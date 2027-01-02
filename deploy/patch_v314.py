import sys
src=open(sys.argv[1]).read()
assert "SERVER_VERSION=313" in src
src=src.replace("SERVER_VERSION=313","SERVER_VERSION=314",1)

PARTY_BLOCK = r'''
# --- v314 HOUSE PARTY + INVITE (dump + probe server asli
# run 53254288596, 2027-01-02) ---
# Dump: PartyEventId Current=0 Start=1 List=2 Stop=3
# Accept=4 GetUser=5; PartyData f1 StartPartyData f2
# PartyId; StartPartyData f1 Owner FriendData f2 Role
# f3 GameServerId; StartPartyRequest f1 eid f2 data
# f3 IsPrivate; List f1 eid f2 Page; Stop f1 eid;
# Accept f1 eid f2 InviterId f3 GameServerId;
# GetUser f1 eid f2 UserId. Respons Current/List
# f1 eid f2 IsSuccess f3 Parties[] f4 Error; Start/Stop
# f1 eid f2 OwnerUserId f3 IsSuccess f4 Error f5 PartyId;
# Accept/GetUser f1 eid f2 IsSuccess f3 Error f4 Party.
# Probe asli membuktikan: current kosong = 1001 saja
# (eid0/error default absen), current = party di game
# server/room yang sama; list page0 publik global;
# start publik/private sukses PartyId owner_epochms;
# private TIDAK muncul list tetapi get/accept tetap
# sukses bila tahu owner+gsid; get party tidak ada =
# eid5 + error Java IllegalStateException persis;
# accept party memberi tahu owner invite ACCEPTED;
# invite send sukses = payload kosong, penerima dapat
# notifikasi eid3 FriendData+gsid+type, decline ->
# pengirim DECLINED tanpa balasan langsung, accept ->
# penerima gsid + pengirim ACCEPTED; stop sukses
# disiarkan ke room yang sama (party orang lain yang
# berhenti terlihat di sesi probe), stop kedua tanpa
# balasan. Dump+probe TIDAK menemukan pesan reward,
# timer, leave, atau kick party: party asli hanya
# daftar + undangan + teleport ke rumah/server owner.
# Kick hanya aksi panel mini terlabel (putus sesi tamu
# di room party), bukan pesan protokol karangan.
PARTIES314={}; INVITES314={}; PARTY_GRANTS314={}
_party314_lock=threading.RLock()
def _party314_gsid(room):
    room=str(room or "world")
    if room.startswith("activity:"):
        return "local::pkxd-mini-activity-%s::%d"%(room[9:17],room_id_of(room))
    return "pkxd-mini-"+room
def _party314_friend(acc,online=True):
    acc=acc or {}
    skin=list(acc.get("skin") or [255,208,176])
    while len(skin)<3: skin.append(176)
    out=(pb_str(1,str(acc.get("userId") or ""))
         +pb_str(2,str(acc.get("nickname") or ""))
         +pb_msg(3,pb_int(1,int(skin[0]))+pb_int(2,int(skin[1]))
                    +pb_int(3,int(skin[2]))))
    if online: out+=pb_bool(4,True)
    items=[int(x or 0) for x in (acc.get("equipped") or []) if int(x or 0)]
    if items: out+=pb_packed_ints(5,items[:64])
    hair=int(acc.get("hairStyle",0) or 0)
    if hair: out+=pb_int(6,hair)
    return out
def _party314_data(p):
    acc=account_by_uid(p["owner"]) or {"userId":p["owner"]}
    role=int(acc.get("role",0) or 0)
    start=pb_msg(1,_party314_friend(acc,True))
    if role: start+=pb_int(2,role)
    start+=pb_str(3,p["gsid"])
    return pb_msg(1,start)+pb_str(2,p["partyId"])
def _party314_prune():
    now=time.time(); stopped=[]
    with _party314_lock:
        for key in list(INVITES314):
            if now-float(INVITES314[key].get("at",0))>300:
                del INVITES314[key]
        for key in list(PARTY_GRANTS314):
            if PARTY_GRANTS314[key]<now: del PARTY_GRANTS314[key]
        for owner in list(PARTIES314):
            p=PARTIES314[owner]
            sess=session_by_uid(owner)
            if sess:
                p["room"]=str(sess.get("room") or "world")
                p["gsid"]=_party314_gsid(p["room"])
                p["ownerSeenAt"]=now
            elif now-float(p.get("ownerSeenAt",p.get("startedAt",now)))>180:
                stopped.append(dict(p)); del PARTIES314[owner]
            for guest in list((p.get("guests") or {})):
                if (not session_by_uid(guest)
                        and now-float(p["guests"][guest])>180):
                    p["guests"].pop(guest,None)
    for p in stopped:
        _party314_broadcast_stop(p,"owner-offline")
    return stopped
def _party314_get(owner):
    _party314_prune()
    with _party314_lock:
        p=PARTIES314.get(str(owner or ""))
        return dict(p) if p else None
def _party314_broadcast_stop(p,reason):
    payload=event(8,"party",pb_int(1,3)+pb_str(2,p["owner"])
                  +pb_bool(3,True)+pb_str(5,p["partyId"]))
    targets={}
    with _sess_lock:
        for x in SESSIONS.values():
            if (x.get("joined") and x.get("send")
                    and str(x.get("room") or "world")==str(p.get("room") or "world")):
                targets[int(x["pid"])]=dict(x)
    for uid in [p["owner"]]+list((p.get("guests") or {}).keys()):
        for x in sessions_by_uid(uid): targets[int(x["pid"])]=x
    sent=0
    for x in targets.values():
        try: x["send"](frame(payload)); sent+=1
        except Exception: pass
    log_block("party-v314","stop broadcast owner=%s party=%s alasan=%s terkirim=%d"%(
        p["owner"][:8],p["partyId"][-13:],reason,sent))
    return sent
def _party314_stop(owner,reason):
    owner=str(owner or "")
    with _party314_lock:
        p=PARTIES314.pop(owner,None)
        for key in list(INVITES314):
            if key[0]==owner: del INVITES314[key]
        for key in list(PARTY_GRANTS314):
            if key[0]==owner: del PARTY_GRANTS314[key]
    if not p: return None
    _party314_broadcast_stop(dict(p),reason)
    return p
def _party314_can_enter(uid,owner):
    uid=str(uid or ""); owner=str(owner or "")
    if not uid or not owner or uid==owner: return True
    _party314_prune()
    with _party314_lock:
        if PARTY_GRANTS314.get((owner,uid),0)>time.time(): return True
        p=PARTIES314.get(owner)
        if not p: return False
        if uid in (p.get("guests") or {}): return True
        if uid in (p.get("invites") or {}): return True
        return not p.get("private")
def _party314_session_bind(uid,room):
    uid=str(uid or "")
    with _party314_lock:
        p=PARTIES314.get(uid)
        if p:
            p["room"]=str(room or "world")
            p["gsid"]=_party314_gsid(p["room"])
            p["ownerSeenAt"]=time.time()
def _party314_disconnect(uid):
    uid=str(uid or "")
    if not uid or session_by_uid(uid): return
    with _party314_lock:
        p=PARTIES314.get(uid)
        if p: p["ownerSeenAt"]=time.time()
    log_block("party-v314","disconnect uid=%s party/guest grace=180dtk reconnect"%uid[:8])
def _party314_handle(eid,f,data):
    me=str(LAST_UID[0] or "")
    acc=current_account() or {}
    _party314_prune()
    if eid==0:  # CurrentServerParties: room/game server sama
        room=sess_room()
        with _party314_lock:
            rows=[dict(p) for p in PARTIES314.values()
                  if str(p.get("room") or "world")==room]
        rows.sort(key=lambda p:-float(p.get("startedAt",0)))
        out=pb_bool(2,True)+b"".join(pb_msg(3,_party314_data(p)) for p in rows)
        log_block("party-v314","current uid=%s room=%s party=%d"%(me[:8],room,len(rows)))
        return out
    if eid==1:  # StartParty
        if not me or not acc.get("userId"):
            return pb_int(1,1)+pb_str(2,me)+pb_str(4,"Sesi tidak valid")+pb_str(5,"")
        is_private=bool(f_int(f,3,0))
        room=sess_room(); now=time.time()
        with _party314_lock:
            old=PARTIES314.get(me)
            party_id=(old or {}).get("partyId") or ("%s_%d"%(me,int(now*1000)))
            guests=dict((old or {}).get("guests") or {})
            invites=dict((old or {}).get("invites") or {})
            started=float((old or {}).get("startedAt",now))
            # Owner yang tadinya tamu party lain keluar dari
            # daftar tamu itu (satu party aktif per akun).
            for other in PARTIES314.values():
                if other["owner"]!=me:
                    (other.get("guests") or {}).pop(me,None)
            PARTIES314[me]={"owner":me,"partyId":party_id,
                "private":is_private,"room":room,
                "gsid":_party314_gsid(room),"startedAt":started,
                "ownerSeenAt":now,"guests":guests,"invites":invites}
        log_block("party-v314","start owner=%s private=%s room=%s party=%s idempotent=%s"%(
            me[:8],is_private,room,party_id[-13:],bool(old)))
        return pb_int(1,1)+pb_str(2,me)+pb_bool(3,True)+pb_str(5,party_id)
    if eid==2:  # ListParties publik, page 20 (probe page0=16)
        page=max(0,min(1000,f_int(f,2,0)))
        with _party314_lock:
            rows=[dict(p) for p in PARTIES314.values() if not p.get("private")]
        rows.sort(key=lambda p:-float(p.get("startedAt",0)))
        rows=rows[page*20:(page+1)*20]
        out=(pb_int(1,2)+pb_bool(2,True)
             +b"".join(pb_msg(3,_party314_data(p)) for p in rows))
        log_block("party-v314","list uid=%s page=%d publik=%d"%(me[:8],page,len(rows)))
        return out
    if eid==3:  # StopParty; tanpa party = tanpa balasan (probe)
        p=_party314_stop(me,"owner")
        if not p:
            log_block("party-v314","stop tanpa party uid=%s tanpa balasan"%me[:8])
        return False
    if eid==4:  # AcceptPartyInvite
        owner=f_str(f,2,""); gsid=f_str(f,3,"")
        p=_party314_get(owner)
        if not p:
            err="java.lang.IllegalStateException: Party of user %s doesn't exist anymore."%owner
            return pb_int(1,4)+pb_str(3,err)
        if gsid and gsid!=p["gsid"]:
            return pb_int(1,4)+pb_str(3,"GameServerId party tidak cocok")
        if _v295_blocked(me,owner):
            return pb_int(1,4)+pb_str(3,"Pemain ini memblokir undangan")
        with _party314_lock:
            live=PARTIES314.get(owner)
            if live is not None and me!=owner:
                live.setdefault("guests",{})[me]=time.time()
                (live.get("invites") or {}).pop(me,None)
            PARTY_GRANTS314[(owner,me)]=time.time()+3600
            INVITES314.pop((owner,me,1),None)
        if me!=owner:
            send_to_uid(owner,event(8,"invite",pb_int(1,2)+pb_str(2,"ACCEPTED")))
        log_block("party-v314","accept guest=%s owner=%s private=%s room=%s"%(
            me[:8],owner[:8],bool(p.get("private")),p.get("room")))
        return pb_int(1,4)+pb_bool(2,True)+pb_msg(4,_party314_data(p))
    if eid==5:  # GetUserParty
        owner=f_str(f,2,""); p=_party314_get(owner)
        if not p:
            err="java.lang.IllegalStateException: Party of user %s doesn't exist anymore."%owner
            log_block("party-v314","get owner=%s tidak ada"%owner[:8])
            return pb_int(1,5)+pb_str(3,err)
        return pb_int(1,5)+pb_bool(2,True)+pb_msg(4,_party314_data(p))
    log_block("party-v314","eid tak dikenal=%d hex=%s"%(eid,data[:96].hex()))
    return pb_int(1,eid)+pb_str(3,"Party event tidak dikenal")
def _invite314_handle(eid,f,data):
    me=str(LAST_UID[0] or ""); acc=current_account() or {}
    _party314_prune()
    if eid==0:  # SendInvite f2 receiver f3 type Server0 Party1 Public2
        receiver=f_str(f,2,""); itype=f_int(f,3,0)
        if itype not in (0,1,2):
            return pb_str(2,"Tipe undangan tidak dikenal")
        if not receiver or receiver==me or not account_by_uid(receiver):
            return pb_str(2,"Pemain tujuan tidak ditemukan")
        if _v295_blocked(me,receiver):
            return pb_str(2,"Pemain ini memblokir undangan")
        if not session_by_uid(receiver):
            return pb_str(2,"Pemain tujuan tidak online")
        if itype==1 and not _party314_get(me):
            return pb_str(2,"Mulai House Party dulu sebelum mengundang")
        if not _v295_rate("invite314",20,60):
            return pb_str(2,"Terlalu banyak undangan, tunggu sebentar")
        room=sess_room(); gsid=_party314_gsid(room); now=time.time()
        with _party314_lock:
            INVITES314[(me,receiver,itype)]={"gsid":gsid,"room":room,"at":now}
            p=PARTIES314.get(me)
            if p is not None:
                p.setdefault("invites",{})[receiver]=now
        note=pb_int(1,3)+pb_msg(2,_party314_friend(acc,True))+pb_str(3,gsid)
        if itype: note+=pb_int(4,itype)
        sent=send_to_uid(receiver,event(8,"invite",note))
        log_block("invite-v314","send dari=%s ke=%s type=%d room=%s terkirim=%s"%(
            me[:8],receiver[:8],itype,room,sent))
        return b"" if sent else pb_str(2,"Pemain tujuan tidak online")
    if eid==1:  # AcceptInvite f2 inviter f3 gsid
        inviter=f_str(f,2,""); gsid=f_str(f,3,"")
        with _party314_lock:
            keys=[k for k in INVITES314 if k[0]==inviter and k[1]==me]
            invite=dict(INVITES314[keys[0]]) if keys else None
            for k in keys: del INVITES314[k]
        p=_party314_get(inviter)
        sess=session_by_uid(inviter)
        if not sess and not p:
            log_block("invite-v314","accept gagal guest=%s inviter=%s offline/tanpa undangan"%(
                me[:8],inviter[:8]))
            return pb_int(1,1)
        room=str((sess or {}).get("room") or (p or {}).get("room") or "world")
        target_gsid=_party314_gsid(room)
        if gsid and invite and gsid!=invite.get("gsid") and gsid!=target_gsid:
            log_block("invite-v314","accept gsid beda guest=%s inviter=%s"%(me[:8],inviter[:8]))
        with _party314_lock:
            PARTY_GRANTS314[(inviter,me)]=time.time()+3600
            live=PARTIES314.get(inviter)
            if live is not None and me!=inviter:
                live.setdefault("guests",{})[me]=time.time()
                (live.get("invites") or {}).pop(me,None)
        if me!=inviter:
            send_to_uid(inviter,event(8,"invite",pb_int(1,2)+pb_str(2,"ACCEPTED")))
        log_block("invite-v314","accept guest=%s inviter=%s room=%s party=%s"%(
            me[:8],inviter[:8],room,bool(p)))
        return pb_int(1,1)+pb_str(2,target_gsid)
    if eid==2:  # DeclineInvite, tanpa balasan langsung (probe)
        inviter=f_str(f,2,"")
        with _party314_lock:
            for k in [k for k in INVITES314 if k[0]==inviter and k[1]==me]:
                del INVITES314[k]
            p=PARTIES314.get(inviter)
            if p is not None: (p.get("invites") or {}).pop(me,None)
        if inviter and inviter!=me:
            send_to_uid(inviter,event(8,"invite",pb_int(1,2)+pb_str(2,"DECLINED")))
        log_block("invite-v314","decline guest=%s inviter=%s"%(me[:8],inviter[:8]))
        return False
    log_block("invite-v314","eid tak dikenal=%d hex=%s"%(eid,data[:96].hex()))
    return pb_int(1,eid)+pb_str(2,"Invite event tidak dikenal")
def _party314_admin_summary():
    _party314_prune(); now=time.time(); rows=[]
    with _party314_lock:
        parties=[dict(p) for p in PARTIES314.values()]
        invites=dict(INVITES314)
    for p in sorted(parties,key=lambda x:-float(x.get("startedAt",0))):
        owner_acc=account_by_uid(p["owner"]) or {}
        guests=[]
        for uid,at in sorted((p.get("guests") or {}).items(),key=lambda x:x[1]):
            gacc=account_by_uid(uid) or {}
            sess=session_by_uid(uid)
            guests.append({"uid":uid,"nickname":str(gacc.get("nickname") or ""),
                "online":bool(sess),
                "inRoom":bool(sess and str(sess.get("room") or "world")==str(p.get("room") or "world")),
                "acceptedAt":int(at)})
        pending=[]
        for (inviter,receiver,itype),inv in invites.items():
            if inviter!=p["owner"]: continue
            racc=account_by_uid(receiver) or {}
            pending.append({"uid":receiver,
                "nickname":str(racc.get("nickname") or ""),
                "type":int(itype),"at":int(inv.get("at",0))})
        rows.append({"ownerUid":p["owner"],
            "ownerNickname":str(owner_acc.get("nickname") or ""),
            "partyId":p["partyId"],"private":bool(p.get("private")),
            "room":str(p.get("room") or "world"),"gameServerId":p["gsid"],
            "startedAt":int(p.get("startedAt",now)),
            "ageSecs":max(0,int(now-float(p.get("startedAt",now)))),
            "ownerOnline":bool(session_by_uid(p["owner"])),
            "guests":guests,"invites":pending})
    return {"parties":rows,"count":len(rows),
            "note":"Game asli tidak punya pesan reward/timer/leave/kick party; kick panel mini memutus sesi tamu di room party."}
def _party314_kick_guest(owner,guest):
    owner=str(owner or ""); guest=str(guest or "")
    with _party314_lock:
        p=PARTIES314.get(owner)
        if not p: return None
        room=str(p.get("room") or "world")
        (p.get("guests") or {}).pop(guest,None)
        (p.get("invites") or {}).pop(guest,None)
        PARTY_GRANTS314.pop((owner,guest),None)
        for k in [k for k in INVITES314 if k[0]==owner and k[1]==guest]:
            del INVITES314[k]
    kicked=0
    with _sess_lock:
        targets=[dict(x) for x in SESSIONS.values()
                 if x.get("joined") and str(x.get("uid") or "")==guest
                 and str(x.get("room") or "world")==room]
    for x in targets:
        conn=x.get("conn")
        try:
            if conn is not None:
                try: conn.shutdown(socket.SHUT_RDWR)
                except Exception: pass
                conn.close()
            else:
                with _sess_lock: SESSIONS.pop(int(x["pid"]),None)
            kicked+=1
        except Exception:
            pass
    log_block("party-v314","panel kick guest=%s owner=%s room=%s sesi_diputus=%d"%(
        guest[:8],owner[:8],room,kicked))
    return kicked
def _party314_admin_action(obj):
    action=str(obj.get("action") or "")
    if action not in ("party_stop","party_kick_guest"):
        return None
    owner=str(obj.get("ownerUid") or "")
    p=_party314_get(owner)
    if not p:
        return 404,{"ok":False,"error":"House Party tidak ditemukan"}
    owner_acc=account_by_uid(owner) or {}
    if action=="party_stop":
        _party314_stop(owner,"panel")
        with _state_lock:
            st=load_state()
            _admin_audit(st,"party","Hentikan House Party",
                         str(owner_acc.get("nickname") or owner[:8]),
                         "party %s"%(p.get("partyId") or ""))
            save_state(st)
        return 200,{"ok":True,
            "message":"House Party %s dihentikan."%str(owner_acc.get("nickname") or owner[:8]),
            "party":_party314_admin_summary(),
            "broadcast":["stop party ke room + tamu"]}
    guest=str(obj.get("guestUid") or "")
    if not guest or guest==owner:
        return 400,{"ok":False,"error":"Tamu tidak valid"}
    kicked=_party314_kick_guest(owner,guest)
    guest_acc=account_by_uid(guest) or {}
    with _state_lock:
        st=load_state()
        _admin_audit(st,"party","Kick tamu House Party",
                     str(guest_acc.get("nickname") or guest[:8]),
                     "owner %s sesi diputus %d"%(owner[:8],int(kicked or 0)))
        save_state(st)
    return 200,{"ok":True,
        "message":"Tamu %s dikeluarkan dari party (%d sesi diputus)."%(
            str(guest_acc.get("nickname") or guest[:8]),int(kicked or 0)),
        "party":_party314_admin_summary(),
        "broadcast":["kick tamu party panel mini"]}
'''

