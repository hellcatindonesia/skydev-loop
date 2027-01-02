import sys
src = open(sys.argv[1]).read()
assert "SERVER_VERSION=316" in src
src = src.replace("SERVER_VERSION=316", "SERVER_VERSION=317", 1)

def rep(old, new, n=1):
    global src
    assert src.count(old) == n, (src.count(old), old[:160])
    src = src.replace(old, new, n)

# --- v317 Builder publish offline + Youni terbaru di atas ---
# Bukti dump: ActivityMetadata.status adalah string, getter
# Status mengubahnya ke ActivityPublicationStatus
# Active=0/Inactive=1/Error=2. v302-v316 mengirim
# "ACTIVE"/"INACTIVE"/"ERROR" huruf besar semua dan
# activityDraft/list ikut mengembalikan activity yang sudah
# publish, sehingga cell draft/offline dapat menimpa cell
# published/online ber-ID sama di My Activities. Log live
# 2027-01-02 13:13:51 publish TESTING sukses, state ACTIVE,
# activity/get sukses, tetapi UI tetap offline.
# Fix Builder: status wire persis enum client
# Active/Inactive/Error di semua metadata; draft/list hanya
# draft belum publish atau revisi kotor; publikasi dan revisi
# draft dipisah (publicationStatus317 + draftDirty317) agar
# edit sesudah publish tidak mematikan publikasi lama;
# searchByUser includeUnlistable memakai identitas JWT pemilik
# (bukan hanya nickname yang bisa basi); activate/deactivate
# idempotent agar toggle online pada activity yang sebenarnya
# sudah aktif tidak ditolak 409. Record lama di-heal di
# _ugc306_heal_record.
#
# Youni: followers/following/likes lama hanya array append
# kronologis dan endpoint mengembalikan urutan itu dengan
# followedAt/likedAt = waktu request untuk semua baris.
# Fix: timestamp ms persisten per relasi/like
# (youniFollowingAt/youniFollowersAt/post.likeAt), respons
# urut timestamp desc; data legacy tanpa timestamp memakai
# urutan sisip terbalik dengan timestamp turunan yang menjaga
# urutan dan tetap di bawah event bertimestamp baru;
# unfollow/unlike menghapus timestamp sehingga follow/like
# ulang menjadi terbaru; dedupe menjaga kemunculan terakhir;
# pagination olderThan/newerThan/batchSize hanya diterapkan
# bila client benar-benar mengirimnya (FetchAll lama utuh).

# ---------- Youni: field timestamp akun ----------
rep('"youniFollowing":[],"youniFollowers":[],"youniPosts":[]',
    '"youniFollowing":[],"youniFollowers":[],"youniFollowingAt":{},'
    '"youniFollowersAt":{},"youniPosts":[]')

rep('''    for k,v in default_account_fields().items():
        if k not in acc:
            acc[k]=v; changed=True
    # v280 heal role/tier''',
    '''    for k,v in default_account_fields().items():
        if k not in acc:
            acc[k]=v; changed=True
    # v317 heal Youni: dedupe followers/following/likes
    # (kemunculan terakhir = paling baru pada array append),
    # prune map timestamp ke ID yang masih ada. Data legacy
    # tanpa timestamp TIDAK diberi timestamp karangan di sini;
    # urutan sisipnya dipakai endpoint sebagai proksi waktu.
    def _y317_clean_ids(_raw):
        _last={}
        for _i,_x in enumerate(_raw if isinstance(_raw,list) else []):
            _s=str(_x or "")
            if _s: _last[_s]=_i
        return [x for x,_ in sorted(_last.items(),key=lambda kv:kv[1])]
    def _y317_clean_map(_raw,_ids):
        _out={}
        if isinstance(_raw,dict):
            for _k,_v in _raw.items():
                if str(_k) not in _ids: continue
                try: _ts=int(float(_v))
                except Exception: continue
                if _ts>0: _out[str(_k)]=_ts
        return _out
    for _lk,_mk in (("youniFollowers","youniFollowersAt"),
                    ("youniFollowing","youniFollowingAt")):
        _clean=_y317_clean_ids(acc.get(_lk))
        if acc.get(_lk)!=_clean: acc[_lk]=_clean; changed=True
        _cmap=_y317_clean_map(acc.get(_mk),set(_clean))
        if acc.get(_mk)!=_cmap: acc[_mk]=_cmap; changed=True
    for _post317 in (acc.get("youniPosts") or []):
        if not isinstance(_post317,dict): continue
        _likes317=_y317_clean_ids(_post317.get("likes"))
        if _post317.get("likes")!=_likes317:
            _post317["likes"]=_likes317; changed=True
        _lmap317=_y317_clean_map(_post317.get("likeAt"),set(_likes317))
        if _post317.get("likeAt")!=_lmap317:
            _post317["likeAt"]=_lmap317; changed=True
    # v280 heal role/tier''')

