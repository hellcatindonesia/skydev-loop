#!/usr/bin/env python3
# Patch v290 -> v291.
# 1) Pet Parade: RoundFinished Results = skor ronde itu saja
#    (log Bartes 2027-01-02: tap reset 12/21/25, tetapi UI
#    menampilkan skor kumulatif 58 melawan jawaban hard 25).
#    Skor total tetap kumulatif untuk tier/GameFinished.
# 2) Batas iklan/tiket semua jalur: ad_boost per type+periode,
#    RoundBoost rb persisten (Parade +3 ronde/ad, Crazy +2/ad
#    dari konstanta dump), buff SourceCap 10/hari benar-benar
#    menggerbang boosted/pending/milestone, cap tiket harian
#    tc per CapType/subtype + ad increase sekali/hari, dan
#    pengetatan fortune/pass/gym/pizza/buah/generic/custom.
import sys
path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
s = open(path, encoding="utf-8").read()
assert "SERVER_VERSION=290" in s, "bukan v290"
assert "v291_" not in s, "sudah v291"
s = s.replace("SERVER_VERSION=290", "SERVER_VERSION=291", 1)

def rep(old, new, count=1):
    global s
    assert s.count(old) == count, "anchor count %d != %d: %r" % (s.count(old), count, old[:160])
    s = s.replace(old, new, count)

# ---------- setting panel batas iklan/tiket ----------
rep('''    ("fortuneWheelAdsLimit","Spin iklan Fortune Wheel per hari (asli 1 sesudah spin gratis, reset 07:00 WIB)","Harian",1,0,100),''',
'''    ("fortuneWheelAdsLimit","Spin iklan Fortune Wheel per hari (asli 1 sesudah spin gratis, reset 07:00 WIB)","Harian",1,0,100),
    ("dailyTicketCap","Cap tiket harian dari minigame/iklan (probe asli run 53220854572 cap200; reset 07:00 WIB)","Harian",200,0,1000000),
    ("dailyTicketCapAdBonus","Kenaikan cap tiket sesudah 1 iklan tc per hari (mini terlabel, kenaikan asli belum capture)","Harian",100,0,1000000),
    ("dailyEventCurrencyCap","Cap mata uang event harian per subtype (probe asli run 53220854572 cap60000; reset 07:00 WIB)","Harian",60000,0,10000000),
    ("dailyEventCurrencyCapAdBonus","Kenaikan cap mata uang event sesudah 1 iklan tc per hari (mini terlabel)","Harian",10000,0,10000000),
    ("roundBoostAdsPerDay","Iklan RoundBoost maks per game per hari (mini terlabel; Parade +3 ronde/ad, Crazy +2/ad dari dump)","Minigame",3,0,100),
    ("roundBoostMaxRounds","Stok ronde RoundBoost maks per game (mini terlabel)","Minigame",9,0,1000),
    ("questAdBonusPerDay","Bonus iklan pizza/buah maks per hari gabungan (mini terlabel)","Minigame",10,0,1000),''')

# ---------- lock transaksi iklan/reward ----------
rep('''MINIGAMES={}; _mg_lock=threading.RLock()  # v284 payload bersarang di dalam lock finish''',
'''MINIGAMES={}; _mg_lock=threading.RLock()  # v284 payload bersarang di dalam lock finish
_ad_lock=threading.RLock()  # v291 transaksi iklan/reward main+clone tidak dobel''')

# ---------- _mg_reward_grant: type benar + buff gate ----------
rep('''def _mg_reward_grant(uid,g):
    """Koin + XP pass sekali per match+pemain. Return
    (coins,earned_xp,xp_state,extra_replies)."""''',
'''def _mg_reward_grant(uid,g,ad_type=None):
    """Koin + XP pass sekali per match+pemain. Return
    (coins,earned_xp,xp_state,extra_replies,buff_used)."""''')
rep('''        if p.get("collected"):
            return 0,0,v233_pass_daily(account_by_uid(uid) or {}),[]''',
'''        if p.get("collected"):
            return 0,0,v233_pass_daily(account_by_uid(uid) or {}),[],False''')
rep('''    _bst266,_ms266=v266_buff_consume(acc); fields["sourceCapBuff"]=_bst266
    fields["adBoostPending"]=v266_ad_pending(17,coins,key="mg:%s"%g["matchId"])''',
'''    _bst266,_ms266,_used266=v291_buff_consume(acc); fields["sourceCapBuff"]=_bst266
    _ad_type266=ad_type
    if _ad_type266 is None:
        _ad_type266={1:14,2:15,5:16,6:17,7:19,8:21}.get(int(g.get("lobby",-1) or -1))
    if _ad_type266 is not None:
        fields["adBoostPending"]=v291_ad_pending(
            acc,_ad_type266,coins if _used266 else 0,
            key="mg:%s"%g["matchId"])''')
rep('''    return coins,earned,st,extra
def _mg_possible_rewards(acc):''',
'''    return coins,earned,st,extra,_used266
def _mg_possible_rewards(acc):''')

# ---------- shooter collect: type6, cap event, RoundBoost ----------
rep('''    evbal=event_balances(acc)
    evbal["Xmas2026"]=int(evbal.get("Xmas2026",0) or 0)+event_amt
    fields["eventCurrencies"]=evbal
    bst,milestone=v266_buff_consume(acc)
    fields["sourceCapBuff"]=bst
    fields["adBoostPending"]=v266_ad_pending(
        17,coins,event_amt=event_amt,key="shooter:%s"%g["matchId"])''',
'''    event_amt,_cap291,_cap_entry291=v291_event_grant(acc,event_amt)
    fields["capDaily"]=_cap291
    evbal=event_balances(acc)
    evbal["Xmas2026"]=int(evbal.get("Xmas2026",0) or 0)+event_amt
    fields["eventCurrencies"]=evbal
    bst,milestone,buff_used=v291_buff_consume(acc)
    fields["sourceCapBuff"]=bst
    _rb291,_rb_used291=v291_round_boost_use(acc,5,1)
    fields["roundBoost"]=_rb291
    fields["adBoostPending"]=v291_ad_pending(
        acc,6,coins if buff_used else 0,
        key="shooter:%s"%g["matchId"])''')
rep('''    payload+=pb_msg(5,v234_quest_reward_bytes(
        coins,0,0,event_amt,49 if milestone else 0))
    payload+=pb_msg(7,b"")  # ScoreReward kosong, UsedRoundBoost absen''',
'''    payload+=pb_msg(5,v234_quest_reward_bytes(
        coins,0,0,event_amt,49 if milestone else 0))
    if _rb_used291: payload+=pb_bool(6,True)  # UsedRoundBoost
    payload+=pb_msg(7,b"")  # ScoreReward kosong''')
rep('''    log_block("freezing-v284","collect match=%s pemain=%s tier=%d koin+%d Xmas+%d xpPass+%d buffTerpakai=%d milestone=%d"%(
        str(g["matchId"])[:8],uid[:8],tier+1,coins,event_amt,earned,
        bst["spent"],milestone))''',
'''    log_block("freezing-v291","collect match=%s pemain=%s tier=%d koin+%d Xmas+%d xpPass+%d buffTerpakai=%d/%d milestone=%d roundBoostDipakai=%d adPendingType=6"%(
        str(g["matchId"])[:8],uid[:8],tier+1,coins,event_amt,earned,
        bst["spent"],V235_BUFF_PER_DAY,milestone,_rb_used291))''')

# ---------- Pet Parade: skor ronde vs total ----------
rep('''def _parade_results_bytes(g):
    out=b""
    with _parade_lock: _ps=list(g["players"].items())
    for uid,p in _ps:
        _r=pb_str(1,uid)
        if p.get("score"): _r+=pb_int(2,int(p["score"]))
        out+=pb_msg(3,_r)
    return out''',
'''def _parade_results_bytes(g,field="score"):
    # v291 RoundFinished memakai roundScore (jawaban stage itu),
    # GameFinished memakai score total. Log Bartes membuktikan
    # TotalCount client reset tiap stage; yang kumulatif dan
    # membuat UI 58 vs jawaban 25 adalah Results server lama.
    out=b""
    with _parade_lock: _ps=list(g["players"].items())
    for uid,p in _ps:
        _r=pb_str(1,uid)
        if p.get(field): _r+=pb_int(2,int(p[field]))
        out+=pb_msg(3,_r)
    return out''')
