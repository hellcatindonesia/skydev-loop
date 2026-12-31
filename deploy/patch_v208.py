#!/usr/bin/env python3
"""Patch v207 -> v208: DIAG visit rumah lengkap (tanpa ubah perilaku).

Bartes: masuk rumah orang lain masih error sesudah v207
(type-only layout), dugaan kekurangan log. Log lama hanya
house-v207 satu baris visit + diag188 hex_awal 64 byte, frame
C/tbulv/PL dibuang, tidak ada urutan sebelum/sesudah visit,
tidak ada hex penuh request/respons, tidak ada snapshot sesi,
tidak ada penanda frame terakhir sebelum client error/putus.

v208 murni penangkapan:
- Ring buffer 60 frame terakhir per pid (in+out, termasuk
  C/tbulv/PL terhitung) selalu direkam; saat visit rumah orang
  lain (house eid0 owner lain) jendela diag208 dibuka 180 detik
  untuk pid pengunjung DAN pid pemilik: ring sebelum visit
  dibuang ke log, lalu tiap frame in/out kedua pid dicatat
  dengan dt_ms sejak visit, hex penuh (cap 4096B), ringkas PB.
  C di-throttle (5 pertama + tiap 20 + hitungan), tbulv/PL penuh.
- house eid0/2/3/7: req hex penuh + respons hex penuh +
  house_data hex + snapshot semua sesi (pid/uid/nick/slot/
  joined/room/world_spawned/spawn_known) + state pemilik
  (type/slot/editing/locked/layouts keys+len).
- HTTP selama jendela aktif dicatat diag208-http (method/path/
  status/durasi), error handle frame + tutup sesi selama
  jendela dicatat diag208-sesi dengan frame terakhir + hitungan.
- Kind diag208-* tidak dipotong mode ringkas.
Perilaku game/katalog/auth/rumah TIDAK diubah sama sekali.
"""
import sys, re as _re
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:120],n,wajib)
    s=s.replace(old,new)
rep("SERVER_VERSION=207","SERVER_VERSION=208")
s=s.replace("pkxd-server-v207","pkxd-server-v208")
s=_re.sub(r"PK XD server v\d+ BESAR","PK XD server v208 BESAR",s,count=1)

# 1) kind diag208 tidak dipotong mode ringkas
rep('_d188 = kind.startswith("diag188")',
    '_d188 = kind.startswith("diag188") or kind.startswith("diag208")')

