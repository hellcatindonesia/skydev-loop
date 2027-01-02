#!/usr/bin/env python3
# v304 teleport Builder loading: samakan allocation activity +
# login activity dengan probe server asli run 53239361587.
import sys
src = open(sys.argv[1], encoding="utf-8").read()
def rep(old, new, n=1):
    global src
    assert src.count(old) == n, (old[:80], src.count(old))
    src = src.replace(old, new)

rep("SERVER_VERSION=303", "SERVER_VERSION=304")

# 1) Allocation activity: gsid datacenter::server::roomId numerik
#    (asli digitalocean-nyc3-02::pkxd-tb-prod-...::89, JoinedRoom
#    room=89), tanpa gameServerUdpPort (asli tidak mengirimnya).
rep('''        _mm=MATCHES.get(PENDING_MATCH.get(str(_uid),"")) if _uid and _room.startswith("match:") else None
        _resp={"successful":True,"gameServerId":(_mm["gameServerId"] if _mm else "pkxd-mini-"+_room),"gameServerEngine":"TOXIC_BIRD","gameServerProtocolVersion":"1.95.0","gameServerAddress":PUBLIC_HOST,"gameServerHosts":[PUBLIC_HOST],"gameServerPort":TCP_PORT,"gameServerUdpPort":UDP_PORT,"gameServerType":(_MM_NAME.get(_mm["lobby"],"DEFAULT") if _mm else ("ACTIVITY" if "activity" in path or _act else "DEFAULT")),"gameServerDatacenterId":"local"}
        if _owner: _resp["gameServerOwnerId"]=_owner
        return _resp''',
'''        _mm=MATCHES.get(PENDING_MATCH.get(str(_uid),"")) if _uid and _room.startswith("match:") else None
        _is_act304=bool(_act) or "activity" in path
        _gsid304=(_mm["gameServerId"] if _mm else
                  ("local::pkxd-mini-activity-%s::%d"%(_act[:8],room_id_of(_room)) if _is_act304
                   else "pkxd-mini-"+_room))
        _resp={"successful":True,"gameServerId":_gsid304,"gameServerEngine":"TOXIC_BIRD","gameServerProtocolVersion":"1.95.0","gameServerAddress":PUBLIC_HOST,"gameServerHosts":[PUBLIC_HOST],"gameServerPort":TCP_PORT,"gameServerType":(_MM_NAME.get(_mm["lobby"],"DEFAULT") if _mm else ("ACTIVITY" if _is_act304 else "DEFAULT")),"gameServerDatacenterId":"local"}
        if not _is_act304: _resp["gameServerUdpPort"]=UDP_PORT
        if _owner: _resp["gameServerOwnerId"]=_owner
        if _is_act304:
            log_block("ugc-v304","allocation activity gsid=%s room_id=%d udp_absen=True"%(_gsid304,room_id_of(_room)))
        return _resp''')

# 2) ActivityItem: Position/Rotation selalu hadir (asli rotation
#    hadir len0 saat nol), ColorId selalu hadir.
rep('''def _ugc302_item_bytes(it):
    _out=b""
    if int(it.get("id",0) or 0): _out+=pb_int(1,int(it["id"]))
    _pos=_ugc302_vec_bytes(it.get("position"))
    if _pos: _out+=pb_msg(2,_pos)
    _rot=_ugc302_vec_bytes(it.get("rotation"))
    if _rot: _out+=pb_msg(3,_rot)
    if int(it.get("colorId",0) or 0): _out+=pb_int(4,int(it["colorId"]))''',
'''def _ugc302_item_bytes(it):
    _out=b""
    if int(it.get("id",0) or 0): _out+=pb_int(1,int(it["id"]))
    _out+=pb_msg(2,_ugc302_vec_bytes(it.get("position")))
    _out+=pb_msg(3,_ugc302_vec_bytes(it.get("rotation")))
    _out+=pb_int(4,int(it.get("colorId",-1) if it.get("colorId") is not None else -1))''')

# 3) bulk vars activity: tanpa var rumah i/s/ht/h.
rep("def bulk_vars(player_id, user_id, acc=None, slot=None, own_login=False):",
    "def bulk_vars(player_id, user_id, acc=None, slot=None, own_login=False, activity=False):")
rep('''    frames=[]
    for k,v in vars_.items():
        kb=k.encode(); d=typed(v)
        frames.append(event(8,"tbulv",struct.pack(">i",player_id)+struct.pack(">i",len(kb))+kb+d))
    return frames  # v64: daftar frame tbulv satu-satu urutan asli''',
'''    if activity:
        for _hk in ("i","s","ht","h"): vars_.pop(_hk,None)
    frames=[]
    for k,v in vars_.items():
        kb=k.encode(); d=typed(v)
        frames.append(event(8,"tbulv",struct.pack(">i",player_id)+struct.pack(">i",len(kb))+kb+d))
    return frames  # v64: daftar frame tbulv satu-satu urutan asli''')
rep("def bulk_vars_b(player_id, user_id, acc=None, slot=None, aaa=None):",
    "def bulk_vars_b(player_id, user_id, acc=None, slot=None, aaa=None, activity=False):")
