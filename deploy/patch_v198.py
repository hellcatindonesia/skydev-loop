#!/usr/bin/env python3
"""Patch v197 -> v198: foto Youni lebih kecil + batas 5 posting
sehari + reset streak/kalender jam 07:00 WIB (Bartes 2026-12-30).

1. Foto Youni di-convert sebelum upload Supabase: sisi terpanjang
   maks 1280px, JPEG kualitas 80 turun bertahap sampai target
   <=350KB (68/62/55 + 1024/800px). Pillow dipakai bila ada;
   bila VPS belum punya, bootstrap pip install sekali ke
   BASE/.pylibs di thread background (tidak memblokir login).
   Supabase image transformation TIDAK aktif di tenant Bartes
   (terbukti 403 FeatureNotEnabled 2026-12-30), jadi convert
   wajib di server. Gagal convert = foto asli tetap di-upload.
2. Batas posting Youni fitur asli: maks 5 post per akun per
   periode reset 07:00 WIB, counter persisten youniPostCount
   (hapus post tidak mengembalikan jatah), post ke-6 ditolak
   status!=0 + pesan Indonesia.
3. Daily streak + kalender harian reset 07:00 WIB: periode
   harian mulai 07:00 WIB (=00:00 UTC, pola daily box v129
   yang sudah terbukti). Streak lastClaim = tanggal periode,
   kalender kartu berikutnya terbuka pada reset 07:00 WIB
   berikutnya, bukan 86400 detik dari jam klaim.
4. Save foto ke gallery dilengkapi: unduh foto postingan
   /api/v1/images/file/<id> disajikan 200 langsung (proxy
   Supabase, bukan 302), Content-Type sesuai magic JPEG/PNG/
   WebP (lama selalu PNG), Content-Disposition nama .jpg.
   Tombol save-nya sendiri NativeGallery lokal client
   (PhotoEditor SaveImageToDirectory, dump 1.95.0).
"""
import sys
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:100],n,wajib)
    s=s.replace(old,new)

rep("SERVER_VERSION=197","SERVER_VERSION=198")
s=s.replace("pkxd-server-v197","pkxd-server-v198")
rep("=== PK XD server v197 BESAR","=== PK XD server v198 BESAR")

# --- helper periode reset + convert foto, sebelum _supabase_upload ---
rep('''def _supabase_upload(uid,fid,raw):''',
'''# --- v198 periode reset harian 07:00 WIB = 00:00 UTC ---
def _v198_period_start(now=None):
    now=int(time.time()) if now is None else int(now)
    return (now//86400)*86400
def _v198_next_reset(now=None):
    return _v198_period_start(now)+86400
def _v198_period_key(now=None):
    return time.strftime("%Y-%m-%d",time.gmtime(_v198_period_start(now)))
def _v198_period_date(now=None):
    import datetime as _dt
    return _dt.date.fromisoformat(_v198_period_key(now))
# --- v198 convert foto Youni lebih kecil (Pillow) ---
_PIL_OK=[None]
def _v198_pil():
    if _PIL_OK[0] is not None: return _PIL_OK[0] or None
    try:
        from PIL import Image
        _PIL_OK[0]=Image; return Image
    except Exception: pass
    try:
        _libs=os.path.join(BASE,".pylibs")
        if _libs not in sys.path: sys.path.insert(0,_libs)
        from PIL import Image
        _PIL_OK[0]=Image; return Image
    except Exception:
        _PIL_OK[0]=False; return None
def _v198_ensure_pillow():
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
        log_block("foto-v198","bootstrap Pillow gagal err=%r, foto asli tetap di-upload"%e)
def _v198_convert_photo(raw):
    """Balik (bytes, info). Maks 1280px JPEG target <=350KB."""
    _orig=len(raw or b"")
    if not _orig: return raw,{"converted":False,"origBytes":0}
    Image=_v198_pil()
    if Image is None:
        return raw,{"converted":False,"origBytes":_orig,"reason":"pillow-belum-siap"}
    try:
        import io
        from PIL import ImageOps
        _im=Image.open(io.BytesIO(raw)); _im.load()
        _im=ImageOps.exif_transpose(_im); _w,_h=_im.size
        if _im.mode in ("RGBA","LA","P"):
            _bg=Image.new("RGB",_im.size,(255,255,255))
            _rgba=_im.convert("RGBA"); _bg.paste(_rgba,mask=_rgba.split()[-1]); _im=_bg
        elif _im.mode!="RGB": _im=_im.convert("RGB")
        _out=b""; _q=80; _tw,_th=_w,_h
        for _maxdim,_q in ((1280,80),(1280,68),(1024,62),(800,55)):
            _t=_im.copy(); _t.thumbnail((_maxdim,_maxdim),Image.LANCZOS)
            _buf=io.BytesIO(); _t.save(_buf,"JPEG",quality=_q,optimize=True,progressive=True)
            _out=_buf.getvalue(); _tw,_th=_t.size
            if len(_out)<=350000: break
        if len(_out)>=_orig and _orig<=350000 and max(_w,_h)<=1280:
            return raw,{"converted":False,"origBytes":_orig,"width":_w,"height":_h,
                        "reason":"sudah-kecil"}
        return _out,{"converted":True,"origBytes":_orig,"bytes":len(_out),
                     "width":_tw,"height":_th,"quality":_q}
    except Exception as e:
        return raw,{"converted":False,"origBytes":_orig,"reason":"convert-gagal:%r"%e}
def _supabase_upload(uid,fid,raw):''')