# ---------- Youni: helper urutan + pagination ----------
rep('''        _batch=max(1,min(50,_qint("batchSize",10) or 10))
        _older=_qint("olderThan",0); _newer=_qint("newerThan",0)
        _parts=[x for x in path.split("/") if x]''',
    '''        _batch=max(1,min(50,_qint("batchSize",10) or 10))
        _older=_qint("olderThan",0); _newer=_qint("newerThan",0)
        _parts=[x for x in path.split("/") if x]
        # v317 urutan Youni terbaru di atas. Event baru punya
        # timestamp ms persisten; legacy tanpa timestamp adalah
        # event sebelum v317, jadi timestamp turunannya ditaruh
        # di bawah event bertimestamp paling awal (atau di bawah
        # sekarang bila semua legacy) mengikuti urutan sisip:
        # sisip terakhir legacy = paling baru di antara legacy.
        def _y317_ms(_v):
            try: return max(0,int(float(_v)))
            except Exception: return 0
        def _y317_rows(_ids,_stamps):
            _last={}
            for _i,_x in enumerate(_ids or []):
                _s=str(_x or "")
                if _s: _last[_s]=_i
            _rows=[]
            for _s,_i in sorted(_last.items(),key=lambda kv:kv[1]):
                _a=account_by_uid(_s)
                if not _a: continue
                _ts=_y317_ms((_stamps or {}).get(_s)) \\
                    if isinstance(_stamps,dict) else 0
                _rows.append([_ts,_i,_s,_a])
            _stamped=[r[0] for r in _rows if r[0]>0]
            _ceil=(min(_stamped)-1) if _stamped else int(time.time()*1000)
            _n=len(_rows)
            for _pos,_r in enumerate(_rows):
                if _r[0]<=0:
                    _r[0]=max(1,_ceil-(_n-1-_pos))
            _rows.sort(key=lambda r:(r[0],r[1]),reverse=True)
            return _rows
        def _y317_page(_rows):
            # Pagination hanya bila client mengirim parameternya;
            # FetchAllFollowers/Following/likes lama tanpa
            # parameter tetap menerima daftar utuh.
            if _older: _rows=[r for r in _rows if r[0]<_older]
            if _newer: _rows=[r for r in _rows if r[0]>_newer]
            if "batchSize" in _q: _rows=_rows[:_batch]
            return _rows''')

# ---------- Youni: followers/following terbaru di atas ----------
rep('''            if "followers" in _parts or "following" in _parts:
                _act="followers" if "followers" in _parts else "following"
                _ids=list((_ta or {}).get("youniFollowers" if _act=="followers" else "youniFollowing") or [])
                return [{"user":_prof(account_by_uid(x)),"followedAt":_iso()} for x in _ids if account_by_uid(x)]''',
    '''            if "followers" in _parts or "following" in _parts:
                _act="followers" if "followers" in _parts else "following"
                _ids=list((_ta or {}).get("youniFollowers" if _act=="followers" else "youniFollowing") or [])
                _stamps=(_ta or {}).get("youniFollowersAt" if _act=="followers" else "youniFollowingAt") or {}
                _rows=_y317_rows(_ids,_stamps); _page=_y317_page(_rows)
                log_block("youni-v317","%s target=%s total=%d dibalas=%d pertama=%s ts=%d olderThan=%d batch=%s"%(
                    _act,(_target or "-")[:8],len(_rows),len(_page),
                    (_page[0][2][:8] if _page else "-"),
                    (_page[0][0] if _page else 0),_older,
                    _q.get("batchSize") or "-"))
                return [{"user":_prof(r[3]),"followedAt":_iso(r[0])} for r in _page]''')

