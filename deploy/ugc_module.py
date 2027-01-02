# --- v302 BUILDER / UGC LENGKAP ---
# Wire terbukti dump 1.95.0 + probe asli lama (ugc_fetch_diag,
# ugc_drafts_diag, ugc_copy_diag, ugc_edit_diag):
# RoomEvent activityDraft/create|edit|editName|editTags|publish|
# get|list (payload protobuf mentah, respons create-activity-draft
# dst, error = nama sukses + "-error" f1 ActivityDraftErrorType),
# activity/get payload kosong/GetActivity{f1 ActivityId} ->
# get-activity GetActivityResponse{f1 Data ActivityData}.
# ActivityData f1 OwnerId f2 ActivityId f3 PublicationId f4 Type
# (terrain item id) f5 Items f6 Rooms; ActivityItem f1 Id
# f2 Position f3 Rotation f4 ColorId f5 EquippedItems;
# ActivityRoom f1 Floor f2 Walls; ActivityDraftMetadata f1 Id
# f2 Name f3 ThumbnailUrl f4 ActivityType f5 Tags;
# ActivityTag f1 TagType string f2 TagId string (dump.cs).
# HTTP metadata (gam-metadata-api /v1/): activities/searchByUser
# {userNickname,includeUnlistable}, searchByName, activities/{id},
# activities/favorites[/{id}], activity-listing/main|favorite|
# tags/{tag}; ActivityMetadata JSON id/userId/userNickname/type/
# name/tags/thumbnail/ccu/protocolVersion/isFeatured/status.
# Nilai mini terlabel (belum capture): batas draft/akun, item,
# room, nama maks, syarat terrain/item/thumbnail publish bisa
# diatur panel (default longgar agar alur privat jalan), portal
# memakai ID config asli sebagai alias lokal karena config
# teleporter bertanda tangan RSA tidak bisa ditandatangani ulang.
_UGC302_PORTAL_IDS=[
    ("central","d7c7a3a7-0f00-4bed-ae3b-f3e280ede703"),
    ("portal1","ce4e5b98-ae62-48f7-a1b1-32497c12887c"),
    ("portal2","eafb4de3-9e3c-4ba6-962b-41c7602c373c"),
    ("portal3","80106922-128a-4a3a-8053-73f9080a4d01"),
    ("portal4","8fbeae4b-42c7-48fd-84eb-64b8d6b48d7e"),
    ("portal5","1727zd11-2c6c-4f93-9a34-9c9a6c2b8d7e"),
    ("portal6","59f3c75c-5d24-4ed1-9794-7b3c3c8b2b2b"),
    ("soccer","d7c7a3a7-0f00-4bed-ae3b-f3e280ede703"),
]
# ID portal persis config tertanam v245 dibaca ulang di bawah
# dari _CONFIG_TANAM_V245 agar tidak salah salin manual.
def _ugc302_portal_config_ids():
    try:
        import base64 as _b64
        _raw=_b64.b64decode(_CONFIG_TANAM_V245["ugc-teleporter-config.json"][0])
        _cfg=json.loads(_raw.decode("utf-8"))
        _out=[]
        for _t in (_cfg.get("teleporterConfigs") or []):
            _out.append((str(_t.get("teleporterId") or ""),str(_t.get("activityId") or "")))
        if _out: return _out
    except Exception:
        pass
    return list(_UGC302_PORTAL_IDS)
_UGC302_TAG_IDS=["Roleplay","School","BeachAndPool","Nature","Shooter",
                 "Parkour","BabyCaring","Sports","Race","Cities","Scary","Arena"]
_UGC302_PROFANITY=("anjing","bangsat","kontol","memek","fuck","shit","bitch")

def _ugc302_store(st):
    _u=st.get("ugc302")
    if not isinstance(_u,dict):
        _u={"activities":{},"reports":[],"portalAliases":{},"seededPortal":False}
        st["ugc302"]=_u
    if not isinstance(_u.get("activities"),dict): _u["activities"]={}
    if not isinstance(_u.get("reports"),list): _u["reports"]=[]
    if not isinstance(_u.get("portalAliases"),dict): _u["portalAliases"]={}
    if not _u.get("seededPortal"):
        _now=int(time.time())
        for _slot,_aid in _ugc302_portal_config_ids():
            if _aid and _aid not in _u["activities"]:
                _u["activities"][_aid]={
                    "id":_aid,"ownerId":"","ownerNickname":"PKXDUniverse#000",
                    "name":"Portal "+_slot,"type":4706,"tags":[],
                    "thumbnailUrl":"","thumbnailB64":"","items":[],"rooms":[],
                    "status":"ACTIVE","publicationId":_aid,"visits":0,
                    "featured":True,"portalSlot":_slot,"system":True,
                    "createdAt":_now,"updatedAt":_now,"publishedAt":_now}
        _u["seededPortal"]=True
    return _u