rep('''        for p in g["players"].values(): p["tap"]=0''',
'''        for p in g["players"].values():
            p["tap"]=0; p["roundScore"]=0''')
rep('''        for p in g["players"].values():
            if not p.get("left"):
                p["score"]=int(p.get("score",0))+min(
                    int(p.get("tap",0)),rd[3])
        g["state"]="interval"
        payload=pb_int(1,3)+pb_str(2,g["id"])+_parade_results_bytes(g)
        _scores={u[:8]:p.get("score",0) for u,p in g["players"].items()}''',
'''        for p in g["players"].values():
            if not p.get("left"):
                p["roundScore"]=min(int(p.get("tap",0)),rd[3])
                p["score"]=int(p.get("score",0))+p["roundScore"]
                if p["roundScore"]>=rd[3]:
                    p["perfectRounds"]=int(p.get("perfectRounds",0) or 0)+1
        g["state"]="interval"
        payload=pb_int(1,3)+pb_str(2,g["id"])+_parade_results_bytes(
            g,"roundScore")
        _scores={u[:8]:(p.get("roundScore",0),p.get("score",0))
                 for u,p in g["players"].items()}''')
rep('''    log_block("parade-v290","RoundFinished game=%s ronde=%d skor=%s terkirim=%d"%(''',
'''    log_block("parade-v291","RoundFinished game=%s ronde=%d skorRondeTotal=%s terkirim=%d"%(''')
# player dict baru membawa perfectRounds/roundScore
s=s.replace('''{"pid":ctx_pid(),"tap":0,"score":0,
                                    "left":False,"rewarded":False}''',
'''{"pid":ctx_pid(),"tap":0,"score":0,"roundScore":0,
                                    "perfectRounds":0,
                                    "left":False,"rewarded":False}''')
s=s.replace('''"players":{uid:{"pid":ctx_pid(),"tap":0,"score":0,
                           "left":False,"rewarded":False}}}''',
'''"players":{uid:{"pid":ctx_pid(),"tap":0,"score":0,
                           "roundScore":0,"perfectRounds":0,
                           "left":False,"rewarded":False}}}''')

# Parade finish terkunci transaksi + boosted/cap/DailyTickets benar.
rep('''def _parade_finish(g):''',
'''def _parade_finish(g):
    with _ad_lock:
        return _parade_finish_locked(g)
def _parade_finish_locked(g):''')
rep('''        coins,tickets,event_amt=V289_PARADE_REWARDS[tier]
        acc=account_by_uid(uid) or {}''',
'''        coins,tickets,event_amt=V289_PARADE_REWARDS[tier]
        acc=account_by_uid(uid) or {}
        _perfect291=int(p.get("perfectRounds",0) or 0)
        _rb291,_rb_used291=v291_round_boost_use(
            acc,0,min(3,_perfect291))
        _full_diff291=V289_PARADE_BOOSTED_TICKETS[tier]-tickets
        _diff291=int(round(_full_diff291*_rb_used291/3.0)) if _rb_used291 else 0
        tickets_want=tickets+_diff291
        tickets,_cap291,_cap_entry291=v291_ticket_grant(acc,tickets_want)
        _daily_tickets291=int(_cap_entry291.get("amount",0) or 0)
        event_amt,_cap291,_event_entry291=v291_event_grant(
            dict(acc,capDaily=_cap291),event_amt)''')
rep('''        evbal=event_balances(acc)
        evbal["Xmas2026"]=int(evbal.get("Xmas2026",0) or 0)+event_amt
        fields["eventCurrencies"]=evbal
        bst,milestone=v266_buff_consume(acc)
        fields["sourceCapBuff"]=bst
        fields["adBoostPending"]=v266_ad_pending(
            17,coins,tickets=tickets,event_amt=event_amt,
            key="parade:%s"%g["id"])''',
'''        evbal=event_balances(acc)
        evbal["Xmas2026"]=int(evbal.get("Xmas2026",0) or 0)+event_amt
        fields["eventCurrencies"]=evbal
        fields["capDaily"]=_cap291
        fields["roundBoost"]=_rb291
        bst,milestone,buff_used=v291_buff_consume(acc)
        fields["sourceCapBuff"]=bst
        fields["adBoostPending"]=v291_ad_pending(
            acc,5,coins if buff_used else 0,
            key="parade:%s"%g["id"])''')
rep('''        payload=pb_int(1,4)+pb_str(2,g["id"])+_parade_results_bytes(g)
        payload+=pb_msg(6,wallet_money(acc2))
        payload+=pb_msg(7,_qr)+pb_msg(8,_qr)
        payload+=pb_int(9,int(acc2.get("tickets",0) or 0))''',
'''        payload=pb_int(1,4)+pb_str(2,g["id"])+_parade_results_bytes(g)
        if _rb_used291:
            payload+=pb_bool(4,True)
            _actual_diff291=max(0,tickets-(tickets_want-_diff291))
            if _actual_diff291: payload+=pb_int(5,_actual_diff291)
        payload+=pb_msg(6,wallet_money(acc2))
        payload+=pb_msg(7,_qr)+pb_msg(8,pb_msg(
            1,_parade_money(coins,tickets,event_amt)))
        if _daily_tickets291: payload+=pb_int(9,_daily_tickets291)''')
rep('''        log_block("parade-v290","GameFinished game=%s pemain=%s skor=%d/%d tier=%d koin+%d tiket+%d Xmas+%d xpPass+%d buffTerpakai=%d milestone=%d"%(
            g["id"][:8],uid[:8],int(p.get("score",0)),_max_score,
            tier+1,coins,tickets,event_amt,earned,bst["spent"],
            milestone))''',
'''        log_block("parade-v291","GameFinished game=%s pemain=%s skor=%d/%d tier=%d koin+%d tiket+%d/%d harian=%d/%d Xmas+%d xpPass+%d buffTerpakai=%d/%d milestone=%d perfect=%d roundBoostDipakai=%d diff=%d adPendingType=5"%(
            g["id"][:8],uid[:8],int(p.get("score",0)),_max_score,
            tier+1,coins,tickets,tickets_want,_daily_tickets291,
            int(_cap_entry291.get("cap",0) or 0),event_amt,earned,
            bst["spent"],V235_BUFF_PER_DAY,milestone,_perfect291,
            _rb_used291,_diff291))''')
# tap: validasi gameId + cap total pet ronde
rep('''    if eid==1:  # OnPetCount f2 GameId f3 TotalCount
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
            log_block("parade-v290","tap game=%s pemain=%s total=%d"%(
                g["id"][:8],me[:8],_tap))''',
'''    if eid==1:  # OnPetCount f2 GameId f3 TotalCount
        g=_parade_game_for(me)
        total=f_int(f,3,0); _gid291=f_str(f,2)
        if g is not None and g["state"]=="playing" and (
                not _gid291 or _gid291==g["id"]):
            with _parade_lock:
                p=g["players"].get(me)
                if p is not None and not p.get("left"):
                    # Log v290: TotalCount reset tiap stage.
                    # Cap total pet ronde agar frame rusak/ulang
                    # tidak menggelembungkan skor stage.
                    _cap_tap291=int((g.get("roundData") or (0,0,0,0))[2] or 0)
                    p["tap"]=max(int(p.get("tap",0)),
                                 min(max(0,total),_cap_tap291))
                    _tap=p["tap"]
                else: _tap=0
            log_block("parade-v291","tap game=%s ronde=%d pemain=%s totalStage=%d"%(
                g["id"][:8],g["round"],me[:8],_tap))''')
