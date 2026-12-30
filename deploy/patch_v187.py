#!/usr/bin/env python3
"""Patch v186 -> v187: kesetiaan respons katalog/config upstream.

Bukti log bersih 19:01 WIB: katalog HEAD+GET 18 toko selesai
200, atlas 403 seperti asli, login TCP OK, client putus
sesudah profile_update eid10. Body katalog sudah verbatim
sejak v185, tetapi PEMBUNGKUSNYA tidak setia:
- katalog toko asli membawa x-amz-meta-av-signature-rsa-sha256
  + checksum + md5; VPS hanya md5+checksum karangan, tanpa
  tanda tangan RSA (client punya WebRequestValidator
  IsSignatureValid/IsChecksumValid).
- atlas asli hanya md5+ETag; VPS menambah checksum karangan.
- status upstream 404 diubah jadi 403, fallback host v2
  tidak dicoba untuk 403/404.
- soft-update/update-info.json asli 200 (md5 release_1_95_1),
  VPS 404; server-health/health.json asli 403, VPS 404.
  Keduanya diminta client di awal init (log 14:00:33 server).

v187 satu variabel: respons katalog/config dibuat setia
upstream - body, status, dan header x-amz-meta-*/ETag/
Last-Modified diteruskan verbatim, fallback dua host
dipulihkan, cache disk tanpa sidecar header dipaksa
fetch ulang. Transformasi price tetap MATI (verbatim);
harga Rp/IAP tampil lagi sementara sampai login terbukti
pulih, handler beli admin gratis v180 tetap ada.
"""
import sys
path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
s = open(path, encoding="utf-8").read()
def rep(old, new, wajib=1):
    global s
    n = s.count(old); assert n == wajib, "pola %r ketemu %d wajib %d" % (old[:90], n, wajib)
    s = s.replace(old, new)

rep("SERVER_VERSION=186", "SERVER_VERSION=187")
s = s.replace('"pkxd-server-v186"', '"pkxd-server-v187"')
rep("=== PK XD server v186 BESAR", "=== PK XD server v187 BESAR")
s = s.replace("katalog-v185", "katalog-v187")

# --- cache tuple kini membawa header upstream (elemen ke-5) ---
rep("""def _catalog_disk_load(path_only):
    try:
        fp=_catalog_disk_path(path_only)
        with open(fp,"rb") as f: payload=f.read()
        if not payload or not payload.lstrip().startswith(b"{"): return None  # v183 buang cache XML 403
        return (os.path.getmtime(fp),payload,hashlib.md5(payload).hexdigest(),200)
    except Exception:
        return None""",
"""def _catalog_disk_load(path_only):
    try:
        fp=_catalog_disk_path(path_only)
        with open(fp,"rb") as f: payload=f.read()
        if not payload or not payload.lstrip().startswith(b"{"): return None  # v183 buang cache XML 403
        # v187: cache tanpa sidecar header upstream = paksa fetch
        # ulang, header tanda tangan RSA tidak boleh hilang.
        with open(fp+".headers",encoding="utf-8") as f: headers=json.load(f)
        if not isinstance(headers,dict): return None
        return (os.path.getmtime(fp),payload,hashlib.md5(payload).hexdigest(),200,headers)
    except Exception:
        return None""")

rep("""def _catalog_disk_save(path_only,payload):
    try:
        os.makedirs(_CATALOG_DIR,exist_ok=True)
        fp=_catalog_disk_path(path_only); tmp=fp+".tmp%d"%threading.get_ident()
        with open(tmp,"wb") as f: f.write(payload)
        os.replace(tmp,fp)
    except Exception as e:
        log_block("katalog-v187","simpan cache disk %s GAGAL %r"%(path_only,e))""",
"""def _catalog_disk_save(path_only,payload,headers=None):
    try:
        os.makedirs(_CATALOG_DIR,exist_ok=True)
        fp=_catalog_disk_path(path_only); tmp=fp+".tmp%d"%threading.get_ident()
        with open(tmp,"wb") as f: f.write(payload)
        os.replace(tmp,fp)
        with open(fp+".headers","w",encoding="utf-8") as f:
            json.dump(headers or {},f)
    except Exception as e:
        log_block("katalog-v187","simpan cache disk %s GAGAL %r"%(path_only,e))""")

