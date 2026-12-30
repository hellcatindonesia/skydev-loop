#!/usr/bin/env python3
"""Patch v196 -> v197: foto Youni ke Supabase Storage + tabel akun.

Bartes 2026-12-30: posting foto Youni gagal; foto jangan makan
storage VPS 512MB, Supabase khusus ref drdnsshxocepdqatqcmz;
data akun juga cocok di Supabase agar hemat VPS.

Akar posting gagal yang terukur di kode v196:
- _read_body memotong body di 2.000.000 byte (chunked maupun
  Content-Length) -> multipart foto HP >2MB terpotong.
- uploadImage memotong raw foto di 1.500.000 byte -> JPEG/PNG
  rusak, client gagal memposting/menampilkan.
- URL gambar http://<node>:26006/... cleartext non-IP, di luar
  network_security_config (hanya IP node) -> gambar diblokir.

Perbaikan:
1. Batas body khusus uploadImage/images = 12MB, foto tidak
   dipotong lagi (maks 10MB utuh).
2. Foto di-upload ke Supabase Storage bucket youni-photos
   (service key dari vps-config, dikirim workflow bertanda
   tangan deployKey lewat /admin/api/supabase-config; kunci
   tidak pernah di repo/chat/log). youniImages menyimpan
   {url,path,bytes} bukan base64 -> database.json menyusut.
   Fallback base64 lokal bila Supabase belum dikonfigurasi /
   upload gagal, posting tetap jalan.
3. URL gambar lama memakai PUBLIC_BASE_URL https alias.
4. Sinkron akun berkala ke tabel pkxd_accounts (upsert,
   youniImages base64 lama tidak ikut dikirim).
"""
import sys
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:100],n,wajib)
    s=s.replace(old,new)

rep("SERVER_VERSION=196","SERVER_VERSION=197")
s=s.replace("pkxd-server-v196","pkxd-server-v197")
rep("=== PK XD server v196 BESAR","=== PK XD server v197 BESAR")

# 1) konfigurasi Supabase + base URL publik https
rep('''DEPLOY_KEY=_cfg("PKXD_DEPLOY_KEY","deployKey","")  # v175 kunci deploy bertanda tangan, min 32 char''',
'''DEPLOY_KEY=_cfg("PKXD_DEPLOY_KEY","deployKey","")  # v175 kunci deploy bertanda tangan, min 32 char
# v197 Supabase khusus Bartes: foto Youni di Storage bucket,
# data akun disinkron ke tabel pkxd_accounts. Service key hanya
# di vps-config.json VPS (dikirim workflow bertanda tangan).
SUPABASE_URL=_cfg("PKXD_SUPABASE_URL","supabaseUrl","https://drdnsshxocepdqatqcmz.supabase.co").rstrip("/")
SUPABASE_KEY=_cfg("PKXD_SUPABASE_KEY","supabaseServiceKey","")
SUPABASE_BUCKET=_cfg("PKXD_SUPABASE_BUCKET","supabaseBucket","youni-photos")
PUBLIC_BASE_URL=_cfg("PKXD_PUBLIC_BASE_URL","publicBaseUrl","https://skydev.apps.bot-hosting.cloud" if VPS_MODE else "").rstrip("/")''')