anchor="RELAY_VAR_KEYS="
assert anchor in src
src=src.replace(anchor,PARTY_BLOCK+"\n"+anchor,1)

# session_bind: party owner pindah room/gsid mengikuti sesi
old='        sess.setdefault("room","world")\n'
assert old in src
src=src.replace(old,old+'        try: _party314_session_bind(uid,sess.get("room"))\n        except Exception: pass\n',1)

# allocation: tamu party/undangan boleh masuk private room owner
old1='''            if (_droom295.startswith("private:")
                    and not _v295_is_friend(_uid,_dest)):'''
new1='''            if (_droom295.startswith("private:")
                    and not _v295_is_friend(_uid,_dest)
                    and not _party314_can_enter(_uid,_dest)):'''
assert old1 in src
src=src.replace(old1,new1,1)
old2='''            if (_owner295!=str(_uid)
                    and not _v295_is_friend(_uid,_owner295)):'''
new2='''            if (_owner295!=str(_uid)
                    and not _v295_is_friend(_uid,_owner295)
                    and not _party314_can_enter(_uid,_owner295)):'''
assert old2 in src
src=src.replace(old2,new2,1)

# panel state + action
old='"ugc":_ugc302_admin_summary()}'
assert old in src
src=src.replace(old,'"ugc":_ugc302_admin_summary(),"party":_party314_admin_summary()}',1)
old='''    _ugc302_admin=_ugc302_admin_action(obj)
    if _ugc302_admin is not None:
        return _ugc302_admin if isinstance(_ugc302_admin,tuple) else (200,_ugc302_admin)'''
