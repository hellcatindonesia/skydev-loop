import sys
src=open(sys.argv[1]).read()
def rep(old,new,cnt=1):
    global src
    assert src.count(old)>=cnt,(old[:80],src.count(old))
    src=src.replace(old,new,cnt)
rep("SERVER_VERSION=310","SERVER_VERSION=311")
# --- generic PossibleRewards tabel asli probe 53246680996: 370/500/750 ---
rep('''def _mg_possible_rewards(acc):
    # Rewards/BoostedRewards = daftar Money peringkat; nilai
    # mini terlabel mengikuti minigameCoins.
    c=_mg_coins()
    vals=[c,max(0,c*2//3),max(0,c//3)]
    return vals''','''def _mg_possible_rewards(acc):
    # v311 tabel ASLI probe 53246680996 generic PossibleRewards:
    # Rewards=BoostedRewards=[370,500,750] koin untuk semua
    # gameId kandidat (slope/mega-ramp/dll), buff koefisien 1.
    return [370,500,750]''')
# --- ll: WatchGameLobby + Slope lobby echo/join ---
rep('''    if lobby in ("PetParadeMatchLobby",):
        return "ll",pb_str(2,lobby)''','''    if lobby in ("PetParadeMatchLobby","WatchGameLobby"):
        # v311 WatchGameLobby di-echo server asli (probe 53246809920)
        return "ll",pb_str(2,lobby)
    if lobby in ("SlopeQueueLobby","SlopeMatchLobby"):
        v311_slope_join(me)
        return "ll",pb_str(2,lobby)''')