# --- fetch upstream: tangkap header, fallback dua host ---
rep("""def _catalog_fetch_upstream(path_only):
    # v184 SATU curl -4 saja; host2 hanya error jaringan.
    # Return (payload,status): status 403/404 = negative-cache.
    import subprocess
    last_err=None
    for host in ("https://game-store-data.aftvrsys.com","https://game-store-data-v2.aftvrsys.com"):
        try:
            r=subprocess.run(["curl","-4","-sS","--compressed","--connect-timeout","2","--max-time","4","-A","pkxd-server-v187","-w","\\n%{http_code}",host+path_only],capture_output=True,timeout=6)
            _body,_,_code=(r.stdout or b"").rpartition(b"\\n")
            code=int(_code.strip() or 0)
            if r.returncode==0 and code==200 and _body.lstrip().startswith(b"{"):
                return _body,200
            if r.returncode==0 and code in (403,404):
                return None,code
            last_err="curl rc=%d http=%d"%(r.returncode,code)
        except Exception as e:
            last_err=repr(e)
    log_block("katalog-v187","ambil upstream %s GAGAL %s"%(path_only,last_err))
    return None,0""",
"""def _split_http(raw):
    # Lewati blok header proxy CONNECT bila ada, ambil blok
    # header respons terakhir + body sesudahnya.
    hdr=b""; rest=raw
    while True:
        h,sep,b=rest.partition(b"\\r\\n\\r\\n")
        if not sep:
            h,sep,b=rest.partition(b"\\n\\n")
        if not sep:
            return hdr,rest
        hdr,rest=h,b
        if not rest.startswith(b"HTTP/"):
            return hdr,rest
def _upstream_headers(raw):
    # v187: hanya header kesetiaan yang diteruskan ke client.
    keep={}
    for line in raw.decode("iso-8859-1","replace").splitlines():
        if ":" not in line: continue
        k,v=line.split(":",1); k=k.strip().lower(); v=v.strip()
        if k.startswith("x-amz-meta-") or k in ("etag","last-modified","x-amz-version-id"):
            keep[k]=v
    return keep
def _catalog_fetch_upstream(path_only):
    # v187: header upstream ditangkap verbatim (tanda tangan RSA
    # katalog toko), 403/404 host pertama tetap coba fallback
    # host v2 seperti client asli. Return (payload,status,headers).
    import subprocess
    last_err=None; neg=None
    for host in ("https://game-store-data.aftvrsys.com","https://game-store-data-v2.aftvrsys.com"):
        try:
            r=subprocess.run(["curl","-4","-sS","--compressed","--connect-timeout","2","--max-time","4","-A","pkxd-server-v187","-D","-","-w","\\n%{http_code}",host+path_only],capture_output=True,timeout=6)
            _rest,_,_code=(r.stdout or b"").rpartition(b"\\n")
            code=int(_code.strip() or 0)
            _hdr,_body=_split_http(_rest)
            if r.returncode==0 and code==200 and _body.lstrip().startswith(b"{"):
                return _body,200,_upstream_headers(_hdr)
            if r.returncode==0 and code in (403,404):
                neg=code; continue
            last_err="curl rc=%d http=%d"%(r.returncode,code)
        except Exception as e:
            last_err=repr(e)
    if neg is not None:
        return None,neg,{}
    log_block("katalog-v187","ambil upstream %s GAGAL %s"%(path_only,last_err))
    return None,0,{}""")

# --- refresh: status dipertahankan, header ikut cache ---
rep("""        if ent is not None: return ent
        st=_catalog_neg_load(path_only)
        if st: return (time.time(),_CATALOG_403_XML,hashlib.md5(b"").hexdigest(),403)
        return None""",
"""        if ent is not None: return ent
        st=_catalog_neg_load(path_only)
        if st: return (time.time(),_CATALOG_403_XML,hashlib.md5(b"").hexdigest(),st,{})
        return None""")
rep("""        t0=time.time(); payload,ustatus=_catalog_fetch_upstream(path_only)
        if not payload:
            if ustatus in (403,404):
                _catalog_neg_save(path_only,ustatus)
                log_block("katalog-v187","%s upstream %d -> negative-cache 403 XML ambil=%.1fdtk"%(path_only,ustatus,time.time()-t0))
                return (time.time(),_CATALOG_403_XML,hashlib.md5(b"").hexdigest(),403)""",
"""        t0=time.time(); payload,ustatus,uheaders=_catalog_fetch_upstream(path_only)
        if not payload:
            if ustatus in (403,404):
                _catalog_neg_save(path_only,ustatus)
                log_block("katalog-v187","%s upstream %d -> negative-cache status sama ambil=%.1fdtk"%(path_only,ustatus,time.time()-t0))
                return (time.time(),_CATALOG_403_XML,hashlib.md5(b"").hexdigest(),ustatus,{})""")
