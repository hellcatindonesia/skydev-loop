#!/usr/bin/env python3
"""Patch v201 -> v202: masuk rumah akun pertama dari akun kedua.

Bukti log VPS 2026-12-30 22:24:56 WIB: Wannabe (slot24) kirim
house eid0 owner=SkyDev, server balas get_home_response type2756
(Admin Vacation Island, sah) slot=25 editing=False, lalu client
diam 12 detik dan tutup sendiri; nol error server, pet depan
rumah sudah terbaca. Capture server asli: own i=25, pemain lain
i=0..24 -- 25 adalah slot rumah SENDIRI di client. v117 memberi
pemain pertama slot global 25, jadi di layar pengunjung rumah
pemilik menempati slot rumah sendiri pengunjung (25) dan
LoadInternalHome gagal/diam. Perbaikan: slot global maksimum 24
(pemain pertama 24, kedua 23, dst), semua jalur i/f7 di-clamp
24, fallback _slot_of mulai 24. Sekalian allocation
gameServerOwnerId = destination (teleport ke teman), dan log
visit mencatat payload layout pemilik (len/rooms/int/ext) agar
kegagalan berikutnya terukur. f4 HouseOwnerName tetap nickname
sesuai nama field dump.
"""
import sys, re as _re
path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
s = open(path, encoding="utf-8").read()
def rep(old, new, wajib=1):
    global s
    n = s.count(old); assert n == wajib, "pola %r ketemu %d wajib %d" % (old[:100], n, wajib)
    s = s.replace(old, new)

rep("SERVER_VERSION=201", "SERVER_VERSION=202")
s = s.replace("pkxd-server-v201", "pkxd-server-v202")
s = _re.sub(r"PK XD server v\d+ BESAR", "PK XD server v202 BESAR", s, count=1)

# slot global maksimum 24: 25 = slot rumah sendiri di client
rep('        if sess is None: return 25  # v117 fallback satu pemain',
    '        if sess is None: return 24  # v202 fallback; 25=slot rumah sendiri client')
rep('''            slot=25
            while slot in used and slot>0: slot-=1''',
    '''            # v202: JANGAN beri 25 ke siapa pun. Capture asli own
            # i=25, pemain lain 0..24; log 22:24 visit slot25 ->
            # client pengunjung diam 12 dtk lalu tutup. Pemain
            # pertama 24, kedua 23, dst tetap beda petak spawn.
            slot=24
            while slot in used and slot>0: slot-=1''')
rep('''        sess=SESSIONS.get(other_pid)
        if sess is not None and sess.get("slot") is not None:
            return int(sess["slot"])
    return 24''',
    '''        sess=SESSIONS.get(other_pid)
        if sess is not None and sess.get("slot") is not None:
            return max(0,min(24,int(sess["slot"])))  # v202 clamp
    return 24''')

# clamp i bulk own + pemain lain
rep('vars_={"i":("byte",max(0,int(slot if slot is not None else house.get("slot",0) or 0))),',
    'vars_={"i":("byte",max(0,min(24,int(slot if slot is not None else house.get("slot",0) or 0)))),  # v202 i maks24')
rep('"i":("byte",max(0,int(slot if slot is not None else house.get("slot",0) or 0))),"gp":False,',
    '"i":("byte",max(0,min(24,int(slot if slot is not None else house.get("slot",0) or 0)))),"gp":False,  # v202 i maks24')

# _slot_of clamp + fallback mulai 24
rep('''            _s=session_by_uid(uid)
            if _s is not None and _s.get("slot") is not None: return int(_s["slot"])
            if str(uid)==str(LAST_UID[0]): return int(house.get("slot",0) or 0)''',
    '''            _s=session_by_uid(uid)
            if _s is not None and _s.get("slot") is not None: return max(0,min(24,int(_s["slot"])))  # v202
            if str(uid)==str(LAST_UID[0]): return max(0,min(24,int(house.get("slot",0) or 0)))''')
rep('            for _cand in range(25,-1,-1):',
    '            for _cand in range(24,-1,-1):  # v202 jangan 25')

# allocation gameServerOwnerId = destination bila teleport
rep('"gameServerOwnerId":str(_uid or "")',
    '"gameServerOwnerId":str(_dest or _uid or "")')

# log visit payload pemilik terukur
rep('''                _oh2=dict(_oacc.get("house") or {})
                log_block("house-v201","visit owner=%s type=%s slot=%s editing=%s rumah dikembalikan"%(str(_oacc.get("userId"))[:8],_oh2.get("type"),_slot_of(_oacc.get("userId")),bool(_oh2.get("editing"))))
                return rn,_house_response(_oacc)''',
    '''                _oh2=dict(_oacc.get("house") or {})
                _hd=house_data(_oacc); _hdf=parse_pb(_hd)
                log_block("house-v202","visit owner=%s type=%s slot=%s editing=%s layout_len=%d walls=%d rooms=%d ext=%d int=%d rumah dikembalikan"%(str(_oacc.get("userId"))[:8],_oh2.get("type"),_slot_of(_oacc.get("userId")),bool(_oh2.get("editing")),len(_hd),len(_hdf.get(2,[])),len(_hdf.get(3,[])),len(_hdf.get(4,[])),len(_hdf.get(5,[]))))
                return rn,_house_response(_oacc)''')

open(path, "w", encoding="utf-8").write(s)
print("patch v202 ok")
