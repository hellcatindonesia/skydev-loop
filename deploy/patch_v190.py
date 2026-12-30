#!/usr/bin/env python3
"""Patch v189 -> v190: transformasi price IAP -> gems aman + gambar toko.

Login pulih di v189 (akar MustHave = /store-trees/ kosong),
jadi transformasi price yang dimatikan v185 diaktifkan lagi,
dengan pelajaran header/cache:
- Dump BaseDynamicStoreInitStep hanya memakai header
  x-amz-meta-md5-hash sebagai kunci cache (HEAD md5 beda ->
  GET JSON baru). Tanda tangan RSA hanya dipakai
  PkxdBucketJsonFetcher untuk config bucket, bukan katalog toko.
- Body berubah -> md5-hash, checksum-sha256, ETag dihitung ulang
  dari body baru; tanda tangan RSA lama DIBUANG (basi, tidak bisa
  menandatangani body baru). publicationId TIDAK dinaikkan
  (atlas SINGLE_IMAGE id dekat publicationId, jangan diutak-atik).
- Namespace cache disk baru supaya cache verbatim v185 tidak
  terpakai. Atlas/pohon/compatibility tetap verbatim.
- Gambar toko: client meminta /product-store/images/... ke VPS
  (bucket teralihkan metadata) dan dulu dijawab 403 XML dari
  jalur katalog -> kartu kuning kosong lama. Sekarang diproksi
  dari pkxd-bucket(-v2) asli + cache disk/memori + prewarm
  gambar atlas toko utama.
Admin tetap gratis di handler beli v180.
"""
import sys
path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
s = open(path, encoding="utf-8").read()
def rep(old, new, wajib=1):
    global s
    n = s.count(old); assert n == wajib, "pola %r ketemu %d wajib %d" % (old[:90], n, wajib)
    s = s.replace(old, new)

rep("SERVER_VERSION=189", "SERVER_VERSION=190")
s = s.replace("pkxd-server-v189", "pkxd-server-v190")
rep("=== PK XD server v189 BESAR", "=== PK XD server v190 BESAR")
s = s.replace('"pkxd-server-v189"', '"pkxd-server-v190"')

# Namespace cache baru: cache verbatim v185 jangan terpakai.
rep('_CATALOG_DIR=os.path.join(BASE,"catalog-cache-v185-verbatim")',
    '_CATALOG_DIR=os.path.join(BASE,"catalog-cache-v190-gems")')

# publicationId jangan dinaikkan lagi (atlas id dekat publicationId).
rep("""    walk(obj)
    if isinstance(obj,dict) and isinstance(obj.get("publicationId"),int):
        obj["publicationId"]=obj["publicationId"]+1000000
    return n[0]""",
"""    walk(obj)
    # v190: publicationId sengaja TIDAK dinaikkan; pemicu unduh
    # ulang client adalah md5-hash HEAD yang berubah.
    return n[0]""")

# Aktifkan transformasi hanya untuk JSON katalog toko.
rep("""        diubah=0  # v185 verbatim asli, tanpa transformasi price
        md5=hashlib.md5(payload).hexdigest()""",
"""        diubah=0
        # v190: transformasi price IAP->gems hanya JSON katalog
        # toko; atlas SINGLE_IMAGE, pohon, compatibility verbatim.
        if (path_only.startswith("/product-store/") and path_only.endswith(".json")
                and "SINGLE_IMAGE" not in path_only
                and not path_only.endswith("compatibility_version.json")):
            try:
                _obj=json.loads(payload.decode("utf-8"))
                diubah=_catalog_transform(_obj)
                if diubah:
                    payload=json.dumps(_obj,ensure_ascii=False,separators=(",",":")).encode()
                    # Header konsisten body baru: md5+checksum+ETag
                    # dihitung ulang, tanda tangan RSA lama dibuang
                    # (tidak bisa menandatangani body baru; validasi
                    # toko di dump hanya md5-hash).
                    uheaders=dict(uheaders or {})
                    uheaders.pop("x-amz-meta-av-signature-rsa-sha256",None)
                    uheaders["x-amz-meta-md5-hash"]=hashlib.md5(payload).hexdigest()
                    uheaders["x-amz-meta-av-checksum-sha256"]=hashlib.sha256(payload).hexdigest()
                    uheaders["etag"]='"%s"'%uheaders["x-amz-meta-md5-hash"]
            except Exception as e:
                diubah=0
                log_block("katalog-v190","transform %s GAGAL %r sajikan verbatim"%(path_only,e))
        md5=hashlib.md5(payload).hexdigest()""")
