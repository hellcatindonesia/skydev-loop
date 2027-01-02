#!/usr/bin/env python3
import io, sys
src, dst = sys.argv[1], sys.argv[2]
s = io.open(src, encoding='utf-8').read()

def rep(old, new, label):
    global s
    assert old in s, label
    s = s.replace(old, new, 1)

rep('SERVER_VERSION=305', 'SERVER_VERSION=306', 'version')

helpers = r'''
# --- v306 Builder listing/thumbnail ---
# Bukti live 2027-01-02: seed Portal system ikut list publik dan
# featured; TESTING (builder user pertama) featured=False; upload
# thumbnail client adalah multipart/form-data berisi JPEG, tetapi
# v302-v305 menyimpan seluruh body multipart sebagai gambar.
# v306: portal sistem tetap ada untuk alias teleporter/direct get,
# tetapi tidak tampil di list/search/tag/favorite publik; builder
# user aktif pertama otomatis unggulan sekali (panel tetap bisa
# mengubah sesudahnya); tag dinormalisasi ke bentuk yang dikirim
# client (game_type/roleplay); thumbnail multipart/raw/JSON
# diekstrak + divalidasi magic, diupload ke Supabase Storage
# bucket yang sama prefix ugc-thumbnails/, fallback lokal tetap
# disimpan agar gambar tetap tampil bila Supabase gagal.
def _ugc306_snake(v):
    _v=str(v or "").strip()
    _v=re.sub(r"([a-z0-9])([A-Z])",r"\1_\2",_v)
    _v=re.sub(r"[^A-Za-z0-9]+","_",_v).strip("_").lower()
    return _v

def _ugc306_tag_norm(t):
    if not isinstance(t,dict): return None
    _tt=_ugc306_snake(t.get("tagType") or "game_type") or "game_type"
    _ti=_ugc306_snake(t.get("tagId") or "")
    if not _ti: return None
    return {"tagType":_tt,"tagId":_ti}

def _ugc306_tags_norm(tags):
    _out=[]; _seen=set()
    for _t in (tags or []):
        _n=_ugc306_tag_norm(_t)
        if _n and (_n["tagType"],_n["tagId"]) not in _seen:
            _seen.add((_n["tagType"],_n["tagId"])); _out.append(_n)
    return _out

def _ugc306_image_info(raw):
    raw=bytes(raw or b"")
    if raw[:3]==b"\xff\xd8\xff": return "jpg","image/jpeg"
    if raw[:8]==b"\x89PNG\r\n\x1a\n": return "png","image/png"
    if raw[:4]==b"RIFF" and raw[8:12]==b"WEBP": return "webp","image/webp"
    if raw[:6] in (b"GIF87a",b"GIF89a"): return "gif","image/gif"
    return None

def _ugc306_extract_image(body,content_type=""):
    body=bytes(body or b"")
    if not body: return b""
    if _ugc306_image_info(body): return body
    # JSON {activityId,imageBytes,image} (imageBytes base64/list int)
    if body[:1]==b"{":
        try:
            _req=json.loads(body.decode("utf-8"))
            _img=_req.get("imageBytes") or _req.get("image") or ""
            if isinstance(_img,list):
                _raw=bytes(int(x)&255 for x in _img)
                if _ugc306_image_info(_raw): return _raw
            elif isinstance(_img,str) and _img:
                import base64 as _b64
                _raw=_b64.b64decode(_img)
                if _ugc306_image_info(_raw): return _raw
                return _ugc306_extract_image(_raw,"")
        except Exception:
            pass
    # multipart/form-data: ambil part bergambar pertama. Bentuk
    # client teramati: Content-Disposition: form-data;
    # filename="file" + application/octet-stream + JPEG.
    _ct=str(content_type or "")
    _m=re.search(r"boundary=(?:\"([^\"]+)\"|([^;\s]+))",_ct)
    _bounds=[]
    if _m: _bounds.append((_m.group(1) or _m.group(2)).encode())
    _first=re.match(rb"\s*--([^\r\n]+)",body)
    if _first: _bounds.append(_first.group(1).strip())
    for _b in _bounds:
        if not _b: continue
        for _part in body.split(b"--"+_b):
            _idx=_part.find(b"\r\n\r\n"); _sep=4
            if _idx<0:
                _idx=_part.find(b"\n\n"); _sep=2
            if _idx<0: continue
            _data=_part[_idx+_sep:]
            if _data.endswith(b"\r\n"): _data=_data[:-2]
            elif _data.endswith(b"\n"): _data=_data[:-1]
            if _ugc306_image_info(_data): return _data
            # toleransi header part tidak lengkap: cari magic gambar
            for _magic in (b"\xff\xd8\xff",b"\x89PNG\r\n\x1a\n",b"RIFF"):
                _pos=_data.find(_magic)
                if _pos>=0 and _ugc306_image_info(_data[_pos:]):
                    return _data[_pos:]
    return b""

def _ugc306_thumb_raw(rec):
    _b64=str((rec or {}).get("thumbnailB64") or "")
    if not _b64: return b"",False
    import base64 as _b64m
    try: _raw=_b64m.b64decode(_b64)
    except Exception: return b"",False
    if _ugc306_image_info(_raw): return _raw,False
    _img=_ugc306_extract_image(_raw,"")
    return _img,bool(_img)

def _ugc306_heal_record(rec):
    if not isinstance(rec,dict): return False
    _changed=False
    _tags=_ugc306_tags_norm(rec.get("tags") or [])
    if _tags!=(rec.get("tags") or []):
        rec["tags"]=_tags; _changed=True
    if rec.get("system") and rec.get("featured"):
        rec["featured"]=False; _changed=True
    _raw,_healed=_ugc306_thumb_raw(rec)
    if _healed:
        import base64 as _b64m
        rec["thumbnailB64"]=_b64m.b64encode(_raw).decode()
        rec["thumbnailSupabaseUrl"]=""; rec["thumbnailSupabasePath"]=""
        if "/v1/thumbnails/" in str(rec.get("thumbnailUrl") or ""):
            rec["thumbnailUrl"]=""
        _changed=True
    return _changed

def _ugc306_supabase_upload(aid,raw):
    _info=_ugc306_image_info(raw)
    if not SUPABASE_KEY or not _info or not aid: return None
    _ext,_ctype=_info
    _obj="ugc-thumbnails/%s.%s"%(aid,_ext)
    _req=urllib.request.Request(
        "%s/storage/v1/object/%s/%s"%(SUPABASE_URL,SUPABASE_BUCKET,_obj),
        data=raw,method="POST",headers={
            "apikey":SUPABASE_KEY,"Authorization":"Bearer "+SUPABASE_KEY,
            "Content-Type":_ctype,"x-upsert":"true"})
    try:
        with urllib.request.urlopen(_req,timeout=30) as _r: _r.read()
        _url="%s/storage/v1/object/public/%s/%s"%(SUPABASE_URL,SUPABASE_BUCKET,_obj)
        log_block("ugc-v306","thumbnail supabase OK id=%s byte=%d path=%s"%(
            str(aid)[:8],len(raw),_obj))
        return {"url":_url,"path":_obj,"bytes":len(raw)}
    except Exception as e:
        log_block("ugc-v306","thumbnail supabase GAGAL id=%s byte=%d err=%r"%(
            str(aid)[:8],len(raw),e))
        return None

_UGC306_MIGRATING=set()
def _ugc306_migrate_thumbnails():
    # Heal + migrasi thumbnail lama ke Supabase di background;
    # tidak menahan state lock saat network. Fallback lokal tetap.
    time.sleep(2)
    try:
        with _state_lock:
            _st=load_state(); _u=_ugc302_store(_st)
            _jobs=[]
            for _rec in list(_u["activities"].values()):
                if _rec.get("deleted") or _rec.get("system"): continue
                if _rec.get("thumbnailSupabaseUrl"): continue
                _raw,_healed=_ugc306_thumb_raw(_rec)
                if _raw: _jobs.append((str(_rec.get("id") or ""),_raw))
            save_state(_st)  # persist heal multipart/featured/tag
        for _aid,_raw in _jobs:
            if _aid in _UGC306_MIGRATING: continue
            _UGC306_MIGRATING.add(_aid)
            try:
                _up=_ugc306_supabase_upload(_aid,_raw)
                if not _up: continue
                with _state_lock:
                    _st=load_state(); _u=_ugc302_store(_st)
                    _rec=_u["activities"].get(_aid)
                    if _rec and not _rec.get("deleted"):
                        _cur,_h=_ugc306_thumb_raw(_rec)
                        if _cur==_raw:
                            _rec["thumbnailSupabaseUrl"]=_up["url"]
                            _rec["thumbnailSupabasePath"]=_up["path"]
                            _rec["thumbnailUrl"]=_up["url"]
                            _rec["updatedAt"]=int(time.time())
                            save_state(_st)
            finally:
                _UGC306_MIGRATING.discard(_aid)
    except Exception as e:
        log_block("ugc-v306","migrasi thumbnail GAGAL err=%r"%(e,))

def _ugc306_migrate_async():
    threading.Thread(target=_ugc306_migrate_thumbnails,daemon=True).start()

'''
rep('\ndef _ugc302_store(st):', '\n'+helpers+'def _ugc302_store(st):', 'helpers')