# ---------- Youni: follow/unfollow simpan/hapus timestamp ----------
rep('''                _un="unfollow" in _parts or req.get("unfollow")
                _fol=list((account_by_uid(_uid) or {}).get("youniFollowing") or [])
                _fers=list(_ta.get("youniFollowers") or [])
                if _un:
                    _fol=[x for x in _fol if x!=_target]; _fers=[x for x in _fers if x!=_uid]
                else:
                    if _target not in _fol: _fol.append(_target)
                    if _uid not in _fers: _fers.append(_uid)
                update_account(_uid,youniFollowing=_fol); update_account(_target,youniFollowers=_fers)
                log_block("youni-v129","%s %s -> %s"%("unfollow" if _un else "follow",_uid[:8],_target[:8]))''',
    '''                _un="unfollow" in _parts or req.get("unfollow")
                _me317=account_by_uid(_uid) or {}
                _fol=list(_me317.get("youniFollowing") or [])
                _fers=list(_ta.get("youniFollowers") or [])
                _fol_at=dict(_me317.get("youniFollowingAt") or {})
                _fers_at=dict(_ta.get("youniFollowersAt") or {})
                _now317=int(time.time()*1000); _baru317=False
                if _un:
                    _fol=[x for x in _fol if x!=_target]
                    _fers=[x for x in _fers if x!=_uid]
                    _fol_at.pop(_target,None); _fers_at.pop(_uid,None)
                else:
                    # Timestamp hanya untuk relasi yang benar-benar
                    # baru di sisi itu; follow ulang yang idempotent
                    # pada relasi lama tidak menjadikannya terbaru.
                    if _target not in _fol:
                        _fol.append(_target); _fol_at[_target]=_now317
                        _baru317=True
                    if _uid not in _fers:
                        _fers.append(_uid); _fers_at[_uid]=_now317
                        _baru317=True
                _fol_at={k:_y317_ms(v) for k,v in _fol_at.items()
                         if k in _fol and _y317_ms(v)>0}
                _fers_at={k:_y317_ms(v) for k,v in _fers_at.items()
                          if k in _fers and _y317_ms(v)>0}
                update_account(_uid,youniFollowing=_fol,
                               youniFollowingAt=_fol_at)
                update_account(_target,youniFollowers=_fers,
                               youniFollowersAt=_fers_at)
                log_block("youni-v317","%s %s -> %s baru=%s ts=%d following=%d followers=%d"%(
                    "unfollow" if _un else "follow",_uid[:8],_target[:8],
                    _baru317,_now317,len(_fol),len(_fers)))''')

# ---------- Youni: likes terbaru di atas ----------
rep('''                if _act=="likes":
                    return [{"postId":_pid,"likedAt":_iso(),
                      "liker":_prof(account_by_uid(x))} for x in (_pst.get("likes") or []) if account_by_uid(x)]''',
    '''                if _act=="likes":
                    _rows=_y317_rows(list(_pst.get("likes") or []),
                                     _pst.get("likeAt") or {})
                    _page=_y317_page(_rows)
                    log_block("youni-v317","likes post=%s total=%d dibalas=%d pertama=%s ts=%d olderThan=%d batch=%s"%(
                        _pid[:8],len(_rows),len(_page),
                        (_page[0][2][:8] if _page else "-"),
                        (_page[0][0] if _page else 0),_older,
                        _q.get("batchSize") or "-"))
                    return [{"postId":_pid,"likedAt":_iso(r[0]),
                      "liker":_prof(r[3])} for r in _page]''')

rep('''                    _likes=list(_pst.get("likes") or [])
                    if _act=="like" and _uid and _uid not in _likes: _likes.append(_uid)
                    if _act=="unlike" and _uid in _likes: _likes.remove(_uid)
                    _pst["likes"]=_likes; update_account(_a["userId"],youniPosts=_mine)
                    log_block("youni-v129","%s post uid=%s postId=%s likes=%d"%(_act,(_uid or "-")[:8],_pid[:8],len(_likes)))''',
    '''                    _likes=list(_pst.get("likes") or [])
                    _like_at=dict(_pst.get("likeAt") or {})
                    _now317=int(time.time()*1000); _baru317=False
                    if _act=="like" and _uid and _uid not in _likes:
                        _likes.append(_uid); _like_at[_uid]=_now317
                        _baru317=True
                    if _act=="unlike" and _uid in _likes:
                        _likes=[x for x in _likes if x!=_uid]
                        _like_at.pop(_uid,None)
                    _like_at={k:_y317_ms(v) for k,v in _like_at.items()
                              if k in _likes and _y317_ms(v)>0}
                    _pst["likes"]=_likes; _pst["likeAt"]=_like_at
                    update_account(_a["userId"],youniPosts=_mine)
                    log_block("youni-v317","%s post uid=%s postId=%s baru=%s ts=%d likes=%d"%(
                        _act,(_uid or "-")[:8],_pid[:8],_baru317,
                        _now317,len(_likes)))''')

rep('"createdAt":int(time.time()*1000),"likes":[],',
    '"createdAt":int(time.time()*1000),"likes":[],"likeAt":{},')

