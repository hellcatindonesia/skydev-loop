#!/usr/bin/env python3
"""Patch v199 -> v200: feed Youni Terdekat/Mengikuti tidak loop.

Bukti log VPS 2026-12-30 sesi Bartes: GET timeline/<uid>?batchSize=10
lalu ?olderThan=<createdAt ms>&batchSize=10 berulang, server selalu
membalas isi sama 632 byte; POST posts/enrich berulang juga isi sama.
Akar: query olderThan/batchSize dibuang sebelum route(), timeline
mengembalikan SEMUA postingan tanpa filter following/pagination,
enrich kosong/format dict mengembalikan semua, dan nearby_feed TCP
tidak mengirim daftar PostData (f3) sehingga client enrich kosong.

Alur asli dump 1.95.0: FetchTimeline(userId,olderThan,batchSize) =
postingan akun yang diikuti saja, halaman berikutnya createdAt <
olderThan; FetchNearbyTimeline = GetNearbyFeed (TCP nearby_feed,
respons EventId0+UserId+Posts[] PostData{Id,UserId,PostedAt,
TaggedUsers}) lalu EnrichedPosts slice startingIndex/batchSize ->
POST v1/posts/enrich {posts:[{id,userId,taggedUserIds}]} hanya
postingan yang diminta. Mengikuti kosong bila tidak follow siapa pun.
"""
import sys
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:100],n,wajib)
    s=s.replace(old,new)

rep("SERVER_VERSION=199","SERVER_VERSION=200")
s=s.replace("pkxd-server-v199","pkxd-server-v200")

# query string diteruskan ke route (olderThan/batchSize Youni)
rep('def route(path, body, headers=None, method="GET", client_ip=""):',
    'def route(path, body, headers=None, method="GET", client_ip="", query=""):')
rep('obj = route(path_only, body, dict(self.headers.items()), self.command, (self.headers.get("X-Forwarded-For") or str(self.client_address[0])).split(",")[0].strip())',
    'obj = route(path_only, body, dict(self.headers.items()), self.command, (self.headers.get("X-Forwarded-For") or str(self.client_address[0])).split(",")[0].strip(), urlsplit(raw_path).query)')

# helper feed: filter penulis + pagination olderThan/newerThan + dedupe
rep('''        def _all_posts(only_uid=None,with_user=False):
            _st=load_state(); _out=[]
            for _a in (_st.get("accounts") or {}).values():
                if only_uid and _a.get("userId")!=only_uid: continue
                for _pst in (_a.get("youniPosts") or []): _out.append(_post_out(_a,_pst,with_user))
            _out.sort(key=lambda x:x.get("postedAt") or "",reverse=True); return _out''',
'''        def _all_posts(only_uid=None,with_user=False,authors=None,older_than=0,newer_than=0,limit=0,tagged_uid=None):
            # v200 pagination asli: urut createdAt desc, halaman
            # berikutnya strictly < olderThan (ms), dedupe id.
            _st=load_state(); _rows=[]; _seen=set()
            for _a in (_st.get("accounts") or {}).values():
                _au=str(_a.get("userId") or "")
                if only_uid and _au!=only_uid: continue
                if authors is not None and _au not in authors and not tagged_uid: continue
                for _pst in (_a.get("youniPosts") or []):
                    if authors is not None and _au not in authors and tagged_uid not in (_pst.get("taggedUserIds") or []): continue
                    _pid=str(_pst.get("id") or "")
                    if not _pid or _pid in _seen: continue
                    _cat=int(_pst.get("createdAt",0) or 0)
                    if older_than and _cat>=older_than: continue
                    if newer_than and _cat<=newer_than: continue
                    _seen.add(_pid); _rows.append((_cat,_a,_pst))
            _rows.sort(key=lambda x:x[0],reverse=True)
            if limit: _rows=_rows[:limit]
            return [_post_out(_a,_pst,with_user) for _cat,_a,_pst in _rows]
        _q={k:v[0] for k,v in parse_qs(query or "").items() if v}
        def _qint(_k,_d=0):
            try: return int(float(_q.get(_k) or _d))
            except Exception: return _d
        _batch=max(1,min(50,_qint("batchSize",10) or 10))
        _older=_qint("olderThan",0); _newer=_qint("newerThan",0)''')

# profile: pagination FetchProfile(userId,olderThan,batchSize,newerThan)
rep('''                return {"user":_prof(_ta),"posts":_all_posts(_target),"currentTime":_iso()}''',
'''                return {"user":_prof(_ta),"posts":_all_posts(_target,older_than=_older,newer_than=_newer,limit=_batch),"currentTime":_iso()}''')

