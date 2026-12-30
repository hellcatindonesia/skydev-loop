#!/usr/bin/env python3
"""Patch v183 -> v184: katalog atlas 403 jangan blokir init.

Log VPS 2026-12-30 12:09-12:10 waktu server (17:09-17:10 WIB):
login email admin OK, frame init jalan, lalu client putus sendiri
MustHaveUnknown ~8 dtk sesudah login, dua sesi berturut-turut.
Bersamaan itu fetch upstream atlas SINGLE_IMAGE pet-shop /
daily-calendar-xmas-2026 / pass-xmas-2026 /
xmas_2026_progressive_store GAGAL 403. Di host asli atlas itu
memang 403 XML AccessDenied (terukur curl), client aslinya
menanganinya. Di v183 tiap request atlas memicu fetch ulang
tanpa negative-cache: curl host1 + urllib host1 + curl host2 +
urllib host2, terukur HEAD atlas dari VPS 2,4 dtk dan status
yang disajikan 404 JSON (asli 403 XML). DownloadDynamicStore
init step menunggu katalog+atlas; lambat/status beda = langkah
MustHave gagal.

v184:
- fetch upstream SATU curl -4 saja (host2 hanya bila error
  jaringan, bukan status HTTP), max-time 4 dtk, tanpa urllib.
- status upstream 403/404 = negative-cache memori+disk 24 jam,
  disajikan 403 XML AccessDenied persis gaya S3 host asli,
  seketika tanpa fetch ulang tiap login.
- prewarm ikut memanaskan negative-cache atlas + compatibility.
- handler katalog mencatat method/path/status/latensi dan
  mengirim x-amz-meta-av-checksum-sha256 seperti host asli.
"""
import re, sys
path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
s = open(path, encoding="utf-8").read()
def rep(old, new, wajib=1):
    global s
    n = s.count(old); assert n == wajib, "pola %r ketemu %d wajib %d" % (old[:80], n, wajib)
    s = s.replace(old, new)

rep("SERVER_VERSION=183", "SERVER_VERSION=184")
s = s.replace('"server":"pkxd-server-v183"', '"server":"pkxd-server-v184"')
rep("=== PK XD server v183 BESAR", "=== PK XD server v184 BESAR")
s = s.replace('"katalog-v183"', '"katalog-v184"')
s = s.replace('"pkxd-server-v183"', '"pkxd-server-v184"')
s = s.replace("katalog v183 error:", "katalog v184 error:")

# negative cache state
rep("_CATALOG_INFLIGHT={}", "_CATALOG_INFLIGHT={}\n_CATALOG_NEG={}  # v184 path -> (epoch,status) upstream 403/404\n_CATALOG_403_XML=b'<?xml version=\"1.0\" encoding=\"UTF-8\"?><Error><Code>AccessDenied</Code><Message>Access Denied</Message></Error>'")