s=s.replace('"parade-v290"','"parade-v291"')

# ---------- custom/fashion: collect hanya fase hasil ----------
rep('''    if eid==2:  # CollectRewards
        if g["state"] not in ("ranking","finish"): _custom_ranking(g)
        coins,earned,st,extra=_mg_reward_grant(me,g)
        acc=current_account()
        payload=(pb_int(1,4)+pb_msg(2,_mg_result(True))
                 +pb_str(3,str(g["matchId"]))
                 +pb_msg(4,wallet_money(acc))
                 +pb_msg(5,v233_xp_reward_bytes(acc,earned,st))
                 +pb_msg(6,v234_quest_reward_bytes(coins,0,0))
                 +pb_int(7,2)+pb_bool(8,False)''',
'''    if eid==2:  # CollectRewards
        if g["state"] not in ("ranking","finish"):
            acc=current_account(); st=v233_pass_daily(acc)
            log_block("adlimit-v291","custom collect DITOLAK route=%s match=%s state=%s belum ranking/finish"%(
                name,str(g["matchId"])[:8],g["state"]))
            payload=(pb_int(1,4)+pb_msg(2,_mg_result(False,"Match belum selesai"))
                     +pb_str(3,str(g["matchId"]))
                     +pb_msg(4,wallet_money(acc))
                     +pb_msg(5,v233_xp_reward_bytes(acc,0,st))
                     +pb_msg(6,v234_quest_reward_bytes(0,0,0))
                     +pb_int(8,False)
                     +pb_msg(9,pb_int(1,0)+pb_int(2,0)+pb_int(3,0)+pb_int(4,0)))
            return [(name,payload),var_broadcast("wa",wallet_money())]
        coins,earned,st,extra,buff_used=_mg_reward_grant(me,g)
        acc=current_account()
        payload=(pb_int(1,4)+pb_msg(2,_mg_result(True))
                 +pb_str(3,str(g["matchId"]))
                 +pb_msg(4,wallet_money(acc))
                 +pb_msg(5,v233_xp_reward_bytes(acc,earned,st))
                 +pb_msg(6,v234_quest_reward_bytes(coins,0,0))
                 +pb_int(7,2)+pb_bool(8,buff_used)''')
rep('''    if eid==4:  # CollectRewards
        if g["state"] not in ("ranking","finish"): _fashion_ranking(g)
        coins,earned,st,extra=_mg_reward_grant(me,g)
        acc=current_account()
        payload=(_fashion_base(6)+pb_msg(4,wallet_money(acc))
                 +pb_msg(5,v233_xp_reward_bytes(acc,earned,st))
                 +pb_msg(6,v234_quest_reward_bytes(coins,0,0))
                 +pb_int(7,2)+pb_bool(8,False)''',
'''    if eid==4:  # CollectRewards
        if g["state"] not in ("ranking","finish"):
            acc=current_account(); st=v233_pass_daily(acc)
            log_block("adlimit-v291","fashion collect DITOLAK match=%s state=%s belum ranking/finish"%(
                str(g["matchId"])[:8],g["state"]))
            payload=(pb_int(1,6)+pb_bool(2,False)
                     +pb_str(3,"Match belum selesai")
                     +pb_msg(4,wallet_money(acc))
                     +pb_msg(5,v233_xp_reward_bytes(acc,0,st))
                     +pb_msg(6,v234_quest_reward_bytes(0,0,0))
                     +pb_bool(8,False)
                     +pb_msg(9,pb_int(1,0)+pb_int(2,0)+pb_int(3,0)+pb_int(4,0)))
            return [("fashionGame",payload),var_broadcast("wa",wallet_money())]
        coins,earned,st,extra,buff_used=_mg_reward_grant(me,g,ad_type=14)
        acc=current_account()
        payload=(_fashion_base(6)+pb_msg(4,wallet_money(acc))
                 +pb_msg(5,v233_xp_reward_bytes(acc,earned,st))
                 +pb_msg(6,v234_quest_reward_bytes(coins,0,0))
                 +pb_int(7,2)+pb_bool(8,buff_used)''')

