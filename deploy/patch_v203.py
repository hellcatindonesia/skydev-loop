#!/usr/bin/env python3
"""Patch v202 -> v203: jarak rumah, masuk rumah, login berbarengan.

Bartes 2026-12-31 05:30 WIB: jarak rumah jauh (slot 24/23 petak
ujung), masuk rumah akun pertama dari akun kedua masih error,
login berbarengan tidak saling melihat karakter.

1. Slot rumah naik dari 0 (pemain pertama 0, kedua 1): petak
   berdekatan seperti pengisian room asli; capture i pemain lain
   tersebar 2..23, bukan menurun dari 24. Fallback slot 0.
2. Spawn resync dua arah di C-pertama (ensure_spawn + penanda
   spawn_known per penonton sesudah world-ready): frame spawn
   yang tiba saat penerima masih loading/login berbarengan
   dibuang client dan dulu tidak pernah dikirim ulang; replay
   var/C pid belum ter-spawn tidak menolong.
3. Snapshot login atomik: satu snapshot _others untuk
   JoinedRoom + tbulvb + gerbang announce (dulu dua snapshot,
   tbulvb bisa di luar JoinedRoom = tidak spawn).
4. Visit rumah: ensure_spawn pemilik ke pengunjung sebelum
   respons (rumah/karakter pemilik terdaftar di client
   pengunjung), buang f13 sky karangan (HouseResponse dump
   hanya f1..f12), log slot pengunjung+owner.
"""
import sys, re as _re
path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
s = open(path, encoding="utf-8").read()
def rep(old, new, wajib=1):
    global s
    n = s.count(old); assert n == wajib, "pola %r ketemu %d wajib %d" % (old[:100], n, wajib)
    s = s.replace(old, new)

rep("SERVER_VERSION=202", "SERVER_VERSION=203")
s = s.replace("pkxd-server-v202", "pkxd-server-v203")
s = _re.sub(r"PK XD server v\d+ BESAR", "PK XD server v203 BESAR", s, count=1)

# 1. slot naik dari 0: petak berdekatan
rep('        if sess is None: return 24  # v202 fallback; 25=slot rumah sendiri client',
    '        if sess is None: return 0  # v203 fallback slot awal')
rep('''            slot=24
            while slot in used and slot>0: slot-=1''',
    '''            # v203 slot NAIK dari 0: pemain pertama 0, kedua 1,
            # petak rumah berdekatan. Menurun 24/23 (v202) membuat
            # jarak rumah jauh-jauhan (verdict Bartes 31-12).
            slot=0
            while slot in used and slot<24: slot+=1''')
rep('''            return max(0,min(24,int(sess["slot"])))  # v202 clamp
    return 24''',
    '''            return max(0,min(24,int(sess["slot"])))  # v202 clamp
    return 0  # v203 fallback slot awal, bukan 24''')
rep('            for _cand in range(24,-1,-1):  # v202 jangan 25',
    '            for _cand in range(0,25):  # v203 slot bebas terendah')
rep('            return 24\n        def _owner_acc(owner):',
    '            return 0\n        def _owner_acc(owner):')

# reset penanda spawn saat bind (relogin/room baru bersih)
rep('        sess["uid"]=str(uid); sess["joined"]=True;',
    '        sess["uid"]=str(uid); sess["joined"]=True; sess["spawn_known"]=set(); sess["world_spawned"]=False;  # v203')

# 2. ensure_spawn sesudah announce_join
rep('''    log_block("multi-sesi-v117","announce pid=%d opcode11=%s opcode9+spawn-vars %d frame aaa=%s slot_global=%s ke %d pemain"%(_pid,with_connected,_nframes,bool(_me.get("aaa")),(_me.get("slot")),len(_targets)))
    return len(_targets)''',
    '''    log_block("multi-sesi-v117","announce pid=%d opcode11=%s opcode9+spawn-vars %d frame aaa=%s slot_global=%s ke %d pemain"%(_pid,with_connected,_nframes,bool(_me.get("aaa")),(_me.get("slot")),len(_targets)))
    return len(_targets)
def ensure_spawn(viewer_pid,subject):
    # v203 resync spawn idempoten: kirim opcode9+spawn-vars subject
    # ke viewer hanya bila viewer sudah world-ready dan belum
    # menerima spawn subject sesudah ready. Frame login-time yang
    # dibuang client saat loading tidak menandai spawn_known,
    # jadi C-pertama mengirim ulang sekali. Join berurutan tidak
    # dobel karena announce login ke penonton ready lewat sini.
    if not subject or subject.get("pid")==viewer_pid or not subject.get("uid"): return False
    with _sess_lock:
        _v=SESSIONS.get(viewer_pid)
        if not _v or not _v.get("joined") or not _v.get("world_spawned"): return False
        if str(_v.get("room") or "world")!=str(subject.get("room") or "world"): return False
        _known=_v.setdefault("spawn_known",set())
        if subject["pid"] in _known: return False
        _known.add(subject["pid"]); _send=_v.get("send")
    if not _send: return False
    _acc=account_by_uid(subject.get("uid")) or {}
    _slot=view_slot(viewer_pid,subject["pid"])
    try:
        _send(frame(bytes([9])+struct.pack(">i",room_id_of(str(subject.get("room") or "world")))+struct.pack(">i",subject["pid"])))
        for _fr in spawn_var_frames(subject["pid"],subject.get("uid"),_acc,slot=_slot,aaa=subject.get("aaa")):
            _send(frame(_fr))
    except Exception as e:
        log_block("spawn-v203","ensure_spawn pid=%s -> viewer=%s GAGAL %r"%(subject.get("pid"),viewer_pid,e)); return False
    log_block("spawn-v203","ensure_spawn pid=%d slot=%d -> viewer=%d (resync world-ready)"%(subject["pid"],_slot,viewer_pid))
    return True''')

