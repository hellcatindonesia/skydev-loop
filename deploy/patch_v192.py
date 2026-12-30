#!/usr/bin/env python3
"""Patch v191 -> v192: gambar atlas toko + hemat resource VPS.

Log diag 2026-12-30 19:48-19:50 WIB: client HEAD
/sprite-atlas/textures/*.TIER_1.ETC2_RGBA8Crunched.crn berulang,
server menjawab {} 2 byte (route generik), jadi gambar toko
loading terus. Host asli game-store-data(-v2) menjawab 200
application/octet-stream + md5-hash untuk path yang sama.

Resource VPS kecil (RAM 256MB/storage 512MB): cache katalog,
gambar, dan config sebelumnya tanpa batas RAM; prewarm memuat
23 toko x 3 file + 17 pohon + 160 PNG ke RAM; cache disk versi
lama, rotasi log, captures, dan 5 backup deploy menumpuk.

v192:
- /sprite-atlas/ diproksi game-store-data(-v2), cache disk,
  HEAD md5/etag/content-length asli, GET binary .crn.
- RAM cache katalog <=12MB, gambar/atlas <=8MB, config <=2MB
  (LRU byte). Prewarm hanya toko utama + atlas TIER_1 .crn.
- Cleanup aman saat start: cache katalog versi lama, captures,
  rotasi log, __pycache__, deploy-candidate, backup deploy
  disisakan 2, cache disk aktif dibatasi 96MB LRU mtime.
- Status resource: RSS proses, disk total/bebas, ukuran cache,
  log, backup, database; tampil di panel Status.
- Log diag188 diringkas (tcp/frame dibuang mode ringkas, http
  hanya katalog/gambar/atlas/gagal) agar CPU/log tidak boros.
"""
import sys
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:100],n,wajib)
    s=s.replace(old,new)

rep("SERVER_VERSION=191","SERVER_VERSION=192")
s=s.replace("pkxd-server-v191","pkxd-server-v192")
rep("=== PK XD server v191 BESAR","=== PK XD server v192 BESAR")
s=s.replace('-A","pkxd-server-v191"','-A","pkxd-server-v192"')

