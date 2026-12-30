#!/usr/bin/env python3
"""Patch v198 -> v199: bootstrap Pillow via wheel PyPI langsung.

Bukti v198 live 2026-12-30: deploy sukses health v198 tetapi
pillow=false sesudah polling workflow ~5 menit; bootstrap pip
tidak terbukti berhasil (timeout 300dtk / pip tidak ada / lambat
CPU 25%) dan alasannya tidak terlihat dari luar.
Perbaikan: unduh wheel Pillow yang cocok (cpXY + manylinux +
arsitektur) langsung dari PyPI JSON + ekstrak zipfile stdlib ke
BASE/.pylibs, pip hanya cadangan timeout 900dtk. Status dan
error terakhir bootstrap tampil di /health (pillowStatus).
"""
import sys
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:100],n,wajib)
    s=s.replace(old,new)

rep("SERVER_VERSION=198","SERVER_VERSION=199")
s=s.replace("pkxd-server-v198","pkxd-server-v199")
rep("=== PK XD server v198 BESAR","=== PK XD server v199 BESAR")

rep('''_PIL_OK=[None]''','''_PIL_OK=[None]
_PIL_STATE={"status":"belum","error":""}''')

rep('''def _v198_ensure_pillow():
    if _v198_pil():
        log_block("foto-v198","Pillow siap, convert foto Youni aktif"); return
    try:
        import subprocess
        _libs=os.path.join(BASE,".pylibs"); os.makedirs(_libs,exist_ok=True)
        log_block("foto-v198","Pillow belum ada, pip install sekali ke .pylibs (background)")
        _r=subprocess.run([sys.executable,"-m","pip","install","--quiet",
            "--disable-pip-version-check","--no-cache-dir","--target",_libs,"Pillow"],
            capture_output=True,timeout=300)
        _PIL_OK[0]=None
        if _v198_pil():
            log_block("foto-v198","Pillow terpasang di .pylibs, convert foto Youni aktif")
        else:
            log_block("foto-v198","pip Pillow gagal rc=%s err=%s"%(_r.returncode,(_r.stderr or b"")[-300:]))
    except Exception as e:
        log_block("foto-v198","bootstrap Pillow gagal err=%r, foto asli tetap di-upload"%e)''',
'''def _v199_bootstrap_wheel():
    """Unduh wheel Pillow cocok dari PyPI, ekstrak ke .pylibs."""
    import io,platform,zipfile
    _cp="cp%d%d"%sys.version_info[:2]; _mach=platform.machine() or "x86_64"
    _PIL_STATE.update(status="unduh-metadata-pypi",error="")
    with urllib.request.urlopen("https://pypi.org/pypi/Pillow/json",timeout=30) as _r:
        _meta=json.loads(_r.read().decode())
    _cands=[]
    for _f in (_meta.get("urls") or []):
        _fn=str(_f.get("filename") or "")
        if _fn.endswith(".whl") and ("-%s-%s-"%(_cp,_cp)) in _fn and _mach in _fn and "manylinux" in _fn:
            _m=re.search(r"manylinux_(\\d+)_(\\d+)",_fn)
            _glibc=(int(_m.group(1)),int(_m.group(2))) if _m else (2,17)
            _cands.append((_glibc,_fn,str(_f.get("url") or ""),int(_f.get("size",0) or 0)))
    if not _cands: raise RuntimeError("wheel Pillow tidak ada untuk %s %s"%(_cp,_mach))
    _cands.sort(); _glibc,_fn,_url,_size=_cands[0]
    _PIL_STATE.update(status="unduh-wheel %s"%_fn)
    log_block("foto-v199","unduh wheel Pillow %s bytes=%d"%(_fn,_size))
    _req=urllib.request.Request(_url,headers={"User-Agent":"pkxd-server-v199"})
    with urllib.request.urlopen(_req,timeout=180) as _r: _data=_r.read()
    _libs=os.path.join(BASE,".pylibs"); os.makedirs(_libs,exist_ok=True)
    with zipfile.ZipFile(io.BytesIO(_data)) as _z:
        for _name in _z.namelist():
            _dest=os.path.normpath(os.path.join(_libs,_name))
            if not _dest.startswith(os.path.normpath(_libs)+os.sep): continue
            if _name.endswith("/"): os.makedirs(_dest,exist_ok=True); continue
            os.makedirs(os.path.dirname(_dest),exist_ok=True)
            with _z.open(_name) as _src,open(_dest,"wb") as _out:
                while True:
                    _chunk=_src.read(262144)
                    if not _chunk: break
                    _out.write(_chunk)
    _PIL_OK[0]=None
    if not _v198_pil(): raise RuntimeError("wheel terunduh tapi PIL tetap tidak terimpor")
    _PIL_STATE.update(status="siap-wheel",error="")
    log_block("foto-v199","Pillow siap dari wheel %s, convert foto Youni aktif"%_fn)
def _v198_ensure_pillow():
    if _v198_pil():
        _PIL_STATE.update(status="siap",error="")
        log_block("foto-v199","Pillow siap, convert foto Youni aktif"); return
    try:
        _v199_bootstrap_wheel(); return
    except Exception as e:
        _PIL_STATE.update(status="wheel-gagal",error=repr(e)[:300])
        log_block("foto-v199","bootstrap wheel Pillow gagal err=%r, coba pip"%e)
    try:
        import subprocess
        _libs=os.path.join(BASE,".pylibs"); os.makedirs(_libs,exist_ok=True)
        _PIL_STATE.update(status="pip-install")
        log_block("foto-v199","pip install Pillow ke .pylibs (background)")
        _r=subprocess.run([sys.executable,"-m","pip","install","--quiet",
            "--disable-pip-version-check","--target",_libs,"Pillow"],
            capture_output=True,timeout=900)
        _PIL_OK[0]=None
        if _v198_pil():
            _PIL_STATE.update(status="siap-pip",error="")
            log_block("foto-v199","Pillow terpasang via pip, convert foto Youni aktif")
        else:
            _err=(_r.stderr or b"")[-300:].decode(errors="replace")
            _PIL_STATE.update(status="pip-gagal",error="rc=%s %s"%(_r.returncode,_err))
            log_block("foto-v199","pip Pillow gagal rc=%s err=%s"%(_r.returncode,_err))
    except Exception as e:
        _PIL_STATE.update(status="bootstrap-gagal",error=repr(e)[:300])
        log_block("foto-v199","bootstrap Pillow gagal err=%r, foto asli tetap di-upload"%e)''')

rep('''"pillow":bool(_v198_pil())}''',
    '''"pillow":bool(_v198_pil()),"pillowStatus":_PIL_STATE.get("status"),"pillowError":_PIL_STATE.get("error")}''')

open(path,"w",encoding="utf-8").write(s)
print("patch v199 OK",len(s))