rep('log_block("katalog-v187","%s -> 200 len=%d price_iap_diubah=%d md5=%s sig=%s ambil=%.1fdtk"%(path_only,len(payload),diubah,md5[:12],"x-amz-meta-av-signature-rsa-sha256" in uheaders,time.time()-t0))',
    'log_block("katalog-v190","%s -> 200 len=%d price_iap_diubah=%d md5=%s sig=%s ambil=%.1fdtk"%(path_only,len(payload),diubah,md5[:12],"x-amz-meta-av-signature-rsa-sha256" in uheaders,time.time()-t0))')

# --- Gambar toko: proksi bucket asli + cache ---
rep("\n_CONFIG_PROXY_CACHE={}", '''
# v190 GAMBAR TOKO: client meminta /product-store/images/... ke
# VPS (host bucket teralihkan metadata v165/v181); dulu jatuh ke
# jalur katalog dan dijawab 403 XML -> kartu kuning kosong lama
# memuat (screenshot Bartes 2026-12-30 19:30). Proksi dari
# pkxd-bucket(-v2) asli, cache memori+disk, validasi magic PNG/JPEG.
_IMAGE_CACHE={}
_IMAGE_INFLIGHT={}
def _image_disk_path(path_only):
    return os.path.join(_CATALOG_DIR,"images",hashlib.sha256(path_only.encode()).hexdigest()+".bin")
def _image_type(payload):
    if payload.startswith(b"\\x89PNG\\r\\n\\x1a\\n"): return "image/png"
    if payload.startswith(b"\\xff\\xd8\\xff"): return "image/jpeg"
    if payload.startswith(b"GIF8"): return "image/gif"
    if payload[:4]==b"RIFF" and payload[8:12]==b"WEBP": return "image/webp"
    return None
def store_image_local(path_only):
    """(status,payload,content_type,md5) gambar toko ter-cache."""
    with _CATALOG_LOCK:
        ent=_IMAGE_CACHE.get(path_only)
    if ent is not None:
        return 200,ent[0],ent[1],ent[2]
    try:
        fp=_image_disk_path(path_only)
        with open(fp,"rb") as f: payload=f.read()
        ct=_image_type(payload)
        if ct:
            md5=hashlib.md5(payload).hexdigest()
            with _CATALOG_LOCK: _IMAGE_CACHE[path_only]=(payload,ct,md5)
            return 200,payload,ct,md5
    except Exception:
        pass
    with _CATALOG_LOCK:
        ev=_IMAGE_INFLIGHT.get(path_only)
        if ev is None:
            ev=threading.Event(); _IMAGE_INFLIGHT[path_only]=ev; owner=True
        else:
            owner=False
    if not owner:
        ev.wait(10)
        with _CATALOG_LOCK:
            ent=_IMAGE_CACHE.get(path_only)
        if ent is not None:
            return 200,ent[0],ent[1],ent[2]
        return 404,_CATALOG_403_XML,"application/xml",hashlib.md5(b"").hexdigest()
    try:
        import subprocess
        t0=time.time(); payload=None; ct=None; last=None
        for host in ("https://pkxd-bucket.aftvrsys.com","https://pkxd-bucket-v2.aftvrsys.com"):
            try:
                r=subprocess.run(["curl","-4","-sS","--compressed","--connect-timeout","2","--max-time","8","-A","pkxd-server-v190","-w","\\n%{http_code}",host+path_only],capture_output=True,timeout=10)
                _body,_,_code=(r.stdout or b"").rpartition(b"\\n")
                code=int(_code.strip() or 0)
                ct=_image_type(_body)
                if r.returncode==0 and code==200 and ct:
                    payload=_body; break
                last="curl rc=%d http=%d type=%s"%(r.returncode,code,ct)
            except Exception as e:
                last=repr(e)
        if not payload:
            log_block("gambar-v190","%s GAGAL %s %.2fdtk"%(path_only,last,time.time()-t0))
            return 404,_CATALOG_403_XML,"application/xml",hashlib.md5(b"").hexdigest()
        md5=hashlib.md5(payload).hexdigest()
        with _CATALOG_LOCK: _IMAGE_CACHE[path_only]=(payload,ct,md5)
        try:
            fp=_image_disk_path(path_only)
            os.makedirs(os.path.dirname(fp),exist_ok=True)
            tmp=fp+".tmp%d"%threading.get_ident()
            with open(tmp,"wb") as f: f.write(payload)
            os.replace(tmp,fp)
        except Exception as e:
            log_block("gambar-v190","simpan cache %s GAGAL %r"%(path_only,e))
        log_block("gambar-v190","%s -> 200 len=%d %s ambil=%.2fdtk"%(path_only,len(payload),ct,time.time()-t0))
        return 200,payload,ct,md5
    finally:
        with _CATALOG_LOCK: _IMAGE_INFLIGHT.pop(path_only,None)
        ev.set()

_CONFIG_PROXY_CACHE={}''')