# ---------- helper cap/RoundBoost/ad pending v291 ----------
rep('''def v266_ad_pending(game_type,coins,tickets=0,event_amt=0,key=""):
    # v266 pending double reward ad_boost: disimpan persisten
    # per akun saat finish, Bonus info = koin pending, watched
    # memberi Money pending sekali (claimed) + XpReward + Wallet.
    return {"type":int(game_type),"coins":int(coins),"tickets":int(tickets),
            "event":int(event_amt),"key":str(key),"claimed":False}
def v266_buff_consume(acc):
    # v266 buff source-cap terpakai 1 per finish minigame
    # (pizza/buah v235; Crazy Run/generic menyusul: milestone
    # 3/6/10 di window hasil tidak akan maju tanpa ini).
    _bst=v235_buff_state(acc)
    if _bst["spent"]<V235_BUFF_PER_DAY: _bst["spent"]+=1
    return _bst,(_bst["spent"] if _bst["spent"] in V235_BUFF_MILESTONES else 0)''',
'''def v266_ad_pending(game_type,coins,tickets=0,event_amt=0,key=""):
    # Kompatibilitas bentuk lama; jalur v291 memakai map per type.
    return {"type":int(game_type),"coins":int(coins),"tickets":int(tickets),
            "event":int(event_amt),"key":str(key),"claimed":False,
            "period":_v198_period_key()}
def v291_buff_consume(acc):
    """Buff SourceCap 10/hari. Return (state,milestone,used).
    Milestone hanya saat spent benar-benar naik ke 3/6/10;
    sesudah 10 used=False sehingga boosted/pending iklan mati,
    reward dasar tetap jalan."""
    _bst=v235_buff_state(acc); _before=_bst["spent"]
    if _bst["spent"]<V235_BUFF_PER_DAY: _bst["spent"]+=1
    _used=_bst["spent"]>_before
    return _bst,(_bst["spent"] if _used and
                 _bst["spent"] in V235_BUFF_MILESTONES else 0),_used
def v266_buff_consume(acc):
    _bst,_ms,_used=v291_buff_consume(acc)
    return _bst,_ms
# --- v291 cap harian tc: CapType Currency0 Ticket1 Xp2 Resource3.
# Amount/cap/adWatched terpisah per type+subtype, reset periode
# 07:00 WIB. XP tetap memakai passXpDaily agar cap200 lama utuh.
def v291_cap_state(acc):
    st=dict(acc.get("capDaily") or {})
    if st.get("period")!=_v198_period_key():
        st={"period":_v198_period_key(),"caps":{},"adCounts":{}}
    st["caps"]=dict(st.get("caps") or {})
    st["adCounts"]=dict(st.get("adCounts") or {})
    return st
def v291_cap_key(cap_type,subtype=""):
    return "%d:%s"%(int(cap_type),str(subtype or ""))
def v291_cap_base(cap_type,subtype=""):
    cap_type=int(cap_type)
    if cap_type==1: return max(0,admin_setting("dailyTicketCap"))
    if cap_type==2: return V233_XP_CAP
    if cap_type==0: return max(0,admin_setting("dailyEventCurrencyCap"))
    return 50  # Resource probe asli Screws/MeteorOre cap50
def v291_cap_total(cap_type,subtype=""):
    # Probe asli: Currency/Ticket/Xp MaxTotalCap=-1;
    # Resource Screws total1500, MeteorOre total200.
    if int(cap_type)==3:
        return {"Screws":1500,"MeteorOre":200}.get(str(subtype or ""),-1)
    return -1
def v291_cap_entry(acc,cap_type,subtype="",state=None):
    cap_type=int(cap_type); subtype=str(subtype or "")
    st=state if state is not None else v291_cap_state(acc)
    key=v291_cap_key(cap_type,subtype)
    if cap_type==2:
        _xp=v233_pass_daily(acc)
        entry={"amount":int(_xp["collected"]),
               "cap":v233_xp_cap(_xp),
               "adWatched":bool(_xp["tcAdWatched"]),
               "capBonus":int(_xp["capBonus"])}
        return st,key,entry
    entry=dict(st["caps"].get(key) or {})
    entry["amount"]=max(0,int(entry.get("amount",0) or 0))
    entry["capBonus"]=max(0,int(entry.get("capBonus",0) or 0))
    entry["adWatched"]=bool(entry.get("adWatched"))
    entry["cap"]=v291_cap_base(cap_type,subtype)+entry["capBonus"]
    st["caps"][key]=entry
    return st,key,entry
def v291_cap_grant(acc,cap_type,subtype,amount,state=None):
    """Potong grant ke sisa cap. Return (granted,state,entry)."""
    st,key,entry=v291_cap_entry(acc,cap_type,subtype,state)
    want=max(0,int(amount or 0))
    granted=min(want,max(0,int(entry["cap"])-int(entry["amount"])))
    entry["amount"]=int(entry["amount"])+granted
    if int(cap_type)!=2: st["caps"][key]=entry
    return granted,st,entry
def v291_ticket_grant(acc,amount,state=None):
    return v291_cap_grant(acc,1,"",amount,state)
def v291_event_grant(acc,amount,subtype="Xmas2026",state=None):
    return v291_cap_grant(acc,0,subtype,amount,state)
def v291_cap_ad_increase(acc,cap_type,subtype=""):
    """Iklan tc naikkan cap sekali/hari per type+subtype.
    Return (state,entry,changed,pass_state_or_None)."""
    cap_type=int(cap_type); subtype=str(subtype or "")
    st,key,entry=v291_cap_entry(acc,cap_type,subtype)
    if entry["adWatched"]:
        return st,entry,False,(v233_pass_daily(acc) if cap_type==2 else None)
    if cap_type==2:
        _xp=v233_pass_daily(acc)
        _xp["tcAdWatched"]=True; _xp["capBonus"]+=V233_TC_CAP_BONUS
        entry={"amount":int(_xp["collected"]),"cap":v233_xp_cap(_xp),
               "adWatched":True,"capBonus":int(_xp["capBonus"])}
        return st,entry,True,_xp
    bonus=(admin_setting("dailyTicketCapAdBonus") if cap_type==1
           else admin_setting("dailyEventCurrencyCapAdBonus")
           if cap_type==0 else 50)
    entry["adWatched"]=True
    entry["capBonus"]=int(entry.get("capBonus",0) or 0)+max(0,int(bonus))
    entry["cap"]=v291_cap_base(cap_type,subtype)+entry["capBonus"]
    st["caps"][key]=entry
    return st,entry,True,None
def v291_quest_ad_bonus(acc):
    """Bonus +800 pizza/buah maks gabungan per hari + buff ada."""
    st=v291_cap_state(acc)
    used=int(st["adCounts"].get("pizzaFruit",0) or 0)
    limit=max(0,admin_setting("questAdBonusPerDay"))
    buff=v235_buff_state(acc)
    if used>=limit or buff["spent"]>=V235_BUFF_PER_DAY:
        return False,st,used,limit,buff
    st["adCounts"]["pizzaFruit"]=used+1
    return True,st,used+1,limit,buff
# --- v291 ad_boost pending per AdBoostGameType + periode.
def v291_ad_pending_map(acc):
    raw=acc.get("adBoostPending") or {}
    out={}
    if isinstance(raw,dict) and "type" in raw:
        # Migrasi pending lama: hanya CrazyRun type2 yang mappingnya
        # pasti benar; type17 lama ambigu dari banyak game, kedaluwarsa.
        if int(raw.get("type",-1) or -1)==2 and not raw.get("claimed"):
            p=dict(raw); p["period"]=_v198_period_key()
            out["2"]=p
        return out
    if isinstance(raw,dict):
        for k,v in raw.items():
            if isinstance(v,dict):
                p=dict(v); p["type"]=int(p.get("type",k) or 0)
                out[str(p["type"])]=p
    return out
def v291_ad_pending(acc,game_type,coins,key=""):
    """Map pending baru. coins<=0 menghapus pending type itu
    (buff habis = tombol iklan tidak boleh tampil lagi)."""
    out=v291_ad_pending_map(acc); game_type=int(game_type)
    if int(coins or 0)>0:
        out[str(game_type)]={"type":game_type,"coins":int(coins),
            "tickets":0,"event":0,"key":str(key),"claimed":False,
            "period":_v198_period_key(),"createdAt":int(time.time())}
    else:
        out.pop(str(game_type),None)
    return out
def v291_ad_pending_get(acc,game_type):
    p=v291_ad_pending_map(acc).get(str(int(game_type)))
    if not p or p.get("claimed"): return None
    if p.get("period")!=_v198_period_key(): return None
    if int(p.get("type",-1) or -1)!=int(game_type): return None
    return p
# --- v291 RoundBoost rb. Dump: Parade ad=+3 ronde, Crazy=+2;
# Shooter tidak ada konstanta popup, mini +1. Amount persisten
# lintas hari; jatah iklan + rewardId dedupe reset 07:00 WIB.
V291_RB_PER_AD={0:3,1:2,5:1}
def v291_round_boost_state(acc):
    st=dict(acc.get("roundBoost") or {})
    amounts=dict(st.get("amounts") or {})
    armed=dict(st.get("armed") or {})
    if st.get("period")!=_v198_period_key():
        st={"period":_v198_period_key(),"amounts":amounts,
            "armed":armed,"adsToday":{},"rewardIds":[]}
    st["amounts"]={str(k):max(0,int(amounts.get(str(k),0) or 0))
                   for k in (0,1,5)}
    st["armed"]={str(k):max(0,int(armed.get(str(k),0) or 0))
                 for k in (0,1,5) if int(armed.get(str(k),0) or 0)>0}
    st["adsToday"]=dict(st.get("adsToday") or {})
    st["rewardIds"]=list(st.get("rewardIds") or [])[-64:]
    return st
def v291_round_boost_bytes(st):
    out=b""
    for field,ctx in ((1,0),(2,1),(3,5)):
        amount=int(st["amounts"].get(str(ctx),0) or 0)
        if amount: out+=pb_int(field,amount)
    return out
def v291_round_boost_add(acc,ctx,reward_id=""):
    st=v291_round_boost_state(acc); ctx=int(ctx)
    if ctx not in V291_RB_PER_AD:
        return st,False,0,"context tidak didukung"
    reward_id=str(reward_id or "")[:128]
    if reward_id and reward_id in st["rewardIds"]:
        return st,False,0,"rewardId duplikat hari ini"
    ads=int(st["adsToday"].get(str(ctx),0) or 0)
    limit=max(0,admin_setting("roundBoostAdsPerDay"))
    if ads>=limit:
        return st,False,0,"jatah iklan harian habis %d/%d"%(ads,limit)
    amount=int(st["amounts"].get(str(ctx),0) or 0)
    cap=max(0,admin_setting("roundBoostMaxRounds"))
    add=min(V291_RB_PER_AD[ctx],max(0,cap-amount))
    if add<=0:
        return st,False,0,"stok ronde penuh %d/%d"%(amount,cap)
    st["amounts"][str(ctx)]=amount+add
    st["adsToday"][str(ctx)]=ads+1
    if reward_id: st["rewardIds"]=(st["rewardIds"]+[reward_id])[-64:]
    return st,True,add,""
def v291_round_boost_arm(acc,ctx):
    st=v291_round_boost_state(acc); ctx=int(ctx)
    if ctx not in V291_RB_PER_AD: return st,False
    if int(st["armed"].get(str(ctx),0) or 0)>0: return st,True
    amount=int(st["amounts"].get(str(ctx),0) or 0)
    if amount<=0: return st,False
    st["amounts"][str(ctx)]=amount-1
    st["armed"][str(ctx)]=1
    return st,True
def v291_round_boost_use(acc,ctx,units=1):
    """Konsumsi armed dulu, lalu stok. Return (state,used_units)."""
    st=v291_round_boost_state(acc); ctx=int(ctx)
    units=max(0,int(units or 0))
    if ctx not in V291_RB_PER_AD or units<=0: return st,0
    armed=int(st["armed"].get(str(ctx),0) or 0)
    used=min(units,armed)
    if used:
        if armed-used: st["armed"][str(ctx)]=armed-used
        else: st["armed"].pop(str(ctx),None)
    remain=units-used
    if remain:
        amount=int(st["amounts"].get(str(ctx),0) or 0)
        take=min(remain,amount)
        st["amounts"][str(ctx)]=amount-take
        used+=take
    return st,used''')