# ganti _catalog_fetch_upstream + _catalog_refresh + catalog_local sekaligus
start = s.index("def _catalog_fetch_upstream(path_only):")
end = s.index("def catalog_prewarm_async():")
new_funcs = '''def _catalog_neg_load(path_only):
    with _CATALOG_LOCK:
        ent=_CATALOG_NEG.get(path_only)
    if ent is not None and time.time()-ent[0]<_CATALOG_TTL:
        return ent[1]
    try:
        fp=_catalog_disk_path(path_only)+".neg"
        if time.time()-os.path.getmtime(fp)<_CATALOG_TTL:
            st=int(open(fp).read().strip() or 403)
            with _CATALOG_LOCK: _CATALOG_NEG[path_only]=(os.path.getmtime(fp),st)
            return st
    except Exception:
        pass
    return None
def _catalog_neg_save(path_only,status):
    with _CATALOG_LOCK: _CATALOG_NEG[path_only]=(time.time(),status)
    try:
        os.makedirs(_CATALOG_DIR,exist_ok=True)
        with open(_catalog_disk_path(path_only)+".neg","w") as f: f.write(str(status))
    except Exception:
        pass
def _catalog_fetch_upstream(path_only):
    # v184 SATU curl -4 saja; host2 hanya error jaringan.
    # Return (payload,status): status 403/404 = negative-cache.
    import subprocess
    last_err=None
    for host in ("https://game-store-data.aftvrsys.com","https://game-store-data-v2.aftvrsys.com"):
        try:
            r=subprocess.run(["curl","-4","-sS","--compressed","--connect-timeout","2","--max-time","4","-A","pkxd-server-v184","-w","\\n%{http_code}",host+path_only],capture_output=True,timeout=6)
            _body,_,_code=(r.stdout or b"").rpartition(b"\\n")
            code=int(_code.strip() or 0)
            if r.returncode==0 and code==200 and _body.lstrip().startswith(b"{"):
                return _body,200
            if r.returncode==0 and code in (403,404):
                return None,code
            last_err="curl rc=%d http=%d"%(r.returncode,code)
        except Exception as e:
            last_err=repr(e)
    log_block("katalog-v184","ambil upstream %s GAGAL %s"%(path_only,last_err))
    return None,0
def _catalog_refresh(path_only):
    # single-flight: satu pengambil per path, penunggu ikut hasil
    with _CATALOG_LOCK:
        ev=_CATALOG_INFLIGHT.get(path_only)
        if ev is None:
            ev=threading.Event(); _CATALOG_INFLIGHT[path_only]=ev; owner=True
        else:
            owner=False
    if not owner:
        ev.wait(8)
        with _CATALOG_LOCK:
            ent=_CATALOG_CACHE.get(path_only)
        if ent is not None: return ent
        st=_catalog_neg_load(path_only)
        if st: return (time.time(),_CATALOG_403_XML,hashlib.md5(b"").hexdigest(),403)
        return None
    try:
        t0=time.time(); payload,ustatus=_catalog_fetch_upstream(path_only)
        if not payload:
            if ustatus in (403,404):
                _catalog_neg_save(path_only,ustatus)
                log_block("katalog-v184","%s upstream %d -> negative-cache 403 XML ambil=%.1fdtk"%(path_only,ustatus,time.time()-t0))
                return (time.time(),_CATALOG_403_XML,hashlib.md5(b"").hexdigest(),403)
            with _CATALOG_LOCK:
                return _CATALOG_CACHE.get(path_only) or _catalog_disk_load(path_only)
        diubah=0
        try:
            obj=json.loads(payload.decode("utf-8"))
            diubah=_catalog_transform(obj)
            payload=json.dumps(obj,ensure_ascii=False,separators=(",",":")).encode("utf-8")
        except Exception as e:
            log_block("katalog-v184","transform %s GAGAL %r ditolak"%(path_only,e))
            with _CATALOG_LOCK:
                return _CATALOG_CACHE.get(path_only) or _catalog_disk_load(path_only)
        md5=hashlib.md5(payload).hexdigest()
        ent=(time.time(),payload,md5,200)
        with _CATALOG_LOCK: _CATALOG_CACHE[path_only]=ent
        _catalog_disk_save(path_only,payload)
        log_block("katalog-v184","%s -> 200 len=%d price_iap_diubah=%d md5=%s ambil=%.1fdtk"%(path_only,len(payload),diubah,md5[:12],time.time()-t0))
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
            threading.Thread(target=_catalog_refresh,args=(path_only,),daemon=True).start()
        return ent[3],ent[1],ent[2]
    if _catalog_neg_load(path_only):
        return 403,_CATALOG_403_XML,hashlib.md5(b"").hexdigest()
    ent=_catalog_refresh(path_only)
    if ent is None:
        return 404,b'{"ok":false,"error":"katalog tidak tersedia"}',hashlib.md5(b"").hexdigest()
    return ent[3],ent[1],ent[2]
'''
s = s[:start] + new_funcs + s[end:]

# handler: content-type XML untuk 403 + checksum + log latensi
rep("""            _status,payload,_md5=catalog_local(path_only)
            try:
                self.send_response(_status); self.send_header("Content-Type","application/json")
                if _md5:
                    self.send_header("x-amz-meta-md5-hash",_md5)
                    self.send_header("ETag",'"%s"'%_md5)""",
"""            _t0=time.time(); _status,payload,_md5=catalog_local(path_only)
            log_block("katalog-v184","req %s %s -> %d len=%d %.2fdtk"%(self.command,path_only,_status,len(payload),time.time()-_t0))
            try:
                self.send_response(_status); self.send_header("Content-Type","application/xml" if _status==403 else "application/json")
                if _md5 and _status==200:
                    self.send_header("x-amz-meta-md5-hash",_md5)
                    self.send_header("x-amz-meta-av-checksum-sha256",hashlib.sha256(payload).hexdigest())
                    self.send_header("ETag",'"%s"'%_md5)""")

# prewarm compatibility ikut negative-cache
rep('''    threading.Thread(target=run,daemon=True).start()''',
'''    def run_compat():
        for p in ("/compatibility_version.json","/product-store/pk-xd/default/compatibility_version.json"):
            try: _catalog_refresh(p)
            except Exception: pass
    threading.Thread(target=run,daemon=True).start()
    threading.Thread(target=run_compat,daemon=True).start()''')

open(path, "w", encoding="utf-8").write(s)
print("patch v184 OK len=%d" % len(s))
