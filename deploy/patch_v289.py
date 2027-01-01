#!/usr/bin/env python3
# Patch v288 -> v289 Pet Parade (probe asli run 53213412704).
import sys
path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
s = open(path, encoding="utf-8").read()
assert "SERVER_VERSION=288" in s, "bukan v288"
assert "parade-v289" not in s, "sudah v289"
s = s.replace("SERVER_VERSION=288", "SERVER_VERSION=289", 1)

CODE = '''
# --- v289 PET PARADE: entry/gameplay/result/reward ---
# Akar tombol mulai mati (log AppHost 2027-01-01 22:58 WIB):
# route ll (local lobby) + pp (Pet Parade) belum ada handler,
# jatuh UNHANDLED-ACK bentuk salah -> popup PossibleRewards
# tidak pernah terbentuk, tombol mulai tidak bereaksi.
# Probe server asli run 53213412704 (2027-01-02): ll join
# f2 nama lobby dibalas ll f2 nama sama; pp PossibleRewards
# eid7 buff koefisien koin2 + tier 1200/130t/100Xmas,
# 800/90/80, 600/70/60 (boosted tiket 160/120/90); pp
# GameState eid5 f2 gameId f5 RoundData (state0 absen);
# join PetParadeQueueLobby -> LobbyStarted eid1 durasi15 +
# ll Queue; +15dtk ll Match + GameStarted eid2 ronde1
# race_01 dur75 total52 correct34 taps50; ronde2 medium_01
# dur30 total47 correct22; ronde3 hard_04 dur30 total25
# correct25; jeda antar ronde ~13dtk; RoundFinished eid3
# Results{UserId,Value}; GameFinished eid4 Results +
# Wallet + Reward/GivenReward QuestReward + DailyTickets +
# XpReward earned100 + ScoreReward kosong, lalu pp kosong
# (Inactive) dan ll eid1 saat leave. Level/seed dirotasi
# dari pola capture; tier reward dari rasio skor (mini
# terlabel, probe solo skor25/81 masuk tier3 persis).
V289_PARADE_LOBBY_SECS=15
V289_PARADE_INTERVAL_SECS=13
V289_PARADE_ROUNDS=(("race_01",75,52,34,50),
                    ("medium_01",30,47,22,0),
                    ("hard_04",30,25,25,0))
V289_PARADE_REWARDS=((1200,130,100),(800,90,80),(600,70,60))
V289_PARADE_BOOSTED_TICKETS=(160,120,90)
PARADE_GAMES={}; _parade_lock=threading.RLock()
def _parade_money(coins,tickets,event_amt):
    return money(coins=coins,tickets=tickets)+pb_msg(
        4,pb_str(1,"Xmas2026")+pb_int(2,event_amt))
def _parade_round_bytes(rd):
    out=pb_str(1,rd[0])+pb_int(2,rd[5])+pb_int(3,rd[1])
    out+=pb_int(4,rd[2])+pb_int(5,rd[3])
    if rd[4]: out+=pb_int(6,rd[4])
    return out
def _parade_game_for(uid):
    uid=str(uid)
    with _parade_lock:
        for g in PARADE_GAMES.values():
            if uid in g["players"] and not g.get("closed"):
                return g
    return None
def _parade_send(uid,payload,pid=None):
    return _mg_send(uid,"pp",payload,pid=pid)
def _parade_broadcast(g,payload,exclude=None):
    sent=0
    with _parade_lock: _ps=list(g["players"].items())
    for uid,p in _ps:
        if uid==exclude or p.get("left"): continue
        if _parade_send(uid,payload,pid=p.get("pid")): sent+=1
    return sent
def _parade_results_bytes(g):
    out=b""
    with _parade_lock: _ps=list(g["players"].items())
    for uid,p in _ps:
        _r=pb_str(1,uid)
        if p.get("score"): _r+=pb_int(2,int(p["score"]))
        out+=pb_msg(3,_r)
    return out
def _parade_close(g,reason):
    with _parade_lock:
        if g.get("closed"): return
        g["closed"]=True; g["state"]="inactive"
        for t in g.get("timers") or []:
            try: t.cancel()
            except Exception: pass
        PARADE_GAMES.pop(g["id"],None)
    log_block("parade-v289","tutup game=%s alasan=%s pemain=%d"%(
        g["id"][:8],reason,len(g["players"])))
def _parade_timer(g,delay,fn):
    t=threading.Timer(max(0.05,float(delay)),fn,args=(g,))
    t.daemon=True
    with _parade_lock:
        if g.get("closed"): return t
        g.setdefault("timers",[]).append(t)
    t.start(); return t
def _parade_start_round(g):
    with _parade_lock:
        if g.get("closed"): return
        g["round"]+=1; idx=g["round"]-1
        if idx>=len(V289_PARADE_ROUNDS):
            _parade_timer(g,V289_PARADE_INTERVAL_SECS,_parade_finish)
            return
        base=V289_PARADE_ROUNDS[idx]
        rd=(base[0],base[1],base[2],base[3],base[4],
            random.randint(-2**31,2**31-1))
        g["roundData"]=rd; g["state"]="playing"
        g["roundEndsAt"]=time.time()+base[1]
        for p in g["players"].values(): p["tap"]=0
        _users=b"".join(pb_str(3,u) for u in g["players"])
        payload=pb_int(1,2)+pb_str(2,g["id"])+_users+pb_msg(
            4,_parade_round_bytes(rd))
    sent=_parade_broadcast(g,payload)
    log_block("parade-v289","GameStarted game=%s ronde=%d level=%s dur=%d total=%d correct=%d terkirim=%d"%(
        g["id"][:8],g["round"],rd[0],rd[1],rd[2],rd[3],sent))
    _parade_timer(g,rd[1],_parade_round_finished)
def _parade_round_finished(g):
    with _parade_lock:
        if g.get("closed") or g["state"]!="playing": return
        rd=g["roundData"]
        for p in g["players"].values():
            if not p.get("left"):
                p["score"]=int(p.get("score",0))+min(
                    int(p.get("tap",0)),rd[3])
        g["state"]="interval"
        payload=pb_int(1,3)+pb_str(2,g["id"])+_parade_results_bytes(g)
        _scores={u[:8]:p.get("score",0) for u,p in g["players"].items()}
    sent=_parade_broadcast(g,payload)
    log_block("parade-v289","RoundFinished game=%s ronde=%d skor=%s terkirim=%d"%(
        g["id"][:8],g["round"],_scores,sent))
    _parade_timer(g,V289_PARADE_INTERVAL_SECS,_parade_start_round)
def _parade_finish(g):
    with _parade_lock:
        if g.get("closed"): return
        g["state"]="finished"
        _max_score=sum(r[3] for r in V289_PARADE_ROUNDS)
        _players=list(g["players"].items())
    for uid,p in _players:
        if p.get("left") or p.get("rewarded"): continue
        p["rewarded"]=True
        _ratio=(int(p.get("score",0))/float(_max_score)) if _max_score else 0
        tier=0 if _ratio>=0.8 else (1 if _ratio>=0.5 else 2)
        coins,tickets,event_amt=V289_PARADE_REWARDS[tier]
        acc=account_by_uid(uid) or {}
        xf,earned,st=v233_grant_pass_xp(
            acc,V233_XP_PER_FINISH,"pet-parade-v289",
            dedupe_key="parade:%s:%s"%(g["id"],uid))
        fields=dict(xf)
        fields["coins"]=int(acc.get("coins",0) or 0)+coins
        fields["tickets"]=int(acc.get("tickets",0) or 0)+tickets
        evbal=event_balances(acc)
        evbal["Xmas2026"]=int(evbal.get("Xmas2026",0) or 0)+event_amt
        fields["eventCurrencies"]=evbal
        bst,milestone=v266_buff_consume(acc)
        fields["sourceCapBuff"]=bst
        fields["adBoostPending"]=v266_ad_pending(
            17,coins,tickets=tickets,event_amt=event_amt,
            key="parade:%s"%g["id"])
        update_account(uid,**fields)
        acc2=account_by_uid(uid) or {}
        _qr=v234_quest_reward_bytes(coins,0,0,event_amt,
                                    49 if milestone else 0)
        # QuestReward f1 Money wajib bawa tiket juga.
        _qr=pb_msg(1,_parade_money(coins,tickets,event_amt))
        if milestone:
            _qr+=pb_msg(2,pb_int(1,49)+pb_msg(2,money()))
        _qr+=pb_int(3,0)+pb_int(4,0)
        payload=pb_int(1,4)+pb_str(2,g["id"])+_parade_results_bytes(g)
        payload+=pb_msg(6,wallet_money(acc2))
        payload+=pb_msg(7,_qr)+pb_msg(8,_qr)
        payload+=pb_int(9,int(acc2.get("tickets",0) or 0))
        payload+=pb_msg(10,v233_xp_reward_bytes(acc2,earned,st))
        if tier<2: payload+=pb_int(11,2-tier)
        payload+=pb_msg(12,b"")
        _parade_send(uid,payload,pid=p.get("pid"))
        if earned>0:
            # progress pass dikirim lewat jalur var biasa:
            try:
                _pr=v138_progress_updated(V138_PASS_STORE,acc2)
                _mg_send(uid,_pr[0],_pr[1],pid=p.get("pid"))
            except Exception: pass
        try:
            changed=advance_quest(acc2,"PET_PARADE_FINISHED",1,
                                  loc="ArcadeHub")
            if changed:
                log_block("parade-v289","quest PET_PARADE_FINISHED pemain=%s berubah=%s"%(
                    uid[:8],changed))
        except Exception as e:
            log_block("parade-v289","quest trigger gagal %r"%e)
        log_block("parade-v289","GameFinished game=%s pemain=%s skor=%d/%d tier=%d koin+%d tiket+%d Xmas+%d xpPass+%d buffTerpakai=%d milestone=%d"%(
            g["id"][:8],uid[:8],int(p.get("score",0)),_max_score,
            tier+1,coins,tickets,event_amt,earned,bst["spent"],
            milestone))
    _parade_broadcast(g,b"")  # Inactive pp kosong (capture)
    _parade_close(g,"selesai")
def _parade_join(uid):
    uid=str(uid)
    with _parade_lock:
        g=_parade_game_for(uid)
        if g is not None:
            g["players"][uid]["left"]=False
            g["players"][uid]["pid"]=ctx_pid()
            return g,False
        # Gabung lobby yang masih antre di room sama bila ada.
        room=sess_room()
        for gg in PARADE_GAMES.values():
            if gg["state"]=="lobby" and gg["room"]==room and not gg.get("closed"):
                gg["players"][uid]={"pid":ctx_pid(),"tap":0,"score":0,
                                    "left":False,"rewarded":False}
                return gg,False
        g={"id":str(uuid.uuid4()),"room":room,"state":"lobby",
           "round":0,"roundData":None,"closed":False,"timers":[],
           "players":{uid:{"pid":ctx_pid(),"tap":0,"score":0,
                           "left":False,"rewarded":False}}}
        PARADE_GAMES[g["id"]]=g
    payload=pb_int(1,1)+pb_str(2,g["id"])+pb_int(
        3,int(V289_PARADE_LOBBY_SECS))
    _parade_broadcast(g,payload)
    log_block("parade-v289","LobbyStarted game=%s pemain=%s durasi=%d room=%s"%(
        g["id"][:8],uid[:8],V289_PARADE_LOBBY_SECS,room))
    def _begin(gg):
        with _parade_lock:
            if gg.get("closed") or gg["state"]!="lobby": return
            gg["state"]="starting"
            _ps=list(gg["players"].items())
        for u,p in _ps:
            if not p.get("left"):
                _mg_send(u,"ll",pb_str(2,"PetParadeMatchLobby"),
                         pid=p.get("pid"))
        log_block("parade-v289","ll PetParadeMatchLobby game=%s pemain=%d"%(
            gg["id"][:8],len(_ps)))
        _parade_start_round(gg)
    _parade_timer(g,V289_PARADE_LOBBY_SECS,_begin)
    return g,True
def _parade_leave(uid,reason):
    uid=str(uid); g=_parade_game_for(uid)
    if not g: return False
    with _parade_lock:
        p=g["players"].get(uid)
        if not p or p.get("left"): return False
        p["left"]=True
        _active=[u for u,x in g["players"].items() if not x.get("left")]
        _state=g["state"]
    _parade_broadcast(g,pb_int(1,6)+pb_str(2,uid),exclude=uid)
    log_block("parade-v289","UserLeft game=%s pemain=%s alasan=%s state=%s sisa=%d"%(
        g["id"][:8],uid[:8],reason,_state,len(_active)))
    if not _active:
        _parade_close(g,"semua keluar "+reason)
    return True
def _parade_disconnect(uid):
    if session_by_uid(str(uid)): return
    _parade_leave(uid,"disconnect")
def v289_local_lobby(name,data,f,eid):
    me=str(LAST_UID[0])
    if eid==1:  # LeaveLocalLobby
        _parade_leave(me,"ll leave")
        log_block("parade-v289","ll leave pemain=%s"%me[:8])
        return "ll",pb_int(1,1)
    lobby=f_str(f,2)
    log_block("parade-v289","ll join lobby=%s pemain=%s"%(lobby,me[:8]))
    if lobby=="PetParadeQueueLobby":
        _parade_join(me)
    return "ll",pb_str(2,lobby)
def v289_parade(name,data,f,eid):
    me=str(LAST_UID[0])
    if eid==2:  # GetPossibleRewards
        acc=current_account()
        payload=pb_int(1,7)+pb_msg(2,_shooter_buff_bytes(acc))
        for coins,tickets,event_amt in V289_PARADE_REWARDS:
            payload+=pb_msg(3,_parade_money(coins,tickets,event_amt))
        for i,(coins,tickets,event_amt) in enumerate(V289_PARADE_REWARDS):
            payload+=pb_msg(4,_parade_money(
                coins,V289_PARADE_BOOSTED_TICKETS[i],event_amt))
        log_block("parade-v289","PossibleRewards pemain=%s"%me[:8])
        return "pp",payload
    if eid==0:  # GetCurrentGameState
        g=_parade_game_for(me)
        if g is None:
            # Bentuk capture saat game lain berjalan: eid5 +
            # gameId + RoundData ronde pertama, state0 absen.
            rd=V289_PARADE_ROUNDS[0]
            rdb=(rd[0],rd[1],rd[2],rd[3],0,
                 random.randint(-2**31,2**31-1))
            payload=pb_int(1,5)+pb_str(2,str(uuid.uuid4()))
            payload+=pb_msg(5,_parade_round_bytes(rdb))
            log_block("parade-v289","GameState pemain=%s belum di game"%me[:8])
            return "pp",payload
        with _parade_lock:
            _state={"lobby":1,"starting":1,"playing":2,
                    "interval":2,"finished":4}.get(g["state"],0)
            payload=pb_int(1,5)+pb_str(2,g["id"])
            if _state: payload+=pb_int(3,_state)
            for u in g["players"]: payload+=pb_str(4,u)
            if g.get("roundData"):
                payload+=pb_msg(5,_parade_round_bytes(g["roundData"]))
        log_block("parade-v289","GameState pemain=%s game=%s state=%s"%(
            me[:8],g["id"][:8],g["state"]))
        return "pp",payload
    if eid==1:  # OnPetCount f2 GameId f3 TotalCount
        g=_parade_game_for(me)
        total=f_int(f,3,0)
        if g is not None and g["state"]=="playing":
            with _parade_lock:
                p=g["players"].get(me)
                if p is not None and not p.get("left"):
                    # TotalCount kumulatif client; hanya naik.
                    p["tap"]=max(int(p.get("tap",0)),max(0,total))
                    _tap=p["tap"]
                else: _tap=0
            log_block("parade-v289","tap game=%s pemain=%s total=%d"%(
                g["id"][:8],me[:8],_tap))
        else:
            log_block("parade-v289","tap di luar ronde pemain=%s total=%d"%(
                me[:8],total))
        return False
    log_block("parade-v289","pp eid tak dikenal=%d pemain=%s hex=%s"%(
        eid,me[:8],data[:128].hex()))
    return False

'''
anchor = "def v260_shooter(name,data,f,eid):"
assert anchor in s
s = s.replace(anchor, CODE + anchor, 1)

old = '    if name=="shooter": return v260_shooter(name,data,f,eid)'
assert old in s
s = s.replace(old, '    if name=="ll": return v289_local_lobby(name,data,f,eid)\n'
                   '    if name=="pp": return v289_parade(name,data,f,eid)\n' + old, 1)

old2 = """            try: _shooter_disconnect(_luid)
            except Exception as _e284: log_block("freezing-v284","disconnect cleanup gagal %r"%_e284)"""
assert old2 in s
s = s.replace(old2, old2 + """
            try: _parade_disconnect(_luid)
            except Exception as _e289: log_block("parade-v289","disconnect cleanup gagal %r"%_e289)""", 1)

open(path, "w", encoding="utf-8").write(s)
print("patch v289 OK", len(s))