# Hapus akun: bersihkan juga map timestamp Youni.
rep('''            if isinstance(other.get(key),list):
                other[key]=[x for x in other[key] if str(x)!=uid]''',
    '''            if isinstance(other.get(key),list):
                other[key]=[x for x in other[key] if str(x)!=uid]
        for key in ("youniFollowersAt","youniFollowingAt"):
            if isinstance(other.get(key),dict):
                other[key].pop(uid,None)''')
rep('''            if isinstance(post.get("likes"),list):
                post["likes"]=[x for x in post["likes"] if str(x)!=uid]''',
    '''            if isinstance(post.get("likes"),list):
                post["likes"]=[x for x in post["likes"] if str(x)!=uid]
            if isinstance(post.get("likeAt"),dict):
                post["likeAt"].pop(uid,None)''')

# ---------- Builder: helper status publikasi ----------
rep('''def _ugc306_heal_record(rec):''',
    '''def _ugc317_internal_status(v):
    # Status internal server tetap ACTIVE/INACTIVE/ERROR/DRAFT;
    # terima juga bentuk enum client Active/Inactive/Error dan
    # angka enum 0/1/2 dari request status.
    if isinstance(v,bool): return ""
    if isinstance(v,(int,float)):
        return {0:"ACTIVE",1:"INACTIVE",2:"ERROR"}.get(int(v),"")
    _s=str(v or "").strip().upper()
    return _s if _s in ("ACTIVE","INACTIVE","ERROR","DRAFT") else ""

def _ugc317_publication_status(rec):
    # Status publikasi terpisah dari revisi draft: edit sesudah
    # publish menandai draftDirty317, publikasi lama tetap
    # Active/Inactive/Error sampai publish ulang/toggle.
    if not isinstance(rec,dict): return ""
    _pub=_ugc317_internal_status(rec.get("publicationStatus317"))
    if _pub in ("ACTIVE","INACTIVE","ERROR"): return _pub
    _st=_ugc317_internal_status(rec.get("status"))
    return _st if _st in ("ACTIVE","INACTIVE","ERROR") else ""

def _ugc317_wire_status(rec):
    # Dump ActivityMetadata.status string -> getter
    # ActivityPublicationStatus Active/Inactive/Error.
    # Bentuk persis enum inilah yang dikirim ke client;
    # "ACTIVE" huruf besar semua adalah bentuk v302-v316 yang
    # membuat cell My Activities jatuh offline.
    _pub=_ugc317_publication_status(rec) if isinstance(rec,dict) \\
        else _ugc317_internal_status(rec)
    return {"ACTIVE":"Active","INACTIVE":"Inactive",
            "ERROR":"Error"}.get(_pub,"Inactive")

def _ugc317_draft_listed(rec):
    # activityDraft/list hanya draft belum publish atau revisi
    # kotor sesudah publish. Activity published bersih hanya
    # tampil lewat metadata searchByUser sebagai cell
    # online/offline, tidak dobel sebagai draft.
    if not isinstance(rec,dict) or rec.get("deleted"): return False
    if not _ugc317_publication_status(rec): return True
    return bool(rec.get("draftDirty317"))

def _ugc306_heal_record(rec):''')

rep('''def _ugc306_heal_record(rec):
    if not isinstance(rec,dict): return False
    _changed=False''',
    '''def _ugc306_heal_record(rec):
    if not isinstance(rec,dict): return False
    _changed=False
    # v317 heal status lama: normalisasi casing internal,
    # isi publicationStatus317/draftDirty317 untuk record
    # v302-v316 (TESTING ACTIVE -> publikasi Active, draft
    # bersih; DRAFT ber-publicationId -> revisi kotor).
    _st317=_ugc317_internal_status(rec.get("status"))
    if _st317 and rec.get("status")!=_st317:
        rec["status"]=_st317; _changed=True
    _pub317=_ugc317_internal_status(rec.get("publicationStatus317"))
    if _pub317 not in ("ACTIVE","INACTIVE","ERROR"):
        _pub317=_st317 if _st317 in ("ACTIVE","INACTIVE","ERROR") else ""
        if _pub317:
            rec["publicationStatus317"]=_pub317; _changed=True
    if _pub317 and _st317=="DRAFT" and not rec.get("draftDirty317"):
        rec["draftDirty317"]=True; _changed=True
    if "draftDirty317" not in rec:
        rec["draftDirty317"]=not bool(_pub317); _changed=True''')