# --- upload foto: convert dulu, log ukuran asal->hasil ---
rep('''            # v197: v<=196 memotong foto di 1,5MB -> JPEG rusak,
            # posting gagal. Sekarang utuh maks 10MB ke Supabase.
            if len(_raw)>10000000: _raw=_raw[:10000000]
            _meta=_supabase_upload(_uid,_fid,_raw)
            _imgs[_fid]=_meta if _meta else base64.b64encode(_raw).decode()
            update_account(_uid,youniImages=_imgs)
            log_block("youni-v197","image upload uid=%s bytes=%d fileId=%s supabase=%s"%(_uid[:8],len(_raw),_fid[:8],bool(_meta)))''',
'''            # v197: v<=196 memotong foto di 1,5MB -> JPEG rusak,
            # posting gagal. Sekarang utuh maks 10MB ke Supabase.
            if len(_raw)>10000000: _raw=_raw[:10000000]
            # v198: convert lebih kecil dulu (maks1280px target
            # <=350KB) agar bucket Supabase hemat; gagal=asli.
            _raw,_conv=_v198_convert_photo(_raw)
            _meta=_supabase_upload(_uid,_fid,_raw)
            if _meta: _meta.update({k:v for k,v in _conv.items() if k!="reason"})
            _imgs[_fid]=_meta if _meta else base64.b64encode(_raw).decode()
            update_account(_uid,youniImages=_imgs)
            log_block("youni-v198","image upload uid=%s bytes=%d->%d convert=%s %sx%s q=%s supabase=%s fileId=%s"%(_uid[:8],_conv.get("origBytes",len(_raw)),len(_raw),_conv.get("converted"),_conv.get("width","-"),_conv.get("height","-"),_conv.get("quality","-"),bool(_meta),_fid[:8]))''')

# --- batas posting Youni 5x per periode reset 07:00 WIB ---
rep('''            if _uid and (req.get("imageId") or req.get("fileId") or req.get("imageUrl") or req.get("image") or req.get("caption") is not None or not _rest):
                _me=account_by_uid(_uid) or {}; _mine=list(_me.get("youniPosts") or [])''',
'''            if _uid and (req.get("imageId") or req.get("fileId") or req.get("imageUrl") or req.get("image") or req.get("caption") is not None or not _rest):
                _me=account_by_uid(_uid) or {}; _mine=list(_me.get("youniPosts") or [])
                # v198 batas asli Youni: maks 5 posting per akun
                # per periode reset 07:00 WIB; counter persisten,
                # hapus post tidak mengembalikan jatah hari itu.
                _now=int(time.time()); _period=_v198_period_key(_now)
                _cnt=dict(_me.get("youniPostCount") or {})
                if _cnt.get("period")!=_period:
                    _start_ms=_v198_period_start(_now)*1000
                    _cnt={"period":_period,"count":sum(1 for _p in _mine
                          if int(_p.get("createdAt",0) or 0)>=_start_ms)}
                if int(_cnt.get("count",0) or 0)>=5:
                    log_block("youni-v198","posting DITOLAK batas 5/hari uid=%s periode=%s reset=%s"%(_uid[:8],_period,time.strftime("%Y-%m-%d %H:%M WIB",time.gmtime(_v198_next_reset(_now)+7*3600))))
                    return {"status":1,"postId":"","statusMessage":"Batas posting Youni hari ini sudah 5 kali. Coba lagi besok setelah jam 07.00 WIB."}''')