assert old in src
src=src.replace(old,old+'''
    _party314_admin=_party314_admin_action(obj)
    if _party314_admin is not None:
        return _party314_admin''',1)

# route party/invite asli menggantikan stub
old='    if name=="party": return name,pb_int(1,eid)+pb_bool(2,False)+pb_str(3,"Tidak tersedia di server mini")'
assert old in src
src=src.replace(old,'''    if name=="party":
        _party314_resp=_party314_handle(eid,f,data)
        return False if _party314_resp is False else (name,_party314_resp)''',1)
old='    if name=="invite": return name,pb_int(1,eid)+pb_str(2,"Tidak tersedia di server mini")'
assert old in src
src=src.replace(old,'''    if name=="invite":
        _invite314_resp=_invite314_handle(eid,f,data)
        return False if _invite314_resp is False else (name,_invite314_resp)''',1)

# disconnect grace party/guest
old='''            try: _parade_disconnect(_luid)
            except Exception as _e289: log_block("parade-v292","disconnect cleanup gagal %r"%_e289)'''
assert old in src
src=src.replace(old,old+'''
            try: _party314_disconnect(_luid)
            except Exception as _e314: log_block("party-v314","disconnect cleanup gagal %r"%_e314)''',1)

# --- Panel HTML House Party ---
old="builder:['Builder/UGC','box'],server:['Kontrol server','server']"
assert old in src
src=src.replace(old,"builder:['Builder/UGC','box'],party:['House Party','users'],server:['Kontrol server','server']",1)
old="const counts={players:accs().length,store:pkgs().length,inventory:accs().reduce((n,a)=>n+(a.ownedCount||0),0),logs:(S?.audit||[]).length}"
assert old in src
src=src.replace(old,"const counts={players:accs().length,store:pkgs().length,inventory:accs().reduce((n,a)=>n+(a.ownedCount||0),0),party:(S?.party?.parties||[]).length,logs:(S?.audit||[]).length}",1)
old="['players','inventory','store','economy','moderation','events','builder']"
assert old in src
src=src.replace(old,"['players','inventory','store','economy','moderation','events','builder','party']",1)
old="builder:renderBuilder,server:renderServer"
assert old in src
src=src.replace(old,"builder:renderBuilder,party:renderParty,server:renderServer",1)

