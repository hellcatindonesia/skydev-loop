#!/usr/bin/env python3
"""Patch v322 -> v323 Builder kursi terisi, wujud tidak terlihat.

Bukti Bartes 2027-01-02 14:45 WIB: akun kedua duduk kursi kiri,
akun pertama tidak bisa duduk kursi kiri (terisi) tapi kanan bisa;
pemain ada di server sama, wujud tidak terlihat dua arah.
Log 14:44: JollyFalcon pid274003 slot0, Admin pid274004 slot1,
satu room activity, ensure_spawn + avatar resync dua arah +
PL pendatang terkirim, C relay jalan, slot_interaction sampai.

Banding frame probe server asli dua akun satu activity
(run 53267144539) vs kita:
- Asli tbulvb pemain lama = 19 kunci persis
  rt,D,hs,ht,bp,hw,sr,brp,i,j,k,l,m,o,ct,sdd,s,y,pl.
  Kita menambah ds,hrsl,mg,eb,po,I,e,g,h,gp,ap,pb,he
  (I=invisible, h=editing rumah ikut terkirim di activity).
- Asli announce pendatang ke pemain lama: op11, op9,
  tbulv i=1,l,sr,hw,ct,o..., op11 lagi.
  Kita tanpa op11.
- Asli relay C activity DUA frame per gerakan, byte ekor
  decompressed 01 lalu 00, seq sama. Kita satu frame ekor 00.
- Resync avatar kita membuang i/s/ht (var penting v305),
  jadi spawn ulang activity tanpa slot i.

v323 samakan presence activity ke probe asli, world tidak
diubah: bulk/spawn activity 19 kunci asli tanpa I/h/ds/po/ap,
resync activity memuat i/s/ht, announce/ensure activity
op11 sebelum+sesudah, relay C activity dua frame ekor 1+0
seq sama, posisi menyusul spawn activity C ganda + PL layer0,
var layer A ikut di-relay.
"""
import sys
src=open(sys.argv[1],encoding="utf-8").read(); out=src
def rep(old,new,n=1):
    global out
    assert out.count(old)==n,(old[:100],out.count(old))
    out=out.replace(old,new)
rep("SERVER_VERSION=322","SERVER_VERSION=323")

# var layer A ikut relay (dump UserVariablePlayerWorldLayer)
rep('RELAY_VAR_KEYS={"m","o","j","hs","he","ap","l","ds","s","i","ht","k","D","rt","I","B","bp","ct","y","pl","hw","sr","aaa","x","z","e","he2","h","hrsl","mg","pb","eb","g","brp","gp","po"}',
    'RELAY_VAR_KEYS={"m","o","j","hs","he","ap","l","ds","s","i","ht","k","D","rt","I","B","bp","ct","y","pl","hw","sr","aaa","x","z","e","he2","h","hrsl","mg","pb","eb","g","brp","gp","po","A"}  # v323 +A layer')

# C relay: tail + seq eksplisit, frame ganda activity
old='''def c_relay_payload(sender_pid,viewer_pid,data):'''
new='''def c_relay_payload(sender_pid,viewer_pid,data,tail=0,seq=None):'''
rep(old,new)
old='''    if not data or len(data)<18: return None
    _seq315=_fresh_seq315(viewer_pid,sender_pid,data[1])
    rec=bytes([view_slot(viewer_pid,sender_pid)&255,_seq315])+bytes(data[2:18])
    co=zlib.compressobj(6,zlib.DEFLATED,-15)
    return event(8,"C",co.compress(rec+b"\\x00")+co.flush())'''
new='''    if not data or len(data)<18: return None
    _seq315=_fresh_seq315(viewer_pid,sender_pid,data[1]) if seq is None else int(seq)&255
    rec=bytes([view_slot(viewer_pid,sender_pid)&255,_seq315])+bytes(data[2:18])
    co=zlib.compressobj(6,zlib.DEFLATED,-15)
    return event(8,"C",co.compress(rec+bytes([int(tail)&255]))+co.flush())
def _c_frames323(sender_pid,viewer_pid,data):
    # v323 relay C activity dua frame ekor 1 lalu 0 seq sama
    # persis probe asli; world satu frame ekor 0 seperti terbukti.
    with _sess_lock:
        _room323=str((SESSIONS.get(sender_pid) or {}).get("room") or "world")
    if not _room323.startswith("activity:"):
        _f=c_relay_payload(sender_pid,viewer_pid,data)
        return [_f] if _f else []
    _seq323=_fresh_seq315(viewer_pid,sender_pid,data[1])
    return [c_relay_payload(sender_pid,viewer_pid,data,tail=1,seq=_seq323),
            c_relay_payload(sender_pid,viewer_pid,data,tail=0,seq=_seq323)]'''
rep(old,new)

# posisi menyusul spawn: activity C ganda + PL layer0
old='''        _lp=(subject or {}).get("last_pos")
        if _lp and len(_lp)>=18:
            _f=c_relay_payload(subject["pid"],viewer_pid,bytes(_lp))
            if _f: out.append(_f)
        if (subject or {}).get("layer") is not None:'''