rep("""        diubah=0  # v185 verbatim asli, tanpa transformasi price
        md5=hashlib.md5(payload).hexdigest()
        ent=(time.time(),payload,md5,200)
        with _CATALOG_LOCK: _CATALOG_CACHE[path_only]=ent
        _catalog_disk_save(path_only,payload)
        log_block("katalog-v187","%s -> 200 len=%d price_iap_diubah=%d md5=%s ambil=%.1fdtk"%(path_only,len(payload),diubah,md5[:12],time.time()-t0))""",
"""        diubah=0  # v185 verbatim asli, tanpa transformasi price
        md5=hashlib.md5(payload).hexdigest()
        ent=(time.time(),payload,md5,200,uheaders)
        with _CATALOG_LOCK: _CATALOG_CACHE[path_only]=ent
        _catalog_disk_save(path_only,payload,uheaders)
        log_block("katalog-v187","%s -> 200 len=%d price_iap_diubah=%d md5=%s sig=%s ambil=%.1fdtk"%(path_only,len(payload),diubah,md5[:12],"x-amz-meta-av-signature-rsa-sha256" in uheaders,time.time()-t0))""")

# --- catalog_local: kembalikan header juga ---
rep("""    if ent is not None:
        if now-ent[0]>_CATALOG_TTL:
            threading.Thread(target=_catalog_refresh,args=(path_only,),daemon=True).start()
        return ent[3],ent[1],ent[2]
    if _catalog_neg_load(path_only):
        return 403,_CATALOG_403_XML,hashlib.md5(b"").hexdigest()
    ent=_catalog_refresh(path_only)
    if ent is None:
        return 404,b'{"ok":false,"error":"katalog tidak tersedia"}',hashlib.md5(b"").hexdigest()
    return ent[3],ent[1],ent[2]""",
"""    if ent is not None:
        if now-ent[0]>_CATALOG_TTL:
            threading.Thread(target=_catalog_refresh,args=(path_only,),daemon=True).start()
        return ent[3],ent[1],ent[2],(ent[4] if len(ent)>4 else {})
    _neg=_catalog_neg_load(path_only)
    if _neg:
        return _neg,_CATALOG_403_XML,hashlib.md5(b"").hexdigest(),{}
    ent=_catalog_refresh(path_only)
    if ent is None:
        return 404,_CATALOG_403_XML,hashlib.md5(b"").hexdigest(),{}
    return ent[3],ent[1],ent[2],(ent[4] if len(ent)>4 else {})""")

# --- handler katalog: header verbatim, tanpa karangan ---
rep("""            _t0=time.time(); _status,payload,_md5=catalog_local(path_only)
            log_block("katalog-v187","req %s %s -> %d len=%d %.2fdtk"%(self.command,path_only,_status,len(payload),time.time()-_t0))
            try:
                self.send_response(_status); self.send_header("Content-Type","application/xml" if _status==403 else "application/json")
                if _md5 and _status==200:
                    self.send_header("x-amz-meta-md5-hash",_md5)
                    self.send_header("x-amz-meta-av-checksum-sha256",hashlib.sha256(payload).hexdigest())
                    self.send_header("ETag",'"%s"'%_md5)
                self.send_header("Cache-Control","no-cache")
                self.send_header("Content-Length",str(len(payload))); self.end_headers()""",
"""            _t0=time.time(); _status,payload,_md5,_uhdr=catalog_local(path_only)
            log_block("katalog-v187","req %s %s -> %d len=%d sig=%s %.2fdtk"%(self.command,path_only,_status,len(payload),"x-amz-meta-av-signature-rsa-sha256" in _uhdr,time.time()-_t0))
            try:
                self.send_response(_status); self.send_header("Content-Type","application/xml" if _status in (403,404) else "application/json")
                # v187 header upstream verbatim; md5 hanya bila
                # upstream tidak mengirimnya (atlas/katalog lama).
                for _hk,_hv in (_uhdr or {}).items():
                    self.send_header(_hk,_hv)
                if _status==200 and "x-amz-meta-md5-hash" not in (_uhdr or {}):
                    self.send_header("x-amz-meta-md5-hash",_md5)
                self.send_header("Content-Length",str(len(payload))); self.end_headers()""")