# --- Slope queued handler + dispatch sebelum genericGameReward ---
slope_code = '''
    if name in ("slope","slopeGame","minigame/slope","minigame/slopeGame"):
        return v311_slope(name,data,f,eid)
'''
rep('    if name=="genericGameReward":', slope_code+'    if name=="genericGameReward":')
# fungsi slope disisipkan sebelum mechanic_response
slope_fn = '''
# --- v311 SLOPE queued minigame (seperti Crazy Run) + Mega Ramp ---
# Dump: SlopeMinigameController:QueuedMinigameController,
# ToxicBirdQueuedMinigameMechanic key per game. Proto
# QueuedMinigame client Join0 Quit1 Finish2 GetState3
# Possible4; server JoinResp0 GetStateResp1 LobbyStarted2
# MatchStarted3 MatchEnded4 PossibleResp5 CollectResp6;
# MatchInfo f1 Seed f2 LobbyOpenedTime f3 StartTime f4
# EndTime f5 TimeToStart f6 Players[]. Probe asli route
# kandidat diam (slope mungkin tidak aktif di world probe),
# jadi route slope/slopeGame dijawab bentuk dump persis.
# Lobby 15dtk + durasi 120dtk = mini terlabel (pola Pet
# Parade lobby15). Reward tabel asli generic 370/500/750.
_SLOPE311={}; _slope311_lock=threading.RLock()
V311_SLOPE_LOBBY_SECS=15; V311_SLOPE_DURATION=120
def _v311_match_info(g):
    now_ms=int(time.time()*1000)
    out=pb_int(1,int(g["seed"]))+pb_int(2,int(g["openedMs"]))
    out+=pb_int(3,int(g["startMs"]))+pb_int(4,int(g["endMs"]))
    out+=pb_int(5,max(0,int(g["startMs"])-now_ms))
    for u in g["players"]: out+=pb_str(6,u)
    return out
def _v311_slope_game(room,create=False):
    with _slope311_lock:
        g=_SLOPE311.get(room)
        if g and not g.get("closed"): return g
        if not create: return None
        now_ms=int(time.time()*1000)
        g={"room":room,"seed":random.randint(1,2**31-1),
           "openedMs":now_ms,
           "startMs":now_ms+V311_SLOPE_LOBBY_SECS*1000,
           "endMs":now_ms+(V311_SLOPE_LOBBY_SECS+V311_SLOPE_DURATION)*1000,
           "players":{},"state":"lobby","closed":False,"timers":[],
           "finishOrder":0,"id":str(uuid.uuid4())}
        _SLOPE311[room]=g
        return g
def _v311_slope_broadcast(g,eid):
    payload=pb_int(1,eid)+pb_msg(2,_v311_match_info(g))
    sent=0
    for u,p in list(g["players"].items()):
        if p.get("left"): continue
        if _mg_send(u,"slope",payload,pid=p.get("pid"),room=g["room"]): sent+=1
    log_block("slope-v311","broadcast eid=%d state=%s pemain=%d terkirim=%d"%(
        eid,g["state"],len(g["players"]),sent))
    return sent
def _v311_slope_close(g,reason):
    with _slope311_lock:
        if g.get("closed"): return
        g["closed"]=True; g["state"]="inactive"
        for t in g.get("timers") or []:
            try: t.cancel()
            except Exception: pass
        if _SLOPE311.get(g["room"]) is g: _SLOPE311.pop(g["room"],None)
    log_block("slope-v311","tutup match=%s alasan=%s pemain=%d"%(
        g["id"][:8],reason,len(g["players"])))
def _v311_slope_timer(g,delay,fn):
    t=threading.Timer(max(0.1,float(delay)),fn,args=(g,))
    t.daemon=True
    with _slope311_lock: g.setdefault("timers",[]).append(t)
    t.start(); return t
def _v311_slope_start(g):
    with _slope311_lock:
        if g.get("closed") or g["state"]!="lobby": return
        if not [p for p in g["players"].values() if not p.get("left")]:
            _v311_slope_close(g,"lobby kosong"); return
        g["state"]="running"
    _v311_slope_broadcast(g,3)
    _v311_slope_timer(g,V311_SLOPE_DURATION,_v311_slope_end)
def _v311_slope_end(g):
    with _slope311_lock:
        if g.get("closed") or g["state"]!="running": return
        g["state"]="ended"
    _v311_slope_broadcast(g,4)
    _v311_slope_timer(g,60,lambda gg:_v311_slope_close(gg,"selesai"))
def v311_slope_join(uid):
    uid=str(uid); room=sess_room()
    g=_v311_slope_game(room,create=True)
    with _slope311_lock:
        p=g["players"].get(uid)
        if p is None:
            p={"left":False,"finished":False,"collected":False,"pid":ctx_pid()}
            g["players"][uid]=p
            first=len(g["players"])==1
        else:
            p["left"]=False; p["pid"]=ctx_pid(); first=False
        state=g["state"]
    if first and state=="lobby":
        _v311_slope_broadcast(g,2)
        _v311_slope_timer(g,V311_SLOPE_LOBBY_SECS,_v311_slope_start)
    log_block("slope-v311","join pemain=%s room=%s state=%s total=%d"%(
        uid[:8],room,state,len(g["players"])))
    return g
def v311_slope(name,data,f,eid):
    me=str(LAST_UID[0]); room=sess_room()
    if eid==4:  # PossibleRewards
        acc=current_account(); _vals=_mg_possible_rewards(acc)
        out=pb_int(1,5)+pb_msg(2,v235_buff_bytes(acc))
        for _v in _vals: out+=pb_msg(3,money(coins=_v))
        for _v in _vals: out+=pb_msg(4,money(coins=_v))
        log_block("slope-v311","PossibleRewards pemain=%s"%me[:8])
        return "slope",out
    if eid==3:  # GetState
        g=_v311_slope_game(room)
        if g is None:
            now_ms=int(time.time()*1000)
            g={"seed":0,"openedMs":now_ms,"startMs":now_ms,
               "endMs":now_ms,"players":{}}
        return "slope",pb_int(1,1)+pb_msg(2,_v311_match_info(g))
    if eid==0:  # Join
        g=v311_slope_join(me)
        return "slope",pb_int(1,0)+pb_msg(2,_v311_match_info(g))
    if eid==1:  # Quit
        g=_v311_slope_game(room)
        if g is not None:
            with _slope311_lock:
                p=g["players"].get(me)
                if p is not None: p["left"]=True
                alive=[x for x in g["players"].values() if not x.get("left")]
            log_block("slope-v311","quit pemain=%s sisa=%d"%(me[:8],len(alive)))
            if not alive: _v311_slope_close(g,"semua quit")
        return False
    if eid==2:  # Finish -> CollectRewards sekali per match
        g=_v311_slope_game(room)
        acc=current_account()
        if g is None or me not in g["players"] or g["players"][me].get("left"):
            return "slope",pb_int(1,6)+pb_msg(2,_mg_result(False,"Belum join Slope"))
        with _slope311_lock:
            p=g["players"][me]
            if p.get("collected"):
                return "slope",pb_int(1,6)+pb_msg(2,_mg_result(False,"Reward sudah diambil"))
            if g["state"] not in ("running","ended"):
                return "slope",pb_int(1,6)+pb_msg(2,_mg_result(False,"Match belum mulai"))
            p["finished"]=True; p["collected"]=True
            g["finishOrder"]=int(g.get("finishOrder",0))+1
            order=g["finishOrder"]
        coins=(750,500,370)[min(order,3)-1]
        stars=(2,1,0)[min(order,3)-1]
        _xf,_earn,_st=v233_grant_pass_xp(acc,V233_XP_PER_FINISH,"slope-v311",
            dedupe_key="slope:%s:%s"%(g["id"],me))
        _fields=dict(_xf); _fields["coins"]=int(acc.get("coins",0) or 0)+coins
        _bst,_ms,_used=v291_buff_consume(acc); _fields["sourceCapBuff"]=_bst
        if _used:
            _fields["adBoostPending"]=v291_ad_pending(acc,20,coins,key="slope:"+g["id"])
        update_account(me,**_fields)
        advance_quest(current_account(),"GENERIC_MINIGAME_FINISHED",1)
        _acc2=current_account()
        log_block("slope-v311","finish pemain=%s urutan=%d koin+%d xp+%d"%(
            me[:8],order,coins,_earn))
        _rep=[("slope",pb_int(1,6)+pb_msg(2,_mg_result(True))
               +pb_msg(3,wallet_money(_acc2))
               +pb_msg(4,v233_xp_reward_bytes(_acc2,_earn,_st))
               +pb_msg(5,v234_quest_reward_bytes(coins,0,0))
               +pb_msg(6,pb_int(1,stars))+pb_bool(7,_used)
               +pb_msg(8,pb_int(1,0)+pb_int(2,0)+pb_int(3,0)+pb_int(4,0))),
              var_broadcast("wa",wallet_money())]
        if _earn>0: _rep.append(v138_progress_updated(V138_PASS_STORE,_acc2))
        return _rep
    log_block("slope-v311","eid tak dikenal=%d hex=%s"%(eid,data[:96].hex()))
    return "slope",pb_int(1,eid)+pb_msg(2,_mg_result(False,"Event tidak dikenal"))

'''
rep("\ndef mechanic_response(name,data):", slope_fn+"\ndef mechanic_response(name,data):")
# --- generic: mega/ramp dikenal, durasi min, reward tier, stars msg, quest ---
rep('"mecha","slope","prop","falcon","turbo","hide"))',
    '"mecha","slope","prop","falcon","turbo","hide","mega","ramp"))')