# ---------- pizza/buah finish: milestone + cap event ----------
rep('''    _fields["coins"]=int(acc.get("coins",0) or 0)+int(coins)
    if event_amt:
        _evb=event_balances(acc)
        _evb["Xmas2026"]=int(_evb.get("Xmas2026",0) or 0)+int(event_amt)
        _fields["eventCurrencies"]=_evb
    _bst=v235_buff_state(acc)
    if _bst["spent"]<V235_BUFF_PER_DAY: _bst["spent"]+=1
    _milestone=_bst["spent"] if _bst["spent"] in V235_BUFF_MILESTONES else 0
    _fields["sourceCapBuff"]=_bst''',
'''    _fields["coins"]=int(acc.get("coins",0) or 0)+int(coins)
    if event_amt:
        event_amt,_cap291,_cap_entry291=v291_event_grant(acc,event_amt)
        _fields["capDaily"]=_cap291
        _evb=event_balances(acc)
        _evb["Xmas2026"]=int(_evb.get("Xmas2026",0) or 0)+int(event_amt)
        _fields["eventCurrencies"]=_evb
    _bst,_milestone,_buff_used291=v291_buff_consume(acc)
    _fields["sourceCapBuff"]=_bst''')
rep('''    return _extra,_earn_pass,_earn_pet,_cur_pet,_milestone''',
'''    return _extra,_earn_pass,_earn_pet,_cur_pet,_milestone''')
# fortune: count iklan naik tepat 1
rep('''        elif st["freeCollected"] and st["adsWatched"]<_ads_req<=_limit:''',
'''        elif st["freeCollected"] and _ads_req==st["adsWatched"]+1 and _ads_req<=_limit:''')
# pass EC cap event + slot tetap terpakai; EP slot terpakai walau cap XP penuh
rep('''            _ec=admin_setting("passAdsEc"); _st8["ecAds"]+=1
            _ev8=event_balances(acc); _ev8["Xmas2026"]=int(_ev8.get("Xmas2026",0) or 0)+_ec
            update_account(LAST_UID[0],passXpDaily=_st8,eventCurrencies=_ev8)
            log_block("passxp-v233","hwn eid8 EC Xmas2026+%d saldo=%d ecAds=%d/3 (nilai mini terlabel)"%(_ec,_ev8["Xmas2026"],_st8["ecAds"]))''',
'''            _ec_want=admin_setting("passAdsEc"); _st8["ecAds"]+=1
            _ec,_cap8,_cap_entry8=v291_event_grant(acc,_ec_want)
            _ev8=event_balances(acc); _ev8["Xmas2026"]=int(_ev8.get("Xmas2026",0) or 0)+_ec
            update_account(LAST_UID[0],passXpDaily=_st8,eventCurrencies=_ev8,capDaily=_cap8)
            log_block("passxp-v291","hwn eid8 EC Xmas2026+%d/%d capHarian=%d/%d saldo=%d ecAds=%d/3 (nilai mini terlabel)"%(_ec,_ec_want,_cap_entry8["amount"],_cap_entry8["cap"],_ev8["Xmas2026"],_st8["ecAds"]))''')
rep('''            _f10,_earn10,_st10b=v233_grant_pass_xp(acc,admin_setting("passAdsXp"),"iklan-EP-eid10")
            if _earn10>0: _st10b["epAds"]+=1''',
'''            _f10,_earn10,_st10b=v233_grant_pass_xp(acc,admin_setting("passAdsXp"),"iklan-EP-eid10")
            _st10b["epAds"]+=1  # v291 slot iklan terpakai walau cap XP penuh''')

# ---------- kunci transaksi route iklan/reward ----------
rep('''def mechanic_response(name,data):
    """Return (response_name, protobuf) or None. Big dispatcher: init + catalog stubs."""
    f=parse_pb(data); eid=f_int(f,1,0); now=int(time.time())''',
'''def mechanic_response(name,data):
    """Return (response_name, protobuf) or None. Big dispatcher: init + catalog stubs."""
    f=parse_pb(data); eid=f_int(f,1,0); now=int(time.time())
    # v291 main+clone akun sama tidak boleh sama-sama lolos cek
    # limit lalu grant dobel. Route reward/iklan diserialkan;
    # RLock + flag thread-local mencegah rekursi dispatcher.
    if (name in ("ad_boost","rb","tc","fw","hwn","pizza","fruit",
                 "genericGameReward","fashionGame","shooter","pp",
                 "crazy-run","crazy_run","petGym","daily_bonus",
                 "A","B","sc","lb")
            or name in _MG_CUSTOM_ROUTES) and not getattr(
                CTX,"ad_lock_held291",False):
        with _ad_lock:
            CTX.ad_lock_held291=True
            try:
                return mechanic_response(name,data)
            finally:
                CTX.ad_lock_held291=False''')