new='''        _lp=(subject or {}).get("last_pos")
        _act323=str((subject or {}).get("room") or "").startswith("activity:")
        if _lp and len(_lp)>=18:
            out.extend(_c_frames323(subject["pid"],viewer_pid,bytes(_lp)))
            if _act323:
                # v323 PL layer0 sesudah C ganda persis probe
                # asli pendatang; layer sesi basi dari world
                # tidak boleh memindah avatar activity.
                out.append(event(8,"PL",
                    bytes([view_slot(viewer_pid,subject["pid"])&255,
                           _fresh_seq315(viewer_pid,subject["pid"],_lp[1])])
                    +bytes(_lp[2:18])+struct.pack(">i",0)))
                return out
        if (subject or {}).get("layer") is not None:'''
rep(old,new)

# relay C live: activity kirim dua frame per penonton
old='''def relay_c_to_others(sender_pid,data):
    # v315 hanya viewer world-ready (probe asli: sesi belum
    # in-world menerima nol C; replay C-pertama menutupnya).
    return relay_to_others(b"",exclude_pid=sender_pid,ready_only=True,
        transform=lambda _vp,_pl: c_relay_payload(sender_pid,_vp,data) or b"")'''
new='''def relay_c_to_others(sender_pid,data):
    # v315 hanya viewer world-ready (probe asli: sesi belum
    # in-world menerima nol C; replay C-pertama menutupnya).
    # v323 activity: dua frame C ekor 1+0 per penonton.
    with _sess_lock:
        _room323=str((SESSIONS.get(sender_pid) or {}).get("room") or "world")
        _targets323=[dict(x) for x in SESSIONS.values()
                     if x.get("joined") and x.get("world_spawned")
                     and x.get("pid")!=sender_pid and x.get("send")
                     and str(x.get("room") or "world")==_room323]
    if not _room323.startswith("activity:"):
        return relay_to_others(b"",exclude_pid=sender_pid,ready_only=True,
            transform=lambda _vp,_pl: c_relay_payload(sender_pid,_vp,data) or b"")
    _sent323=0
    for _t323 in _targets323:
        try:
            for _fr323 in _c_frames323(sender_pid,_t323["pid"],data):
                _t323["send"](frame(_fr323))
            _sent323+=1
        except Exception as e:
            log_block("ugc-v323","relay C ganda ke pid=%s GAGAL %r"%(_t323.get("pid"),e))
    return _sent323'''
rep(old,new)

# bulk tbulvb activity: 19 kunci asli saja
old='''    # v305: tbulvb activity tetap memuat i/s/ht/h lengkap.
    body=struct.pack(">i",player_id)'''
new='''    # v305: tbulvb activity tetap memuat i/s/ht lengkap.
    # v323 activity hanya 19 kunci probe asli, tanpa
    # I/h/ds/po/ap/he/mg/eb/e/g/gp/pb/hrsl karangan mini.
    if activity:
        _keep323=["rt","D","hs","ht","bp","hw","sr","brp","i","j","k","l","m","o","ct","sdd","s","y","pl"]
        vars_={_k:vars_[_k] for _k in _keep323 if _k in vars_}
    body=struct.pack(">i",player_id)'''
rep(old,new)

# spawn vars activity: tanpa ap/po/I/ds, tanpa h ekor
old='''    keep={"i","l","sr","s","ht","k","m","j","ap","D","rt","y","pl","hs","hw","ds","ct","sdd","brp","bp","o","po","I"}  # v130 +ds; v305 activity keep i/s/ht'''
new='''    keep={"i","l","sr","s","ht","k","m","j","ap","D","rt","y","pl","hs","hw","ds","ct","sdd","brp","bp","o","po","I"}  # v130 +ds; v305 activity keep i/s/ht
    if activity:
        # v323 spawn activity 19 kunci asli, tanpa I/ds/po/ap
        keep={"i","l","sr","s","ht","k","m","j","D","rt","y","pl","hs","hw","ct","sdd","brp","bp","o"}'''
rep(old,new)
old='''    _kb=b"h"; frames.append(event(8,"tbulv",struct.pack(">i",player_id)+struct.pack(">i",len(_kb))+_kb+typed(bool(((acc or {}).get("house") or {}).get("editing",False)))))  # v205 h spawn; v305 juga activity
    return frames'''
new='''    if not activity:
        _kb=b"h"; frames.append(event(8,"tbulv",struct.pack(">i",player_id)+struct.pack(">i",len(_kb))+_kb+typed(bool(((acc or {}).get("house") or {}).get("editing",False)))))  # v205 h spawn; v323 activity tanpa h persis bulk asli
    return frames'''
rep(old,new)