def _ugc302_resolve(st,aid):
    _u=_ugc302_store(st); _aid=str(aid or "")
    _alias=str((_u.get("portalAliases") or {}).get(_aid) or "")
    if _alias and _alias in _u["activities"]:
        return _u["activities"][_alias]
    return _u["activities"].get(_aid)

def _ugc302_ccu(aid):
    _room="activity:"+str(aid); _n=0
    with _sess_lock:
        for _s in SESSIONS.values():
            if _s.get("joined") and str(_s.get("room") or "")==_room: _n+=1
    return _n

def _ugc302_thumb_url(rec):
    if rec.get("thumbnailB64"):
        return "http://%s:%d/v1/thumbnails/%s.jpg"%(PUBLIC_HOST,HTTP_PORT,rec.get("id"))
    return str(rec.get("thumbnailUrl") or "")

def _ugc302_metadata(st,rec):
    _owner=(st.get("accounts") or {}).get(str(rec.get("ownerId") or "")) or {}
    return {"id":rec.get("id"),"userId":rec.get("ownerId") or "",
            "ownerUserId":rec.get("ownerId") or "",
            "userNickname":rec.get("ownerNickname") or _owner.get("nickname") or "",
            "type":int(rec.get("type",0) or 0),"name":rec.get("name") or "",
            "tags":[{"tagType":t.get("tagType") or "GameType","tagId":t.get("tagId") or ""}
                    for t in (rec.get("tags") or []) if isinstance(t,dict)],
            "thumbnail":_ugc302_thumb_url(rec),"ccu":_ugc302_ccu(rec.get("id")),
            "protocolVersion":"0.2.94","isFeatured":bool(rec.get("featured")),
            "status":rec.get("status") or "ACTIVE",
            "visits":int(rec.get("visits",0) or 0),
            "publicationId":rec.get("publicationId") or ""}

def _ugc302_vec_bytes(v):
    v=v if isinstance(v,dict) else {}
    _out=b""
    for _i,_k in ((1,"x"),(2,"y"),(3,"z")):
        _val=float(v.get(_k,0) or 0)
        if _val: _out+=pb_float(_i,_val)
    return _out

def _ugc302_item_bytes(it):
    _out=b""
    if int(it.get("id",0) or 0): _out+=pb_int(1,int(it["id"]))
    _pos=_ugc302_vec_bytes(it.get("position"))
    if _pos: _out+=pb_msg(2,_pos)
    _rot=_ugc302_vec_bytes(it.get("rotation"))
    if _rot: _out+=pb_msg(3,_rot)
    if int(it.get("colorId",0) or 0): _out+=pb_int(4,int(it["colorId"]))
    _eq=[int(x) for x in (it.get("equippedItems") or []) if x]
    if _eq:
        _packed=b"".join(pb_varint(x & ((1<<64)-1) if x<0 else x) for x in _eq)
        _out+=pb_msg(5,_packed)
    return _out

def _ugc302_room_bytes(rm):
    _out=b""
    if int(rm.get("floor",0) or 0): _out+=pb_int(1,int(rm["floor"]))
    _walls=[int(x) for x in (rm.get("walls") or []) if x]
    if _walls:
        _packed=b"".join(pb_varint(x & ((1<<64)-1) if x<0 else x) for x in _walls)
        _out+=pb_msg(2,_packed)
    return _out

def _ugc302_tag_bytes(t):
    _out=b""
    if t.get("tagType"): _out+=pb_str(1,str(t["tagType"]))
    if t.get("tagId"): _out+=pb_str(2,str(t["tagId"]))
    return _out

def _ugc302_data_bytes(rec,published=True):
    _out=b""
    if published:
        if rec.get("ownerId"): _out+=pb_str(1,str(rec["ownerId"]))
        if rec.get("id"): _out+=pb_str(2,str(rec["id"]))
        if rec.get("publicationId"): _out+=pb_str(3,str(rec["publicationId"]))
    # draft belum publish: f1/f2/f3 absen (bukti ugc_draftget_*.json)
    if int(rec.get("type",0) or 0): _out+=pb_int(4,int(rec["type"]))
    for _it in (rec.get("items") or []):
        _out+=pb_msg(5,_ugc302_item_bytes(_it))
    for _rm in (rec.get("rooms") or []):
        _out+=pb_msg(6,_ugc302_room_bytes(_rm))
    return _out