# seed portal tidak featured
rep('"featured":True,"portalSlot":_slot,"system":True,',
    '"featured":False,"portalSlot":_slot,"system":True,', 'seed featured')

# heal di store + auto-featured builder user pertama sekali
rep('''        _u["seededPortal"]=True
    return _u''',
'''        _u["seededPortal"]=True
    for _rec306 in list(_u["activities"].values()):
        _ugc306_heal_record(_rec306)
    if not _u.get("featuredAutoV306"):
        _cand306=[r for r in _u["activities"].values()
                  if not r.get("deleted") and not r.get("system")
                  and r.get("status")=="ACTIVE"]
        if _cand306:
            if not any(r.get("featured") for r in _cand306):
                _cand306.sort(key=lambda r:(int(r.get("publishedAt",0) or 0),
                                            int(r.get("createdAt",0) or 0)))
                _cand306[0]["featured"]=True
                log_block("ugc-v306","builder user pertama unggulan id=%s nama=%r"%(
                    str(_cand306[0].get("id"))[:8],_cand306[0].get("name")))
            _u["featuredAutoV306"]=True
    return _u''', 'store heal')

# thumbnail URL: Supabase dulu, lokal cache-bust stabil
rep('''def _ugc302_thumb_url(rec):
    if rec.get("thumbnailB64"):
        return "http://%s:%d/v1/thumbnails/%s.jpg"%(PUBLIC_HOST,HTTP_PORT,rec.get("id"))
    return str(rec.get("thumbnailUrl") or "")''',
'''def _ugc302_thumb_url(rec):
    if rec.get("thumbnailSupabaseUrl"):
        return str(rec.get("thumbnailSupabaseUrl"))
    _url=str(rec.get("thumbnailUrl") or "")
    if _url.startswith("http://") or _url.startswith("https://"):
        if "/v1/thumbnails/" not in _url: return _url
    if rec.get("thumbnailB64"):
        _ver=hashlib.sha256(str(rec.get("thumbnailB64")).encode()).hexdigest()[:12]
        return "http://%s:%d/v1/thumbnails/%s.jpg?v=%s"%(
            PUBLIC_HOST,HTTP_PORT,rec.get("id"),_ver)
    return _url''', 'thumb url')