# 2) helper diag208 sesudah diag188()
HELPERS = '''
# --- v208 DIAG VISIT RUMAH LENGKAP (murni log, tanpa ubah perilaku) ---
_V208_RING={}; _V208_WIN={}; _V208_LOCK=threading.Lock(); _V208_SEQ=[0]
def diag208(kind, text):
    with _V208_LOCK:
        _V208_SEQ[0]+=1; _n=_V208_SEQ[0]
    log_block("diag208-"+kind, "#%d %s"%(_n,text))
def _v208_hex(data, cap=4096):
    try:
        b=bytes(data or b"")
    except Exception:
        return "<bukan-bytes %r>"%(data,)
    if b"eyJ" in b: return "<redacted-jwt len=%d>"%len(b)
    return b[:cap].hex()+("...[dipotong total=%d]"%len(b) if len(b)>cap else "")
def _v208_sessions():
    try:
        with _sess_lock:
            rows=[]
            for x in SESSIONS.values():
                _acc=account_by_uid(str(x.get("uid") or "")) or {}
                rows.append("pid=%s uid=%s nick=%r slot=%s joined=%s room=%s world_spawned=%s spawn_known=%s last_frame=%s"%(
                    x.get("pid"),str(x.get("uid") or "-")[:8],_acc.get("nickname"),
                    x.get("slot"),bool(x.get("joined")),x.get("room"),
                    bool(x.get("world_spawned")),sorted(x.get("spawn_known") or []),
                    x.get("last_frame")))
            return " | ".join(rows) if rows else "(tidak ada sesi)"
    except Exception as e:
        return "snapshot-error=%r"%e
def _v208_window(pid):
    if pid is None: return None
    with _V208_LOCK:
        w=_V208_WIN.get(pid)
        if w and time.time()-w["t0"]<=180: return w
        if w: _V208_WIN.pop(pid,None)
    return None
def _v208_any_window():
    with _V208_LOCK:
        now=time.time()
        return any(now-w["t0"]<=180 for w in _V208_WIN.values())
def _v208_record(pid, arah, op, nm, payload):
    # Rekam ring selalu; selama jendela visit aktif catat penuh.
    try:
        if pid is None: return
        _nm=nm or ("op%d"%op)
        _line="%s op=%d name=%s len=%d hex=%s"%(arah,op,_nm,len(payload),_v208_hex(payload,512))
        with _V208_LOCK:
            ring=_V208_RING.setdefault(pid,[])
            ring.append((time.time(),_line))
            if len(ring)>60: del ring[:len(ring)-60]
        w=_v208_window(pid)
        if not w: return
        _dt=int((time.time()-w["t0"])*1000)
        if _nm=="C":
            w["c_"+arah]=w.get("c_"+arah,0)+1
            if w["c_"+arah]>5 and w["c_"+arah]%20!=0: return
            diag208("frame","visit#%s pid=%s dt_ms=%d %s C_ke=%d hex=%s"%(
                w["id"],pid,_dt,arah,w["c_"+arah],_v208_hex(payload,64)))
            return
        w["n_"+arah]=w.get("n_"+arah,0)+1
        w["last_"+arah]="%s/op%d dt_ms=%d"%(_nm,op,_dt)
        _op2,_nm2,_dt2=_d188_frame_name(payload)
        diag208("frame","visit#%s pid=%s dt_ms=%d %s op=%d name=%s len=%d ringkas=%s hex=%s"%(
            w["id"],pid,_dt,arah,op,_nm,len(payload),
            v57_pb_summary(_dt2) if _dt2 else "(kosong)",_v208_hex(payload)))
    except Exception:
        pass
def _v208_start(visitor_pid, owner_pid, info):
    # Buka jendela untuk pengunjung + pemilik, buang ring sebelum.
    _id=int(time.time()*1000)%100000000
    for pid,peran in ((visitor_pid,"pengunjung"),(owner_pid,"pemilik")):
        if pid is None: continue
        with _V208_LOCK:
            ring=list(_V208_RING.get(pid) or [])
            _V208_WIN[pid]={"t0":time.time(),"id":_id,"peran":peran}
        diag208("visit","MULAI visit#%d peran=%s pid=%s %s"%( _id,peran,pid,info))
        diag208("sebelum","visit#%d pid=%s %d frame terakhir sebelum visit:\\n%s"%(
            _id,pid,len(ring),"\\n".join("  -%dms %s"%(int((time.time()-t)*1000),ln) for t,ln in ring) or "  (kosong)"))
    diag208("sesi","visit#%d snapshot sesi: %s"%(_id,_v208_sessions()))
    return _id
def _v208_close(pid, alasan):
    w=_v208_window(pid)
    if not w: return
    diag208("sesi","visit#%s pid=%s peran=%s TUTUP alasan=%s dt_ms=%d frame_in=%d frame_out=%d C_in=%d C_out=%d terakhir_in=%s terakhir_out=%s snapshot: %s"%(
        w["id"],pid,w.get("peran"),alasan,int((time.time()-w["t0"])*1000),
        w.get("n_in",0),w.get("n_out",0),w.get("c_in",0),w.get("c_out",0),
        w.get("last_in","-"),w.get("last_out","-"),_v208_sessions()))
'''
rep('_D188_MUSTHAVE_HTTP=', HELPERS.strip()+"\n_D188_MUSTHAVE_HTTP=")

# 3) HTTP selama jendela visit aktif
rep('''                if any(k in _raw for k in _D188_MUSTHAVE_HTTP):''',
'''                if _v208_any_window():
                    diag208("http","%s %s -> status=%s durasi_ms=%d content_length=%s err=%s"%(
                        self.command,_raw,self._d188_status,int((time.time()-_t0)*1000),_rh.get("content-length"),_err))
                if any(k in _raw for k in _D188_MUSTHAVE_HTTP):''')

# 4) house: diag req/resp penuh + buka jendela saat visit orang lain
rep('''        house_diag(acc,"house-mech eid=%d owner=%s req_len=%d"%(eid,f_str(f,2,""),len(data)))''',
'''        house_diag(acc,"house-mech eid=%d owner=%s req_len=%d"%(eid,f_str(f,2,""),len(data)))
        diag208("house","req eid=%d dari_uid=%s nick=%r owner_field=%r len=%d ringkas=%s hex=%s"%(
            eid,str(LAST_UID[0])[:8],acc.get("nickname"),f_str(f,2,""),len(data),v57_pb_summary(data),_v208_hex(data)))''')

