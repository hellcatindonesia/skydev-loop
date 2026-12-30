#!/usr/bin/env python3
"""Patch v184 -> v185: katalog verbatim asli, pulihkan login.

Bukti log 18:43/18:44 WIB: sesi token tersimpan dan sesi login
email identik frame-nya, sama-sama putus sesudah profile_update
eid10. Bukan data email. Dump: MustHaveUnknown=58 catch-all
exception generic step MustHave. Satu-satunya perubahan sebelum
gejala: metadata v181 mengarahkan katalog ke VPS + transformasi
price IAP->HARD_CURRENCY + publicationId+1.000.000.

v185 uji penentu sekaligus pemulihan: katalog disajikan byte
verbatim upstream (tanpa transformasi, tanpa bump publication),
cache disk namespace baru agar cache transformasi lama tidak
terpakai. Harga Rp/IAP tampil lagi sementara; handler beli
admin gratis v180 tetap ada. Transformasi aman dirancang ulang
sesudah login terbukti pulih.
"""
import sys
path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
s = open(path, encoding="utf-8").read()
def rep(old, new, wajib=1):
    global s
    n = s.count(old); assert n == wajib, "pola %r ketemu %d wajib %d" % (old[:80], n, wajib)
    s = s.replace(old, new)
rep("SERVER_VERSION=184", "SERVER_VERSION=185")
s = s.replace('"server":"pkxd-server-v184"', '"server":"pkxd-server-v185"')
s = s.replace('"pkxd-server-v184"', '"pkxd-server-v185"')
rep("=== PK XD server v184 BESAR", "=== PK XD server v185 BESAR")
s = s.replace("katalog-v184", "katalog-v185")
# Cache namespace baru: buang cache hasil transformasi v181-v184.
rep('_CATALOG_DIR=os.path.join(BASE,"catalog-cache")',
    '_CATALOG_DIR=os.path.join(BASE,"catalog-cache-v185-verbatim")')
# Matikan transformasi: sajikan payload upstream apa adanya.
rep("""        diubah=0
        try:
            obj=json.loads(payload.decode("utf-8"))
            diubah=_catalog_transform(obj)
            payload=json.dumps(obj,ensure_ascii=False,separators=(",",":")).encode("utf-8")
        except Exception as e:
            log_block("katalog-v185","transform %s GAGAL %r ditolak"%(path_only,e))
            with _CATALOG_LOCK:
                return _CATALOG_CACHE.get(path_only) or _catalog_disk_load(path_only)""",
"""        diubah=0  # v185 verbatim asli, tanpa transformasi price""")
open(path, "w", encoding="utf-8").write(s)
print("patch v185 ok", len(s.encode()))
