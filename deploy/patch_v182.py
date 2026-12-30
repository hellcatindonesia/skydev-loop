#!/usr/bin/env python3
"""Patch v181 -> v182: katalog cepat + log ringkas.

Akar MustHaveUnknown + harga Rp tetap tampil sesudah hapus data
(Bartes 2026-12-30): HEAD katalog dingin ke VPS terukur 11,1-11,5
detik per toko (10 toko), sedangkan timeout request client hanya
10 detik (WebRequestModule.RequestTimeoutValue). Sesudah hapus
data client wajib unduh semua katalog dinamis; HEAD timeout ->
init MustHave gagal -> koneksi hilang, dan katalog tertanam
(harga Rp/IAP) yang tampil. v181 mengambil katalog asli secara
sinkron di request pertama: curl s/d 20 dtk + urllib 3x15 dtk +
host kedua, cache memori saja TTL 300 dtk, hilang tiap restart.

v182: cache katalog persisten di disk (catalog-cache/), TTL 24
jam, stale-while-revalidate (sajikan cache lama seketika, refresh
di background satu per path), prewarm semua toko 1_95_0 +
latest di background saat start, ambil upstream cepat (curl -4
--compressed connect 3 dtk maks 8 dtk, satu fallback urllib 8
dtk, host kedua hanya bila perlu), single-flight per path supaya
HEAD+GET bersamaan tidak dobel ambil. Log mode ringkas tidak
lagi menulis blok feather/http penuh (spam yang menenggelamkan
log katalog/auth), dan /admin/api/log menerima ?lines= s/d 5000.
"""
import re, sys
path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
s = open(path, encoding="utf-8").read()
def rep(old, new, wajib=1):
    global s
    n = s.count(old); assert n == wajib, "pola %r ketemu %d wajib %d" % (old[:80], n, wajib)
    s = s.replace(old, new)
rep("SERVER_VERSION=181", "SERVER_VERSION=182")
s = s.replace('"server":"pkxd-server-v181"', '"server":"pkxd-server-v182"')
s = s.replace('"server=pkxd-server-v181"', '"server=pkxd-server-v182"')
rep("=== PK XD server v181 BESAR", "=== PK XD server v182 BESAR")