def _ugc302_meta_bytes(rec):
    _out=b""
    if rec.get("id"): _out+=pb_str(1,str(rec["id"]))
    if rec.get("name"): _out+=pb_str(2,str(rec["name"]))
    _thumb=_ugc302_thumb_url(rec)
    if _thumb: _out+=pb_str(3,_thumb)
    if int(rec.get("type",0) or 0): _out+=pb_int(4,int(rec["type"]))
    for _t in (rec.get("tags") or []):
        if isinstance(_t,dict): _out+=pb_msg(5,_ugc302_tag_bytes(_t))
    return _out

def _ugc302_parse_vec(raw):
    _f=parse_pb(raw or b""); _out={}
    for _i,_k in ((1,"x"),(2,"y"),(3,"z")):
        _v=(_f.get(_i) or [None])[0]
        _out[_k]=struct.unpack("<f",bytes(_v))[0] if isinstance(_v,(bytes,bytearray)) and len(_v)>=4 else 0.0
    return _out

def _ugc302_parse_items(fields):
    _items=[]
    for _raw in (fields.get(2) or []):
        if not isinstance(_raw,(bytes,bytearray)): continue
        _f=parse_pb(bytes(_raw))
        _items.append({"id":f_int(_f,1,0),
                       "position":_ugc302_parse_vec((_f.get(2) or [b""])[0]),
                       "rotation":_ugc302_parse_vec((_f.get(3) or [b""])[0]),
                       "colorId":f_int(_f,4,0),
                       "equippedItems":f_ints(_f,5)})
    _rooms=[]
    for _raw in (fields.get(3) or []):
        if not isinstance(_raw,(bytes,bytearray)): continue
        _f=parse_pb(bytes(_raw))
        _rooms.append({"floor":f_int(_f,1,0),"walls":f_ints(_f,2)})
    return _items,_rooms

def _ugc302_parse_tags(fields,field_no=2):
    _tags=[]
    for _raw in (fields.get(field_no) or []):
        if not isinstance(_raw,(bytes,bytearray)): continue
        _f=parse_pb(bytes(_raw))
        _tt=f_str(_f,1); _ti=f_str(_f,2)
        # toleransi bentuk lama {id int, name string}
        if not _tt and f_int(_f,1,0): _tt="GameType"
        if not _ti and f_int(_f,1,0) and 0<=f_int(_f,1,0)<len(_UGC302_TAG_IDS):
            _ti=_UGC302_TAG_IDS[f_int(_f,1,0)]
        if _ti: _tags.append({"tagType":_tt or "GameType","tagId":_ti})
    return _tags

def _ugc302_name_error(name):
    _n=str(name or "")
    if _n[:1]==" ": return 10
    if len(_n.strip())<4: return 6
    if len(_n)>30: return 7
    if sum(1 for c in _n if c.isdigit())>10: return 8
    if any(ord(c)<32 for c in _n): return 4
    _low=_n.lower()
    if any(w in _low for w in _UGC302_PROFANITY): return 9
    return 0

def _ugc302_err(resp_name,code):
    return resp_name+"-error",pb_int(1,int(code))

def _ugc302_owned(acc):
    return set(int(x) for x in (acc.get("owned") or []) if x)

