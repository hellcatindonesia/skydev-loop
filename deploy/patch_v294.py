#!/usr/bin/env python3
# Patch v293 -> v294: sisa audit arcade/quest.
# - rnk high score mesin arcade stub kosong: SendScore tidak
#   disimpan, Ranking tanpa entri. Dump RankingScore
#   f1 UserId f2 Score float f3 RoomId; request eid0 ranking
#   f3 GameName, eid1 sendScore f2 score f3 gameName,
#   eid5 possibleRewards f2 gameName; response eid0 ranking,
#   eid1 reward, eid6 possibleRewards.
# - Host match matchmaking hanya lobby 0/3 yang domain alias;
#   lobby lain host sama world (pola macet v264/v288).
# - Panel houseLikes tidak menyinkronkan kpiValues.
import sys
path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
s = open(path, encoding="utf-8").read()
assert "SERVER_VERSION=293" in s, "bukan v293"
assert "arcade-v294" not in s, "sudah v294"
s = s.replace("SERVER_VERSION=293", "SERVER_VERSION=294", 1)

def rep(old, new, count=1):
    global s
    assert s.count(old) == count, "anchor count %d != %d: %r" % (
        s.count(old), count, old[:160])
    s = s.replace(old, new, count)

rep("    _host264=_mm_match_host() if lt in (0,3) else PUBLIC_HOST",
    "    _host264=_mm_match_host()  # v294 semua lobby domain alias")
rep("threading.Timer(10.0 if lt in (0,3) else 4.0,_mm_same_session_fallback",
    "threading.Timer(10.0,_mm_same_session_fallback")

rep('''                if "houseLikes" in obj: acc["houseLikeCount"]=max(0,min(2000000000,_admin_int(obj,"houseLikes",0)))''',
    '''                if "houseLikes" in obj:
                    acc["houseLikeCount"]=max(0,min(2000000000,_admin_int(obj,"houseLikes",0)))
                    _kv=dict(acc.get("kpiValues") or {}); _kv["house_likes_count"]=max(int(_kv.get("house_likes_count",0) or 0),acc["houseLikeCount"]); acc["kpiValues"]=_kv  # v294 panel sinkron KPI''')

rep('''    if name=="rnk":
        log_block("arcade-v165","rnk eid=%d hex=%s (skor mesin, bentuk belum terkunci)"%(eid,data[:96].hex()))
        return name,pb_int(1,eid)+pb_str(3,f_str(f,3))''',
    '''    if name=="rnk":
        # v294 high score mesin arcade persisten per GameName.
        acc=current_account(); _scores=dict(acc.get("arcadeScores") or {})
        if eid==1:  # SendScore f2 float f3 GameName
            _game=f_str(f,3,""); _score=0.0
            _raw=f.get(2,[None])[0]
            if isinstance(_raw,(bytes,bytearray)) and len(_raw)==4:
                _score=struct.unpack("<f",bytes(_raw))[0]
            elif isinstance(_raw,(int,float)): _score=float(_raw)
            _old=float(_scores.get(_game,0) or 0)
            if _game and _score>_old:
                _scores[_game]=_score
                update_account(LAST_UID[0],arcadeScores=_scores)
            log_block("arcade-v294","rnk sendScore game=%r skor=%s terbaik=%s"%(_game,_score,max(_old,_score)))
            return name,pb_int(1,1)+pb_int(2,0)+pb_msg(3,pb_msg(1,money()))+pb_msg(4,wallet_money())+pb_str(6,_game)
        if eid==5:  # PossibleRewards f2 GameName -> eid6
            _game=f_str(f,2,"")
            log_block("arcade-v294","rnk possibleRewards game=%r"%_game)
            return name,pb_int(1,6)+pb_msg(3,money(coins=300))+pb_msg(3,money(coins=600))+pb_msg(3,money(coins=1200))
        if eid==0:  # Ranking f3 GameName
            _game=f_str(f,3,""); _rows=[]
            try:
                for _uid2,_acc2 in (load_state().get("accounts") or {}).items():
                    _sc=float((_acc2.get("arcadeScores") or {}).get(_game,0) or 0)
                    if _sc>0: _rows.append((_sc,str(_uid2)))
            except Exception: pass
            _rows.sort(reverse=True)
            out=pb_int(1,0)
            for _sc,_uid2 in _rows[:20]:
                out+=pb_msg(2,pb_str(1,_uid2)+pb_float(2,_sc)+pb_int(3,1))
            out+=pb_str(3,_game)
            log_block("arcade-v294","rnk ranking game=%r entri=%d"%(_game,len(_rows[:20])))
            return name,out
        log_block("arcade-v294","rnk eid=%d hex=%s"%(eid,data[:96].hex()))
        return name,pb_int(1,eid)+pb_str(3,f_str(f,3))''')

open(path, "w", encoding="utf-8").write(s)
print("patch v294 ok")
