#!/usr/bin/env python3
"""v189: /store-trees/ diproksi verbatim upstream (MustHaveUnknown).

Bukti log diag188 sesi Bartes 19:19-19:20 WIB 2026-12-30:
17 request GET /store-trees/pk-xd/<tree>/<tree>-latest ke VPS
semua dijawab 200 content-length=2 ({}), karena metadata v181
mengarahkan host game-store-data ke VPS tetapi routing hanya
menangani /product-store/ dan /store-tree/ (tunggal, cek lokal
v132); path jamak /store-trees/ jatuh ke route() generik -> {}.
Di host asli avatar-store-1_91_0-latest = 200, 253.706 byte
JSON pohon penuh. Client throw di step MustHave sesudah
account_created_date + fetch pohon kosong itu, lalu putus
bersih ~0,9 dtk sesudah frame terakhir (diag188-sesi eof).

Perbaikan: /store-trees/ masuk jalur catalog_local yang sama
dengan /product-store/ (verbatim upstream + header + cache
disk + negative-cache), dan 17 pohon yang diminta client
di-prewarm saat start.
"""
import sys

path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
src = open(path, encoding="utf-8").read()
orig = src

def rep(old, new, n=1):
    global src
    assert src.count(old) >= n, "tidak ketemu: %r" % old[:90]
    src = src.replace(old, new, n)

# --- versi ---
rep("SERVER_VERSION=188", "SERVER_VERSION=189")
src = src.replace("pkxd-server-v188", "pkxd-server-v189")
rep('print("=== PK XD server v188 BESAR', 'print("=== PK XD server v189 BESAR')

# --- routing /store-trees/ ke katalog verbatim ---
rep('if path_only.startswith("/product-store/") or path_only.endswith("compatibility_version.json"):',
    'if path_only.startswith("/product-store/") or path_only.startswith("/store-trees/") or path_only.endswith("compatibility_version.json"):  # v189 pohon HTTP verbatim, dulu {} 2 byte')

# --- prewarm 17 pohon yang diminta client (log diag188) ---
rep('''    threading.Thread(target=run,daemon=True).start()
    threading.Thread(target=run_compat,daemon=True).start()''',
'''    def run_trees():
        # v189: pohon yang diminta client saat init (log diag188
        # 2026-12-30), dipanaskan agar login tidak menunggu fetch.
        for _tid in ("houses-store-0_2_05","pets-store-0_1_56","home-store-1_93_0","pets-inventory-0_2_92","eggs-store-0_1_86","avatar-store-1_91_0","services-store-1_89_0","holdables-store-1_94_0","social-network-store-0_2_95","lootbox-store-0_1_57","vehicles-store-0_2_72","gesture-store-0_2_90","batteries-store-0_2_67","ugc-activities-store-1_94_0","vehicle-parts-store-1_85_0","ugc-builder-in-game-store-1_91_0","outfit-store-1_95_0"):
            p="/store-trees/pk-xd/%s/%s-latest"%(_tid,_tid)
            try:
                ent=_catalog_disk_load(p)
                if ent is not None and time.time()-ent[0]<_CATALOG_TTL:
                    with _CATALOG_LOCK: _CATALOG_CACHE[p]=ent
                    continue
                _catalog_refresh(p)
            except Exception as e:
                log_block("katalog-v189","prewarm pohon %s GAGAL %r"%(_tid,e))
        log_block("katalog-v189","prewarm pohon selesai")
    threading.Thread(target=run,daemon=True).start()
    threading.Thread(target=run_compat,daemon=True).start()
    threading.Thread(target=run_trees,daemon=True).start()''')

assert src != orig
open(path, "w", encoding="utf-8").write(src)
print("patch v189 ok, delta byte:", len(src.encode()) - len(orig.encode()))
