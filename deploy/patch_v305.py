#!/usr/bin/env python3
# v305 Builder waiting player data: v304 membuang var rumah
# i/s/ht/h dari login activity. Log 10:11 WIB membuktikan
# client berhenti sebelum init_pos/activity/get (hanya
# Analytics), sedangkan v303 dengan var lengkap lanjut ke
# init_pos+activity/get. Catatan lama + metadata client:
# gerbang important variables menunggu key s/i. Pulihkan
# var lengkap di semua jalur activity; allocation numerik
# dan ActivityItem v304 dipertahankan.
import sys
src = open(sys.argv[1], encoding="utf-8").read()
def rep(old, new, n=1):
    global src
    assert src.count(old) == n, (old[:80], src.count(old))
    src = src.replace(old, new)

rep("SERVER_VERSION=304", "SERVER_VERSION=305")

# bulk own-login: i/s/ht wajib hadir juga di activity.
rep('''    house_diag(acc,"bulk-vars-login")
    if activity:
        for _hk in ("i","s","ht","h"): vars_.pop(_hk,None)
    frames=[]''',
'''    house_diag(acc,"bulk-vars-login")
    # v305: activity=True TIDAK membuang i/s/ht; ketiganya
    # important variables gerbang waiting player data.
    frames=[]''')

# tbulvb pemain lama: var lengkap seperti world.
rep('''    if activity:
        for _hk in ("i","s","ht","h"): vars_.pop(_hk,None)
    body=struct.pack(">i",player_id)''',
'''    # v305: tbulvb activity tetap memuat i/s/ht/h lengkap.
    body=struct.pack(">i",player_id)''')

# spawn pendatang: keep + h lengkap.
rep('''    keep={"i","l","sr","s","ht","k","m","j","ap","D","rt","y","pl","hs","hw","ds","ct","sdd","brp","bp","o","po","I"}  # v130 +ds: pendatang streak-nya terlihat pemain lama
    if activity: keep-={"i","s","ht","h"}''',
'''    keep={"i","l","sr","s","ht","k","m","j","ap","D","rt","y","pl","hs","hw","ds","ct","sdd","brp","bp","o","po","I"}  # v130 +ds; v305 activity keep i/s/ht''')
rep('''    if not activity:
        _kb=b"h"; frames.append(event(8,"tbulv",struct.pack(">i",player_id)+struct.pack(">i",len(_kb))+_kb+typed(bool(((acc or {}).get("house") or {}).get("editing",False)))))  # v205 h spawn''',
'''    _kb=b"h"; frames.append(event(8,"tbulv",struct.pack(">i",player_id)+struct.pack(">i",len(_kb))+_kb+typed(bool(((acc or {}).get("house") or {}).get("editing",False)))))  # v205 h spawn; v305 juga activity''')

# role refresh sesi activity: i/h/ht/s tetap dikirim.
rep('''        if str(_s.get("room") or "").startswith("activity:"):
            _vals=[(_k,_v) for _k,_v in _vals if _k not in ("i","h","ht","s")]
        try:''',
'''        # v305: refresh activity tidak membuang i/h/ht/s.
        try:''')

# log bukti own vars activity sesudah bulk login terkirim.
rep('''            for _bv in bulk_vars(_pid,uid,acc,slot=_slot,own_login=True,activity=_myroom.startswith("activity:")): send(frame(_bv))  # v117 own i=slot global; v304 activity tanpa var rumah''',
'''            _own305=bulk_vars(_pid,uid,acc,slot=_slot,own_login=True,activity=_myroom.startswith("activity:"))
            for _bv in _own305: send(frame(_bv))  # v117 own i=slot global; v305 activity var lengkap
            if _myroom.startswith("activity:"):
                _keys305=[]
                for _fr305 in _own305:
                    try:
                        _kl305=struct.unpack(">i",_fr305[11:15])[0]
                        _keys305.append(_fr305[15:15+_kl305].decode(errors="replace"))
                    except Exception: pass
                log_block("ugc-v305","own vars activity terkirim keys=%s i=%s s=%s ht=%s slot=%d room=%s"%(
                    ",".join(_keys305),"i" in _keys305,"s" in _keys305,"ht" in _keys305,_slot,_myroom))''')

open(sys.argv[2], "w", encoding="utf-8").write(src)
print("patch v305 OK", len(src))