# ---------- tc cap per type/subtype, eid dump benar ----------
rep('''    if name=="tc":
        # v233 cap XP nyata: cap 200 (+bonus tc), collectedToday,
        # AdWatched persisten harian reset 07:00 WIB. Update ads
        # (eid2) naikkan cap +100 sekali/hari mini terlabel
        # (kenaikan asli belum terukur capture).
        _acc_tc=current_account(); _st_tc=v233_pass_daily(_acc_tc)
        if eid==0:
            spec=parse_pb(bytes(f[3][0])) if f.get(3) and isinstance(f[3][0],(bytes,bytearray)) else {}
            key="%d:%d"%(f_int(spec,1),f_int(spec,2))
            _spec_id=f_int(spec,1)
            _cap_tc=60000 if _spec_id==0 else v233_xp_cap(_st_tc)
            log_block("passxp-v235","tc cap info spec=%s collected=%d cap=%d adWatched=%s (bentuk asli f3 tanggal f6 cap f7 -1)"%(key,_st_tc["collected"],_cap_tc,_st_tc["tcAdWatched"]))
            _out_tc=pb_str(3,_v198_period_key())
            if _spec_id and _st_tc["collected"]: _out_tc+=pb_int(4,_st_tc["collected"])
            if _st_tc["tcAdWatched"]: _out_tc+=pb_bool(5,True)
            return name,_out_tc+pb_int(6,_cap_tc)+pb_int(7,-1)
        if eid==2:
            if not _st_tc["tcAdWatched"]:
                _st_tc["tcAdWatched"]=True; _st_tc["capBonus"]+=V233_TC_CAP_BONUS
                update_account(LAST_UID[0],passXpDaily=_st_tc)
                log_block("passxp-v233","tc ads cap naik +%d jadi %d (mini terlabel) hex=%s"%(V233_TC_CAP_BONUS,v233_xp_cap(_st_tc),data[:128].hex()))
            else:
                log_block("passxp-v233","tc ads DEDUPE sudah AdWatched hari ini cap=%d"%v233_xp_cap(_st_tc))
            return name,pb_int(1,1)+pb_int(2,v233_xp_cap(_st_tc))
        return name,pb_int(1,2)+pb_str(2,"")+pb_int(3,0)+pb_bool(4,False)''',
'''    if name=="tc":
        # v291 dump CapRequestEventId GetInfo0 UpdateInfo1
        # RequestMaxCap2; CapResponseEventId GetInfo0 MaxCap1
        # UpdateInfo2. CapSpecification f1 Type f2 SubType string.
        # GetInfo f2 CallbackId f3 spec; Update/MaxCap f2 spec
        # f3 AdWatched. Amount/cap/ad terpisah per type+subtype.
        _acc_tc=current_account()
        _spec_field=3 if eid==0 else 2
        _spec_raw=f.get(_spec_field,[b""])[0]
        _spec=parse_pb(bytes(_spec_raw)) if isinstance(
            _spec_raw,(bytes,bytearray)) else {}
        _cap_type=f_int(_spec,1,0); _subtype=f_str(_spec,2)
        if _cap_type==3 and _subtype not in ("Screws","MeteorOre"):
            # Probe asli subtype Resource kosong/MeteorOres diam.
            log_block("cap-v291","tc Resource subtype tak dikenal=%r TANPA respons (pola probe asli)"%_subtype)
            return False
        if eid==0:
            _callback=f_int(f,2,0)
            _st_tc,_key_tc,_entry_tc=v291_cap_entry(
                _acc_tc,_cap_type,_subtype)
            _out_tc=b""  # EventId0 absen di wire asli
            if _callback: _out_tc+=pb_int(2,_callback)
            _out_tc+=pb_str(3,_v198_period_key())
            if _entry_tc["amount"]: _out_tc+=pb_int(4,_entry_tc["amount"])
            if _entry_tc["adWatched"]: _out_tc+=pb_bool(5,True)
            _out_tc+=pb_int(6,_entry_tc["cap"])+pb_int(7,v291_cap_total(_cap_type,_subtype))
            log_block("cap-v291","tc GetInfo callback=%d type=%d subtype=%r amount=%d cap=%d adWatched=%s"%(
                _callback,_cap_type,_subtype,_entry_tc["amount"],
                _entry_tc["cap"],_entry_tc["adWatched"]))
            return name,_out_tc
        if eid==1:
            _ad_watched=f_bool(f,3,False)
            if not _ad_watched:
                _st_tc,_key_tc,_entry_tc=v291_cap_entry(
                    _acc_tc,_cap_type,_subtype)
                log_block("cap-v291","tc UpdateInfo TANPA AdWatched type=%d subtype=%r amount=%d cap=%d"%(
                    _cap_type,_subtype,_entry_tc["amount"],_entry_tc["cap"]))
                _out_tc=pb_int(1,2)+pb_str(2,_v198_period_key())
                if _entry_tc["amount"]: _out_tc+=pb_int(3,_entry_tc["amount"])
                if _entry_tc["adWatched"]: _out_tc+=pb_bool(4,True)
                return name,_out_tc
            _st_tc,_entry_tc,_changed_tc,_xp_tc=v291_cap_ad_increase(
                _acc_tc,_cap_type,_subtype)
            _fields_tc={"capDaily":_st_tc}
            if _xp_tc is not None: _fields_tc["passXpDaily"]=_xp_tc
            update_account(LAST_UID[0],**_fields_tc)
            log_block("cap-v291","tc UpdateInfo AdWatched type=%d subtype=%r berubah=%s amount=%d cap=%d (kenaikan sekali/hari)"%(
                _cap_type,_subtype,_changed_tc,_entry_tc["amount"],
                _entry_tc["cap"]))
            _out_tc=pb_int(1,2)+pb_str(2,_v198_period_key())
            if _entry_tc["amount"]: _out_tc+=pb_int(3,_entry_tc["amount"])
            return name,_out_tc+pb_bool(4,True)
        if eid==2:
            _st_tc,_key_tc,_entry_tc=v291_cap_entry(
                _acc_tc,_cap_type,_subtype)
            log_block("cap-v291","tc RequestMaxCap type=%d subtype=%r maxCap=%d amount=%d adWatched=%s (baca saja)"%(
                _cap_type,_subtype,_entry_tc["cap"],_entry_tc["amount"],
                _entry_tc["adWatched"]))
            return name,pb_int(1,1)+pb_int(2,_entry_tc["cap"])
        log_block("cap-v291","tc eid tak dikenal=%d hex=%s"%(eid,data[:96].hex()))
        return name,pb_int(1,eid)''')

# ---------- ad_boost exact type/periode/sekali ----------
_old_ad_start=s.index('    if name=="ad_boost":')
_old_ad_end=s.index('    if name=="mbk":',_old_ad_start)
_old_ad=s[_old_ad_start:_old_ad_end]
_new_ad='''    if name=="ad_boost":
        # v291 dump AdBoostGameType Pizza0 Fruit1 CrazyRun2
        # EventQuest3 WorldRace4 PetParade5 Shooter6 EggHunt7
        # Staircase8 RingRace9 GroundRace10 Collection11
        # RingCollection12 Cupid13 Fashion14 Stalker15 Marathon16
        # Race17 XdCooked18 Mecha19 Slope20 PropHunt21.
        # Probe asli Bonus=1 semua type: koefisien bonus, bukan
        # jumlah koin pending. Watched hanya grant pending type
        # persis + periode sama sekali. Pending baru hanya koin
        # (tiket boosted lewat RoundBoost, bukan dobel).
        acc=current_account(); _type291=f_int(f,2,0)
        _pend_map291=v291_ad_pending_map(acc)
        _pend291=v291_ad_pending_get(acc,_type291)
        if eid==0:
            _bonus291=1
            log_block("adboost-v291","info type=%d bonusKoefisien=%d pendingKoin=%d pending=%s"%(
                _type291,_bonus291,
                int((_pend291 or {}).get("coins",0) or 0),
                (_pend291 or {}).get("key","-")))
            return name,pb_int(2,_bonus291)  # EventId0 absen wire asli
        if eid!=1:
            log_block("adboost-v291","eid tak dikenal=%d type=%d TANPA grant"%(
                eid,_type291))
            return name,pb_int(1,eid)
        _reward291=money(); _granted291=False
        if _pend291:
            _c291=int(_pend291.get("coins",0) or 0)
            _t_want291=int(_pend291.get("tickets",0) or 0)
            _e_want291=int(_pend291.get("event",0) or 0)
            _t291,_cap291,_cap_entry291=v291_ticket_grant(acc,_t_want291)
            _e291,_cap291,_event_entry291=v291_event_grant(
                dict(acc,capDaily=_cap291),_e_want291)
            _evb291=event_balances(acc)
            _evb291["Xmas2026"]=int(_evb291.get("Xmas2026",0) or 0)+_e291
            _pend291=dict(_pend291); _pend291["claimed"]=True
            _pend_map291[str(_type291)]=_pend291
            update_account(LAST_UID[0],
                           coins=int(acc.get("coins",0) or 0)+_c291,
                           tickets=int(acc.get("tickets",0) or 0)+_t291,
                           eventCurrencies=_evb291,capDaily=_cap291,
                           adBoostPending=_pend_map291)
            _reward291=money(coins=_c291,tickets=_t291)
            if _e291:
                _reward291+=pb_msg(4,pb_str(1,"Xmas2026")+pb_int(2,_e291))
            _granted291=True
            log_block("adboost-v291","watched type=%d grant koin+%d tiket+%d/%d Xmas+%d/%d key=%s"%(
                _type291,_c291,_t291,_t_want291,_e291,_e_want291,
                _pend291.get("key","-")))
        else:
            log_block("adboost-v291","watched type=%d TANPA grant (tidak ada pending type itu/sudah klaim/kedaluwarsa)"%_type291)
        return [(name,pb_int(1,1)+pb_msg(2,_reward291)
                 +pb_msg(3,v233_xp_reward_bytes(current_account(),0))
                 +pb_msg(4,wallet_money())),var_broadcast("wa",wallet_money())]
'''
s=s[:_old_ad_start]+_new_ad+s[_old_ad_end:]