# metadata tags ternormalisasi + featured system selalu False
rep('''            "tags":[{"tagType":t.get("tagType") or "GameType","tagId":t.get("tagId") or ""}
                    for t in (rec.get("tags") or []) if isinstance(t,dict)],''',
'''            "tags":_ugc306_tags_norm(rec.get("tags") or []),''', 'metadata tags')
rep('"protocolVersion":"0.2.94","isFeatured":bool(rec.get("featured")),',
    '"protocolVersion":"0.2.94","isFeatured":bool(rec.get("featured")) and not rec.get("system"),',
    'metadata featured')

# parse tags ternormalisasi
rep('''        if _ti: _tags.append({"tagType":_tt or "GameType","tagId":_ti})
    return _tags''',
'''        if _ti:
            _n=_ugc306_tag_norm({"tagType":_tt or "game_type","tagId":_ti})
            if _n: _tags.append(_n)
    return _ugc306_tags_norm(_tags)''', 'parse tags')

# publish: bila belum ada builder user unggulan, yang publish jadi unggulan
rep('''            _rec["status"]="ACTIVE"; _rec["publishedAt"]=_now
            _rec["updatedAt"]=_now''',
'''            if not any((not _o.get("deleted")) and (not _o.get("system"))
                       and _o.get("status")=="ACTIVE" and _o.get("featured")
                       for _o in _acts.values()):
                _rec["featured"]=True; _u["featuredAutoV306"]=True
            _rec["status"]="ACTIVE"; _rec["publishedAt"]=_now
            _rec["updatedAt"]=_now''', 'publish featured')

# public active/search/tag/favorite: system disembunyikan
rep('''            _rows=[r for r in _acts.values() if not r.get("deleted")
                   and r.get("status")=="ACTIVE"]''',
'''            _rows=[r for r in _acts.values() if not r.get("deleted")
                   and not r.get("system") and r.get("status")=="ACTIVE"]''',
    'active exclude system')
rep('''            for _r in _acts.values():
                if _r.get("deleted"): continue''',
'''            for _r in _acts.values():
                if _r.get("deleted") or _r.get("system"): continue''',
    'searchByUser exclude system')
