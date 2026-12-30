#!/usr/bin/env python3
"""Patch v182 -> v183: katalog upstream non-200 tidak disajikan 200.

Log VPS 2026-12-30 11:45-11:46 (16:45-16:46 WIB): HP Bartes
meminta HEAD+GET semua katalog ke VPS dan dijawab 200
tertransformasi, login email OK, lalu client putus sendiri
MustHaveUnknown. Tersangka terukur: GET /compatibility_version.json
dan /product-store/pk-xd/default/compatibility_version.json di
host asli = 403 XML AccessDenied, tetapi server menyajikannya
sebagai 200 berisi XML (curl rc=0, transform gagal, sajikan asli).
Client yang mengharap JSON/403 bisa gagal parse di init MustHave
dan jatuh ke katalog tertanam harga Rp.

v183: ambil upstream wajib cek status HTTP (hanya 200 diterima),
payload non-JSON ditolak, cache disk beracun (XML) diabaikan,
prewarm ditambah house-packs/houses/xmas_2026_progressive_store
+ atlas SINGLE_IMAGE. compatibility_version kini 404 seperti
semangat host asli 403, client fallback normal.
"""
import sys
path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
s = open(path, encoding="utf-8").read()
def rep(old, new, wajib=1):
    global s
    n = s.count(old); assert n == wajib, "pola %r ketemu %d wajib %d" % (old[:80], n, wajib)
    s = s.replace(old, new)
rep("SERVER_VERSION=182", "SERVER_VERSION=183")
s = s.replace('"server":"pkxd-server-v182"', '"server":"pkxd-server-v183"')
s = s.replace('"server=pkxd-server-v182"', '"server=pkxd-server-v183"')
rep("=== PK XD server v182 BESAR", "=== PK XD server v183 BESAR")
s = s.replace('"katalog-v182"', '"katalog-v183"')
s = s.replace("# v182 katalog toko lokal (cepat, cache disk+prewarm)",
              "# v183 katalog toko lokal (cepat, cache disk+prewarm, upstream non-200 ditolak)")
s = s.replace('print("katalog v182 error:"', 'print("katalog v183 error:"')
s = s.replace('"pkxd-server-v182"', '"pkxd-server-v183"')

# Prewarm: toko yang benar-benar diminta HP + atlas SINGLE_IMAGE
rep('_CATALOG_STORES=("currencies","bundles","customizations","daily-deals","featured","furniture","pets","vehicles","loot-boxes","step-by-step","wandering-vendor","xd-plus-store","pet-shop","pass-xmas-2026","daily-calendar-xmas-2026","quest-daily","quest-weekly","quest-christmas","social-network","services")',
    '_CATALOG_STORES=("currencies","bundles","customizations","daily-deals","featured","furniture","pets","vehicles","loot-boxes","step-by-step","wandering-vendor","xd-plus-store","pet-shop","pass-xmas-2026","daily-calendar-xmas-2026","house-packs","houses","xmas_2026_progressive_store","quest-daily","quest-weekly","quest-christmas","social-network","services")')
rep('for fn in ("1_95_0.json","latest.json"):',
    'for fn in ("1_95_0.json","latest.json","1_95_0.SINGLE_IMAGE.ETC2_RGBA8Crunched.json"):')

# Cache disk beracun (XML 403 lama) diabaikan
rep("""        with open(fp,"rb") as f: payload=f.read()
        if not payload: return None""",
    """        with open(fp,"rb") as f: payload=f.read()
        if not payload or not payload.lstrip().startswith(b"{"): return None  # v183 buang cache XML 403""")

# Upstream: wajib status 200 (curl -w), payload wajib JSON objek
rep("""            r=subprocess.run(["curl","-4","-sS","--compressed","--connect-timeout","3","--max-time","8","-A","pkxd-server-v183",host+path_only],capture_output=True,timeout=10)
            if r.returncode==0 and r.stdout: payload=r.stdout
            elif r.returncode!=0: last_err="curl rc=%d %s"%(r.returncode,(r.stderr or b"")[:160])""",
    """            r=subprocess.run(["curl","-4","-sS","--compressed","--connect-timeout","3","--max-time","8","-A","pkxd-server-v183","-w","\\n%{http_code}",host+path_only],capture_output=True,timeout=10)
            _body,_,_code=(r.stdout or b"").rpartition(b"\\n")
            if r.returncode==0 and _code.strip()==b"200" and _body.lstrip().startswith(b"{"): payload=_body
            else: last_err="curl rc=%d http=%s"%(r.returncode,_code.strip().decode(errors="replace"))""")
rep('req=urllib.request.Request(host+path_only,headers={"User-Agent":"pkxd-server-v183","Accept-Encoding":"identity"})',
    'req=urllib.request.Request(host+path_only,headers={"User-Agent":"pkxd-server-v183","Accept-Encoding":"identity"})')
rep("""                with urllib.request.urlopen(req,timeout=8) as resp:
                    if resp.status==200: payload=resp.read()""",
    """                with urllib.request.urlopen(req,timeout=8) as resp:
                    if resp.status==200:
                        _b=resp.read()
                        if _b.lstrip().startswith(b"{"): payload=_b""")

# Transform gagal = jangan sajikan mentah sebagai 200
rep("""        except Exception as e:
            log_block("katalog-v183","transform %s GAGAL %r sajikan asli"%(path_only,e))""",
    """        except Exception as e:
            log_block("katalog-v183","transform %s GAGAL %r ditolak"%(path_only,e))
            with _CATALOG_LOCK:
                return _CATALOG_CACHE.get(path_only) or _catalog_disk_load(path_only)""")

open(path, "w", encoding="utf-8").write(s)
print("patch v183 OK len=%d" % len(s))