NEW_BLOCK = '''_CATALOG_CACHE={}  # path -> (epoch,payload_bytes,md5hex,status)
_CATALOG_LOCK=threading.Lock()
_CATALOG_TTL=86400  # v182: 24 jam, stale tetap disajikan + refresh background
_CATALOG_DIR=os.path.join(BASE,"catalog-cache")
_CATALOG_INFLIGHT={}
_CATALOG_STORES=("currencies","bundles","customizations","daily-deals","featured","furniture","pets","vehicles","loot-boxes","step-by-step","wandering-vendor","xd-plus-store","pet-shop","pass-xmas-2026","daily-calendar-xmas-2026","quest-daily","quest-weekly","quest-christmas","social-network","services")
def _catalog_transform(obj):
    n=[0]
    def walk(x):
        if isinstance(x,dict):
            p=x.get("price")
            if isinstance(p,dict) and p.get("kind") in ("IN_APP_PURCHASE","SUBSCRIPTION"):
                oid=str(x.get("offerId") or "")
                ent=IAP_MAP.get(oid)
                if ent is not None and any(i[2]!=5 for i in ent[0]):
                    amt=v180_iap_price(ent[0])
                elif ent is not None:
                    amt=1000  # paket mata uang: user ditolak server, admin gratis
                elif p.get("kind")=="SUBSCRIPTION":
                    amt=150
                else:
                    amt=100
                x["price"]={"kind":"HARD_CURRENCY","hardCurrency":int(amt)}
                n[0]+=1
            for v in x.values(): walk(v)
        elif isinstance(x,list):
            for v in x: walk(v)
    walk(obj)
    if isinstance(obj,dict) and isinstance(obj.get("publicationId"),int):
        obj["publicationId"]=obj["publicationId"]+1000000
    return n[0]
def _catalog_disk_path(path_only):
    return os.path.join(_CATALOG_DIR,hashlib.sha256(path_only.encode()).hexdigest()+".json")
def _catalog_disk_load(path_only):
    try:
        fp=_catalog_disk_path(path_only)
        with open(fp,"rb") as f: payload=f.read()
        if not payload: return None
        return (os.path.getmtime(fp),payload,hashlib.md5(payload).hexdigest(),200)
    except Exception:
        return None
def _catalog_disk_save(path_only,payload):
    try:
        os.makedirs(_CATALOG_DIR,exist_ok=True)
        fp=_catalog_disk_path(path_only); tmp=fp+".tmp%d"%threading.get_ident()
        with open(tmp,"wb") as f: f.write(payload)
        os.replace(tmp,fp)
    except Exception as e:
        log_block("katalog-v182","simpan cache disk %s GAGAL %r"%(path_only,e))
def _catalog_fetch_upstream(path_only):
    # v182 cepat: curl -4 --compressed (DNS IPv6 lambat di VPS
    # membuat HEAD dingin 11 dtk > timeout client 10 dtk).
    import subprocess
    last_err=None
    for host in ("https://game-store-data.aftvrsys.com","https://game-store-data-v2.aftvrsys.com"):
        payload=None
        try:
            r=subprocess.run(["curl","-4","-sS","--compressed","--connect-timeout","3","--max-time","8","-A","pkxd-server-v182",host+path_only],capture_output=True,timeout=10)
            if r.returncode==0 and r.stdout: payload=r.stdout
            elif r.returncode!=0: last_err="curl rc=%d %s"%(r.returncode,(r.stderr or b"")[:160])
        except Exception as e:
            last_err=repr(e); payload=None
        if payload is None:
            try:
                req=urllib.request.Request(host+path_only,headers={"User-Agent":"pkxd-server-v182","Accept-Encoding":"identity"})
                with urllib.request.urlopen(req,timeout=8) as resp:
                    if resp.status==200: payload=resp.read()
            except Exception as e:
                last_err=repr(e); payload=None
        if payload:
            return payload
    log_block("katalog-v182","ambil upstream %s GAGAL %s"%(path_only,last_err))
    return None
def _catalog_refresh(path_only):
    # single-flight: satu pengambil per path, penunggu ikut hasil
    with _CATALOG_LOCK:
        ev=_CATALOG_INFLIGHT.get(path_only)
        if ev is None:
            ev=threading.Event(); _CATALOG_INFLIGHT[path_only]=ev; owner=True
        else:
            owner=False
    if not owner:
        ev.wait(12)
        with _CATALOG_LOCK:
            ent=_CATALOG_CACHE.get(path_only)
        return ent
    try:
        t0=time.time(); payload=_catalog_fetch_upstream(path_only)
        if not payload:
            with _CATALOG_LOCK:
                return _CATALOG_CACHE.get(path_only) or _catalog_disk_load(path_only)
        diubah=0
        try:
            obj=json.loads(payload.decode("utf-8"))
            diubah=_catalog_transform(obj)
            payload=json.dumps(obj,ensure_ascii=False,separators=(",",":")).encode("utf-8")
        except Exception as e:
            log_block("katalog-v182","transform %s GAGAL %r sajikan asli"%(path_only,e))
        md5=hashlib.md5(payload).hexdigest()
        ent=(time.time(),payload,md5,200)
        with _CATALOG_LOCK: _CATALOG_CACHE[path_only]=ent
        _catalog_disk_save(path_only,payload)
        log_block("katalog-v182","%s -> 200 len=%d price_iap_diubah=%d md5=%s ambil=%.1fdtk"%(path_only,len(payload),diubah,md5[:12],time.time()-t0))
        return ent
    finally:
        with _CATALOG_LOCK: _CATALOG_INFLIGHT.pop(path_only,None)
        ev.set()
def catalog_local(path_only):
    now=time.time()
    with _CATALOG_LOCK:
        ent=_CATALOG_CACHE.get(path_only)
    if ent is None:
        ent=_catalog_disk_load(path_only)
        if ent is not None:
            with _CATALOG_LOCK: _CATALOG_CACHE[path_only]=ent
    if ent is not None:
        if now-ent[0]>_CATALOG_TTL:
            # stale-while-revalidate: jawab seketika, segarkan diam-diam
            threading.Thread(target=_catalog_refresh,args=(path_only,),daemon=True).start()
        return ent[3],ent[1],ent[2]
    ent=_catalog_refresh(path_only)
    if ent is None:
        return 404,b'{"ok":false,"error":"katalog tidak tersedia"}',hashlib.md5(b"").hexdigest()
    return ent[3],ent[1],ent[2]
def catalog_prewarm_async():
    def run():
        n=0
        for store in _CATALOG_STORES:
            for fn in ("1_95_0.json","latest.json"):
                p="/product-store/pk-xd/default/%s/v1/%s"%(store,fn)
                try:
                    ent=_catalog_disk_load(p)
                    if ent is not None and time.time()-ent[0]<_CATALOG_TTL:
                        with _CATALOG_LOCK: _CATALOG_CACHE[p]=ent
                        n+=1; continue
                    if _catalog_refresh(p) is not None: n+=1
                except Exception as e:
                    log_block("katalog-v182","prewarm %s GAGAL %r"%(p,e))
        log_block("katalog-v182","prewarm selesai %d katalog siap di cache"%(n))
    threading.Thread(target=run,daemon=True).start()
'''
pat = re.compile(r"_CATALOG_CACHE=\{\}.*?return 200,payload,md5\n", re.S)
s2, n = pat.subn(NEW_BLOCK, s, count=1)
assert n == 1, "blok katalog v181 tidak ketemu"
s = s2
s = s.replace('"katalog-v181"', '"katalog-v182"')
s = s.replace("# v181 katalog toko lokal", "# v182 katalog toko lokal (cepat, cache disk+prewarm)")
s = s.replace('print("katalog v181 error:"', 'print("katalog v182 error:"')

# Prewarm saat start (background, tidak menahan boot)
rep('    print("Stop: Ctrl+C", flush=True)',
    '    print("Katalog: prewarm background + cache disk catalog-cache/ (v182)", flush=True)\n'
    '    catalog_prewarm_async()\n'
    '    print("Stop: Ctrl+C", flush=True)')

# Log ringkas: blok feather/http tidak lagi menenggelamkan log
rep("def log_block(kind, text):\n    with _lock:",
    "def log_block(kind, text):\n"
    "    if LOG_MODE!=\"penuh\" and kind in (\"feather\",\"http\",\"http-response\"):\n"
    "        return \"\"  # v182 spam frame/http dibuang di mode ringkas\n"
    "    with _lock:")

# Log API: ?lines= sampai 5000 (dulu mentok 400, katalog/auth tenggelam)
rep('                with open(LOG_FILE,encoding="utf-8",errors="replace") as _lf: _tail=_lf.read().splitlines()[-400:]',
    '                _n=max(1,min(5000,int((parse_qs(urlsplit(handler.path).query).get("lines") or ["400"])[0])))\n'
    '                with open(LOG_FILE,encoding="utf-8",errors="replace") as _lf: _tail=_lf.read().splitlines()[-_n:]')

open(path, "w", encoding="utf-8").write(s)
print("patch v182 OK len=%d" % len(s))