# ---------- Builder: metadata wire ----------
rep('''def _ugc302_metadata(st,rec):
    _owner=(st.get("accounts") or {}).get(str(rec.get("ownerId") or "")) or {}
    return {"id":rec.get("id"),"userId":rec.get("ownerId") or "",
            "ownerUserId":rec.get("ownerId") or "",
            "userNickname":rec.get("ownerNickname") or _owner.get("nickname") or "",
            "type":int(rec.get("type",0) or 0),"name":rec.get("name") or "",
            "tags":_ugc306_tags_norm(rec.get("tags") or []),
            "thumbnail":_ugc302_thumb_url(rec),"ccu":_ugc302_ccu(rec.get("id")),
            "protocolVersion":"0.2.94","isFeatured":bool(rec.get("featured")) and not rec.get("system"),
            "status":rec.get("status") or "ACTIVE",
            "visits":int(rec.get("visits",0) or 0),
            "publicationId":rec.get("publicationId") or ""}''',
    '''def _ugc302_metadata(st,rec):
    _owner=(st.get("accounts") or {}).get(str(rec.get("ownerId") or "")) or {}
    return {"id":rec.get("id"),"userId":rec.get("ownerId") or "",
            "ownerUserId":rec.get("ownerId") or "",
            # Nickname pemilik terkini lebih dulu: ownerNickname
            # tersimpan bisa basi sesudah ganti nama.
            "userNickname":_owner.get("nickname") or rec.get("ownerNickname") or "",
            "type":int(rec.get("type",0) or 0),"name":rec.get("name") or "",
            "tags":_ugc306_tags_norm(rec.get("tags") or []),
            "thumbnail":_ugc302_thumb_url(rec),"ccu":_ugc302_ccu(rec.get("id")),
            "protocolVersion":"0.2.94","isFeatured":bool(rec.get("featured")) and not rec.get("system"),
            # v317 status wire persis enum client.
            "status":_ugc317_wire_status(rec),
            "visits":int(rec.get("visits",0) or 0),
            "publicationId":rec.get("publicationId") or ""}''')

# Featured otomatis: nilai publikasi, bukan status draft.
rep('''        _cand306=[r for r in _u["activities"].values()
                  if not r.get("deleted") and not r.get("system")
                  and r.get("status")=="ACTIVE"]''',
    '''        _cand306=[r for r in _u["activities"].values()
                  if not r.get("deleted") and not r.get("system")
                  and _ugc317_publication_status(r)=="ACTIVE"]''')

# ---------- Builder: draft/list hanya draft ----------
rep('''        if name=="activityDraft/list":
            _mine=[r for r in _acts.values()
                   if str(r.get("ownerId") or "")==_uid and not r.get("deleted")]
            _mine.sort(key=lambda r:int(r.get("updatedAt",0) or 0),reverse=True)
            log_block("ugc-v302","list uid=%s draft=%d"%(_uid[:8],len(_mine)))
            return _resp,b"".join(pb_msg(1,_ugc302_meta_bytes(r)) for r in _mine)''',
    '''        if name=="activityDraft/list":
            _all317=[r for r in _acts.values()
                     if str(r.get("ownerId") or "")==_uid
                     and not r.get("deleted")]
            _mine=[r for r in _all317 if _ugc317_draft_listed(r)]
            _mine.sort(key=lambda r:int(r.get("updatedAt",0) or 0),reverse=True)
            log_block("ugc-v317","draft/list uid=%s total=%d draft=%d published_bersih=%d status=%s"%(
                _uid[:8],len(_all317),len(_mine),
                len(_all317)-len(_mine),
                ",".join(sorted(_ugc317_wire_status(r) for r in _all317))))
            return _resp,b"".join(pb_msg(1,_ugc302_meta_bytes(r)) for r in _mine)''')

rep('''                         "status":"DRAFT","publicationId":"","visits":0,''',
    '''                         "status":"DRAFT","publicationId":"","visits":0,
                         "publicationStatus317":"","draftDirty317":True,''')

# ---------- Builder: activity/get + allocation ----------
rep('''            _owner=str(_rec.get("ownerId") or "")==_uid
            _published=_rec.get("status") in ("ACTIVE","INACTIVE","ERROR")
            if _rec.get("status")=="DRAFT" and not _owner:
                return _ugc302_err(_resp,2)
            if _rec.get("status") in ("INACTIVE","ERROR") and not _owner \\
                    and int(_acc.get("role",0) or 0)!=2:
                return _ugc302_err(_resp,2)''',
    '''            _owner=str(_rec.get("ownerId") or "")==_uid
            _pub317=_ugc317_publication_status(_rec)
            _published=bool(_pub317)
            if not _published and not _owner:
                return _ugc302_err(_resp,2)
            if _pub317 in ("INACTIVE","ERROR") and not _owner \\
                    and int(_acc.get("role",0) or 0)!=2:
                return _ugc302_err(_resp,2)''')
