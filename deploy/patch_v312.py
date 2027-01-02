import sys
src=open(sys.argv[1]).read()
assert "SERVER_VERSION=311" in src
src=src.replace("SERVER_VERSION=311","SERVER_VERSION=312",1)
start=src.index('    if name=="rnk":')
end=src.index('    if name=="SBS":',start)
new_block='''    if name=="rnk":
        # v312 Parkour Race/IceRace route rnk (Ranking proto
        # dump): Request Ranking0 SendScore1 JoinLobby2
        # RaceStatus3 RaceQuit4 PossibleRewards5; Response
        # Ranking0 Reward1 JoinLobby2 LobbyStarted3
        # RaceFinished4 RaceStatus5 PossibleReward6
        # RaceStarted7. RankingRewardResponseMessage f1 eid
        # f2 Stars(QuestStars msg) f3 Reward(QuestReward)
        # f4 Wallet f5 UsedRoundBoost f6 GameName f7 XpReward.
        # v294 salah: f2 varint 0 (Stars bukan message) +
        # f3 QuestReward Money kosong -> window hadiah tidak
        # pernah muncul, koin 0. Log Bartes 11:31 WIB
        # sendScore Skating 38.049 quest GENERIC IceRace maju
        # tapi reward kosong; terbaik max() juga salah untuk
        # game waktu (38.049 < 43.838 tidak tersimpan).
        # Probe asli 53248855074: PossibleRewards Skating
        # Rewards=Boosted=[360koin+Xmas40,240+30,180+20],
        # Ranking f2{uid,score float,roomId} f3 GameName,
        # SendScore solo diam (skor tercatat tanpa grant).
        # Private: SendScore membalas reward bentuk dump
        # tabel asli itu (tier waktu mini terlabel).
        acc=current_account()
        _RNK_TABLE312=[(360,40),(240,30),(180,20)]
        def _rnk_money312(c,e):
            return money(coins=c)+pb_msg(4,pb_str(1,"Xmas2026")+pb_int(2,e))
        def _rnk_time312(g):
            return any(k in g.lower() for k in
                ("skating","ice","race","parkour","slope","run","stair"))
        if eid==5:  # PossibleRewards f2 GameName -> eid6
            _game=f_str(f,2,"")
            _out312=pb_int(1,6)+pb_msg(2,v235_buff_bytes(acc))
            for _c,_e in _RNK_TABLE312: _out312+=pb_msg(3,_rnk_money312(_c,_e))
            for _c,_e in _RNK_TABLE312: _out312+=pb_msg(4,_rnk_money312(_c,_e))
            log_block("rnk-v312","possibleRewards game=%r tabel=360/240/180+Xmas40/30/20"%_game)
            return name,_out312
        if eid==0:  # Ranking f3 GameName
            _game=f_str(f,3,""); _rows=[]
            try:
                for _uid2,_acc2 in (load_state().get("accounts") or {}).items():
                    _sc=float((_acc2.get("arcadeScores") or {}).get(_game,0) or 0)
                    if _sc>0: _rows.append((_sc,str(_uid2)))
            except Exception: pass
            _rows.sort(reverse=not _rnk_time312(_game))
            _out312=b""
            for _sc,_uid2 in _rows[:20]:
                _out312+=pb_msg(2,pb_str(1,_uid2)+pb_float(2,_sc)+pb_int(3,0))
            _out312+=pb_str(3,_game)
            log_block("rnk-v312","ranking game=%r entri=%d urut=%s"%(
                _game,len(_rows[:20]),"waktu-tercepat" if _rnk_time312(_game) else "skor-tertinggi"))
            return name,_out312
        if eid==2:  # JoinLobby f2 GameName
            _game=f_str(f,2,"") or f_str(f,3,"")
            log_block("rnk-v312","joinLobby game=%r pemain=%s"%(_game,str(LAST_UID[0])[:8]))
            return name,(pb_int(1,2)+pb_int(2,15)+pb_str(3,_game)
                         +pb_bool(4,False)+pb_int(5,0))
        if eid==3:  # RaceStatus f2 GameName -> eid5
            _game=f_str(f,2,"") or f_str(f,3,"")
            return name,pb_int(1,5)+pb_int(2,0)+pb_str(3,_game)+pb_bool(4,False)
        if eid==4:  # RaceQuit f2 GameName -> default
            _game=f_str(f,2,"") or f_str(f,3,"")
            log_block("rnk-v312","raceQuit game=%r pemain=%s"%(_game,str(LAST_UID[0])[:8]))
            return name,pb_int(1,4)+pb_str(2,_game)
        if eid==1:  # SendScore f2 float f3 GameName f4 multi
            _game=f_str(f,3,""); _score=0.0
            _raw=f.get(2,[None])[0]
            if isinstance(_raw,(bytes,bytearray)) and len(_raw)==4:
                _score=struct.unpack("<f",bytes(_raw))[0]
            elif isinstance(_raw,(int,float)): _score=float(_raw)
            _scores=dict(acc.get("arcadeScores") or {})
            _old=float(_scores.get(_game,0) or 0)
            if (not re.match(r"^[A-Za-z0-9_-]{1,32}$",_game or "")
                    or _score!=_score or _score<=0 or _score>1000000):
                log_block("rnk-v312","sendScore DITOLAK game=%r skor=%s"%(_game,_score))
                return name,(pb_int(1,1)+pb_msg(2,pb_int(1,0))
                    +pb_msg(3,v234_quest_reward_bytes(0,0,0))
                    +pb_msg(4,wallet_money())+pb_bool(5,False)
                    +pb_str(6,_game)+pb_msg(7,v233_xp_reward_bytes(acc,0)))
            _is_time=_rnk_time312(_game)
            _best=_score if (_old<=0 or (_score<_old if _is_time else _score>_old)) else _old
            if _game in _scores or len(_scores)<32:
                _scores[_game]=_best
            # anti-farm: dedupe kiriman identik <60dtk, cap
            # reward 20/hari reset 07:00 (pola generic v295)
            _day312=dict(acc.get("rnkRewardDay") or {})
            if _day312.get("period")!=_v198_period_key():
                _day312={"period":_v198_period_key(),"count":0}
            _last312=dict(acc.get("rnkLastScore") or {})
            _dup312=(_last312.get("game")==_game
                     and abs(float(_last312.get("score",-1) or -1)-_score)<0.001
                     and now-int(_last312.get("at",0) or 0)<60)
            _fields312={"arcadeScores":_scores}
            if _dup312 or int(_day312.get("count",0) or 0)>=20:
                _fields312["rnkRewardDay"]=_day312
                update_account(LAST_UID[0],**_fields312)
                log_block("rnk-v312","sendScore game=%r skor=%.3f terbaik=%.3f reward DEDUPE/CAP count=%d"%(
                    _game,_score,_best,int(_day312.get("count",0) or 0)))
                return name,(pb_int(1,1)+pb_msg(2,pb_int(1,0))
                    +pb_msg(3,v234_quest_reward_bytes(0,0,0))
                    +pb_msg(4,wallet_money())+pb_bool(5,False)
                    +pb_str(6,_game)+pb_msg(7,v233_xp_reward_bytes(current_account(),0)))
            if _is_time:
                _tier312=0 if _score<=40 else 1 if _score<=60 else 2
            else:
                _tier312=0 if _score>=150 else 1 if _score>=50 else 2
            _coins312,_event312=_RNK_TABLE312[_tier312]
            _stars312=2-_tier312
            _day312["count"]=int(_day312.get("count",0) or 0)+1
            _key312="rnk:%s:%s:%d"%(_game,_day312["period"],_day312["count"])
            _xf312,_earn312,_st312=v233_grant_pass_xp(
                acc,V233_XP_PER_FINISH,"rnk-v312",dedupe_key=_key312)
            _fields312.update(_xf312)
            _fields312["coins"]=int(acc.get("coins",0) or 0)+_coins312
            _ev312=event_balances(acc)
            _ev312["Xmas2026"]=int(_ev312.get("Xmas2026",0) or 0)+_event312
            _fields312["eventCurrencies"]=_ev312
            _bst312,_ms312,_buff312=v291_buff_consume(acc)
            _fields312["sourceCapBuff"]=_bst312
            if _buff312:
                _fields312["adBoostPending"]=v291_ad_pending(
                    acc,17,_coins312,key=_key312)
            _fields312["rnkRewardDay"]=_day312
            _fields312["rnkLastScore"]={"game":_game,"score":_score,"at":now}
            update_account(LAST_UID[0],**_fields312)
            _acc312=current_account()
            log_block("rnk-v312","sendScore game=%r skor=%.3f terbaik=%.3f tier=%d koin+%d Xmas+%d xp+%d buff=%d count=%d"%(
                _game,_score,_best,_tier312,_coins312,_event312,_earn312,
                int(_buff312),_day312["count"]))
            _rep312=[(name,pb_int(1,1)+pb_msg(2,pb_int(1,_stars312))
                +pb_msg(3,v234_quest_reward_bytes(_coins312,0,0,_event312))
                +pb_msg(4,wallet_money(_acc312))+pb_bool(5,_buff312)
                +pb_str(6,_game)
                +pb_msg(7,v233_xp_reward_bytes(_acc312,_earn312,_st312))),
                var_broadcast("wa",wallet_money())]
            if _earn312>0:
                _rep312.append(v138_progress_updated(V138_PASS_STORE,_acc312))
            return _rep312
        log_block("rnk-v312","eid tak dikenal=%d hex=%s"%(eid,data[:96].hex()))
        return name,pb_int(1,eid)+pb_str(3,f_str(f,3))
'''
src=src[:start]+new_block+src[end:]
open(sys.argv[2],"w").write(src)
print("patch v312 ok",len(src))