# --- config bucket yang tidak ada lokal: proksi upstream setia ---
rep("""            _cfg=os.path.join(BASE,"config",os.path.basename(path_only))
            _hdr=_cfg+".headers"
            log_block("config-portal-v165","%s %s host=%s file_lokal=%s header=%s"%(self.command,raw_path,self.headers.get("Host"),os.path.exists(_cfg),os.path.exists(_hdr)))
            if os.path.exists(_cfg):
                payload=open(_cfg,"rb").read(); _status=200
            else:
                payload=b'{"ok":false,"error":"config belum ada di folder config/ server mini"}'; _status=404
            try:
                self.send_response(_status); self.send_header("Content-Type","application/json")
                if _status==200 and os.path.exists(_hdr):
                    for _hl in open(_hdr,encoding="utf-8",errors="replace"):
                        _hl=_hl.strip()
                        if ":" in _hl and _hl.lower().startswith("x-amz-meta-"):
                            _hn,_hv=_hl.split(":",1); self.send_header(_hn.strip(),_hv.strip())
                self.send_header("Content-Length",str(len(payload))); self.end_headers()""",
"""            _cfg=os.path.join(BASE,"config",os.path.basename(path_only))
            _hdr=_cfg+".headers"
            log_block("config-portal-v165","%s %s host=%s file_lokal=%s header=%s"%(self.command,raw_path,self.headers.get("Host"),os.path.exists(_cfg),os.path.exists(_hdr)))
            _uhdr={}
            if os.path.exists(_cfg):
                payload=open(_cfg,"rb").read(); _status=200
            else:
                # v187: config tak ada lokal (soft-update 200,
                # server-health 403 di asli) diproksi verbatim
                # dari bucket asli, bukan 404 karangan.
                _status,payload,_uhdr=_config_proxy(path_only)
            try:
                self.send_response(_status); self.send_header("Content-Type","application/xml" if _status in (403,404) else "application/json")
                if _status==200 and os.path.exists(_hdr):
                    for _hl in open(_hdr,encoding="utf-8",errors="replace"):
                        _hl=_hl.strip()
                        if ":" in _hl and _hl.lower().startswith("x-amz-meta-"):
                            _hn,_hv=_hl.split(":",1); self.send_header(_hn.strip(),_hv.strip())
                for _hk,_hv in (_uhdr or {}).items():
                    self.send_header(_hk,_hv)
                self.send_header("Content-Length",str(len(payload))); self.end_headers()""")

# fungsi proksi config, tepat sesudah catalog_prewarm_async
rep("""    threading.Thread(target=run,daemon=True).start()
    threading.Thread(target=run_compat,daemon=True).start()""",
"""    threading.Thread(target=run,daemon=True).start()
    threading.Thread(target=run_compat,daemon=True).start()

_CONFIG_PROXY_CACHE={}
def _config_proxy(path_only):
    # v187 proksi config bucket asli verbatim (status+body+header),
    # cache memori 1 jam. Gagal jaringan -> 404 XML gaya S3.
    ent=_CONFIG_PROXY_CACHE.get(path_only)
    if ent is not None and time.time()-ent[0]<3600:
        return ent[1],ent[2],ent[3]
    import subprocess
    for host in ("https://pkxd-bucket-v2.aftvrsys.com","https://pkxd-bucket.aftvrsys.com"):
        try:
            r=subprocess.run(["curl","-4","-sS","--compressed","--connect-timeout","2","--max-time","4","-A","pkxd-server-v187","-D","-","-w","\\n%{http_code}",host+path_only],capture_output=True,timeout=6)
            _rest,_,_code=(r.stdout or b"").rpartition(b"\\n")
            code=int(_code.strip() or 0)
            _hdr,_body=_split_http(_rest)
            if r.returncode==0 and code in (200,403,404):
                _uh=_upstream_headers(_hdr)
                _CONFIG_PROXY_CACHE[path_only]=(time.time(),code,_body,_uh)
                log_block("config-v187","proksi %s -> %d len=%d header=%s"%(path_only,code,len(_body),sorted(_uh)))
                return code,_body,_uh
        except Exception as e:
            log_block("config-v187","proksi %s GAGAL %r"%(path_only,e))
    return 404,_CATALOG_403_XML,{}""")

open(path, "w", encoding="utf-8").write(s)
print("patch v187 ok", len(s.encode()))