rep('''        if (not _gid_g or not _known295 or _init_g.get("gameId")!=_gid_g
                or now-int(_init_g.get("at",0) or 0)>3600
                or now-int(_init_g.get("at",0) or 0)<20''',
'''        # v311 Mega Ramp/Slope run pendek: gate asli menolak
        # 3,7dtk (probe 53247012945 "very fast"), min 5dtk
        # untuk mega/ramp/slope, game lain tetap 20dtk.
        _min_dur311=5 if any(_n in _gid_g.lower() for _n in ("mega","ramp","slope")) else 20
        if (not _gid_g or not _known295 or _init_g.get("gameId")!=_gid_g
                or now-int(_init_g.get("at",0) or 0)>3600
                or now-int(_init_g.get("at",0) or 0)<_min_dur311''')
rep('''            log_block("adlimit-v291","generic End DITOLAK game=%s init=%r umur=%d"%(
                _gid_g,_init_g.get("gameId"),
                now-int(_init_g.get("at",0) or 0)))
            return False''',
'''            log_block("generic-v311","generic End DITOLAK game=%s init=%r umur=%d"%(
                _gid_g,_init_g.get("gameId"),
                now-int(_init_g.get("at",0) or 0)))
            # bentuk error ASLI probe: f2 Result{f2 pesan}
            # f3/f4 kosong f5{f1 kosong} f8 kosong, tanpa eid
            return name,(pb_msg(2,pb_str(2,"Reward ditolak"))
                         +pb_msg(3,b"")+pb_msg(4,b"")
                         +pb_msg(5,pb_msg(1,b""))+pb_msg(8,b""))''')
rep("        _coins_g=_mg_coins()",
"""        # v311 tier tabel asli 370/500/750 menurut skor
        # (ambang skor mini terlabel, belum capture)
        _coins_g=750 if _score_g>=150 else 500 if _score_g>=50 else 370""")
rep('("race",17),("cooked",18),("mecha",19),("slope",20),',
    '("race",17),("cooked",18),("mecha",19),("slope",20),("mega",20),("ramp",20),')
rep('''        update_account(LAST_UID[0],**_f_g)
        log_block("adlimit-v291","generic End game=%s''',
'''        update_account(LAST_UID[0],**_f_g)
        advance_quest(current_account(),"GENERIC_MINIGAME_FINISHED",1)
        log_block("generic-v311","generic End game=%s''')
rep("+pb_int(6,2)+pb_bool(7,_buff_used_g)",
    "+pb_msg(6,pb_int(1,2 if _coins_g>=750 else 1 if _coins_g>=500 else 0))+pb_bool(7,_buff_used_g)")
open(sys.argv[2],"w").write(src)
print("patch v311 OK",len(src))