rep('''                _osess=session_by_uid(_oacc.get("userId"))
                _resync=ensure_spawn(ctx_pid(),_osess) if _osess else False''',
'''                _osess=session_by_uid(_oacc.get("userId"))
                _v208_start(ctx_pid(),(_osess or {}).get("pid"),
                    "pengunjung_uid=%s pengunjung_nick=%r owner_uid=%s owner_nick=%r owner_type=%s owner_slot_state=%s editing=%s locked=%s layouts=%s"%(
                    str(LAST_UID[0])[:8],acc.get("nickname"),str(_oacc.get("userId"))[:8],
                    _oacc.get("nickname"),_oh2.get("type"),_oh2.get("slot"),
                    bool(_oh2.get("editing")),bool(_oh2.get("locked")),
                    {k:len(str(v))//2 for k,v in (_oh2.get("layouts") or {}).items()}))
                diag208("house","visit house_data len=%d hex=%s"% (len(_hd),_v208_hex(_hd)))
                _resync=ensure_spawn(ctx_pid(),_osess) if _osess else False
                diag208("house","visit ensure_spawn pemilik -> pengunjung hasil=%s owner_sesi=%s"%(
                    _resync,("pid=%s slot=%s joined=%s world_spawned=%s"%(_osess.get("pid"),_osess.get("slot"),bool(_osess.get("joined")),bool(_osess.get("world_spawned")))) if _osess else "OFFLINE/tidak ada sesi"))''')

rep('''                return rn,_house_response(_oacc)
            return rn,_house_response(acc)''',
'''                _resp208=_house_response(_oacc)
                diag208("house","visit respons %s len=%d ringkas=%s hex=%s"%(
                    rn,len(_resp208),v57_pb_summary(_resp208),_v208_hex(_resp208)))
                return rn,_resp208
            _resp208=_house_response(acc)
            diag208("house","respons-sendiri %s len=%d ringkas=%s hex=%s"%(
                rn,len(_resp208),v57_pb_summary(_resp208),_v208_hex(_resp208)))
            return rn,_resp208''')

# getall respons penuh
rep('''            log_block("house-v165","getall owner=%s layouts=%d"%(str(_oacc.get("userId"))[:8],len(_seen)))
            return rn,_out''',
'''            log_block("house-v165","getall owner=%s layouts=%d"%(str(_oacc.get("userId"))[:8],len(_seen)))
            diag208("house","getall owner=%s respons len=%d ringkas=%s hex=%s"%(
                str(_oacc.get("userId"))[:8],len(_out),v57_pb_summary(_out),_v208_hex(_out)))
            return rn,_out''')

# select respons penuh
rep('''            log_block("house-v196","select type=%d layout_pulih=%s broadcast clone"%(_hid,bool(_lay)))
            return [(rn,_house_response(acc))]+house_broadcasts(acc)''',
'''            log_block("house-v196","select type=%d layout_pulih=%s broadcast clone"%(_hid,bool(_lay)))
            _resp208=_house_response(acc)
            diag208("house","select type=%d respons len=%d ringkas=%s hex=%s"%(
                _hid,len(_resp208),v57_pb_summary(_resp208),_v208_hex(_resp208)))
            return [(rn,_resp208)]+house_broadcasts(acc)''')

# 5) tcp send/recv: rekam ring + jendela; tutup sesi selama jendela
rep('''        try:
            _pl=data[4:] if len(data)>=4 else data
            _op,_nm,_dt=_d188_frame_name(_pl)''',
'''        try:
            _pl=data[4:] if len(data)>=4 else data
            _op,_nm,_dt=_d188_frame_name(_pl)
            try: _v208_record(_sess["pid"],"out",_op,_nm,_pl)
            except Exception: pass''')

rep('''                _op,_nm,_dt=_d188_frame_name(payload)
                if _nm in ("C","tbulv","PL"):''',
'''                _op,_nm,_dt=_d188_frame_name(payload)
                _v208_record(_sess["pid"],"in",_op,_nm,payload)
                if _nm in ("C","tbulv","PL"):''')

rep('''                except Exception as _fe:
                    diag188("tcp","handle GAGAL name=%s err=%r"%(_nm,_fe)); raise''',
'''                except Exception as _fe:
                    diag188("tcp","handle GAGAL name=%s err=%r"%(_nm,_fe))
                    if _v208_window(_sess["pid"]):
                        diag208("sesi","handle GAGAL pid=%s name=%s err=%r hex=%s"%(
                            _sess["pid"],_nm,_fe,_v208_hex(payload)))
                    raise''')

rep('''        diag188("sesi","tutup dari=%s:%s alasan=%s''',
'''        _v208_close(_sess.get("pid"),_d188_close_reason[0])
        diag188("sesi","tutup dari=%s:%s alasan=%s''')

open(path,"w",encoding="utf-8").write(s)
print("patch v208 OK")