# 2) helper Supabase sebelum route()
rep('''def route(path, body, headers=None, method="GET", client_ip=""):''',
'''def _supabase_upload(uid,fid,raw):
    """v197: upload foto Youni ke Supabase Storage, balik URL publik/None."""
    if not SUPABASE_KEY or not raw: return None
    if raw[:3]==b"\\xff\\xd8\\xff": ext,ctype="jpg","image/jpeg"
    elif raw[:8]==b"\\x89PNG\\r\\n\\x1a\\n": ext,ctype="png","image/png"
    else: ext,ctype="bin","application/octet-stream"
    obj="%s/%s.%s"%(uid,fid,ext)
    req=urllib.request.Request(
        "%s/storage/v1/object/%s/%s"%(SUPABASE_URL,SUPABASE_BUCKET,obj),
        data=raw,method="POST",headers={
            "apikey":SUPABASE_KEY,"Authorization":"Bearer "+SUPABASE_KEY,
            "Content-Type":ctype,"x-upsert":"true"})
    try:
        with urllib.request.urlopen(req,timeout=30) as r: r.read()
        url="%s/storage/v1/object/public/%s/%s"%(SUPABASE_URL,SUPABASE_BUCKET,obj)
        log_block("supabase-v197","foto upload uid=%s bytes=%d path=%s OK"%(uid[:8],len(raw),obj))
        return {"url":url,"path":obj,"bytes":len(raw)}
    except Exception as e:
        log_block("supabase-v197","foto upload GAGAL uid=%s bytes=%d err=%r"%(uid[:8],len(raw),e))
        return None
def _supabase_sync_accounts():
    """v197: upsert semua akun ke tabel pkxd_accounts (tanpa base64 foto)."""
    if not SUPABASE_KEY: return False
    try:
        st=load_state(); rows=[]
        for uid,acc in (st.get("accounts") or {}).items():
            data=dict(acc)
            imgs={}
            for k,v in (acc.get("youniImages") or {}).items():
                imgs[k]=v if isinstance(v,dict) else {"legacyBase64":True}
            data["youniImages"]=imgs
            rows.append({"user_id":uid,"email":acc.get("email"),
                         "nickname":acc.get("nickname"),"data":data})
        if not rows: return True
        body=json.dumps(rows).encode()
        req=urllib.request.Request(
            SUPABASE_URL+"/rest/v1/pkxd_accounts?on_conflict=user_id",
            data=body,method="POST",headers={
                "apikey":SUPABASE_KEY,"Authorization":"Bearer "+SUPABASE_KEY,
                "Content-Type":"application/json",
                "Prefer":"resolution=merge-duplicates,return=minimal"})
        with urllib.request.urlopen(req,timeout=30) as r: r.read()
        log_block("supabase-v197","sinkron akun OK rows=%d bytes=%d"%(len(rows),len(body)))
        return True
    except Exception as e:
        log_block("supabase-v197","sinkron akun GAGAL err=%r"%e)
        return False
def _supabase_sync_loop():
    time.sleep(20)
    while True:
        try: _supabase_sync_accounts()
        except Exception: pass
        time.sleep(120)
def route(path, body, headers=None, method="GET", client_ip=""):''')

# 3) URL gambar post: metadata Supabase / base https
rep('''            _img=str(pst.get("imageUrl") or pst.get("image") or "")
            if not _img and pst.get("imageId"):
                _img="http://%s:%d/api/v1/images/file/"%(PUBLIC_HOST,HTTP_PORT)+str(pst.get("imageId"))''',
'''            _img=str(pst.get("imageUrl") or pst.get("image") or "")
            if not _img and pst.get("imageId"):
                _meta=(a.get("youniImages") or {}).get(str(pst.get("imageId")))
                if isinstance(_meta,dict) and _meta.get("url"):
                    _img=str(_meta["url"])  # v197 foto di Supabase Storage
                elif PUBLIC_BASE_URL:
                    _img=PUBLIC_BASE_URL+"/api/v1/images/file/"+str(pst.get("imageId"))
                else:
                    _img="http://%s:%d/api/v1/images/file/"%(PUBLIC_HOST,HTTP_PORT)+str(pst.get("imageId"))''')

# 4) upload: jangan potong foto, simpan ke Supabase
rep('''            if len(_raw)>1500000: _raw=_raw[:1500000]
            _imgs[_fid]=base64.b64encode(_raw).decode()
            update_account(_uid,youniImages=_imgs)
            log_block("youni-v129","image upload uid=%s bytes=%d fileId=%s"%(_uid[:8],len(_raw),_fid[:8]))''',
'''            # v197: v<=196 memotong foto di 1,5MB -> JPEG rusak,
            # posting gagal. Sekarang utuh maks 10MB ke Supabase.
            if len(_raw)>10000000: _raw=_raw[:10000000]
            _meta=_supabase_upload(_uid,_fid,_raw)
            _imgs[_fid]=_meta if _meta else base64.b64encode(_raw).decode()
            update_account(_uid,youniImages=_imgs)
            log_block("youni-v197","image upload uid=%s bytes=%d fileId=%s supabase=%s"%(_uid[:8],len(_raw),_fid[:8],bool(_meta)))''')