# --- Helper resource + batas RAM + cleanup ---
rep('''_CATALOG_STORES=("currencies","bundles","customizations","daily-deals","featured","furniture","pets","vehicles","loot-boxes","step-by-step","wandering-vendor","xd-plus-store","pet-shop","pass-xmas-2026","daily-calendar-xmas-2026","house-packs","houses","xmas_2026_progressive_store","quest-daily","quest-weekly","quest-christmas","social-network","services")''',
'''_CATALOG_STORES=("currencies","bundles","customizations","daily-deals","featured","furniture","pets","vehicles","loot-boxes","step-by-step","wandering-vendor","xd-plus-store","pet-shop","pass-xmas-2026","daily-calendar-xmas-2026","house-packs","houses","xmas_2026_progressive_store","quest-daily","quest-weekly","quest-christmas","social-network","services")
# v192 VPS kecil: batas RAM cache (LRU byte) + cleanup disk.
_CATALOG_RAM_MAX=12*1024*1024
_IMAGE_RAM_MAX=8*1024*1024
_CONFIG_RAM_MAX=2*1024*1024
_CATALOG_DISK_MAX=96*1024*1024
def _catalog_ram_put(path_only,ent):
    with _CATALOG_LOCK:
        _CATALOG_CACHE.pop(path_only,None); _CATALOG_CACHE[path_only]=ent
        while len(_CATALOG_CACHE)>1 and sum(len(e[1]) for e in _CATALOG_CACHE.values())>_CATALOG_RAM_MAX:
            _CATALOG_CACHE.pop(next(iter(_CATALOG_CACHE)))
def _image_ram_put(path_only,ent):
    with _CATALOG_LOCK:
        _IMAGE_CACHE.pop(path_only,None); _IMAGE_CACHE[path_only]=ent
        while len(_IMAGE_CACHE)>1 and sum(len(e[0]) for e in _IMAGE_CACHE.values())>_IMAGE_RAM_MAX:
            _IMAGE_CACHE.pop(next(iter(_IMAGE_CACHE)))
def _dir_size(p):
    total=0; files=0
    try:
        for root,dirs,names in os.walk(p):
            for name in names:
                try: total+=os.path.getsize(os.path.join(root,name)); files+=1
                except Exception: pass
    except Exception: pass
    return total,files
def _rss_bytes():
    try:
        with open("/proc/self/status",encoding="utf-8") as f:
            for ln in f:
                if ln.startswith("VmRSS:"): return int(ln.split()[1])*1024
    except Exception: pass
    return 0
def _resource_status():
    import shutil
    try:
        du=shutil.disk_usage(BASE); disk_total,disk_free=du.total,du.free
    except Exception: disk_total=disk_free=0
    cache_bytes,cache_files=_dir_size(_CATALOG_DIR)
    old_bytes=0
    try:
        for name in os.listdir(BASE):
            if name.startswith("catalog-cache") and os.path.join(BASE,name)!=_CATALOG_DIR:
                old_bytes+=_dir_size(os.path.join(BASE,name))[0]
    except Exception: pass
    backup_bytes,backup_files=_dir_size(os.path.join(BASE,"backups"))
    capture_bytes,capture_files=_dir_size(CAP_DIR)
    log_bytes=0
    for fp in [LOG_FILE]+[LOG_FILE+".%d"%i for i in range(2,LOG_KEEP+2)]:
        try: log_bytes+=os.path.getsize(fp)
        except Exception: pass
    with _CATALOG_LOCK:
        catalog_ram=sum(len(e[1]) for e in _CATALOG_CACHE.values()); catalog_ram_files=len(_CATALOG_CACHE)
        image_ram=sum(len(e[0]) for e in _IMAGE_CACHE.values()); image_ram_files=len(_IMAGE_CACHE)
    return {"rssBytes":_rss_bytes(),"diskTotalBytes":disk_total,"diskFreeBytes":disk_free,
        "diskUsedBytes":max(0,disk_total-disk_free),"catalogCacheBytes":cache_bytes,
        "catalogCacheFiles":cache_files,"oldCatalogCacheBytes":old_bytes,
        "backupBytes":backup_bytes,"backupFiles":backup_files,
        "captureBytes":capture_bytes,"captureFiles":capture_files,
        "logTotalBytes":log_bytes,"catalogRamBytes":catalog_ram,
        "catalogRamFiles":catalog_ram_files,"imageRamBytes":image_ram,
        "imageRamFiles":image_ram_files}
def _cleanup_resources(reason="start"):
    import shutil
    deleted=0; files=0
    def rm_file(fp):
        nonlocal deleted,files
        try: deleted+=os.path.getsize(fp); os.remove(fp); files+=1
        except Exception: pass
    def rm_tree(p):
        nonlocal deleted,files
        size,count=_dir_size(p)
        try: shutil.rmtree(p); deleted+=size; files+=count
        except Exception: pass
    try:
        for name in os.listdir(BASE):
            p=os.path.join(BASE,name)
            if name.startswith("catalog-cache") and p!=_CATALOG_DIR and os.path.isdir(p): rm_tree(p)
            elif name=="__pycache__" and os.path.isdir(p): rm_tree(p)
            elif name=="deploy-candidate.py": rm_file(p)
    except Exception: pass
    # captures + rotasi log lama; log aktif tidak dikosongkan di sini.
    try:
        for name in os.listdir(CAP_DIR): rm_file(os.path.join(CAP_DIR,name))
    except Exception: pass
    for i in range(2,LOG_KEEP+2): rm_file(LOG_FILE+".%d"%i)
    # backup deploy sisakan 2 terbaru.
    try:
        bdir=os.path.join(BASE,"backups")
        bks=sorted([os.path.join(bdir,f) for f in os.listdir(bdir) if f.startswith("main-") and f.endswith(".py")])
        for fp in bks[:-2]: rm_file(fp)
    except Exception: pass
    # cache disk aktif <=96MB, buang tertua (mtime) dulu.
    try:
        entries=[]
        for root,dirs,names in os.walk(_CATALOG_DIR):
            for name in names:
                fp=os.path.join(root,name)
                if name.endswith((".headers",".neg")): continue
                try: entries.append((os.path.getmtime(fp),os.path.getsize(fp),fp))
                except Exception: pass
        total=sum(x[1] for x in entries)
        for _mt,size,fp in sorted(entries):
            if total<=_CATALOG_DISK_MAX: break
            rm_file(fp); rm_file(fp+".headers"); rm_file(fp+".neg"); total-=size
    except Exception: pass
    res=_resource_status(); res.update({"cleanupReason":reason,"deletedBytes":deleted,"deletedFiles":files})
    log_block("resource-v192","cleanup %s hapus=%dbyte/%dfile rss=%d disk_bebas=%d cache=%d/%dfile cache_lama=%d backup=%d log=%d ram_katalog=%d ram_gambar=%d"%(
        reason,deleted,files,res["rssBytes"],res["diskFreeBytes"],res["catalogCacheBytes"],res["catalogCacheFiles"],
        res["oldCatalogCacheBytes"],res["backupBytes"],res["logTotalBytes"],res["catalogRamBytes"],res["imageRamBytes"]))
    return res''')