rep('''            if _published and _rec.get("status")=="ACTIVE":''',
    '''            if _published and _pub317=="ACTIVE":''')
rep('''            log_block("ugc-v304","activity/get id=%s owner=%s status=%s items=%d rooms=%d type=%s data_len=%d visits=%d counted=%s"%(
                str(_rec.get("id"))[:8],_owner,_rec.get("status"),''',
    '''            log_block("ugc-v317","activity/get id=%s owner=%s status=%s wire=%s dirty=%s items=%d rooms=%d type=%s data_len=%d visits=%d counted=%s"%(
                str(_rec.get("id"))[:8],_owner,
                _pub317 or _rec.get("status"),_ugc317_wire_status(_rec),
                bool(_rec.get("draftDirty317")),''')

rep('''        if name=="activityDraft/get":
            _published=_rec.get("status") in ("ACTIVE","INACTIVE","ERROR")''',
    '''        if name=="activityDraft/get":
            _published=bool(_ugc317_publication_status(_rec))''')

# Edit sesudah publish = revisi kotor, publikasi tetap hidup.
rep('''            _rec["items"]=_items; _rec["rooms"]=_rooms
            _rec["updatedAt"]=_now
            if _rec.get("status") in ("ACTIVE","INACTIVE"):
                _rec["status"]="DRAFT"  # edit sesudah publish = draft revisi
            save_state(_st)''',
    '''            _rec["items"]=_items; _rec["rooms"]=_rooms
            _rec["updatedAt"]=_now
            # v317 edit sesudah publish hanya menandai revisi
            # draft kotor; status publikasi lama tidak diturunkan
            # jadi DRAFT (itu mematikan cell online).
            _rec["draftDirty317"]=True
            save_state(_st)''')
rep('''            _rec["name"]=_nm.strip(); _rec["updatedAt"]=_now; save_state(_st)''',
    '''            _rec["name"]=_nm.strip(); _rec["updatedAt"]=_now
            if _ugc317_publication_status(_rec):
                _rec["draftDirty317"]=True
            save_state(_st)''')
rep('''            _rec["tags"]=_tags; _rec["updatedAt"]=_now; save_state(_st)''',
    '''            _rec["tags"]=_tags; _rec["updatedAt"]=_now
            if _ugc317_publication_status(_rec):
                _rec["draftDirty317"]=True
            save_state(_st)''')

# Publish: publikasi Active + draft bersih.
rep('''                if (_other.get("id")!=_aid and not _other.get("deleted")
                        and _other.get("status")=="ACTIVE"''',
    '''                if (_other.get("id")!=_aid and not _other.get("deleted")
                        and _ugc317_publication_status(_other)=="ACTIVE"''')
rep('''            if not any((not _o.get("deleted")) and (not _o.get("system"))
                       and _o.get("status")=="ACTIVE" and _o.get("featured")
                       for _o in _acts.values()):''',
    '''            if not any((not _o.get("deleted")) and (not _o.get("system"))
                       and _ugc317_publication_status(_o)=="ACTIVE"
                       and _o.get("featured")
                       for _o in _acts.values()):''')
rep('''            _rec["status"]="ACTIVE"; _rec["publishedAt"]=_now
            _rec["updatedAt"]=_now''',
    '''            _rec["status"]="ACTIVE"
            _rec["publicationStatus317"]="ACTIVE"
            _rec["draftDirty317"]=False
            _rec["publishedAt"]=_now
            _rec["updatedAt"]=_now''')
rep('''            log_block("ugc-v302","publish id=%s nama=%r pub=%s"%(
                _aid[:8],_rec.get("name"),str(_rec.get("publicationId"))[:8]))''',
    '''            log_block("ugc-v317","publish id=%s nama=%r pub=%s wire=%s dirty=%s"%(
                _aid[:8],_rec.get("name"),
                str(_rec.get("publicationId"))[:8],
                _ugc317_wire_status(_rec),
                bool(_rec.get("draftDirty317"))))''')

