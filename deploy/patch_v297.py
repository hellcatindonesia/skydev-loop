#!/usr/bin/env python3
# Patch v297: skip quest iklan mentok cap mini 3/hari (v295).
# Log Bartes 2027-01-02 08:39 WIB: 3 skip iklan berhasil
# (0d9b3afe, 3d05e9bd, 65ac0038), sesudah itu semua LEWATI iklan
# ditolak "Jatah skip iklan hari ini habis" dan client hanya
# menampilkan error generik, padahal tombol LEWATI tetap tampil.
# Klaim quest tanpa iklan tetap bisa. Cap 3 itu nilai mini
# karangan, bukan capture server asli.
import sys

path = sys.argv[1]
src = open(path, encoding="utf-8").read()
if "SERVER_VERSION=297" in src and "_quest_skip_ads_cap297" in src:
    print("v297 sudah terpatch")
    raise SystemExit(0)

def rep(old, new, count=1):
    global src
    found = src.count(old)
    if found != count:
        raise SystemExit("anchor %r ditemukan %d, harapan %d" % (old[:100], found, count))
    src = src.replace(old, new, count)

rep("SERVER_VERSION=296", "SERVER_VERSION=297")

# Default cap dinaikkan; panel tetap bisa menaikkan lebih jauh.
rep('''    ("questSkipAdsPerDay","Skip quest iklan maks per hari reset 07:00 WIB (mini terlabel)","Lainnya",3,0,100),''',
    '''    ("questSkipAdsPerDay","Skip quest iklan maks per hari reset 07:00 WIB (mini terlabel; v297 default 30, client tetap menampilkan tombol LEWATI)","Lainnya",30,0,100),''')

# Cap efektif tidak boleh di bawah jumlah quest skippable yang
# dikenal (13): tiap quest hanya bisa di-skip sekali sebelum
# collected/idempoten, jadi cap segitu tidak pernah memblokir
# quest sah dan tidak membuka farm. Ini juga menolong database
# lama yang adminSettings-nya masih menyimpan default lama 3.
rep('''                        _per=_v198_period_key()
                        _sa=dict(acc.get("questSkipAds") or {})
                        if _sa.get("period")!=_per: _sa={"period":_per,"count":0}
                        if int(_sa.get("count",0) or 0)>=admin_setting("questSkipAdsPerDay"):''',
    '''                        _per=_v198_period_key()
                        _sa=dict(acc.get("questSkipAds") or {})
                        if _sa.get("period")!=_per: _sa={"period":_per,"count":0}
                        _quest_skip_ads_cap297=max(admin_setting("questSkipAdsPerDay"),len(SKIPPABLE_QUEST_IDS))
                        if int(_sa.get("count",0) or 0)>=_quest_skip_ads_cap297:''')

rep('''                    log_block("quest-skip-v295","qid=%s gems=-%d ads=%s"%(qid[:8],_skip_gems,bool(_skip_ads)))''',
    '''                    log_block("quest-skip-v297","qid=%s gems=-%d ads=%s count=%s cap=%s"%(qid[:8],_skip_gems,bool(_skip_ads),(_skip_ads or {}).get("count"),_quest_skip_ads_cap297 if _skip_ads else "-"))''')

open(path, "w", encoding="utf-8").write(src)
print("patch v297 OK")