def _ugc302_mechanic(name,data):
    if name not in ("activityDraft/create","activityDraft/edit",
                    "activityDraft/editName","activityDraft/editTags",
                    "activityDraft/publish","activityDraft/get",
                    "activityDraft/list","activity/get"):
        return None
    _uid=str(LAST_UID[0]); _acc=current_account(); _f=parse_pb(data or b"")
    _resp={"activityDraft/create":"create-activity-draft",
           "activityDraft/edit":"edit-activity-draft",
           "activityDraft/editName":"edit-name-activity-draft",
           "activityDraft/editTags":"edit-tags-activity-draft",
           "activityDraft/publish":"publish-activity-draft",
           "activityDraft/get":"get-activity-draft",
           "activityDraft/list":"list-activity-drafts",
           "activity/get":"get-activity"}[name]
    with _state_lock:
        _st=load_state(); _u=_ugc302_store(_st); _acts=_u["activities"]
        _now=int(time.time())
        if name=="activityDraft/list":
            _mine=[r for r in _acts.values()
                   if str(r.get("ownerId") or "")==_uid and not r.get("deleted")]
            _mine.sort(key=lambda r:int(r.get("updatedAt",0) or 0),reverse=True)
            log_block("ugc-v302","list uid=%s draft=%d"%(_uid[:8],len(_mine)))
            return _resp,b"".join(pb_msg(1,_ugc302_meta_bytes(r)) for r in _mine)
        if name=="activityDraft/create":
            _type=f_int(_f,1,0)
            _mine=[r for r in _acts.values()
                   if str(r.get("ownerId") or "")==_uid and not r.get("deleted")]
            if len(_mine)>=max(1,admin_setting("ugcMaxActivities")):
                log_block("ugc-v302","create DITOLAK limit uid=%s total=%d"%(_uid[:8],len(_mine)))
                return _ugc302_err(_resp,0)
            if (admin_setting("ugcRequireTerrain") and _type
                    and _type not in _ugc302_owned(_acc)
                    and int(_acc.get("role",0) or 0)!=2):
                return _ugc302_err(_resp,1)
            _aid=str(uuid.uuid4())
            _acts[_aid]={"id":_aid,"ownerId":_uid,
                         "ownerNickname":_acc.get("nickname") or "",
                         "name":"","type":_type,"tags":[],"thumbnailUrl":"",
                         "thumbnailB64":"","items":[],"rooms":[],
                         "status":"DRAFT","publicationId":"","visits":0,
                         "featured":False,"createdAt":_now,"updatedAt":_now,
                         "publishedAt":0}
            save_state(_st)
            log_block("ugc-v302","create uid=%s id=%s terrain=%d"%(_uid[:8],_aid[:8],_type))
            return _resp,pb_str(1,_aid)
        if name=="activity/get":
            _aid=f_str(_f,1)
            if not _aid:
                _room=sess_room()
                if _room.startswith("activity:"): _aid=_room.split(":",1)[1]
            _rec=_ugc302_resolve(_st,_aid)
            if not _rec or _rec.get("deleted"):
                log_block("ugc-v302","activity/get TIDAK ADA id=%s room=%s"%(_aid[:8],sess_room()))
                return _ugc302_err(_resp,2)
            _owner=str(_rec.get("ownerId") or "")==_uid
            _published=_rec.get("status") in ("ACTIVE","INACTIVE","ERROR")
            if _rec.get("status")=="DRAFT" and not _owner:
                return _ugc302_err(_resp,2)
            if _rec.get("status") in ("INACTIVE","ERROR") and not _owner \
                    and int(_acc.get("role",0) or 0)!=2:
                return _ugc302_err(_resp,2)
            # kunjungan tamu: sekali per sesi per activity,
            # KPI pemilik activity_visits_count +1 (builder-side,
            # re-join sesi baru dihitung lagi seperti server asli).
            _counted=False
            if _published and _rec.get("status")=="ACTIVE":
                with _sess_lock:
                    _sess=SESSIONS.get(ctx_pid())
                    if _sess is not None:
                        _seen=set(_sess.get("ugcVisited302") or [])
                        if str(_rec.get("id")) not in _seen:
                            _seen.add(str(_rec.get("id")))
                            _sess["ugcVisited302"]=sorted(_seen); _counted=True
                if _counted:
                    _rec["visits"]=int(_rec.get("visits",0) or 0)+1
                    _own_acc=(_st.get("accounts") or {}).get(str(_rec.get("ownerId") or ""))
                    if isinstance(_own_acc,dict):
                        _vals=dict(_own_acc.get("kpiValues") or {})
                        _vals["activity_visits_count"]=int(_vals.get("activity_visits_count",0) or 0)+1
                        _own_acc["kpiValues"]=_vals
                    save_state(_st)
            log_block("ugc-v302","activity/get id=%s owner=%s status=%s items=%d visits=%d counted=%s"%(
                str(_rec.get("id"))[:8],_owner,_rec.get("status"),
                len(_rec.get("items") or []),int(_rec.get("visits",0) or 0),_counted))
            return _resp,pb_msg(1,_ugc302_data_bytes(_rec,published=_published))
        # sisa: operasi draft milik sendiri
        _aid=f_str(_f,1); _rec=_acts.get(_aid)
        if not _rec or _rec.get("deleted") or str(_rec.get("ownerId") or "")!=_uid:
            return _ugc302_err(_resp,2)
        if name=="activityDraft/get":
            _published=_rec.get("status") in ("ACTIVE","INACTIVE","ERROR")
            return _resp,(pb_msg(1,_ugc302_data_bytes(_rec,published=_published))
                          +pb_msg(2,_ugc302_meta_bytes(_rec)))
        if name=="activityDraft/edit":
            _items,_rooms=_ugc302_parse_items(_f)
            if len(_items)>max(1,admin_setting("ugcMaxItems")) \
                    or len(_rooms)>max(1,admin_setting("ugcMaxRooms")):
                return _ugc302_err(_resp,0)
            if admin_setting("ugcRequireItems") and int(_acc.get("role",0) or 0)!=2:
                _owned=_ugc302_owned(_acc)
                _need=set(int(i.get("id",0) or 0) for i in _items if i.get("id"))
                _need|={int(r.get("floor",0) or 0) for r in _rooms if r.get("floor")}
                for _r in _rooms: _need|={int(w) for w in (_r.get("walls") or []) if w}
                if _need-_owned:
                    log_block("ugc-v302","edit DITOLAK item belum dimiliki=%s"%sorted(_need-_owned)[:10])
                    return _ugc302_err(_resp,3)
            _rec["items"]=_items; _rec["rooms"]=_rooms
            _rec["updatedAt"]=_now
            if _rec.get("status") in ("ACTIVE","INACTIVE"):
                _rec["status"]="DRAFT"  # edit sesudah publish = draft revisi
            save_state(_st)
            log_block("ugc-v302","edit id=%s items=%d rooms=%d tree=%s"%(
                _aid[:8],len(_items),len(_rooms),f_str(_f,4)[:40]))
            return _resp,b""
        if name=="activityDraft/editName":
            _nm=f_str(_f,2); _e=_ugc302_name_error(_nm)
            if _e: return _ugc302_err(_resp,_e)
            _rec["name"]=_nm.strip(); _rec["updatedAt"]=_now; save_state(_st)
            log_block("ugc-v302","editName id=%s nama=%r"%(_aid[:8],_rec["name"]))
            return _resp,b""
        if name=="activityDraft/editTags":
            _tags=_ugc302_parse_tags(_f,2)
            if len(_tags)>5: return _ugc302_err(_resp,14)
            _rec["tags"]=_tags; _rec["updatedAt"]=_now; save_state(_st)
            log_block("ugc-v302","editTags id=%s tags=%s"%(_aid[:8],_tags))
            return _resp,b""
        if name=="activityDraft/publish":
            if not str(_rec.get("name") or "").strip():
                return _ugc302_err(_resp,11)
            _e=_ugc302_name_error(_rec.get("name"))
            if _e: return _ugc302_err(_resp,_e)
            for _other in _acts.values():
                if (_other.get("id")!=_aid and not _other.get("deleted")
                        and _other.get("status")=="ACTIVE"
                        and str(_other.get("name") or "").lower()
                        ==str(_rec.get("name") or "").lower()):
                    return _ugc302_err(_resp,12)
            if admin_setting("ugcRequireThumbnail") \
                    and not (_rec.get("thumbnailB64") or _rec.get("thumbnailUrl")):
                return _ugc302_err(_resp,13)
            if len(_rec.get("tags") or [])>5:
                return _ugc302_err(_resp,14)
            if not _rec.get("publicationId"):
                _rec["publicationId"]=str(uuid.uuid4())
            _rec["status"]="ACTIVE"; _rec["publishedAt"]=_now
            _rec["updatedAt"]=_now
            _rec["ownerNickname"]=_acc.get("nickname") or _rec.get("ownerNickname") or ""
            save_state(_st)
            log_block("ugc-v302","publish id=%s nama=%r pub=%s"%(
                _aid[:8],_rec.get("name"),str(_rec.get("publicationId"))[:8]))
            return _resp,b""
    return _ugc302_err(_resp,0)