# timeline/enrich/feeds: alur asli
rep('''            if _rest[:1] in (["timeline"],["enrich"],["feeds"]) or _rest[:2]==["feeds","memorybook"]:
                _want=[str(x) for x in (req.get("postIds") or req.get("posts") or []) if isinstance(x,(str,int))]
                _posts=_all_posts(with_user=True)
                if _want: _posts=[x for x in _posts if str(x.get("id")) in _want]
                return {"posts":_posts}''',
'''            if _rest[:1]==["enrich"]:
                # v200 EnrichPostBodyModel{posts:[{id,userId,
                # taggedUserIds}]}: hanya yang diminta, urutan
                # request, dedupe; kosong = kosong (dulu semua ->
                # Terdekat loop append isi sama tiap scroll).
                _want=[]
                for _x in (req.get("posts") or req.get("postIds") or []):
                    if isinstance(_x,dict):
                        _wp=str(_x.get("id") or _x.get("postId") or ""); _wu=str(_x.get("userId") or "")
                    else:
                        _wp=str(_x); _wu=""
                    if _wp and _wp not in [w[0] for w in _want]: _want.append((_wp,_wu))
                _by={str(x.get("id")):x for x in _all_posts(with_user=True)}
                _posts=[_by[_wp] for _wp,_wu in _want if _wp in _by
                        and (not _wu or str((_by[_wp].get("user") or {}).get("userId") or "")==_wu)]
                log_block("youni-v200","enrich diminta=%d dibalas=%d uid=%s"%(len(_want),len(_posts),(_uid or "-")[:8]))
                return {"posts":_posts}
            if _rest[:1]==["timeline"] or _rest[:1]==["feeds"]:
                # v200 FetchTimeline: Mengikuti = postingan akun
                # yang diikuti saja (kosong bila tidak follow
                # siapa pun, postingan sendiri tidak ikut),
                # pagination olderThan/batchSize.
                _target=_rest[1] if len(_rest)>1 and len(_rest[1])>=32 else _uid
                if _rest[:2]==["feeds","memorybook"]:
                    _target=_rest[2] if len(_rest)>2 and len(_rest[2])>=32 else _uid
                    _posts=_all_posts(with_user=True,authors={_target},tagged_uid=_target,
                                      older_than=_older,newer_than=_newer,limit=_batch)
                    log_block("youni-v200","memorybook uid=%s dibalas=%d olderThan=%d batch=%d"%((_target or "-")[:8],len(_posts),_older,_batch))
                    return {"posts":_posts}
                _fol={str(x) for x in ((account_by_uid(_target) or {}).get("youniFollowing") or [])}
                _posts=_all_posts(with_user=True,authors=_fol,older_than=_older,limit=_batch)
                log_block("youni-v200","timeline Mengikuti uid=%s following=%d dibalas=%d olderThan=%d batch=%d"%((_target or "-")[:8],len(_fol),len(_posts),_older,_batch))
                return {"posts":_posts}''')

# fallback timeline/feed generik: sama, bukan semua postingan
rep('''        if any(k in path for k in ("timeline","feed")):
            return {"posts":_all_posts(with_user=True)}''',
'''        if any(k in path for k in ("timeline","feed")):
            _fol={str(x) for x in ((account_by_uid(_uid) or {}).get("youniFollowing") or [])} if _uid else set()
            return {"posts":_all_posts(with_user=True,authors=_fol,older_than=_older,limit=_batch)}''')

# nearby_feed TCP: kirim PostData pemain satu room + diri sendiri;
# create/delete post diteruskan ke pemain lain satu room.
rep('''    if name=="nearby_feed": return name,pb_int(1,0)+pb_str(2,LAST_UID[0])''',
'''    if name=="nearby_feed":
        # v200 alur asli: NearbyFeedRequest eid0 UserId ->
        # NearbyFeedResponse eid0 UserId Posts[] PostData{Id,
        # UserId,PostedAt,TaggedUsers}; client lalu enrich slice
        # startingIndex/batchSize. Dulu Posts kosong -> enrich
        # kosong dibalas semua postingan -> Terdekat loop.
        # CreatePostRequest eid1/DeletePostRequest eid2 diteruskan
        # sebagai posts-update ke pemain lain satu room.
        _me=str(LAST_UID[0] or "")
        if eid in (1,2):
            _pd=f.get(2,[b""])[0]
            _pd=bytes(_pd) if isinstance(_pd,(bytes,bytearray)) else b""
            if eid==1 and _pd:
                _n=relay_to_others(event(8,"nearby_feed",pb_int(1,0)+pb_str(2,_me)+pb_msg(3,_pd)))
                log_block("youni-v200","create-post update relay_ke=%d uid=%s"%(_n,_me[:8]))
            else:
                log_block("youni-v200","delete-post update uid=%s id=%s"%(_me[:8],f_str(f,2)[:8]))
            return False
        _room=str((SESSIONS.get(ctx_pid()) or {}).get("room") or "world")
        with _sess_lock:
            _authors={_me}|{str(x.get("uid")) for x in SESSIONS.values()
                            if x.get("joined") and x.get("uid")
                            and str(x.get("room") or "world")==_room}
        _st=load_state(); _rows=[]; _seen=set()
        for _a in (_st.get("accounts") or {}).values():
            _au=str(_a.get("userId") or "")
            if _au not in _authors: continue
            for _pst in (_a.get("youniPosts") or []):
                _pid=str(_pst.get("id") or "")
                if not _pid or _pid in _seen: continue
                _seen.add(_pid)
                _rows.append((int(_pst.get("createdAt",0) or 0),_au,_pst))
        _rows.sort(key=lambda x:x[0],reverse=True); _rows=_rows[:100]
        _out=pb_int(1,0)+pb_str(2,_me)
        for _cat,_au,_pst in _rows:
            _pd=pb_str(1,str(_pst.get("id")))+pb_str(2,_au)+pb_str(3,time.strftime("%Y-%m-%dT%H:%M:%S",time.gmtime(_cat/1000))+(".%06dZ"%((_cat%1000)*1000)))
            for _t in (_pst.get("taggedUserIds") or []): _pd+=pb_str(4,str(_t))
            _out+=pb_msg(3,_pd)
        log_block("youni-v200","nearby Terdekat uid=%s room=%s authors=%d posts=%d"%(_me[:8],_room,len(_authors),len(_rows)))
        return name,_out''')

open(path,"w",encoding="utf-8").write(s)
print("patch v200 OK",len(s))