PARTY_JS=r'''
function partyAge(secs){secs=Math.max(0,Number(secs||0));const m=Math.floor(secs/60),s=secs%60;return m?m+' mnt '+s+' dtk':s+' dtk'}
function renderParty(){
 const rows=(S.party&&S.party.parties)||[];
 const cards=rows.map(p=>{
  const guests=(p.guests||[]).map(g=>`<div class="mini-row"><span class="grow"><strong>${esc(g.nickname||g.uid)}</strong><br><small class="muted">${g.online?(g.inRoom?'Online di room party':'Online di room lain'):'Offline (grace reconnect)'} · masuk ${new Date(g.acceptedAt*1000).toLocaleString('id-ID')}</small></span><button class="btn btn-sm btn-danger" onclick="partyKick('${esc(p.ownerUid)}','${esc(g.uid)}')">Kick tamu</button></div>`).join('');
  const invites=(p.invites||[]).map(g=>`<div class="mini-row"><span class="grow"><strong>${esc(g.nickname||g.uid)}</strong><br><small class="muted">Undangan menunggu · tipe ${num(g.type)} · ${new Date(g.at*1000).toLocaleString('id-ID')}</small></span></div>`).join('');
  return `<article class="card"><div class="card-body">
   <div class="between"><h3>${esc(p.ownerNickname||p.ownerUid)}</h3>${badge(p.private?'Private':'Publik',p.private?'gray':'green',true)}</div>
   <p class="muted small">${p.ownerOnline?'Owner online':'Owner offline (grace 180 dtk)'} · umur ${partyAge(p.ageSecs)} · ${(p.guests||[]).length} tamu · ${(p.invites||[]).length} undangan menunggu</p>
   <p class="small wrap-anywhere">Party ${esc(p.partyId)}<br>Room ${esc(p.room)}<br>GameServer ${esc(p.gameServerId)}</p>
   <div class="card-actions"><button class="btn btn-sm btn-danger" onclick="partyStop('${esc(p.ownerUid)}')">Hentikan party</button></div>
   <h3>Tamu</h3><div class="mini-list">${guests||'<p class="muted">Belum ada tamu yang menerima.</p>'}</div>
   <h3>Undangan menunggu</h3><div class="mini-list">${invites||'<p class="muted">Tidak ada undangan menunggu.</p>'}</div>
  </div></article>`}).join('');
 return heading('House Party','Party aktif, owner, tamu, undangan menunggu, stop, dan kick tamu panel. Game asli tidak punya pesan reward/timer/leave/kick party; kick di sini memutus sesi tamu di room party.')
  +(cards||emptyState('Belum ada House Party','Mulai party dari rumah di game, lalu refresh panel.'));
}
async function partyStop(ownerUid){try{await act({action:'party_stop',ownerUid});toast('House Party dihentikan')}catch(e){}}
async function partyKick(ownerUid,guestUid){try{await act({action:'party_kick_guest',ownerUid,guestUid});toast('Tamu dikeluarkan dari party')}catch(e){}}
'''
anchor="function renderBuilder(){"
assert anchor in src
src=src.replace(anchor,PARTY_JS+"\n"+anchor,1)

open(sys.argv[2],"w").write(src)
print("patch v314 ok",len(src))