def _ugc302_alloc_check(uid,act):
    if not act: return None
    with _state_lock:
        _st=load_state(); _rec=_ugc302_resolve(_st,act)
        if not _rec or _rec.get("deleted"):
            return 404,{"successful":False,"status":"ACTIVITY_NOT_FOUND",
                        "description":"Activity tidak ditemukan."}
        _owner=str(_rec.get("ownerId") or "")==str(uid)
        _acc=(_st.get("accounts") or {}).get(str(uid)) or {}
        if _rec.get("status")=="DRAFT" and not _owner:
            return 403,{"successful":False,"status":"ACTIVITY_DRAFT",
                        "description":"Draft hanya untuk pemilik."}
        if _rec.get("status") in ("INACTIVE","ERROR") and not _owner \
                and int(_acc.get("role",0) or 0)!=2:
            return 403,{"successful":False,"status":"ACTIVITY_INACTIVE",
                        "description":"Activity sedang tidak aktif."}
        if _v295_blocked(str(_rec.get("ownerId") or ""),str(uid)):
            return 403,{"successful":False,"status":"BLOCKED",
                        "description":"Tidak bisa masuk activity ini."}
    return None

def _ugc302_route(path,req,method,bearer,body):
    _p=path
    for _pre in ("/v1/","/api/v1/","/"):
        if _p.startswith(_pre+"activities") or _p.startswith(_pre+"activity-listing") \
                or _p.startswith(_pre+"thumbnails"):
            _p="/"+_p[len(_pre):]; break
    if not (_p.startswith("/activities") or _p.startswith("/activity-listing")
            or _p.startswith("/thumbnails")):
        return None
    _uid=_jwt_uid(bearer)
    if not _uid and bearer:
        _st0=load_state(); _uid=(_st0.get("indexes",{}).get("byToken") or {}).get(bearer)
    _acc=account_by_uid(_uid) if _uid else None
    if _uid and not _acc: _uid=None
    with _state_lock:
        _st=load_state(); _u=_ugc302_store(_st); _acts=_u["activities"]
        def _pub_list(_rows):
            return {"activities":[_ugc302_metadata(_st,r) for r in _rows]}
        def _active():
            _rows=[r for r in _acts.values() if not r.get("deleted")
                   and r.get("status")=="ACTIVE"]
            _rows.sort(key=lambda r:(not r.get("featured"),
                                     -int(r.get("visits",0) or 0),
                                     -int(r.get("publishedAt",0) or 0)))
            return _rows
        log_block("ugc-http-v302","%s %s uid=%s keys=%s"%(
            method,_p,(_uid or "-")[:8],",".join(sorted((req or {}).keys()))[:80]))
        if _p in ("/activities","/activity-listing/main"):
            return _pub_list(_active()[:100])
        if _p=="/activities/searchByUser":
            _nick=str((req or {}).get("userNickname") or "")
            _incl=bool((req or {}).get("includeUnlistable"))
            _rows=[]
            for _r in _acts.values():
                if _r.get("deleted"): continue
                _own=(_st.get("accounts") or {}).get(str(_r.get("ownerId") or "")) or {}
                _rn=str(_r.get("ownerNickname") or _own.get("nickname") or "")
                if _rn.lower()!=_nick.lower(): continue
                if _r.get("status")=="ACTIVE" or (_incl and str(_r.get("ownerId") or "")==str(_uid)):
                    _rows.append(_r)
            return _pub_list(_rows)
        if _p=="/activities/searchByName":
            _q=str((req or {}).get("activityName") or (req or {}).get("name") or "").lower()
            return _pub_list([r for r in _active()
                              if _q in str(r.get("name") or "").lower()][:100])
        if _p.startswith("/activity-listing/tags/"):
            _tag=_p.rsplit("/",1)[-1]
            return _pub_list([r for r in _active()
                              if any(str(t.get("tagId") or "").lower()==_tag.lower()
                                     for t in (r.get("tags") or []) if isinstance(t,dict))][:100])
        if _p in ("/activities/favorites","/activity-listing/favorite"):
            if not _uid: return 401,{"error":"SESSION_INVALID"}
            _fav=list((_acc or {}).get("favoriteActivities302") or [])
            if _p.endswith("/favorite") or method=="GET":
                return _pub_list([_acts[i] for i in _fav
                                  if i in _acts and not _acts[i].get("deleted")
                                  and _acts[i].get("status")=="ACTIVE"])
            return _pub_list([])
        if _p=="/activities/favorites/ids":
            if not _uid: return 401,{"error":"SESSION_INVALID"}
            return {"activitiesIds":list((_acc or {}).get("favoriteActivities302") or [])}
        _m=re.match(r"^/activities/favorites/([A-Za-z0-9_-]+)$",_p)
        if _m:
            if not _uid: return 401,{"error":"SESSION_INVALID"}
            _aid=_m.group(1); _rec=_ugc302_resolve(_st,_aid)
            if not _rec or _rec.get("deleted"):
                return 404,{"error":"ACTIVITY_NOT_FOUND"}
            _fav=list((_acc or {}).get("favoriteActivities302") or [])
            if method in ("DELETE",) or (req or {}).get("favorite") is False:
                _fav=[x for x in _fav if x!=str(_rec.get("id"))]
            elif str(_rec.get("id")) not in _fav:
                _fav.append(str(_rec.get("id")))
            _acc_live=(_st.get("accounts") or {}).get(str(_uid))
            if isinstance(_acc_live,dict):
                _acc_live["favoriteActivities302"]=_fav[:200]; save_state(_st)
            return {"ok":True,"favorite":str(_rec.get("id")) in _fav}
        _m=re.match(r"^/activities/([A-Za-z0-9_-]+)(?:/(activate|deactivate|status|deeplink|report))?$",_p)
        if _m:
            _aid,_act=_m.group(1),_m.group(2) or ""
            _rec=_ugc302_resolve(_st,_aid)
            if not _rec or _rec.get("deleted"):
                return 404,{"error":"ACTIVITY_NOT_FOUND"}
            if not _act:
                _owner=str(_rec.get("ownerId") or "")==str(_uid)
                if _rec.get("status")!="ACTIVE" and not _owner:
                    return 404,{"error":"ACTIVITY_NOT_FOUND"}
                return _ugc302_metadata(_st,_rec)
            if _act=="deeplink":
                return {"link":"playkidsxd://home?action=TeleportToActivity&activityId=%s"%_rec.get("id")}
            if _act=="report":
                if not _uid: return 401,{"error":"SESSION_INVALID"}
                _u["reports"].append({
                    "id":str(uuid.uuid4()),"activityId":_rec.get("id"),
                    "reporterId":_uid,"reason":str((req or {}).get("reason")
                        or (req or {}).get("reportReason") or "")[:500],
                    "at":int(time.time()),"status":"open"})
                _u["reports"]=_u["reports"][-500:]; save_state(_st)
                log_block("ugc-v302","report activity=%s oleh=%s"%(_aid[:8],str(_uid)[:8]))
                return {"ok":True}
            # activate/deactivate/status: pemilik atau Admin
            if str(_rec.get("ownerId") or "")!=str(_uid) \
                    and int((_acc or {}).get("role",0) or 0)!=2:
                return 403,{"error":"FORBIDDEN"}
            _want="ACTIVE" if _act=="activate" else "INACTIVE" if _act=="deactivate" \
                else str((req or {}).get("status") or "ACTIVE").upper()
            if _want not in ("ACTIVE","INACTIVE"):
                return 400,{"error":"STATUS_INVALID"}
            if _rec.get("status")==_want:
                return 409,{"error":"STATUS_ALREADY_SET"}
            if _rec.get("status")=="DRAFT" and _want=="ACTIVE":
                return 409,{"error":"DRAFT_NOT_PUBLISHED"}
            _rec["status"]=_want; _rec["updatedAt"]=int(time.time())
            save_state(_st)
            return {"ok":True,"status":_want}
    return 404,{"error":"ACTIVITY_ROUTE_NOT_FOUND"}