# announce activity: op11 sebelum + sesudah
old='''        try:
            _t["send"](frame(bytes([9])+struct.pack(">i",room_id_of(str(_me.get("room") or "world")))+struct.pack(">i",_pid)))
            for _fr in _frames: _t["send"](frame(_fr))
            for _pf in _pos_frames_for(_me,_t["pid"]): _t["send"](frame(_pf))  # v223
        except Exception as e: log_block("multi-sesi-v117","announce ke pid=%s GAGAL %r"%(_t.get("pid"),e))'''
new='''        try:
            _act323=str(_me.get("room") or "").startswith("activity:")
            if _act323: _t["send"](frame(bytes([11])+struct.pack(">i",_pid)))  # v323 op11 asli
            _t["send"](frame(bytes([9])+struct.pack(">i",room_id_of(str(_me.get("room") or "world")))+struct.pack(">i",_pid)))
            for _fr in _frames: _t["send"](frame(_fr))
            for _pf in _pos_frames_for(_me,_t["pid"]): _t["send"](frame(_pf))  # v223
            if _act323: _t["send"](frame(bytes([11])+struct.pack(">i",_pid)))
        except Exception as e: log_block("multi-sesi-v117","announce ke pid=%s GAGAL %r"%(_t.get("pid"),e))'''
rep(old,new)

# ensure_spawn activity: op11 sebelum + sesudah
old='''    try:
        _send(frame(bytes([9])+struct.pack(">i",room_id_of(str(subject.get("room") or "world")))+struct.pack(">i",subject["pid"])))
        for _fr in spawn_var_frames(subject["pid"],subject.get("uid"),_acc,slot=_slot,aaa=subject.get("aaa"),activity=str(subject.get("room") or "").startswith("activity:")):
            _send(frame(_fr))
        for _pf in _pos_frames_for(subject,viewer_pid): _send(frame(_pf))  # v223 posisi menyusul spawn
    except Exception as e:
        log_block("spawn-v205","ensure_spawn pid=%s -> viewer=%s GAGAL %r (known tidak ditandai, bisa retry)"%(subject.get("pid"),viewer_pid,e)); return False'''
new='''    try:
        _act323=str(subject.get("room") or "").startswith("activity:")
        if _act323: _send(frame(bytes([11])+struct.pack(">i",subject["pid"])))  # v323 op11 asli
        _send(frame(bytes([9])+struct.pack(">i",room_id_of(str(subject.get("room") or "world")))+struct.pack(">i",subject["pid"])))
        for _fr in spawn_var_frames(subject["pid"],subject.get("uid"),_acc,slot=_slot,aaa=subject.get("aaa"),activity=_act323):
            _send(frame(_fr))
        for _pf in _pos_frames_for(subject,viewer_pid): _send(frame(_pf))  # v223 posisi menyusul spawn
        if _act323: _send(frame(bytes([11])+struct.pack(">i",subject["pid"])))
    except Exception as e:
        log_block("spawn-v205","ensure_spawn pid=%s -> viewer=%s GAGAL %r (known tidak ditandai, bisa retry)"%(subject.get("pid"),viewer_pid,e)); return False'''
rep(old,new)

# avatar resync activity: jangan buang i/s/ht
old='''        _send(frame(bytes([9])+struct.pack(">i",room_id_of(str(subject.get("room") or "world")))+struct.pack(">i",subject["pid"])))
        _n=0
        for _fr in spawn_var_frames(subject["pid"],subject.get("uid"),_acc,slot=_slot,aaa=subject.get("aaa"),activity=str(subject.get("room") or "").startswith("activity:")):
            try:
                _klen=struct.unpack(">i",_fr[11:15])[0]; _key=_fr[15:15+_klen].decode(errors="replace")
            except Exception: continue
            if _key in ("i","s","ht","h"): continue
            _send(frame(_fr)); _n+=1
        for _pf in _pos_frames_for(subject,viewer["pid"]): _send(frame(_pf)); _n+=1  # v223'''
new='''        _act323=str(subject.get("room") or "").startswith("activity:")
        if _act323: _send(frame(bytes([11])+struct.pack(">i",subject["pid"])))
        _send(frame(bytes([9])+struct.pack(">i",room_id_of(str(subject.get("room") or "world")))+struct.pack(">i",subject["pid"])))
        _n=0
        for _fr in spawn_var_frames(subject["pid"],subject.get("uid"),_acc,slot=_slot,aaa=subject.get("aaa"),activity=_act323):
            try:
                _klen=struct.unpack(">i",_fr[11:15])[0]; _key=_fr[15:15+_klen].decode(errors="replace")
            except Exception: continue
            # v323 activity resync memuat i/s/ht lengkap;
            # membuangnya membuat spawn ulang tanpa slot.
            if not _act323 and _key in ("i","s","ht","h"): continue
            _send(frame(_fr)); _n+=1
        for _pf in _pos_frames_for(subject,viewer["pid"]): _send(frame(_pf)); _n+=1  # v223
        if _act323: _send(frame(bytes([11])+struct.pack(">i",subject["pid"]))); _n+=1'''
rep(old,new)

open(sys.argv[2],"w",encoding="utf-8").write(out)
print("patch v323 OK",len(out))