rep('''                _mine.append(_post); update_account(_uid,youniPosts=_mine)
                log_block("youni-v129","post baru uid=%s postId=%s tags=%d"%(_uid[:8],_post["id"][:8],len(_post["taggedUserIds"])))''',
'''                _mine.append(_post); _cnt["count"]=int(_cnt.get("count",0) or 0)+1
                update_account(_uid,youniPosts=_mine,youniPostCount=_cnt)
                log_block("youni-v198","post baru uid=%s postId=%s tags=%d posting_ke=%d/5 periode=%s"%(_uid[:8],_post["id"][:8],len(_post["taggedUserIds"]),_cnt["count"],_period))''')

# --- streak status: periode reset 07:00 WIB ---
rep('''    import datetime as _dt
    st=dict(acc.get("dailyStreak") or {})
    _tzs=str(acc.get("timezone") or "GMT+07:00")
    _m=re.search(r"GMT([+-])(\\d{1,2})(?::(\\d{2}))?",_tzs)
    _off=(int(_m.group(2))*60+int(_m.group(3) or 0))*(1 if _m and _m.group(1)=="+" else -1) if _m else 420
    _today=(_dt.datetime.now(_dt.timezone.utc)+_dt.timedelta(minutes=_off)).date()
    _last=st.get("lastClaim") or ""; _count=int(st.get("count",0) or 0); _freeze=int(st.get("freezeDays",0) or 0)
    try: _last_d=_dt.date.fromisoformat(_last) if _last else None
    except Exception: _last_d=None
    _gap=(_today-_last_d).days if _last_d else None
    _collected=(_gap==0); _lost=bool(_count and _gap is not None and _gap>1)''',
'''    import datetime as _dt
    st=dict(acc.get("dailyStreak") or {})
    _today=_v198_period_date()  # v198 reset 07:00 WIB
    _last=st.get("lastClaim") or ""; _count=int(st.get("count",0) or 0); _freeze=int(st.get("freezeDays",0) or 0)
    try: _last_d=_dt.date.fromisoformat(_last) if _last else None
    except Exception: _last_d=None
    _gap=(_today-_last_d).days if _last_d else None
    # gap<0: lastClaim lama tanggal lokal sebelum jam07:00, anggap
    # sudah klaim periode ini agar tidak dobel saat migrasi v198.
    _collected=(_gap is not None and _gap<=0); _lost=bool(_count and _gap is not None and _gap>1)''')

# --- streak handler: periode reset 07:00 WIB ---
rep('''        import datetime as _dt
        acc=current_account(); st=dict(acc.get("dailyStreak") or {})
        _tzs=str(acc.get("timezone") or "GMT+07:00")
        _m=re.search(r"GMT([+-])(\\d{1,2})(?::(\\d{2}))?",_tzs)
        _off=(int(_m.group(2))*60+int(_m.group(3) or 0))*(1 if _m and _m.group(1)=="+" else -1) if _m else 420
        _today=(_dt.datetime.now(_dt.timezone.utc)+_dt.timedelta(minutes=_off)).date()
        _last=st.get("lastClaim") or ""; _count=int(st.get("count",0) or 0); _freeze=int(st.get("freezeDays",0) or 0)
        try: _last_d=_dt.date.fromisoformat(_last) if _last else None
        except Exception: _last_d=None
        _gap=(_today-_last_d).days if _last_d else None
        _collected=(_gap==0); _lost=bool(_count and _gap is not None and _gap>1)''',
'''        import datetime as _dt
        acc=current_account(); st=dict(acc.get("dailyStreak") or {})
        _tzs="Asia/Jakarta reset07:00WIB"  # v198
        _today=_v198_period_date()
        _last=st.get("lastClaim") or ""; _count=int(st.get("count",0) or 0); _freeze=int(st.get("freezeDays",0) or 0)
        try: _last_d=_dt.date.fromisoformat(_last) if _last else None
        except Exception: _last_d=None
        _gap=(_today-_last_d).days if _last_d else None
        _collected=(_gap is not None and _gap<=0); _lost=bool(_count and _gap is not None and _gap>1)''')

# --- kalender: kartu berikutnya terbuka reset 07:00 WIB ---
rep('''    nxt=last+86400 if last else 0
    return nxt if nxt>now else 0''',
'''    # v198: bukan 86400dtk dari jam klaim; kartu berikutnya
    # terbuka pada reset 07:00 WIB sesudah periode klaim.
    if not last or claimed>=7: return 0
    if _v198_period_start(last)==_v198_period_start(now):
        return _v198_next_reset(now)
    return 0''')