# Prewarm gambar atlas toko utama.
rep("""    threading.Thread(target=run,daemon=True).start()
    threading.Thread(target=run_compat,daemon=True).start()
    threading.Thread(target=run_trees,daemon=True).start()""",
"""    def run_images():
        # v190: panaskan gambar atlas toko utama (tier<=1) supaya
        # kartu toko tidak kuning kosong menunggu unduhan pertama.
        seen=set(); n=0
        for store in ("featured","bundles","daily-deals","pets","furniture","currencies","step-by-step","wandering-vendor"):
            p="/product-store/pk-xd/default/%s/v1/1_95_0.SINGLE_IMAGE.ETC2_RGBA8Crunched.json"%store
            try:
                _st,_payload,_md5,_uh=catalog_local(p)
                if _st!=200: continue
                _obj=json.loads(_payload.decode("utf-8"))
                for _tx in (_obj.get("textures") or []):
                    if int(_tx.get("tierId") or 0)>1: continue
                    _id=str(_tx.get("id") or "")
                    _i=_id.find("/product-store/")
                    if _i<0: continue
                    _ip=_id[_i:]
                    if _ip in seen: continue
                    seen.add(_ip)
                    _s2,_b2,_c2,_m2=store_image_local(_ip)
                    if _s2==200: n+=1
                    if n>=160: break
            except Exception as e:
                log_block("gambar-v190","prewarm atlas %s GAGAL %r"%(store,e))
            if n>=160: break
        log_block("gambar-v190","prewarm gambar selesai %d gambar siap di cache"%n)
    threading.Thread(target=run,daemon=True).start()
    threading.Thread(target=run_compat,daemon=True).start()
    threading.Thread(target=run_trees,daemon=True).start()
    threading.Thread(target=run_images,daemon=True).start()""")

# Cabang HTTP gambar sebelum cabang katalog.
rep('''        if path_only.startswith("/product-store/") or path_only.startswith("/store-trees/") or path_only.endswith("compatibility_version.json"):  # v189 pohon HTTP verbatim, dulu {} 2 byte''',
'''        if path_only.startswith("/product-store/images/") or (path_only.startswith("/product-store/") and _lp_img(path_only)):
            # v190 gambar toko dari bucket asli ter-cache; dulu
            # 403 XML jalur katalog, kartu kuning kosong lama.
            _t0=time.time(); _status,payload,_ct,_md5=store_image_local(path_only)
            log_block("gambar-v190","req %s %s -> %d len=%d %.2fdtk"%(self.command,path_only,_status,len(payload),time.time()-_t0))
            try:
                self.send_response(_status); self.send_header("Content-Type",_ct)
                self.send_header("ETag",'"%s"'%_md5)
                self.send_header("Cache-Control","public, max-age=86400")
                self.send_header("Content-Length",str(len(payload))); self.end_headers()
                if self.command!="HEAD": self.wfile.write(payload)
            except Exception as e: print("gambar v190 error:",e,flush=True)
            return
        if path_only.startswith("/product-store/") or path_only.startswith("/store-trees/") or path_only.endswith("compatibility_version.json"):  # v189 pohon HTTP verbatim, dulu {} 2 byte''')

# Helper _lp_img dekat catalog_local.
rep("\ndef catalog_local(path_only):",
"""
def _lp_img(path_only):
    _l=path_only.lower()
    return _l.endswith((".png",".jpg",".jpeg",".webp",".gif"))
def catalog_local(path_only):""")

open(path, "w", encoding="utf-8").write(s)
print("patch v190 ok", len(s.encode()))