# announce login ke penonton ready lewat ensure_spawn (tandai),
# penonton belum ready tetap kirim capture tanpa tanda.
rep('''    _nframes=0
    for _t in _targets:
        _slot=view_slot(_t["pid"],_pid)''',
    '''    _nframes=0
    for _t in _targets:
        if _t.get("world_spawned") and ensure_spawn(_t["pid"],_me):
            _nframes=19; continue  # v203 sudah ditandai spawn_known
        _slot=view_slot(_t["pid"],_pid)''')

# 3. snapshot login atomik satu _others
rep('''            _myroom=sess_room(_pid)
            with _sess_lock: _room_pids=sorted(x["pid"] for x in SESSIONS.values() if x.get("joined") and x["pid"]!=_pid and str(x.get("room") or "world")==_myroom)''',
    '''            _myroom=sess_room(_pid)
            # v203 satu snapshot atomik untuk JoinedRoom+tbulvb+
            # announce; dua snapshot lama bisa tbulvb di luar
            # JoinedRoom saat login berbarengan = tidak spawn.
            with _sess_lock: _others=[dict(x) for x in SESSIONS.values() if x.get("joined") and x["pid"]!=_pid and str(x.get("room") or "world")==_myroom]
            _room_pids=sorted(x["pid"] for x in _others)''')
rep('''            _myroom=sess_room(_pid)
            with _sess_lock: _others=[dict(x) for x in SESSIONS.values() if x.get("joined") and x.get("pid")!=_pid and str(x.get("room") or "world")==_myroom]
            for _o in _others:
                _oacc=account_by_uid(_o.get("uid")) or {}''',
    '''            for _o in _others:
                _oacc=account_by_uid(_o.get("uid")) or {}''')

# C-pertama: resync spawn dua arah sebelum replay var/C
rep('''                    _replayed=0
                    _myroom=sess_room(_pid)
                    with _sess_lock: _others=[dict(x) for x in SESSIONS.values() if x.get("joined") and x.get("pid")!=_pid and str(x.get("room") or "world")==_myroom]''',
    '''                    _replayed=0
                    _myroom=sess_room(_pid)
                    with _sess_lock:
                        _others=[dict(x) for x in SESSIONS.values() if x.get("joined") and x["pid"]!=_pid and str(x.get("room") or "world")==_myroom]
                        _me_snap=dict(SESSIONS.get(_pid) or {})
                    # v203 login berbarengan: spawn yang dibuang saat
                    # loading dikirim ulang dua arah sesudah ready,
                    # SEBELUM replay var/C pid yang belum ter-spawn.
                    _resync=0
                    for _o in _others:
                        if ensure_spawn(_pid,_o): _resync+=1
                        if ensure_spawn(_o["pid"],_me_snap): _resync+=1
                    if _others: log_block("spawn-v203","C-pertama pid=%d resync spawn %d arah dari %d pemain lain"%(_pid,_resync,len(_others)))''')

# 4. visit: buang f13 sky karangan + ensure_spawn pemilik
rep('''            _out+=pb_bool(12,_locked_for(oacc,LAST_UID[0]))
            _sky=_hf.get(6,[None])[0]
            _out+=pb_msg(13,bytes(_sky) if isinstance(_sky,(bytes,bytearray)) and _sky else pb_int(1,int(_oh.get("sky",0) or 0)))
            return _out''',
    '''            _out+=pb_bool(12,_locked_for(oacc,LAST_UID[0]))
            # v203 HouseResponse dump hanya f1..f12; f13 sky
            # karangan dibuang (sky ada di var s HouseData f6).
            return _out''')
rep('''                _oh2=dict(_oacc.get("house") or {})
                _hd=house_data(_oacc); _hdf=parse_pb(_hd)
                log_block("house-v202","visit owner=%s type=%s slot=%s editing=%s layout_len=%d walls=%d rooms=%d ext=%d int=%d rumah dikembalikan"%(str(_oacc.get("userId"))[:8],_oh2.get("type"),_slot_of(_oacc.get("userId")),bool(_oh2.get("editing")),len(_hd),len(_hdf.get(2,[])),len(_hdf.get(3,[])),len(_hdf.get(4,[])),len(_hdf.get(5,[]))))
                return rn,_house_response(_oacc)''',
    '''                _oh2=dict(_oacc.get("house") or {})
                _hd=house_data(_oacc); _hdf=parse_pb(_hd)
                # v203 pastikan karakter+rumah pemilik terdaftar di
                # client pengunjung sebelum interior dimuat; spawn
                # login yang dibuang saat loading di-resync di sini.
                _osess=session_by_uid(_oacc.get("userId"))
                _resync=ensure_spawn(ctx_pid(),_osess) if _osess else False
                log_block("house-v203","visit owner=%s type=%s slot=%s slot_pengunjung=%s editing=%s layout_len=%d walls=%d rooms=%d ext=%d int=%d resync_spawn=%s rumah dikembalikan"%(str(_oacc.get("userId"))[:8],_oh2.get("type"),_slot_of(_oacc.get("userId")),_slot_of(LAST_UID[0]),bool(_oh2.get("editing")),len(_hd),len(_hdf.get(2,[])),len(_hdf.get(3,[])),len(_hdf.get(4,[])),len(_hdf.get(5,[])),_resync))
                return rn,_house_response(_oacc)''')

open(path, "w", encoding="utf-8").write(s)
print("patch v203 ok")