# ---------- rb RoundBoost persisten ----------
rep('''    if name=="rb": return name,pb_int(1,0)+pb_int(2,0)+pb_int(3,0)''',
'''    if name=="rb":
        # v291 dump RoundBoostEventId GetInfo0 UpdateInfo1
        # UseBoost2. Update f2 BoostType f3 RewardId; Use f2
        # BoostType. Respons tanpa EventId: f1 PetParadeBoosts
        # f2 CrazyRunBoosts f3 ShooterGameBoosts.
        _acc_rb=current_account()
        if eid==0:
            _st_rb=v291_round_boost_state(_acc_rb)
            log_block("roundboost-v291","GetInfo parade=%d crazy=%d shooter=%d armed=%s"%(
                _st_rb["amounts"]["0"],_st_rb["amounts"]["1"],
                _st_rb["amounts"]["5"],_st_rb["armed"]))
            return name,v291_round_boost_bytes(_st_rb)
        if eid==1:
            _ctx_rb=f_int(f,2,0); _reward_rb=f_str(f,3)
            _st_rb,_ok_rb,_add_rb,_why_rb=v291_round_boost_add(
                _acc_rb,_ctx_rb,_reward_rb)
            update_account(LAST_UID[0],roundBoost=_st_rb)
            log_block("roundboost-v291","UpdateInfo iklan context=%d rewardId=%r ok=%s tambah=%d stok=%s adsHari=%s alasan=%s"%(
                _ctx_rb,_reward_rb,_ok_rb,_add_rb,_st_rb["amounts"],
                _st_rb["adsToday"],_why_rb or "-"))
            return name,v291_round_boost_bytes(_st_rb)
        if eid==2:
            _ctx_rb=f_int(f,2,0)
            _st_rb,_ok_rb=v291_round_boost_arm(_acc_rb,_ctx_rb)
            update_account(LAST_UID[0],roundBoost=_st_rb)
            log_block("roundboost-v291","UseBoost context=%d ok=%s stok=%s armed=%s"%(
                _ctx_rb,_ok_rb,_st_rb["amounts"],_st_rb["armed"]))
            return name,v291_round_boost_bytes(_st_rb)
        log_block("roundboost-v291","eid tak dikenal=%d hex=%s"%(eid,data[:96].hex()))
        return name,v291_round_boost_bytes(
            v291_round_boost_state(_acc_rb))''')

# ---------- Crazy Run boosted/cap/pending ----------
rep('''                _coins265,_tix265,_ev265=v265_cr_reward(_time)''',
'''                _coins265,_tix265,_ev265=v265_cr_reward(_time)
                _tix_base291=_tix265
                _tier291=0 if _time<=62 else 1 if _time<=94 else 2
                _rb291,_rb_used291=v291_round_boost_use(acc,1,1)
                _diff291=(30,20,15)[_tier291] if _rb_used291 else 0
                _tix_want291=_tix265+_diff291
                _tix265,_cap291,_cap_entry291=v291_ticket_grant(
                    acc,_tix_want291)
                _ev265,_cap291,_event_entry291=v291_event_grant(
                    dict(acc,capDaily=_cap291),_ev265)''')
rep('''                _bst266,_ms266=v266_buff_consume(acc)
                _evb265=event_balances(acc); _evb265["Xmas2026"]=int(_evb265.get("Xmas2026",0) or 0)+_ev265
                update_account(me,crazyRun=_cr,coins=int(acc.get("coins",0) or 0)+_coins265,
                               tickets=int(acc.get("tickets",0) or 0)+_tix265,eventCurrencies=_evb265,
                               sourceCapBuff=_bst266,
                               adBoostPending=v266_ad_pending(2,_coins265,_tix265,_ev265,key="crazy:"+_gid),''',
'''                _bst266,_ms266,_buff_used291=v291_buff_consume(acc)
                _evb265=event_balances(acc); _evb265["Xmas2026"]=int(_evb265.get("Xmas2026",0) or 0)+_ev265
                update_account(me,crazyRun=_cr,coins=int(acc.get("coins",0) or 0)+_coins265,
                               tickets=int(acc.get("tickets",0) or 0)+_tix265,eventCurrencies=_evb265,
                               sourceCapBuff=_bst266,capDaily=_cap291,
                               roundBoost=_rb291,
                               adBoostPending=v291_ad_pending(acc,2,_coins265 if _buff_used291 else 0,key="crazy:"+_gid),''')
rep('''                _fin265={"time":_time,"coins":_coins265,"tickets":_tix265,"event":_ev265,
                         "runCount":int(_cr.get("runCount",0) or 0),"xpEarned":_xp_earn,
                         "petEarned":_earn_pet266,"petCurrent":_cur_pet266,"milestone":_ms266,
                         "buffSpent":_bst266["spent"]}''',
'''                _fin265={"time":_time,"coins":_coins265,"tickets":_tix265,"event":_ev265,
                         "runCount":int(_cr.get("runCount",0) or 0),"xpEarned":_xp_earn,
                         "petEarned":_earn_pet266,"petCurrent":_cur_pet266,"milestone":_ms266,
                         "buffSpent":_bst266["spent"],
                         "boostUsed":bool(_rb_used291),
                         "ticketsWant":_tix_want291,
                         "dailyTickets":int(_cap_entry291["amount"])}''')
rep('''            _res=(pb_int(1,7)+pb_str(2,_gid)+pb_str(3,me)
                  +pb_msg(4,_qr266)+pb_msg(5,pb_msg(1,_money265))
                  +pb_msg(6,wallet_money())+pb_float(7,_fin265["time"])
                  +pb_int(8,ctx_pid())+pb_int(9,_fin265["runCount"])
                  +pb_msg(11,v233_xp_reward_bytes(current_account(),_xp_earn,_xp_st))
                  +pb_msg(12,b""))''',
'''            _res=(pb_int(1,7)+pb_str(2,_gid)+pb_str(3,me)
                  +pb_msg(4,_qr266)+pb_msg(5,pb_msg(1,_money265))
                  +pb_msg(6,wallet_money())+pb_float(7,_fin265["time"])
                  +pb_int(8,ctx_pid())+pb_int(9,_fin265["runCount"])
                  +(pb_bool(10,True) if _fin265.get("boostUsed") else b"")
                  +pb_msg(11,v233_xp_reward_bytes(current_account(),_xp_earn,_xp_st))
                  +pb_msg(12,b""))''')
rep('''            log_block("minigame-v266","crazy-run finish game=%s time=%.2f reward=%dkoin+%dtiket+Xmas%d runCount=%d wantPetXp=%s xpPet+%d (skrg %d) xpPass+%d collected=%d/%d buffTerpakai=%d/%d milestone=%d doublePending=%dkoin"%(_gid[:8],_fin265["time"],_fin265["coins"],_fin265["tickets"],_fin265["event"],_fin265["runCount"],_want_pet,int(_fin265.get("petEarned",0) or 0),int(_fin265.get("petCurrent",0) or 0),_xp_earn,_xp_st["collected"],v233_xp_cap(_xp_st),int(_fin265.get("buffSpent",0) or 0),V235_BUFF_PER_DAY,int(_fin265.get("milestone",0) or 0),_fin265["coins"]))''',
'''            log_block("minigame-v291","crazy-run finish game=%s time=%.2f reward=%dkoin+%d/%dtiket harian=%d Xmas%d runCount=%d wantPetXp=%s xpPet+%d (skrg %d) xpPass+%d collected=%d/%d buffTerpakai=%d/%d milestone=%d boostDipakai=%s adPendingType=2"%(_gid[:8],_fin265["time"],_fin265["coins"],_fin265["tickets"],int(_fin265.get("ticketsWant",_fin265["tickets"])),int(_fin265.get("dailyTickets",0) or 0),_fin265["event"],_fin265["runCount"],_want_pet,int(_fin265.get("petEarned",0) or 0),int(_fin265.get("petCurrent",0) or 0),_xp_earn,_xp_st["collected"],v233_xp_cap(_xp_st),int(_fin265.get("buffSpent",0) or 0),V235_BUFF_PER_DAY,int(_fin265.get("milestone",0) or 0),bool(_fin265.get("boostUsed"))))''')