rep('''        _owner=str(_rec.get("ownerId") or "")==str(uid)
        _acc=(_st.get("accounts") or {}).get(str(uid)) or {}
        if _rec.get("status")=="DRAFT" and not _owner:
            return 403,{"successful":False,"status":"ACTIVITY_DRAFT",
                        "description":"Draft hanya untuk pemilik."}
        if _rec.get("status") in ("INACTIVE","ERROR") and not _owner \\''',
    '''        _owner=str(_rec.get("ownerId") or "")==str(uid)
        _acc=(_st.get("accounts") or {}).get(str(uid)) or {}
        _pub317=_ugc317_publication_status(_rec)
        if not _pub317 and not _owner:
            return 403,{"successful":False,"status":"ACTIVITY_DRAFT",
                        "description":"Draft hanya untuk pemilik."}
        if _pub317 in ("INACTIVE","ERROR") and not _owner \\''')

# ---------- Builder: list/search/favorite/detail/status ----------
rep('''        def _active():
            _rows=[r for r in _acts.values() if not r.get("deleted")
                   and not r.get("system") and r.get("status")=="ACTIVE"]''',
    '''        def _active():
            _rows=[r for r in _acts.values() if not r.get("deleted")
                   and not r.get("system")
                   and _ugc317_publication_status(r)=="ACTIVE"]''')

rep('''        if _p=="/activities/searchByUser":
            _nick=str((req or {}).get("userNickname") or "")
            _incl=bool((req or {}).get("includeUnlistable"))
            _rows=[]
            for _r in _acts.values():
                if _r.get("deleted") or _r.get("system"): continue
                _own=(_st.get("accounts") or {}).get(str(_r.get("ownerId") or "")) or {}
                _rn=str(_r.get("ownerNickname") or _own.get("nickname") or "")
                if _rn.lower()!=_nick.lower(): continue
                if _r.get("status")=="ACTIVE" or (_incl and str(_r.get("ownerId") or "")==str(_uid)):
                    _rows.append(_r)
            return _pub_list(_rows)''',
    '''        if _p=="/activities/searchByUser":
            _nick=str((req or {}).get("userNickname") or "")
            _incl=bool((req or {}).get("includeUnlistable"))
            _rows=[]
            for _r in _acts.values():
                if _r.get("deleted") or _r.get("system"): continue
                _pub317=_ugc317_publication_status(_r)
                if not _pub317: continue  # draft murni bukan metadata
                _own=(_st.get("accounts") or {}).get(str(_r.get("ownerId") or "")) or {}
                _rn=str(_own.get("nickname") or _r.get("ownerNickname") or "")
                _mine317=bool(_uid) and str(_r.get("ownerId") or "")==str(_uid)
                # My Activities (includeUnlistable) identitasnya
                # JWT pemilik, bukan nickname yang bisa basi/beda
                # format; pencarian publik tetap nickname + Active.
                if (_incl and _mine317) or \\
                        (_rn.lower()==_nick.lower() and _pub317=="ACTIVE"):
                    _rows.append(_r)
            _rows.sort(key=lambda r:-int(r.get("updatedAt",0) or 0))
            log_block("ugc-v317","searchByUser nick=%r incl=%s uid=%s rows=%d wire=%s"%(
                _nick,_incl,(_uid or "-")[:8],len(_rows),
                ",".join(_ugc317_wire_status(r) for r in _rows)))
            return _pub_list(_rows)''')

rep('''            return _pub_list([_acts[i] for i in _fav
                              if _acts[i].get("status")=="ACTIVE"])''',
    '''            return _pub_list([_acts[i] for i in _fav
                              if _ugc317_publication_status(_acts[i])=="ACTIVE"])''')

rep('''            if not _act:
                _owner=str(_rec.get("ownerId") or "")==str(_uid)
                if _rec.get("status")!="ACTIVE" and not _owner:
                    return 404,{"error":"ACTIVITY_NOT_FOUND"}
                return _ugc302_metadata(_st,_rec)''',
    '''            if not _act:
                _owner=str(_rec.get("ownerId") or "")==str(_uid)
                if _ugc317_publication_status(_rec)!="ACTIVE" and not _owner:
                    return 404,{"error":"ACTIVITY_NOT_FOUND"}
                _meta317=_ugc302_metadata(_st,_rec)
                log_block("ugc-v317","detail id=%s owner=%s wire=%s dirty=%s"%(
                    _aid[:8],_owner,_meta317.get("status"),
                    bool(_rec.get("draftDirty317"))))
                return _meta317''')

