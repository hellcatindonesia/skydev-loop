#!/usr/bin/env python3
"""Patch v204 -> v205: masuk rumah orang lain.

Log 31-12 06:34:25 visit Wannabe->SkyDev type2756 layout_len56
walls1 rooms3 ext0 int0 layout_kosong_nonstarter=True; tidak ada
eid1/eid2 SkyDev, layout asli belum tersimpan. Dump: rooms per
tipe tetap, walls luar 3, interior dibangun dari rooms aset tipe;
template starter rooms3 dilabeli 2756 tidak cocok aset 2756.
Audit kode menemukan layout kaya bisa dibuang/ditimpa:
house_data f1 mismatch di layouts[type], getall layout kosong
menang, select/template menghancurkan, editing basi, spawn h
hilang, ensure_spawn known sebelum kirim sukses, slot fallback 25.
Patch ini memperbaiki jalur simpan/saji itu tanpa renumber slot.
"""
import sys, re as _re
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:120],n,wajib)
    s=s.replace(old,new)
rep("SERVER_VERSION=204","SERVER_VERSION=205")
s=s.replace("pkxd-server-v204","pkxd-server-v205")
s=_re.sub(r"PK XD server v\d+ BESAR","PK XD server v205 BESAR",s,count=1)

# 1 house_data: layouts[type] f1 mismatch di-relabel (kunci otoritatif),
# rawHex mismatch tetap ditolak; geometri rooms<=1 asli dipertahankan.
rep('''    _cands=[]
    for _hex in [h.get("rawHex"),(h.get("layouts") or {}).get(str(_ht))]:
        try:
            _raw=bytes.fromhex(str(_hex or ""))
            if _valid_house_data(_raw) and f_int(parse_pb(_raw),1,0)==_ht: _cands.append(_raw)
        except Exception: pass
    if _cands:
        _use=max(_cands,key=_house_richness)
        if _house_richness(_use)[0]<=1 and _house_richness(_use)[1]==0:
            return _empty_house_data(_ht)''',
'''    _cands=[]
    try:
        _raw=bytes.fromhex(str(h.get("rawHex") or ""))
        if _valid_house_data(_raw) and f_int(parse_pb(_raw),1,0)==_ht: _cands.append(_raw)
    except Exception: pass
    try:  # v205 kunci layouts[type] otoritatif walau f1 lama
        _raw=bytes.fromhex(str((h.get("layouts") or {}).get(str(_ht)) or ""))
        if _valid_house_data(_raw): _cands.append(_house_relabel(_raw,_ht))
    except Exception: pass
    if _cands:
        _use=max(_cands,key=_house_richness)''')

# 2 spawn_var_frames: tambah h editing + aaa ekor capture
rep('''    keep={"i","l","sr","s","ht","k","m","j","ap","D","rt","y","pl","hs","hw","ds","ct","sdd","brp","bp","o","po","I"}  # v130 +ds: pendatang streak-nya terlihat pemain lama
    frames=[]''',
'''    keep={"i","l","sr","s","ht","k","m","j","ap","D","rt","y","pl","hs","hw","ds","ct","sdd","brp","bp","o","po","I"}  # v130 +ds: pendatang streak-nya terlihat pemain lama
    frames=[]
    if aaa:  # v205 aaa ekor spawn capture, dulu parameter dibuang
        _kb=b"aaa"; frames.append(event(8,"tbulv",struct.pack(">i",player_id)+struct.pack(">i",len(_kb))+_kb+typed(bytes(aaa))))''')
rep('''        if key in keep: frames.append(fr)
    return frames''',
'''        if key in keep: frames.append(fr)
    _kb=b"h"; frames.append(event(8,"tbulv",struct.pack(">i",player_id)+struct.pack(">i",len(_kb))+_kb+typed(bool(((acc or {}).get("house") or {}).get("editing",False)))))  # v205 h spawn
    return frames''')