rep('''            return _pub_list([r for r in _active()
                              if any(str(t.get("tagId") or "").lower()==_tag.lower()
                                     for t in (r.get("tags") or []) if isinstance(t,dict))][:100])''',
'''            _tag306=_ugc306_snake(_tag)
            return _pub_list([r for r in _active()
                              if any(_ugc306_snake(t.get("tagId") or "")==_tag306
                                     for t in (r.get("tags") or []) if isinstance(t,dict))][:100])''',
    'tag route norm')
rep('''            if _p=="/activities/favorites" and method=="GET":
                return {"activitiesIds":_fav}
            return _pub_list([_acts[i] for i in _fav
                              if i in _acts and not _acts[i].get("deleted")
                              and _acts[i].get("status")=="ACTIVE"])''',
'''            _fav=[i for i in _fav if i in _acts and not _acts[i].get("deleted")
                  and not _acts[i].get("system")]
            if _p=="/activities/favorites" and method=="GET":
                return {"activitiesIds":_fav}
            return _pub_list([_acts[i] for i in _fav
                              if _acts[i].get("status")=="ACTIVE"])''',
    'favorites exclude system')
rep('''            return {"activitiesIds":list((_acc or {}).get("favoriteActivities302") or [])}''',
'''            return {"activitiesIds":[i for i in list((_acc or {}).get("favoriteActivities302") or [])
                                     if i in _acts and not _acts[i].get("deleted")
                                     and not _acts[i].get("system")]}''',
    'favorite ids exclude system')
rep('''            if not _rec or _rec.get("deleted"):
                return 404,{"error":"ACTIVITY_NOT_FOUND"}
            _fav=list((_acc or {}).get("favoriteActivities302") or [])''',
'''            if not _rec or _rec.get("deleted") or _rec.get("system"):
                return 404,{"error":"ACTIVITY_NOT_FOUND"}
            _fav=list((_acc or {}).get("favoriteActivities302") or [])''',
    'favorite add exclude system')

# panel: portal sistem tidak bisa featured; aktivasi builder pertama auto unggulan
rep('''        elif _action=="ugc_featured":
            _rec["featured"]=bool(obj.get("featured"))''',
'''        elif _action=="ugc_featured":
            if _rec.get("system"):
                return 400,{"ok":False,"error":"Portal sistem tidak tampil publik dan tidak bisa unggulan"}
            _rec["featured"]=bool(obj.get("featured"))
            _u["featuredAutoV306"]=True''', 'panel featured')
rep('''            if _want=="ACTIVE" and not _rec.get("publicationId"):
                _rec["publicationId"]=str(uuid.uuid4())
                _rec["publishedAt"]=int(time.time())''',
'''            if _want=="ACTIVE" and not _rec.get("publicationId"):
                _rec["publicationId"]=str(uuid.uuid4())
                _rec["publishedAt"]=int(time.time())
            if _want=="ACTIVE" and not _rec.get("system") and not any(
                    (not _o.get("deleted")) and (not _o.get("system"))
                    and _o.get("status")=="ACTIVE" and _o.get("featured")
                    for _o in _acts.values()):
                _rec["featured"]=True; _u["featuredAutoV306"]=True''',
    'panel activate featured')