# Pakai LRU put di semua cache RAM.
s=s.replace("with _CATALOG_LOCK: _CATALOG_CACHE[path_only]=ent","_catalog_ram_put(path_only,ent)")
s=s.replace("with _CATALOG_LOCK: _CATALOG_CACHE[p]=ent","_catalog_ram_put(p,ent)")
s=s.replace("with _CATALOG_LOCK: _IMAGE_CACHE[path_only]=(payload,ct,md5)","_image_ram_put(path_only,(payload,ct,md5))")

# --- Prewarm ringan: toko utama saja, atlas .crn TIER_1 ---
rep('''    def run():
        n=0
        for store in _CATALOG_STORES:
            for fn in ("1_95_0.json","latest.json","1_95_0.SINGLE_IMAGE.ETC2_RGBA8Crunched.json"):''',
'''    def run():
        n=0
        # v192 prewarm ringan VPS kecil: toko utama saja; toko
        # lain fetch saat diminta lalu cache disk.
        for store in ("featured","bundles","daily-deals","currencies","customizations","pets","furniture","step-by-step","wandering-vendor","pet-shop","pass-xmas-2026","daily-calendar-xmas-2026"):
            for fn in ("1_95_0.json","latest.json","1_95_0.SINGLE_IMAGE.ETC2_RGBA8Crunched.json"):''')
rep('''    def run_images():
        # v190: panaskan gambar atlas toko utama (tier<=1) supaya
        # kartu toko tidak kuning kosong menunggu unduhan pertama.
        seen=set(); n=0
        for store in ("featured","bundles","daily-deals","pets","furniture","currencies","step-by-step","wandering-vendor"):''',
'''    def run_images():
        # v192: client memakai atlas .crn TIER_1 (log 19:48 WIB),
        # bukan PNG. Panaskan .crn toko utama maks 96 file disk.
        time.sleep(3)
        seen=set(); n=0
        for store in ("featured","bundles","daily-deals","pets","furniture","currencies","step-by-step","wandering-vendor"):''')
rep('''                for _tx in (_obj.get("textures") or []):
                    if int(_tx.get("tierId") or 0)>1: continue
                    _id=str(_tx.get("id") or "")
                    _i=_id.find("/product-store/")
                    if _i<0: continue
                    _ip=_id[_i:]
                    if _ip in seen: continue
                    seen.add(_ip)
                    _s2,_b2,_c2,_m2=store_image_local(_ip)
                    if _s2==200: n+=1
                    if n>=160: break''',
'''                for _tx in (_obj.get("textures") or []):
                    if int(_tx.get("tierId") or 0)!=1: continue
                    _prefix=str(_tx.get("fileNamePrefix") or "")
                    if not _prefix: continue
                    _ip="/sprite-atlas/textures/%s.TIER_1.ETC2_RGBA8Crunched.crn"%_prefix
                    if _ip in seen: continue
                    seen.add(_ip)
                    _s2,_b2,_c2,_m2=store_image_local(_ip)
                    if _s2==200: n+=1
                    if n>=96: break''')
s=s.replace("if n>=160: break","if n>=96: break")

# --- Atlas .crn + negative cache gambar ---
rep('''_IMAGE_CACHE={}
_IMAGE_INFLIGHT={}''',
'''_IMAGE_CACHE={}
_IMAGE_INFLIGHT={}
_IMAGE_NEG={}  # v192 path -> epoch gagal, 10 menit''')
rep('''def store_image_local(path_only):
    """(status,payload,content_type,md5) gambar toko ter-cache."""
    with _CATALOG_LOCK:
        ent=_IMAGE_CACHE.get(path_only)
    if ent is not None:
        return 200,ent[0],ent[1],ent[2]
    try:
        fp=_image_disk_path(path_only)
        with open(fp,"rb") as f: payload=f.read()
        ct=_image_type(payload)
        if ct:''',
'''def store_image_local(path_only):
    """(status,payload,content_type,md5) gambar/atlas ter-cache."""
    _atlas=path_only.startswith("/sprite-atlas/")
    with _CATALOG_LOCK:
        ent=_IMAGE_CACHE.get(path_only)
        if ent is not None:
            _IMAGE_CACHE.pop(path_only,None); _IMAGE_CACHE[path_only]=ent
    if ent is not None:
        return 200,ent[0],ent[1],ent[2]
    try:
        fp=_image_disk_path(path_only)
        with open(fp,"rb") as f: payload=f.read()
        ct="application/octet-stream" if _atlas and payload and not payload.lstrip().startswith(b"<") else _image_type(payload)
        if ct:''')