# ---------- pizza/buah bonus iklan terbatas ----------
rep('''            if _valid:
                _rank=int(_act.get("rankSTime",0) or 0)''',
'''            if _valid:
                if _ad:
                    _ad_ok291,_cap291,_ad_used291,_ad_limit291,_buff291=v291_quest_ad_bonus(current_account())
                    update_account(LAST_UID[0],capDaily=_cap291)
                    if not _ad_ok291:
                        log_block("adlimit-v291","pizza bonus iklan DITOLAK quest=%s adHari=%d/%d buffTerpakai=%d/%d"%(
                            _qid[:8],_ad_used291,_ad_limit291,
                            _buff291["spent"],V235_BUFF_PER_DAY))
                    _ad=_ad_ok291
                _rank=int(_act.get("rankSTime",0) or 0)''')
rep('''            if _match and _stars and _qid not in _fq["done"]:
                _coins,_event_amt=v235_star_reward("fruit",_base,_stars,_ad)''',
'''            if _match and _stars and _qid not in _fq["done"]:
                if _ad:
                    _ad_ok291,_cap291,_ad_used291,_ad_limit291,_buff291=v291_quest_ad_bonus(current_account())
                    update_account(LAST_UID[0],capDaily=_cap291)
                    if not _ad_ok291:
                        log_block("adlimit-v291","fruit bonus iklan DITOLAK quest=%s adHari=%d/%d buffTerpakai=%d/%d"%(
                            _qid[:8],_ad_used291,_ad_limit291,
                            _buff291["spent"],V235_BUFF_PER_DAY))
                    _ad=_ad_ok291
                _coins,_event_amt=v235_star_reward("fruit",_base,_stars,_ad)''')
# pet gym: jangan konsumsi jatah iklan bila waktu sudah habis
rep('''                if int(_tr.get("adsUsed",0) or 0)>=3: return name,bytes.fromhex("0802")
                _tr["adsUsed"]=int(_tr.get("adsUsed",0) or 0)+1; _tr["endsAt"]=int(_tr.get("endsAt",now))-3600''',
'''                if int(_tr.get("adsUsed",0) or 0)>=3: return name,bytes.fromhex("0802")
                if int(_tr.get("endsAt",0) or 0)<=now:
                    log_block("adlimit-v291","pet gym iklan DITOLAK waktu sudah habis ads=%d/3 jatah tidak terpakai"%int(_tr.get("adsUsed",0) or 0))
                    return name,bytes.fromhex("0802")
                _tr["adsUsed"]=int(_tr.get("adsUsed",0) or 0)+1; _tr["endsAt"]=int(_tr.get("endsAt",now))-3600''')

# ---------- generic: Init wajib, End eid1 saja, type dari gameId ----------
_old_generic_start=s.index('    if name=="genericGameReward":')
_old_generic_end=s.index('    if name=="ll":',_old_generic_start)
_new_generic='''    if name=="genericGameReward":
        # v291 dump client Init0 End1 Possible2 (f2 GameId
        # f3 Score); server RewardResponse0 f2 Result f3 Wallet
        # f4 XpReward f5 Reward f6 Stars f7 UsedRoundBoost
        # f8 ScoreReward; Possible1 f2 Result f3 BuffStatus
        # f4 Rewards f5 BoostedRewards. End tanpa Init, eid
        # asing, atau Init yang sama dipakai ulang ditolak.
        acc=current_account(); _gid_g=f_str(f,2); _score_g=f_int(f,3,0)
        if eid==2:
            _vals=_mg_possible_rewards(acc)
            _out=pb_int(1,1)+pb_msg(2,_mg_result(True))+pb_msg(3,v235_buff_bytes(acc))
            for _v in _vals: _out+=pb_msg(4,money(coins=_v))
            for _v in _vals: _out+=pb_msg(5,money(coins=_v))
            return name,_out
        if eid==0:
            _init_g={"gameId":_gid_g,"at":now,
                     "nonce":str(uuid.uuid4())}
            update_account(LAST_UID[0],genericGameInit=_init_g)
            log_block("adlimit-v291","generic Init game=%s pemain=%s"%(_gid_g,str(LAST_UID[0])[:8]))
            return False
        if eid!=1:
            log_block("adlimit-v291","generic eid tak dikenal=%d game=%s TANPA reward"%(eid,_gid_g))
            return False
        _init_g=dict(acc.get("genericGameInit") or {})
        if (not _gid_g or _init_g.get("gameId")!=_gid_g
                or now-int(_init_g.get("at",0) or 0)>3600):
            log_block("adlimit-v291","generic End DITOLAK game=%s init=%r umur=%d"%(
                _gid_g,_init_g.get("gameId"),
                now-int(_init_g.get("at",0) or 0)))
            return False
        _key_g="generic:"+hashlib.sha256(
            (_gid_g+"|"+str(_init_g.get("nonce") or "")).encode()
            ).hexdigest()[:24]
        _seen=list(acc.get("genericRewardKeys") or [])
        if _key_g in _seen:
            log_block("adlimit-v291","generic End ULANG game=%s DEDUPE window sekali"%_gid_g); return False
        _coins_g=_mg_coins()
        _f_g,_earn_g,_st_g=v233_grant_pass_xp(acc,V233_XP_PER_FINISH,"genericGameReward",dedupe_key=_key_g)
        _f_g["coins"]=int(acc.get("coins",0) or 0)+_coins_g
        _f_g["genericRewardKeys"]=(_seen+[_key_g])[-64:]
        _f_g["genericGameInit"]={}
        _bst_g,_ms_g,_buff_used_g=v291_buff_consume(acc); _f_g["sourceCapBuff"]=_bst_g
        _gid_low_g=_gid_g.lower()
        _ad_type_g=None
        for _needle_g,_type_g in (
                ("pizza",0),("fruit",1),("crazy",2),("eventquest",3),
                ("worldrace",4),("parade",5),("shooter",6),
                ("freezing",6),("egg",7),("stair",8),("ringrace",9),
                ("collection",10),("ringcollection",12),("cupid",13),
                ("fashion",14),("stalker",15),("marathon",16),
                ("race",17),("cooked",18),("mecha",19),("slope",20),
                ("prop",21)):
            if _needle_g in _gid_low_g:
                _ad_type_g=_type_g; break
        if _ad_type_g is not None:
            _f_g["adBoostPending"]=v291_ad_pending(
                acc,_ad_type_g,_coins_g if _buff_used_g else 0,key=_key_g)
        update_account(LAST_UID[0],**_f_g)
        log_block("adlimit-v291","generic End game=%s score=%d koin+%d xp+%d collected=%d/%d buff=%d/%d adType=%s"%(_gid_g,_score_g,_coins_g,_earn_g,_st_g["collected"],v233_xp_cap(_st_g),_bst_g["spent"],V235_BUFF_PER_DAY,_ad_type_g))
        _acc2=current_account()
        _rep_g=[(name,pb_msg(2,_mg_result(True))+pb_msg(3,wallet_money(_acc2))+pb_msg(4,v233_xp_reward_bytes(_acc2,_earn_g,_st_g))+pb_msg(5,v234_quest_reward_bytes(_coins_g,0,0))+pb_int(6,2)+pb_bool(7,_buff_used_g)+pb_msg(8,pb_int(1,0)+pb_int(2,0)+pb_int(3,0)+pb_int(4,0))),var_broadcast("wa",wallet_money())]
        if _earn_g>0: _rep_g.append(v138_progress_updated(V138_PASS_STORE,_acc2))
        return _rep_g
'''
s=s[:_old_generic_start]+_new_generic+s[_old_generic_end:]

open(path, "w", encoding="utf-8").write(s)
print("PATCH V291 OK")