def _ugc302_thumb_handle(handler,path_only,body):
    _m=re.match(r"^/(?:v1/)?(?:thumbnails|drafts|publications)/([A-Za-z0-9_-]+)(?:\.jpg)?$",path_only or "")
    if not _m:
        _m=re.match(r"^/(?:v1/)?publications/[A-Za-z0-9_-]+/([A-Za-z0-9_-]+)(?:\.jpg)?$",path_only or "")
    if not _m: return False
    _aid=_m.group(1)
    _bearer=""
    _auth=str(handler.headers.get("Authorization") or "")
    if _auth.lower().startswith("bearer "): _bearer=_auth[7:]
    _uid=_jwt_uid(_bearer)
    with _state_lock:
        _st=load_state(); _rec=_ugc302_resolve(_st,_aid)
        if handler.command in ("POST","PUT"):
            if not _rec or _rec.get("deleted") \
                    or (str(_rec.get("ownerId") or "")!=str(_uid)
                        and int((account_by_uid(_uid) or {}).get("role",0) or 0)!=2):
                _payload=b'{"error":"FORBIDDEN"}'; _status=403
            elif not body or len(body)>2*1024*1024:
                _payload=b'{"error":"THUMBNAIL_INVALID"}'; _status=400
            else:
                import base64 as _b64
                _rec["thumbnailB64"]=_b64.b64encode(body).decode()
                _rec["updatedAt"]=int(time.time()); save_state(_st)
                _payload=json.dumps({"ok":True,"thumbnail":_ugc302_thumb_url(_rec)}).encode()
                _status=200
                log_block("ugc-v302","thumbnail upload id=%s byte=%d"%(_aid[:8],len(body)))
            handler.send_response(_status)
            handler.send_header("Content-Type","application/json")
            handler.send_header("Content-Length",str(len(_payload)))
            handler.end_headers(); handler.wfile.write(_payload); return True
        _raw=None
        if _rec and _rec.get("thumbnailB64"):
            import base64 as _b64
            try: _raw=_b64.b64decode(_rec["thumbnailB64"])
            except Exception: _raw=None
        if not _raw:
            _raw=bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000a49444154789c6360000000020001e221bc330000000049454e44ae426082")
            _ct="image/png"
        elif _raw[:3]==b"\xff\xd8\xff": _ct="image/jpeg"
        elif _raw[:4]==b"RIFF": _ct="image/webp"
        else: _ct="image/png"
        handler.send_response(200); handler.send_header("Content-Type",_ct)
        handler.send_header("Cache-Control","public, max-age=3600")
        handler.send_header("Content-Length",str(len(_raw))); handler.end_headers()
        if handler.command!="HEAD": handler.wfile.write(_raw)
        return True

