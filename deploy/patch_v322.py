#!/usr/bin/env python3
"""Patch v321 -> v322 Builder dekorasi sama, wujud lawan tidak ada.

Log 2027-01-02 14:32 WIB: Admin pid274003 slot25 dan tamu
pid274004 slot24 satu room activity, ensure_spawn + avatar
resync dua arah terkirim, Terdekat menampilkan Admin, tetapi
wujud avatar tidak tampil di scene Builder.

Probe server asli dua akun satu activity (run 53267144539):
slot i activity NAIK dari 0 (A own i=0, B i=1, byte slot C
0/1), dan pendatang menerima posisi pemain lama sebagai
frame PL layer0 sesudah activity/get (sendiri: PL kosong).
Slot activity kita 25/24 turunan slot rumah world; di scene
Builder indeks spawn sebesar itu tidak ter-spawn client.

v322: slot room activity bebas terendah naik dari 0 (world
tetap turun dari 25 seperti terbukti), dan sesudah
activity/get pendatang menerima PL layer0 posisi pemain
lama satu room (PL kosong bila sendiri, persis asli).
"""
import sys
src=open(sys.argv[1],encoding="utf-8").read(); out=src
def rep(old,new,n=1):
    global out
    assert out.count(old)==n,(old[:100],out.count(old))
    out=out.replace(old,new)
rep("SERVER_VERSION=321","SERVER_VERSION=322")
old='''            _free295=[s for s in range(25,-1,-1) if s not in used]
            slot=_free295[0] if _free295 else -1'''
new='''            # v322 slot activity NAIK dari 0 persis probe asli
            # dua akun (A i=0, B i=1); slot 25/24 turunan rumah
            # world membuat avatar Builder tidak ter-spawn
            # walau presence terkirim dan Terdekat tampil.
            if str(sess.get("room") or "").startswith("activity:"):
                _free322=[s for s in range(0,26) if s not in used]
            else:
                _free322=[s for s in range(25,-1,-1) if s not in used]
            slot=_free322[0] if _free322 else -1'''
rep(old,new)
old='''def _ugc321_schedule_presence(pid,room,aid):'''
new='''def _ugc322_pl_newcomer(pid,room):
    # v322 posisi pemain lama ke pendatang activity sebagai
    # PL layer0 sesudah activity/get, persis probe asli
    # (B menerima PL A slot0 xyzrot layer0; A sendiri PL
    # kosong). Tanpa ini avatar lawan yang diam tidak
    # pernah masuk scene pendatang.
    pid=int(pid or 0); room=str(room or "")
    if not pid or not room.startswith("activity:"): return 0
    with _sess_lock:
        _me=dict(SESSIONS.get(pid) or {})
        _others=[dict(x) for x in SESSIONS.values()
                 if x.get("joined") and x.get("pid")!=pid
                 and str(x.get("room") or "")==room]
    _send=_me.get("send")
    if not _send: return 0
    _n=0
    for _o in _others:
        _lp=_o.get("last_pos")
        if not _lp or len(_lp)<18: continue
        try:
            _send(frame(event(8,"PL",
                bytes([view_slot(pid,_o["pid"])&255,
                       _fresh_seq315(pid,_o["pid"],_lp[1])])
                +bytes(_lp[2:18])+struct.pack(">i",0))))
            _n+=1
        except Exception: pass
    if not _n:
        try: _send(frame(event(8,"PL",b"")))
        except Exception: pass
    log_block("ugc-v322","PL pendatang pid=%d room=%s pemain_lama=%d terkirim=%d slot_sendiri=%s"%(
        pid,room[:24],len(_others),_n,_me.get("slot")))
    return _n

def _ugc321_schedule_presence(pid,room,aid):'''
rep(old,new)
old='''            _ugc321_schedule_presence(ctx_pid(),sess_room(),_rec.get("id"))'''
new='''            _ugc322_pl_newcomer(ctx_pid(),sess_room())
            _ugc321_schedule_presence(ctx_pid(),sess_room(),_rec.get("id"))'''
rep(old,new)
open(sys.argv[2],"w",encoding="utf-8").write(out)
print("patch v322 OK",len(out))