# 3 ensure_spawn: verifikasi subject hidup, known hanya sesudah kirim sukses
rep('''    if not subject or subject.get("pid")==viewer_pid or not subject.get("uid"): return False
    with _sess_lock:
        _v=SESSIONS.get(viewer_pid)
        if not _v or not _v.get("joined") or not _v.get("world_spawned"): return False
        if str(_v.get("room") or "world")!=str(subject.get("room") or "world"): return False
        _known=_v.setdefault("spawn_known",set())
        if subject["pid"] in _known: return False
        _known.add(subject["pid"]); _send=_v.get("send")''',
'''    if not subject or subject.get("pid")==viewer_pid or not subject.get("uid"): return False
    with _sess_lock:
        _v=SESSIONS.get(viewer_pid); _sub=SESSIONS.get(subject.get("pid"))
        if not _sub or not _sub.get("joined") or str(_sub.get("uid"))!=str(subject.get("uid")): return False
        if not _v or not _v.get("joined") or not _v.get("world_spawned"): return False
        if str(_v.get("room") or "world")!=str(_sub.get("room") or "world"): return False
        _known=_v.setdefault("spawn_known",set())
        if subject["pid"] in _known: return False
        _send=_v.get("send")''')
rep('''    except Exception as e:
        log_block("spawn-v203","ensure_spawn pid=%s -> viewer=%s GAGAL %r"%(subject.get("pid"),viewer_pid,e)); return False
    log_block("spawn-v203","ensure_spawn pid=%d slot=%d -> viewer=%d (resync world-ready)"%(subject["pid"],_slot,viewer_pid))''',
'''    except Exception as e:
        log_block("spawn-v205","ensure_spawn pid=%s -> viewer=%s GAGAL %r (known tidak ditandai, bisa retry)"%(subject.get("pid"),viewer_pid,e)); return False
    with _sess_lock:
        _v=SESSIONS.get(viewer_pid)
        if _v is not None: _v.setdefault("spawn_known",set()).add(subject["pid"])
    log_block("spawn-v205","ensure_spawn pid=%d slot=%d -> viewer=%d (resync world-ready)"%(subject["pid"],_slot,viewer_pid))''')

# 4 house_broadcasts urutan i,h,ht,s (s terakhir)
rep('''    return [var_broadcast("s",_hd),var_broadcast("i",("byte",session_slot())),  # v117 own i=slot global sesi ini; relay i ke pemain lain = slot global pengirim
            var_broadcast("h",bool(house.get("editing",False))),  # v204 pengunjung tahu pemilik edit
            var_broadcast("ht",max(0,int(house.get("template",0) or 0)))]  # v165 ht sama bulk/spawn (template -1 -> 0)''',
'''    return [var_broadcast("i",("byte",session_slot())),  # v205 i sebelum s persis spawn capture
            var_broadcast("h",bool(house.get("editing",False))),
            var_broadcast("ht",max(0,int(house.get("template",0) or 0))),
            var_broadcast("s",_hd)]''')

# 5 slot fallback offline jangan 25 / slot pengunjung
rep('''            for _cand in range(25,-1,-1):  # v204 slot bebas dari 25
                if _cand not in _used and _cand!=_me.get("slot"): return _cand
            return 25''',
'''            for _cand in range(24,-1,-1):  # v205 offline jangan 25
                if _cand not in _used and _cand!=_me.get("slot"): return _cand
            return 24''')

# 6 editing hanya bila pemilik online; log visit v205 + f4/f5 nick dump
rep('pb_bool(3,bool(_oh.get("editing")))','pb_bool(3,bool(_oh.get("editing")) and session_by_uid(oacc.get("userId")) is not None)  # v205 editing basi offline')
s=s.replace('log_block("house-v204","visit layout_kosong_nonstarter=','log_block("house-v205","visit layout_kosong_nonstarter=')

# 7 _save_layout kunci house.type + relabel mismatch
rep('''            if h.get("rawHex"):
                try: _lt=f_int(parse_pb(bytes.fromhex(str(h["rawHex"]))),1,0)
                except Exception: _lt=0
                if _lt>0:
                    _lay=dict(h.get("layouts") or {}); _lay[str(_lt)]=h["rawHex"]; h["layouts"]=_lay
            return h''',
'''            if h.get("rawHex"):
                try:
                    _raw=bytes.fromhex(str(h["rawHex"])); _lt=int(h.get("type",0) or 0) or f_int(parse_pb(_raw),1,0)
                    if _lt>0 and _valid_house_data(_raw):
                        _lay=dict(h.get("layouts") or {}); _lay[str(_lt)]=_house_relabel(_raw,_lt).hex(); h["layouts"]=_lay
                except Exception: pass
            return h''')