rep('''            _want="ACTIVE" if _act=="activate" else "INACTIVE" if _act=="deactivate" \\
                else str((req or {}).get("status") or "ACTIVE").upper()
            if _want not in ("ACTIVE","INACTIVE"):
                return 400,{"error":"STATUS_INVALID"}
            if _rec.get("status")==_want:
                return 409,{"error":"STATUS_ALREADY_SET"}
            if _rec.get("status")=="DRAFT" and _want=="ACTIVE":
                return 409,{"error":"DRAFT_NOT_PUBLISHED"}
            _rec["status"]=_want; _rec["updatedAt"]=int(time.time())
            save_state(_st)
            return {"ok":True,"status":_want}''',
    '''            if _act=="status" and method=="GET":
                return {"ok":True,"status":_ugc317_wire_status(_rec),
                        "activity":_ugc302_metadata(_st,_rec)}
            _want="ACTIVE" if _act=="activate" else "INACTIVE" if _act=="deactivate" \\
                else _ugc317_internal_status((req or {}).get("status"))
            if _want not in ("ACTIVE","INACTIVE"):
                return 400,{"error":"STATUS_INVALID"}
            _pub317=_ugc317_publication_status(_rec)
            if not _pub317:
                return 409,{"error":"DRAFT_NOT_PUBLISHED"}
            if _pub317==_want:
                # Idempotent: UI yang sempat membaca offline lalu
                # menekan online pada activity yang sebenarnya
                # sudah Active harus sembuh, bukan ditolak 409.
                log_block("ugc-v317","%s id=%s idempotent wire=%s"%(
                    _act,_aid[:8],_ugc317_wire_status(_rec)))
                return {"ok":True,"status":_ugc317_wire_status(_rec),
                        "idempotent":True}
            _rec["status"]=_want
            _rec["publicationStatus317"]=_want
            _rec["updatedAt"]=int(time.time())
            save_state(_st)
            log_block("ugc-v317","%s id=%s %s->%s wire=%s dirty=%s"%(
                _act,_aid[:8],_pub317,_want,
                _ugc317_wire_status(_rec),
                bool(_rec.get("draftDirty317"))))
            return {"ok":True,"status":_ugc317_wire_status(_rec),
                    "idempotent":False}''')

# Thumbnail sesudah publish = revisi draft kotor.
rep('''                    _rec["updatedAt"]=int(time.time()); save_state(_st)
                    _payload=json.dumps({"ok":True,"thumbnail":_ugc302_thumb_url(_rec)}).encode()''',
    '''                    if _ugc317_publication_status(_rec):
                        _rec["draftDirty317"]=True
                    _rec["updatedAt"]=int(time.time()); save_state(_st)
                    _payload=json.dumps({"ok":True,"thumbnail":_ugc302_thumb_url(_rec)}).encode()''')

# ---------- Builder: panel tetap status internal ----------
rep('''            _m=_ugc302_metadata(_st,_r)
            _m["items"]=len(_r.get("items") or [])''',
    '''            _m=_ugc302_metadata(_st,_r)
            _m["wireStatus317"]=_m.get("status")
            _m["status"]=_ugc317_publication_status(_r) or \\
                str(_r.get("status") or "DRAFT").upper()
            _m["draftDirty317"]=bool(_r.get("draftDirty317"))
            _m["items"]=len(_r.get("items") or [])''')

rep('''            _rec["status"]=_want
            if _want=="ACTIVE" and not _rec.get("publicationId"):''',
    '''            _rec["status"]=_want
            if _want in ("ACTIVE","INACTIVE","ERROR"):
                _rec["publicationStatus317"]=_want
                _rec["draftDirty317"]=False
            else:
                _rec["draftDirty317"]=True
            if _want=="ACTIVE" and not _rec.get("publicationId"):''')
rep('''            if _want=="ACTIVE" and not _rec.get("system") and not any(
                    (not _o.get("deleted")) and (not _o.get("system"))
                    and _o.get("status")=="ACTIVE" and _o.get("featured")
                    for _o in _acts.values()):''',
    '''            if _want=="ACTIVE" and not _rec.get("system") and not any(
                    (not _o.get("deleted")) and (not _o.get("system"))
                    and _ugc317_publication_status(_o)=="ACTIVE"
                    and _o.get("featured")
                    for _o in _acts.values()):''')
rep('''            if _rec.get("status")!="ACTIVE":
                return 400,{"ok":False,"error":"Hanya activity ACTIVE yang bisa jadi portal"}''',
    '''            if _ugc317_publication_status(_rec)!="ACTIVE":
                return 400,{"ok":False,"error":"Hanya activity ACTIVE yang bisa jadi portal"}''')

open(sys.argv[2], "w").write(src)
print("patch v317 ok", len(src))