def _ugc302_admin_summary():
    with _state_lock:
        _st=load_state(); _u=_ugc302_store(_st)
        _rows=[]
        for _r in sorted(_u["activities"].values(),
                         key=lambda r:-int(r.get("updatedAt",0) or 0)):
            if _r.get("deleted"): continue
            _m=_ugc302_metadata(_st,_r)
            _m["items"]=len(_r.get("items") or [])
            _m["rooms"]=len(_r.get("rooms") or [])
            _m["system"]=bool(_r.get("system"))
            _m["portalSlot"]=_r.get("portalSlot") or ""
            _rows.append(_m)
        return {"activities":_rows,"reports":list(_u.get("reports") or [])[-100:][::-1],
                "portalAliases":dict(_u.get("portalAliases") or {}),
                "portalSlots":[{"slot":s,"activityId":a}
                                for s,a in _ugc302_portal_config_ids()]}

def _ugc302_admin_action(obj):
    _action=str(obj.get("action") or "")
    if not _action.startswith("ugc_"): return None
    _aid=str(obj.get("activityId") or "")
    with _state_lock:
        _st=load_state(); _u=_ugc302_store(_st); _acts=_u["activities"]
        _rec=_acts.get(_aid)
        if _action=="ugc_report_resolve":
            for _rep in (_u.get("reports") or []):
                if str(_rep.get("id"))==str(obj.get("reportId") or ""):
                    _rep["status"]=str(obj.get("status") or "resolved")
            save_state(_st); return {"ok":True,"message":"Report diperbarui"}
        if not _rec:
            return 404,{"ok":False,"error":"Activity tidak ditemukan"}
        if _action=="ugc_set_status":
            _want=str(obj.get("status") or "").upper()
            if _want not in ("ACTIVE","INACTIVE","ERROR","DRAFT"):
                return 400,{"ok":False,"error":"Status tidak valid"}
            _rec["status"]=_want
            if _want=="ACTIVE" and not _rec.get("publicationId"):
                _rec["publicationId"]=str(uuid.uuid4())
                _rec["publishedAt"]=int(time.time())
        elif _action=="ugc_featured":
            _rec["featured"]=bool(obj.get("featured"))
        elif _action=="ugc_rename":
            _nm=str(obj.get("name") or "").strip()
            if len(_nm)<4: return 400,{"ok":False,"error":"Nama minimal 4 karakter"}
            _rec["name"]=_nm[:30]
        elif _action=="ugc_delete":
            if _rec.get("system"):
                return 400,{"ok":False,"error":"Activity portal sistem tidak bisa dihapus; nonaktifkan saja"}
            _rec["deleted"]=True; _rec["status"]="ERROR"
            for _slot,_target in list((_u.get("portalAliases") or {}).items()):
                if _target==_aid: _u["portalAliases"].pop(_slot,None)
        elif _action=="ugc_portal_assign":
            _slot=str(obj.get("slot") or "")
            _portal=dict(_ugc302_portal_config_ids())
            if _slot not in _portal:
                return 400,{"ok":False,"error":"Slot portal tidak dikenal"}
            if _rec.get("status")!="ACTIVE":
                return 400,{"ok":False,"error":"Hanya activity ACTIVE yang bisa jadi portal"}
            _u.setdefault("portalAliases",{})[_portal[_slot]]=_aid
        elif _action=="ugc_portal_clear":
            _slot=str(obj.get("slot") or "")
            _portal=dict(_ugc302_portal_config_ids())
            (_u.get("portalAliases") or {}).pop(_portal.get(_slot,""),None)
        elif _action=="ugc_set_visits":
            _rec["visits"]=max(0,int(obj.get("visits",0) or 0))
        else:
            return 400,{"ok":False,"error":"Aksi UGC tidak dikenal"}
        _rec["updatedAt"]=int(time.time()); save_state(_st)
        _admin_audit(_st,"ugc",_action,_aid,str(_rec.get("name") or ""))
        save_state(_st)
    log_block("ugc-v302","panel %s id=%s"%(_action,_aid[:8]))
    return {"ok":True,"message":"Builder/UGC diperbarui"}
# --- akhir v302 ---
