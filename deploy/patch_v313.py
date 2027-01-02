import sys
src=open(sys.argv[1]).read()
assert "SERVER_VERSION=312" in src
src=src.replace("SERVER_VERSION=312","SERVER_VERSION=313",1)
anchor='SESSIONS={}; _sess_lock=threading.RLock();'
assert anchor in src
src=src.replace(anchor,anchor+'\n_RNK_BOARD313={}; _rnk_board_lock313=threading.RLock()  # v313 leaderboard rnk per room+sesi (bukan persisten)',1)
start=src.index('    if name=="rnk":')
end=src.index('    if name=="SBS":',start)
new_block='''    if name=="rnk":
        # v313 Parkour Race/IceRace route rnk. Koreksi v312
        # dari dump+probe asli 53249719455 + laporan Bartes
        # 11:39 WIB (43 detik bintang 1, leaderboard harus
        # bersih saat player off):
        # 1) Stars f2 adalah enum QuestStars LANGSUNG
        #    (One=0 Two=1 Three=2), bukan message. v312
        #    mengirim pb_msg(2,...) -> parser client membaca
        #    default One=0, bintang selalu 1. Probe asli
        #    sendScore 43.5 membalas reward hex 0801 1002
        #    (eid1, Stars varint 2=Three) + 360koin+Xmas40.
        # 2) Tier bukan ambang waktu mini v312 (<=40/<=60):
        #    43.5 solo tetap tier1/Three. Tier mengikuti
        #    peringkat leaderboard room saat finish
        #    (rank1 tier1, rank2 tier2, rank3+ tier3;
        #    rank1 terbukti probe, rank2/3 urutan
        #    PossibleRewards asli 360/240/180).
        # 3) Leaderboard per room+sesi, bukan semua akun
        #    persisten: probe sesi1 ranking awal KOSONG
        #    (skor lama 38.05 tidak ada), sesudah sendScore
        #    entri muncul roomId=pid sesi (57030 persis);
        #    disconnect lalu sesi2 ranking awal tanpa entri
        #    lama, entri baru 44.5 roomId=pid baru 286091,
        #    berdampingan pemain lain di room itu (56.479).
        #    Rekor pribadi arcadeScores tetap persisten,
        #    tapi tidak masuk board sebelum skor baru sesi
        #    ini. Player off -> entri di-prune.
        acc=current_account()
        _RNK_TABLE313=[(360,40),(240,30),(180,20)]
        def _rnk_money313(c,e):
            return money(coins=c)+pb_msg(4,pb_str(1,"Xmas2026")+pb_int(2,e))
        def _rnk_time313(g):
            return any(k in g.lower() for k in
                ("skating","ice","race","parkour","slope","run","stair"))
        def _rnk_rows313(game,room):
            # Prune entri sesi mati/pindah room, lalu baris
            # board game+room ini urut peringkat.
            with _rnk_board_lock313:
                for _k in list(_RNK_BOARD313):
                    _e=_RNK_BOARD313[_k]; _s=SESSIONS.get(_e["pid"]) or {}
                    if (not _s.get("joined")
                            or str(_s.get("room") or "world")!=_e["room"]):
                        del _RNK_BOARD313[_k]
                _rows=[dict(_e) for _e in _RNK_BOARD313.values()
                       if _e["game"]==game and _e["room"]==room]
            _rows.sort(key=lambda _e:_e["score"],
                       reverse=not _rnk_time313(game))
            return _rows
        def _rnk_ranking_bytes313(game,room):
            _out=b""
            for _e in _rnk_rows313(game,room)[:20]:
                _out+=pb_msg(2,pb_str(1,_e["uid"])
                             +pb_float(2,_e["score"])
                             +pb_int(3,_e["pid"]))
            return _out+pb_str(3,game)
        if eid==5:  # PossibleRewards f2 GameName -> eid6
            _game=f_str(f,2,"")
            _out313=pb_int(1,6)+pb_msg(2,v235_buff_bytes(acc))
            for _c,_e in _RNK_TABLE313: _out313+=pb_msg(3,_rnk_money313(_c,_e))
            for _c,_e in _RNK_TABLE313: _out313+=pb_msg(4,_rnk_money313(_c,_e))
            log_block("rnk-v313","possibleRewards game=%r tabel=360/240/180+Xmas40/30/20"%_game)
            return name,_out313
        if eid==0:  # Ranking f3 GameName, board room+sesi saja
            _game=f_str(f,3,""); _room=sess_room()
            _rows=_rnk_rows313(_game,_room)
            log_block("rnk-v313","ranking game=%r room=%s entri=%d (sesi online room ini saja)"%(
                _game,_room,len(_rows[:20])))
            return name,_rnk_ranking_bytes313(_game,_room)
        if eid==2:  # JoinLobby f2 GameName
            _game=f_str(f,2,"") or f_str(f,3,"")
            log_block("rnk-v313","joinLobby game=%r pemain=%s"%(_game,str(LAST_UID[0])[:8]))
            return name,(pb_int(1,2)+pb_int(2,15)+pb_str(3,_game)
                         +pb_bool(4,False)+pb_int(5,0))
        if eid==3:  # RaceStatus f2 GameName -> eid5
            _game=f_str(f,2,"") or f_str(f,3,"")
            return name,pb_int(1,5)+pb_int(2,0)+pb_str(3,_game)+pb_bool(4,False)
        if eid==4:  # RaceQuit f2 GameName -> default
            _game=f_str(f,2,"") or f_str(f,3,"")
            log_block("rnk-v313","raceQuit game=%r pemain=%s"%(_game,str(LAST_UID[0])[:8]))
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
                log_block("rnk-v313","sendScore DITOLAK game=%r skor=%s"%(_game,_score))
                return name,(pb_int(1,1)+pb_int(2,0)
                    +pb_msg(3,v234_quest_reward_bytes(0,0,0))
                    +pb_msg(4,wallet_money())+pb_bool(5,False)
                    +pb_str(6,_game)+pb_msg(7,v233_xp_reward_bytes(acc,0)))
            _is_time=_rnk_time313(_game)
            _best=_score if (_old<=0 or (_score<_old if _is_time else _score>_old)) else _old
            if _game in _scores or len(_scores)<32:
                _scores[_game]=_best
            # Board room+sesi: entri pid ini, skor terbaik
            # sesi ini; peringkat menentukan tier/bintang.
            _room=sess_room(); _pid=ctx_pid()
            with _rnk_board_lock313:
                _key=(_room,_game,_pid)
                _prev=_RNK_BOARD313.get(_key)
                _board_best=_score
                if _prev:
                    _board_best=(min(_prev["score"],_score) if _is_time
                                 else max(_prev["score"],_score))
                _RNK_BOARD313[_key]={"uid":str(LAST_UID[0]),
                    "score":_board_best,"pid":_pid,"room":_room,
                    "game":_game,"at":now}
            _rows=_rnk_rows313(_game,_room)
            _rank=1+sum(1 for _e in _rows if _e["pid"]!=_pid and
                        (_e["score"]<_board_best if _is_time
                         else _e["score"]>_board_best))
            _tier313=min(2,_rank-1)
            _stars313=2-_tier313  # enum Three=2 Two=1 One=0
            # anti-farm: dedupe kiriman identik <60dtk, cap
            # reward 20/hari reset 07:00 (pola generic v295)
            _day313=dict(acc.get("rnkRewardDay") or {})
            if _day313.get("period")!=_v198_period_key():
                _day313={"period":_v198_period_key(),"count":0}
            _last313=dict(acc.get("rnkLastScore") or {})
            _dup313=(_last313.get("game")==_game
                     and abs(float(_last313.get("score",-1) or -1)-_score)<0.001
                     and now-int(_last313.get("at",0) or 0)<60)
            _fields313={"arcadeScores":_scores}
            if _dup313 or int(_day313.get("count",0) or 0)>=20:
                _fields313["rnkRewardDay"]=_day313
                update_account(LAST_UID[0],**_fields313)
                log_block("rnk-v313","sendScore game=%r skor=%.3f board=%.3f rank=%d/%d reward DEDUPE/CAP count=%d"%(
                    _game,_score,_board_best,_rank,len(_rows),
                    int(_day313.get("count",0) or 0)))
                return [(name,pb_int(1,1)+pb_int(2,_stars313)
                    +pb_msg(3,v234_quest_reward_bytes(0,0,0))
                    +pb_msg(4,wallet_money())+pb_bool(5,False)
                    +pb_str(6,_game)
                    +pb_msg(7,v233_xp_reward_bytes(current_account(),0))),
                    (name,_rnk_ranking_bytes313(_game,_room))]
            _coins313,_event313=_RNK_TABLE313[_tier313]
            _day313["count"]=int(_day313.get("count",0) or 0)+1
            _key313="rnk:%s:%s:%d"%(_game,_day313["period"],_day313["count"])
            _xf313,_earn313,_st313=v233_grant_pass_xp(
                acc,V233_XP_PER_FINISH,"rnk-v313",dedupe_key=_key313)
            _fields313.update(_xf313)
            _fields313["coins"]=int(acc.get("coins",0) or 0)+_coins313
            _ev313=event_balances(acc)
            _ev313["Xmas2026"]=int(_ev313.get("Xmas2026",0) or 0)+_event313
            _fields313["eventCurrencies"]=_ev313
            _bst313,_ms313,_buff313=v291_buff_consume(acc)
            _fields313["sourceCapBuff"]=_bst313
            if _buff313:
                _fields313["adBoostPending"]=v291_ad_pending(
                    acc,17,_coins313,key=_key313)
            _fields313["rnkRewardDay"]=_day313
            _fields313["rnkLastScore"]={"game":_game,"score":_score,"at":now}
            update_account(LAST_UID[0],**_fields313)
            _acc313=current_account()
            log_block("rnk-v313","sendScore game=%r skor=%.3f terbaik=%.3f board=%.3f rank=%d/%d tier=%d starsEnum=%d koin+%d Xmas+%d xp+%d buff=%d count=%d"%(
                _game,_score,_best,_board_best,_rank,len(_rows),
                _tier313,_stars313,_coins313,_event313,_earn313,
                int(_buff313),_day313["count"]))
            _rep313=[(name,pb_int(1,1)+pb_int(2,_stars313)
                +pb_msg(3,v234_quest_reward_bytes(_coins313,0,0,_event313))
                +pb_msg(4,wallet_money(_acc313))+pb_bool(5,_buff313)
                +pb_str(6,_game)
                +pb_msg(7,v233_xp_reward_bytes(_acc313,_earn313,_st313))),
                (name,_rnk_ranking_bytes313(_game,_room)),
                var_broadcast("wa",wallet_money())]
            if _earn313>0:
                _rep313.append(v138_progress_updated(V138_PASS_STORE,_acc313))
            return _rep313
        log_block("rnk-v313","eid tak dikenal=%d hex=%s"%(eid,data[:96].hex()))
        return name,pb_int(1,eid)+pb_str(3,f_str(f,3))
'''
src=src[:start]+new_block+src[end:]
open(sys.argv[2],"w").write(src)
print("patch v313 ok",len(src))