rep('''    body=struct.pack(">i",player_id)
    for k,v in vars_.items():
        kb=k.encode(); d=typed(v)
        body+=struct.pack(">i",len(kb))+kb+struct.pack(">i",len(d))+d
    return event(8,"tbulvb",body)''',
'''    if activity:
        for _hk in ("i","s","ht","h"): vars_.pop(_hk,None)
    body=struct.pack(">i",player_id)
    for k,v in vars_.items():
        kb=k.encode(); d=typed(v)
        body+=struct.pack(">i",len(kb))+kb+struct.pack(">i",len(d))+d
    return event(8,"tbulvb",body)''')
rep("def spawn_var_frames(player_id, user_id, acc=None, slot=None, aaa=None):",
    "def spawn_var_frames(player_id, user_id, acc=None, slot=None, aaa=None, activity=False):")
rep('''    keep={"i","l","sr","s","ht","k","m","j","ap","D","rt","y","pl","hs","hw","ds","ct","sdd","brp","bp","o","po","I"}  # v130 +ds: pendatang streak-nya terlihat pemain lama''',
'''    keep={"i","l","sr","s","ht","k","m","j","ap","D","rt","y","pl","hs","hw","ds","ct","sdd","brp","bp","o","po","I"}  # v130 +ds: pendatang streak-nya terlihat pemain lama
    if activity: keep-={"i","s","ht","h"}''')
rep("    for fr in bulk_vars(player_id,user_id,acc,slot=slot):",
    "    for fr in bulk_vars(player_id,user_id,acc,slot=slot,activity=activity):")
rep('''    _kb=b"h"; frames.append(event(8,"tbulv",struct.pack(">i",player_id)+struct.pack(">i",len(_kb))+_kb+typed(bool(((acc or {}).get("house") or {}).get("editing",False)))))  # v205 h spawn''',
'''    if not activity:
        _kb=b"h"; frames.append(event(8,"tbulv",struct.pack(">i",player_id)+struct.pack(">i",len(_kb))+_kb+typed(bool(((acc or {}).get("house") or {}).get("editing",False)))))  # v205 h spawn''')

# pemanggil: login, announce, ensure_spawn
rep('send(frame(bulk_vars_b(_o["pid"],_o.get("uid"),_oacc,slot=_vslot,aaa=_o.get("aaa"))))',
    'send(frame(bulk_vars_b(_o["pid"],_o.get("uid"),_oacc,slot=_vslot,aaa=_o.get("aaa"),activity=_myroom.startswith("activity:"))))')
rep('for _bv in bulk_vars(_pid,uid,acc,slot=_slot,own_login=True): send(frame(_bv))  # v117 own i=slot global; v274 own D/rt netral hanya Influencer',
    'for _bv in bulk_vars(_pid,uid,acc,slot=_slot,own_login=True,activity=_myroom.startswith("activity:")): send(frame(_bv))  # v117 own i=slot global; v304 activity tanpa var rumah')
rep('_frames=spawn_var_frames(_pid,_uid,_acc,slot=_slot,aaa=_me.get("aaa"))',
    '_frames=spawn_var_frames(_pid,_uid,_acc,slot=_slot,aaa=_me.get("aaa"),activity=str(_me.get("room") or "").startswith("activity:"))')
rep('for _fr in spawn_var_frames(subject["pid"],subject.get("uid"),_acc,slot=_slot,aaa=subject.get("aaa")):',
    'for _fr in spawn_var_frames(subject["pid"],subject.get("uid"),_acc,slot=_slot,aaa=subject.get("aaa"),activity=str(subject.get("room") or "").startswith("activity:")):',2)

# role refresh: jangan kirim i/h/ht/s di sesi activity
rep('''        try:
            for _k,_v in _vals: send0(v273_own_var_frame(pid,_k,_v))''',
'''        if str(_s.get("room") or "").startswith("activity:"):
            _vals=[(_k,_v) for _k,_v in _vals if _k not in ("i","h","ht","s")]
        try:
            for _k,_v in _vals: send0(v273_own_var_frame(pid,_k,_v))''')

# log get-activity ukuran byte
rep('''            log_block("ugc-v302","activity/get id=%s owner=%s status=%s items=%d visits=%d counted=%s"%(
                str(_rec.get("id"))[:8],_owner,_rec.get("status"),
                len(_rec.get("items") or []),int(_rec.get("visits",0) or 0),_counted))
            return _resp,pb_msg(1,_ugc302_data_bytes(_rec,published=_published))''',
'''            _data304=_ugc302_data_bytes(_rec,published=_published)
            log_block("ugc-v304","activity/get id=%s owner=%s status=%s items=%d rooms=%d type=%s data_len=%d visits=%d counted=%s"%(
                str(_rec.get("id"))[:8],_owner,_rec.get("status"),
                len(_rec.get("items") or []),len(_rec.get("rooms") or []),
                _rec.get("type"),len(_data304),
                int(_rec.get("visits",0) or 0),_counted))
            return _resp,pb_msg(1,_data304)''')

open(sys.argv[2], "w", encoding="utf-8").write(src)
print("patch v304 OK", len(src))