# 8 select: layout mismatch di-relabel, jangan ditimpa kosong
rep('''            _lay=(house.get("layouts") or {}).get(str(_hid))
            if _lay:
                # v193 layout di kunci tipe ini bisa teracuni hex
                # starter (template activate); hanya pakai bila
                # f1-nya benar tipe yang dipilih.
                try:
                    if f_int(parse_pb(bytes.fromhex(str(_lay))),1,0)!=_hid: _lay=None
                except Exception: _lay=None
            if _lay:
                house["rawHex"]=_lay
            else:''',
'''            _lay=(house.get("layouts") or {}).get(str(_hid))
            if _lay:
                try:
                    _raw=bytes.fromhex(str(_lay))
                    _lay=_house_relabel(_raw,_hid).hex() if _valid_house_data(_raw) else None
                except Exception: _lay=None
            if _lay:
                house["rawHex"]=_lay; house=_save_layout(house)
            else:''')

# 9 getall: aktif selalu house_data, lain relabel ke kuncinya
rep('''            _seen=set()
            for _t,_hex in sorted((_oh.get("layouts") or {}).items()):
                try:
                    _raw=bytes.fromhex(str(_hex))
                    if _valid_house_data(_raw) and f_int(parse_pb(_raw),1,0)==int(_t):
                        if int(_t)!=HOUSE_TYPE and _is_copied_starter(_raw): _raw=_empty_house_data(int(_t))
                        _out+=pb_msg(3,_raw); _seen.add(int(_t))
                except Exception: pass
            if int(_oh.get("type",HOUSE_TYPE) or HOUSE_TYPE) not in _seen:
                _out+=pb_msg(3,house_data(_oacc))''',
'''            _seen=set(); _aktif=int(_oh.get("type",HOUSE_TYPE) or HOUSE_TYPE)
            for _t,_hex in sorted((_oh.get("layouts") or {}).items()):
                try:
                    if int(_t)==_aktif: continue
                    _raw=bytes.fromhex(str(_hex))
                    if _valid_house_data(_raw):
                        _raw=_house_relabel(_raw,int(_t))
                        if int(_t)!=HOUSE_TYPE and _is_copied_starter(_raw): _raw=_empty_house_data(int(_t))
                        _out+=pb_msg(3,_raw); _seen.add(int(_t))
                except Exception: pass
            _out+=pb_msg(3,house_data(_oacc)); _seen.add(_aktif)  # v205 aktif sama persis visit''')

# 10 template activate relabel + swap layout lama
rep('''            _cur=house_data(acc).hex()
            house["rawHex"]=_tpl[str(_tid)]; house["template"]=_tid
            _lay=dict(house.get("layouts") or {}); _lay[str(int(house.get("type",HOUSE_TYPE) or HOUSE_TYPE))]=house["rawHex"]; house["layouts"]=_lay''',
'''            _cur=house_data(acc).hex(); _ht=int(house.get("type",HOUSE_TYPE) or HOUSE_TYPE)
            try:
                _traw=bytes.fromhex(str(_tpl[str(_tid)]))
                house["rawHex"]=_house_relabel(_traw,_ht).hex() if _valid_house_data(_traw) else _empty_house_data(_ht).hex()
            except Exception: house["rawHex"]=_empty_house_data(_ht).hex()
            house["template"]=_tid; _tpl[str(_tid)]=_cur  # v205 swap, layout lama tidak hilang
            house=_save_layout(house)''')
rep('update_account(LAST_UID[0],house=house)\n            log_block("house-v165","template activate id=%d broadcast clone"%_tid)',
    'update_account(LAST_UID[0],house=house,houseTemplates=_tpl)\n            log_block("house-v205","template activate id=%d relabel+swap broadcast clone"%_tid)')

open(path,"w",encoding="utf-8").write(s)
print("patch v205 ok")