# ganti handler thumbnail utuh
start = s.index('def _ugc302_thumb_handle(handler,path_only,body):')
end = s.index('\ndef _ugc302_admin_summary():', start)
new_handler = r'''def _ugc302_thumb_handle(handler,path_only,body):
    if re.match(r"^/(?:v1/)?thumbnails/?$",path_only or "") and handler.command in ("POST","PUT"):
        try:
            _req=json.loads((body or b"").decode("utf-8") or "{}")
        except Exception:
            _req={}
        _aid=str(_req.get("activityId") or _req.get("id") or "")
        _raw=_ugc306_extract_image(body,handler.headers.get("Content-Type") or "")
        if _aid and _raw:
            return _ugc302_thumb_handle(handler,"/v1/thumbnails/"+_aid,_raw)
        _payload=b'{"error":"THUMBNAIL_INVALID"}'
        handler.send_response(400); handler.send_header("Content-Type","application/json")
        handler.send_header("Content-Length",str(len(_payload))); handler.end_headers()
        handler.wfile.write(_payload); return True
    _m=re.match(r"^/(?:v1/)?(?:thumbnails|drafts|publications)/([A-Za-z0-9_-]+)(?:\.jpg)?$",path_only or "")
    if not _m:
        _m=re.match(r"^/(?:v1/)?publications/[A-Za-z0-9_-]+/([A-Za-z0-9_-]+)(?:\.jpg)?$",path_only or "")
    if not _m: return False
    _aid=_m.group(1)
    _bearer=""
    _auth=str(handler.headers.get("Authorization") or "")
    if _auth.lower().startswith("bearer "): _bearer=_auth[7:]
    _uid=_jwt_uid(_bearer)
    if handler.command in ("POST","PUT"):
        _raw=_ugc306_extract_image(body,handler.headers.get("Content-Type") or "")
        with _state_lock:
            _st=load_state(); _rec=_ugc302_resolve(_st,_aid)
            _allowed=bool(_rec and not _rec.get("deleted") and not _rec.get("system")
                          and (str(_rec.get("ownerId") or "")==str(_uid)
                               or int((account_by_uid(_uid) or {}).get("role",0) or 0)==2))
            _real_id=str((_rec or {}).get("id") or _aid)
        if not _allowed:
            _payload=b'{"error":"FORBIDDEN"}'; _status=403
        elif not _raw or len(_raw)>2*1024*1024:
            _payload=b'{"error":"THUMBNAIL_INVALID"}'; _status=400
        else:
            _up=_ugc306_supabase_upload(_real_id,_raw)
            import base64 as _b64
            with _state_lock:
                _st=load_state(); _rec=_ugc302_resolve(_st,_aid)
                if not _rec or _rec.get("deleted"):
                    _payload=b'{"error":"ACTIVITY_NOT_FOUND"}'; _status=404
                else:
                    _rec["thumbnailB64"]=_b64.b64encode(_raw).decode()
                    if _up:
                        _rec["thumbnailSupabaseUrl"]=_up["url"]
                        _rec["thumbnailSupabasePath"]=_up["path"]
                        _rec["thumbnailUrl"]=_up["url"]
                    else:
                        _rec["thumbnailSupabaseUrl"]=""
                        _rec["thumbnailSupabasePath"]=""
                        _rec["thumbnailUrl"]=""
                    _rec["updatedAt"]=int(time.time()); save_state(_st)
                    _payload=json.dumps({"ok":True,"thumbnail":_ugc302_thumb_url(_rec)}).encode()
                    _status=200
                    log_block("ugc-v306","thumbnail upload id=%s body=%d gambar=%d tipe=%s supabase=%s"%(
                        _aid[:8],len(body or b""),len(_raw),
                        _ugc306_image_info(_raw)[1],bool(_up)))
        handler.send_response(_status)
        handler.send_header("Content-Type","application/json")
        handler.send_header("Content-Length",str(len(_payload)))
        handler.end_headers(); handler.wfile.write(_payload); return True
    with _state_lock:
        _st=load_state(); _rec=_ugc302_resolve(_st,_aid)
        _raw=None; _ext_url=""
        if _rec:
            _raw,_healed=_ugc306_thumb_raw(_rec)
            if _healed:
                import base64 as _b64
                _rec["thumbnailB64"]=_b64.b64encode(_raw).decode()
                _rec["thumbnailSupabaseUrl"]=""; _rec["thumbnailSupabasePath"]=""
                if "/v1/thumbnails/" in str(_rec.get("thumbnailUrl") or ""):
                    _rec["thumbnailUrl"]=""
                save_state(_st); _ugc306_migrate_async()
            _ext_url=str(_rec.get("thumbnailSupabaseUrl") or _rec.get("thumbnailUrl") or "")
    if not _raw and (_ext_url.startswith("https://") or _ext_url.startswith("http://")) \
            and "/v1/thumbnails/" not in _ext_url:
        handler.send_response(302); handler.send_header("Location",_ext_url)
        handler.send_header("Content-Length","0"); handler.end_headers(); return True
    if not _raw:
        _raw=bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000a49444154789c6360000000020001e221bc330000000049454e44ae426082")
        _ct="image/png"
    else:
        _ct=_ugc306_image_info(_raw)[1]
    handler.send_response(200); handler.send_header("Content-Type",_ct)
    handler.send_header("Cache-Control","no-cache")
    handler.send_header("Content-Length",str(len(_raw))); handler.end_headers()
    if handler.command!="HEAD": handler.wfile.write(_raw)
    return True
'''
s = s[:start] + new_handler + s[end:]

# migrasi thumbnail lama saat startup
rep('''    threading.Thread(target=_supabase_sync_loop,daemon=True).start()  # v197''',
'''    threading.Thread(target=_supabase_sync_loop,daemon=True).start()  # v197
    _ugc306_migrate_async()  # v306 heal+migrasi thumbnail Builder''',
    'startup migrate')

io.open(dst, 'w', encoding='utf-8').write(s)
print('patched', len(s))
