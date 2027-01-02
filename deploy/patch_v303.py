#!/usr/bin/env python3
import io,sys
src,dst=sys.argv[1],sys.argv[2]
s=io.open(src,encoding='utf-8').read()
def rep(old,new,label):
    global s
    assert old in s,label
    s=s.replace(old,new,1)
rep('SERVER_VERSION=302','SERVER_VERSION=303','version')
rep('"Builder maks activity per akun (mini terlabel)","Builder/UGC",20,1,1000',
    '"Builder maks activity per akun (MAX_OWNED_ACTIVITIES=50 dump)","Builder/UGC",50,1,1000','limit50')
rep('(activate|deactivate|status|deeplink|report)','(activate|deactivate|status|deeplink|deepLink|report)','deepLink')
rep('if _act=="deeplink":','if _act in ("deeplink","deepLink"):','deepLink2')
# GET activities/favorites = daftar ID (ListActivitiesIdsResponse dump);
# activity-listing/favorite = daftar metadata.
rep('''        if _p in ("/activities/favorites","/activity-listing/favorite"):
            if not _uid: return 401,{"error":"SESSION_INVALID"}
            _fav=list((_acc or {}).get("favoriteActivities302") or [])
            if _p.endswith("/favorite") or method=="GET":
                return _pub_list([_acts[i] for i in _fav
                                  if i in _acts and not _acts[i].get("deleted")
                                  and _acts[i].get("status")=="ACTIVE"])
            return _pub_list([])''',
'''        if _p in ("/activities/favorites","/activity-listing/favorite"):
            if not _uid: return 401,{"error":"SESSION_INVALID"}
            _fav=list((_acc or {}).get("favoriteActivities302") or [])
            if _p=="/activities/favorites" and method=="GET":
                return {"activitiesIds":_fav}
            return _pub_list([_acts[i] for i in _fav
                              if i in _acts and not _acts[i].get("deleted")
                              and _acts[i].get("status")=="ACTIVE"])''','favorites ids')
# thumbnail upload bentuk JSON {activityId,imageBytes,secureHash}
rep('''    _m=re.match(r"^/(?:v1/)?(?:thumbnails|drafts|publications)/([A-Za-z0-9_-]+)(?:\\.jpg)?$",path_only or "")''',
'''    if re.match(r"^/(?:v1/)?thumbnails/?$",path_only or "") and handler.command in ("POST","PUT"):
        try:
            _req=json.loads((body or b"").decode("utf-8") or "{}")
        except Exception:
            _req={}
        _aid=str(_req.get("activityId") or _req.get("id") or "")
        _img=_req.get("imageBytes") or _req.get("image") or ""
        if _aid and isinstance(_img,str) and _img:
            import base64 as _b64
            try:
                _raw=_b64.b64decode(_img)
            except Exception:
                _raw=b""
            if _raw:
                return _ugc302_thumb_handle(handler,"/v1/thumbnails/"+_aid,_raw)
        _payload=b'{"error":"THUMBNAIL_INVALID"}'
        handler.send_response(400); handler.send_header("Content-Type","application/json")
        handler.send_header("Content-Length",str(len(_payload))); handler.end_headers()
        handler.wfile.write(_payload); return True
    _m=re.match(r"^/(?:v1/)?(?:thumbnails|drafts|publications)/([A-Za-z0-9_-]+)(?:\\.jpg)?$",path_only or "")''','thumb json')
io.open(dst,'w',encoding='utf-8').write(s)
print('patched',len(s))