rep('''    if cooldown and st["lastClaimAt"] and int(time.time())<st["lastClaimAt"]+int(cooldown):
        return False,"cooldown",{},{},b"",[],gid''',
'''    _last_claim=int(st["lastClaimAt"] or 0)
    if _last_claim>100000000000: _last_claim//=1000
    if cooldown and _last_claim and (
            _v198_period_start(_last_claim)==_v198_period_start()
            if store==V138_CAL_STORE else int(time.time())<_last_claim+int(cooldown)):
        return False,"cooldown",{},{},b"",[],gid''')

# --- health + resource: penanda Pillow, bootstrap saat start ---
rep('''            _status=200; payload = json.dumps({"ok":True,"server":"pkxd-server-v198","version":SERVER_VERSION,"deployEnabled":len(DEPLOY_KEY)>=32},separators=(",",":")).encode()''',
'''            _status=200; payload = json.dumps({"ok":True,"server":"pkxd-server-v198","version":SERVER_VERSION,"deployEnabled":len(DEPLOY_KEY)>=32,"pillow":bool(_v198_pil())},separators=(",",":")).encode()''')
rep('''    threading.Thread(target=_supabase_sync_loop,daemon=True).start()  # v197''',
'''    threading.Thread(target=_supabase_sync_loop,daemon=True).start()  # v197
    threading.Thread(target=_v198_ensure_pillow,daemon=True).start()  # v198''')

# --- save foto ke gallery: unduh foto postingan harus JPEG asli ---
rep('''        if path_only.startswith("/api/v1/images/file/"):
            _fid=path_only.rsplit("/",1)[-1]; _raw=None
            try:
                _st=load_state()
                for _a in (_st.get("accounts") or {}).values():
                    _b=(_a.get("youniImages") or {}).get(_fid)
                    if isinstance(_b,dict) and _b.get("url"):
                        self.send_response(302); self.send_header("Location",str(_b["url"]))
                        self.send_header("Content-Length","0"); self.end_headers(); return
                    if _b: _raw=base64.b64decode(_b); break
            except Exception: _raw=None
            payload=_raw or bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000a49444154789c6360000000020001e221bc330000000049454e44ae426082")
            try:
                self.send_response(200); self.send_header("Content-Type","image/png")
                self.send_header("Content-Length",str(len(payload))); self.end_headers()
                if self.command!="HEAD": self.wfile.write(payload)
            except Exception as e: print("youni image error:",e,flush=True)
            return''',
'''        if path_only.startswith("/api/v1/images/file/"):
            # v198 save foto ke gallery: client (NativeGallery)
            # menyimpan texture/bytes foto; sajian lama selalu
            # Content-Type image/png walau JPEG + redirect 302
            # Supabase -> decode/save bisa gagal. Sekarang bytes
            # disajikan langsung 200, tipe sesuai magic, nama
            # file .jpg/.png + disposition attachment.
            _fid=path_only.rsplit("/",1)[-1]; _raw=None; _url=None
            try:
                _st=load_state()
                for _a in (_st.get("accounts") or {}).values():
                    _b=(_a.get("youniImages") or {}).get(_fid)
                    if isinstance(_b,dict) and _b.get("url"): _url=str(_b["url"]); break
                    if _b: _raw=base64.b64decode(_b); break
            except Exception: _raw=None
            if _raw is None and _url:
                try:
                    with urllib.request.urlopen(_url,timeout=15) as _r: _raw=_r.read()
                except Exception as e:
                    log_block("gallery-v198","proxy foto Supabase gagal fid=%s err=%r, redirect"%(_fid[:8],e))
                    self.send_response(302); self.send_header("Location",_url)
                    self.send_header("Content-Length","0"); self.end_headers(); return
            payload=_raw or bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000a49444154789c6360000000020001e221bc330000000049454e44ae426082")
            if payload[:3]==b"\\xff\\xd8\\xff": _ct,_ext="image/jpeg","jpg"
            elif payload[:4]==b"RIFF" and payload[8:12]==b"WEBP": _ct,_ext="image/webp","webp"
            else: _ct,_ext="image/png","png"
            log_block("gallery-v198","unduh foto fid=%s bytes=%d type=%s sumber=%s"%(_fid[:8],len(payload),_ct,"supabase" if _url else "lokal"))
            try:
                self.send_response(200); self.send_header("Content-Type",_ct)
                self.send_header("Content-Disposition","attachment; filename=pkxd-%s.%s"%(_fid[:8],_ext))
                self.send_header("Cache-Control","public, max-age=86400, immutable")
                self.send_header("Content-Length",str(len(payload))); self.end_headers()
                if self.command!="HEAD": self.wfile.write(payload)
            except Exception as e: print("youni image error:",e,flush=True)
            return''')

open(path,"w",encoding="utf-8").write(s)
print("patch v198 OK",len(s))