rep('''    if not owner:
        ev.wait(10)
        with _CATALOG_LOCK:
            ent=_IMAGE_CACHE.get(path_only)
        if ent is not None:
            return 200,ent[0],ent[1],ent[2]
        return 404,_CATALOG_403_XML,"application/xml",hashlib.md5(b"").hexdigest()''',
'''    if not owner:
        ev.wait(10)
        with _CATALOG_LOCK:
            ent=_IMAGE_CACHE.get(path_only)
        if ent is not None:
            return 200,ent[0],ent[1],ent[2]
        return 404,_CATALOG_403_XML,"application/xml",hashlib.md5(b"").hexdigest()
    with _CATALOG_LOCK:
        _neg=_IMAGE_NEG.get(path_only,0)
    if time.time()-_neg<600:
        return 404,_CATALOG_403_XML,"application/xml",hashlib.md5(b"").hexdigest()''')
rep('''        for host in ("https://pkxd-bucket.aftvrsys.com","https://pkxd-bucket-v2.aftvrsys.com"):
            try:
                r=subprocess.run(["curl","-4","-sS","--compressed","--connect-timeout","2","--max-time","8","-A","pkxd-server-v192","-w","\\n%{http_code}",host+path_only],capture_output=True,timeout=10)
                _body,_,_code=(r.stdout or b"").rpartition(b"\\n")
                code=int(_code.strip() or 0)
                ct=_image_type(_body)''',
'''        _hosts=("https://game-store-data.aftvrsys.com","https://game-store-data-v2.aftvrsys.com") if _atlas else ("https://pkxd-bucket.aftvrsys.com","https://pkxd-bucket-v2.aftvrsys.com")
        for host in _hosts:
            try:
                r=subprocess.run(["curl","-4","-sS","--compressed","--connect-timeout","2","--max-time","8","-A","pkxd-server-v192","-w","\\n%{http_code}",host+path_only],capture_output=True,timeout=10)
                _body,_,_code=(r.stdout or b"").rpartition(b"\\n")
                code=int(_code.strip() or 0)
                ct="application/octet-stream" if _atlas and _body and not _body.lstrip().startswith(b"<") else _image_type(_body)''')
rep('''        if not payload:
            log_block("gambar-v190","%s GAGAL %s %.2fdtk"%(path_only,last,time.time()-t0))''',
'''        if not payload:
            with _CATALOG_LOCK: _IMAGE_NEG[path_only]=time.time()
            log_block("gambar-v192","%s GAGAL %s %.2fdtk"%(path_only,last,time.time()-t0))''')
rep('log_block("gambar-v190","%s -> 200 len=%d %s ambil=%.2fdtk"%(path_only,len(payload),ct,time.time()-t0))',
    'log_block("gambar-v192","%s -> 200 len=%d %s ambil=%.2fdtk"%(path_only,len(payload),ct,time.time()-t0))')

# Config cache cap sederhana.
rep('''                _CONFIG_PROXY_CACHE[path_only]=(time.time(),code,_body,_uh)''',
'''                _CONFIG_PROXY_CACHE[path_only]=(time.time(),code,_body,_uh)
                while len(_CONFIG_PROXY_CACHE)>1 and sum(len(v[2]) for v in _CONFIG_PROXY_CACHE.values())>_CONFIG_RAM_MAX:
                    _CONFIG_PROXY_CACHE.pop(next(iter(_CONFIG_PROXY_CACHE)))''')

# --- Route atlas + ETag 304 + TCP_NODELAY ---
rep('''class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "PKXDServer/32"''',
'''class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "PKXDServer/32"
    def setup(self):
        BaseHTTPRequestHandler.setup(self)
        try: self.connection.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
        except Exception: pass''')