# 5) endpoint gambar lama: redirect metadata Supabase
rep('''                for _a in (_st.get("accounts") or {}).values():
                    _b=(_a.get("youniImages") or {}).get(_fid)
                    if _b: _raw=base64.b64decode(_b); break''',
'''                for _a in (_st.get("accounts") or {}).values():
                    _b=(_a.get("youniImages") or {}).get(_fid)
                    if isinstance(_b,dict) and _b.get("url"):
                        self.send_response(302); self.send_header("Location",str(_b["url"]))
                        self.send_header("Content-Length","0"); self.end_headers(); return
                    if _b: _raw=base64.b64decode(_b); break''')

# 6) batas body foto 12MB
rep('''    def _read_body(self):
        te = (self.headers.get("Transfer-Encoding") or "").lower()''',
'''    def _read_body(self):
        # v197: multipart foto Youni bisa >2MB; batas umum 2MB
        # memotongnya -> posting gagal. Jalur foto 12MB.
        _lim=12000000 if any(k in (self.path or "") for k in ("uploadImage","/images")) else 2000000
        te = (self.headers.get("Transfer-Encoding") or "").lower()''')
rep("                if total > 2_000_000:","                if total > _lim:")
rep("        return self.rfile.read(min(length, 2_000_000))",
    "        return self.rfile.read(min(length, _lim))")

# 7) endpoint terima konfigurasi Supabase bertanda tangan deployKey
rep('''    if path_only in ("/admin/api/deploy","/admin/api/restart","/admin/api/rollback","/admin/api/log/clear"):''',
'''    if path_only in ("/admin/api/deploy","/admin/api/restart","/admin/api/rollback","/admin/api/log/clear","/admin/api/supabase-config"):''')
rep('''            if path_only=="/admin/api/log/clear":''',
'''            if path_only=="/admin/api/supabase-config":
                # v197: workflow GitHub mengirim URL+service key
                # Supabase dari secret, ditandatangani deployKey.
                # Kunci hanya ditulis vps-config.json, tidak dilog.
                _cfgj=json.loads(body.decode("utf-8") or "{}")
                _url=str(_cfgj.get("supabaseUrl") or "").rstrip("/")
                _key=str(_cfgj.get("supabaseServiceKey") or "")
                if not _url.startswith("https://") or len(_key)<40:
                    raise ValueError("supabaseUrl/serviceKey tidak valid")
                _vcfg={}
                try:
                    with open(os.path.join(BASE,"vps-config.json"),encoding="utf-8") as _f: _vcfg=json.load(_f) or {}
                except Exception: _vcfg={}
                _vcfg["supabaseUrl"]=_url; _vcfg["supabaseServiceKey"]=_key
                _vcfg["supabaseBucket"]=str(_cfgj.get("supabaseBucket") or "youni-photos")
                _tmp=os.path.join(BASE,"vps-config.json.tmp")
                with open(_tmp,"w",encoding="utf-8") as _f: json.dump(_vcfg,_f,indent=1)
                os.replace(_tmp,os.path.join(BASE,"vps-config.json"))
                globals()["SUPABASE_URL"]=_url; globals()["SUPABASE_KEY"]=_key
                globals()["SUPABASE_BUCKET"]=_vcfg["supabaseBucket"]
                log_block("supabase-v197","konfigurasi diterima url=%s bucket=%s key_len=%d"%(_url,_vcfg["supabaseBucket"],len(_key)))
                _ok=_supabase_sync_accounts()
                _send(200,json.dumps({"ok":True,"supabaseUrl":_url,"bucket":_vcfg["supabaseBucket"],"syncAkun":_ok}).encode(),"application/json"); return True
            if path_only=="/admin/api/log/clear":''')

# 8) thread sinkron + banner info
rep('''    catalog_prewarm_async()''',
'''    catalog_prewarm_async()
    threading.Thread(target=_supabase_sync_loop,daemon=True).start()  # v197
    print("Supabase: %s bucket=%s key=%s (foto Youni + tabel pkxd_accounts)"%(SUPABASE_URL,SUPABASE_BUCKET,"terpasang" if SUPABASE_KEY else "BELUM"),flush=True)''')

open(path,"w",encoding="utf-8").write(s)
print("patch v197 OK",len(s))