rep('''        if path_only.startswith("/product-store/images/") or (path_only.startswith("/product-store/") and _lp_img(path_only)):''',
'''        if path_only.startswith("/sprite-atlas/") or path_only.startswith("/product-store/images/") or (path_only.startswith("/product-store/") and _lp_img(path_only)):''')
rep('log_block("gambar-v190","req %s %s -> %d len=%d %.2fdtk"%(self.command,path_only,_status,len(payload),time.time()-_t0))',
    'log_block("gambar-v192","req %s %s -> %d len=%d %.2fdtk"%(self.command,path_only,_status,len(payload),time.time()-_t0))')
rep("""            try:
                self.send_response(_status); self.send_header("Content-Type",_ct)""",
"""            try:
                if _status==200 and (self.headers.get("If-None-Match") or "").strip().strip(chr(34))==_md5:
                    self.send_response(304); self.send_header("ETag",chr(34)+_md5+chr(34))
                    self.send_header("Cache-Control","public, max-age=86400, immutable")
                    self.send_header("Content-Length","0"); self.end_headers(); return
                self.send_response(_status); self.send_header("Content-Type",_ct)
                self.send_header("x-amz-meta-md5-hash",_md5)""")
rep('self.send_header("Cache-Control","public, max-age=86400")\n                self.send_header("Content-Length",str(len(payload))); self.end_headers()\n                if self.command!="HEAD": self.wfile.write(payload)\n            except Exception as e: print("gambar v190 error:",e,flush=True)',
    'self.send_header("Cache-Control","public, max-age=86400, immutable")\n                self.send_header("Content-Length",str(len(payload))); self.end_headers()\n                if self.command!="HEAD": self.wfile.write(payload)\n            except Exception as e: print("gambar v192 error:",e,flush=True)')

# --- Log diag ringkas ---
rep('''    if LOG_MODE!="penuh" and kind in ("feather","http","http-response"):
        return ""  # v182 spam frame/http dibuang di mode ringkas''',
'''    if LOG_MODE!="penuh" and kind in ("feather","http","http-response","FRAME-IN","FRAME-OUT","feather-send","feather-event"):
        return ""  # v192 spam frame/http dibuang di mode ringkas''')
rep('''def diag188(kind, text):
    with _D188_LOCK:''',
'''def diag188(kind, text):
    if LOG_MODE!="penuh":
        if kind=="tcp": return
        if kind=="http" and not any(k in text for k in ("sprite-atlas","product-store","store-trees","status=4","status=5","err=")):
            return
    with _D188_LOCK:''')

# --- Backup deploy sisakan 2, status resource, panel ---
rep("for old in _deploy_backups()[:-5]:","for old in _deploy_backups()[:-2]:")
rep('''    _status={"version":"v178","uptimeSecs":int(elapsed_ms()/1000),''',
'''    _status={"version":"v192","uptimeSecs":int(elapsed_ms()/1000),''')
rep('''             "deployEnabled":len(DEPLOY_KEY)>=32,"deployBackups":len(_deploy_backups())}''',
'''             "deployEnabled":len(DEPLOY_KEY)>=32,"deployBackups":len(_deploy_backups()),
             "resource":_resource_status()}''')
rep('''    tile(bytes(st.dbBytes||0),'Ukuran database')+tile(bytes(st.logBytes||0),'Ukuran log ('+(st.logMode||'')+')');''',
'''    tile(bytes(st.dbBytes||0),'Ukuran database')+tile(bytes(st.logBytes||0),'Ukuran log ('+(st.logMode||'')+')')+
    tile(bytes((st.resource||{}).rssBytes||0),'RAM proses server')+
    tile(bytes((st.resource||{}).diskFreeBytes||0),'Storage bebas')+
    tile(bytes((st.resource||{}).catalogCacheBytes||0),'Cache katalog+gambar')+
    tile(bytes(((st.resource||{}).catalogRamBytes||0)+((st.resource||{}).imageRamBytes||0)),'Cache di RAM');''')

# --- Cleanup saat start sebelum prewarm ---
rep('''    print("Katalog: prewarm background + cache disk catalog-cache/ (v182)", flush=True)
    catalog_prewarm_async()''',
'''    print("Katalog: prewarm ringan background + cache disk terbatas (v192)", flush=True)
    try: _cleanup_resources("start-v192")
    except Exception as e: print("cleanup resource gagal:",repr(e),flush=True)
    catalog_prewarm_async()''')

open(path,"w",encoding="utf-8").write(s)
print("patch v192 ok",len(s))
