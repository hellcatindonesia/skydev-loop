#!/usr/bin/env python3
# Patch v299: audit lanjutan Event Pass/Piggy Bank.
# - LevelPoints level maksimum = surplus di atas 2400, bukan
#   dipin 100 (2660 -> 260, cocok Kotak Bonus 260/600).
# - hwn eid6 BonusBank PointsToComplete=600, GiftId stabil,
#   quantity item/pet di-expand.
# - Isi Kotak Bonus dari pool lootbox asli capture lb-info:
#   gems 40/20/10/5 atau koin 7500/2500/1500/2000, satu hasil.
#   Bobot kualitas mengikuti v236 (probabilitas persis bonus
#   belum capture, poolnya asli).
# - Tutup bypass lb eid2 pass_xmas_2026_bonus_bank 1 gem.
# - Harga skip pass tampil 12 gems, sama dengan tagihan.
# - Lock main+clone untuk claim dan pigbank status/collect.
import sys
path=sys.argv[1]; src=open(path,encoding="utf-8").read()
if "SERVER_VERSION=299" in src and "v299_bonus_pool_pick" in src:
    print("v299 sudah terpatch"); raise SystemExit(0)
def rep(old,new,count=1):
    global src
    found=src.count(old)
    if found!=count: raise SystemExit("anchor %r ditemukan %d harapan %d"%(old[:120],found,count))
    src=src.replace(old,new,count)

rep("SERVER_VERSION=298","SERVER_VERSION=299")
rep("=== PK XD server v298 BESAR","=== PK XD server v299 BESAR")

# Label setting bonus: pool asli, setting lama tidak lagi grant.
rep('''    ("passBonusBankCoins","Bonus bank pass (koin, mini terlabel; isi lootbox asli belum capture)","Pass & kalender",5000,0,10000000),
    ("passBonusBankGems","Bonus bank pass (gems, mini terlabel; isi lootbox asli belum capture)","Pass & kalender",10,0,100000),''',
'''    ("passBonusBankCoins","Bonus bank pass koin cadangan lama (v299 tidak dipakai; pool lootbox asli capture)","Pass & kalender",5000,0,10000000),
    ("passBonusBankGems","Bonus bank pass gems cadangan lama (v299 tidak dipakai; pool lootbox asli capture)","Pass & kalender",10,0,100000),''')

# Harga skip tampil sama tagihan: kecualikan offer skip dari
# transformasi semua harga menjadi 1 gem.
rep('''            if isinstance(p,dict) and p.get("kind") in ("IN_APP_PURCHASE","SUBSCRIPTION","HARD_CURRENCY","SOFT_CURRENCY","EVENT_CURRENCY") and not (p.get("kind")=="EVENT_CURRENCY" and str(_ev237.get("currencyName") or "")=="Xmas2026"):''',
'''            if isinstance(p,dict) and p.get("kind") in ("IN_APP_PURCHASE","SUBSCRIPTION","HARD_CURRENCY","SOFT_CURRENCY","EVENT_CURRENCY") and str(x.get("offerId") or "")!="pass_xmas_2026_skip" and not (p.get("kind")=="EVENT_CURRENCY" and str(_ev237.get("currencyName") or "")=="Xmas2026"):''')

# LevelPoints surplus.
rep('''        lvl=min(V138_PASS_MAX_LEVEL,1+st["points"]//V138_PASS_POINTS_PER_LEVEL)
        return lvl,(V138_PASS_POINTS_PER_LEVEL if lvl>=V138_PASS_MAX_LEVEL else st["points"]%V138_PASS_POINTS_PER_LEVEL)''',
'''        lvl=min(V138_PASS_MAX_LEVEL,1+st["points"]//V138_PASS_POINTS_PER_LEVEL)
        # v299 carry-over: level maks LevelPoints=surplus di
        # atas ambang 2400 (2660 -> 260), bukan dipin 100.
        return lvl,(max(0,st["points"]-2400) if lvl>=V138_PASS_MAX_LEVEL else st["points"]%V138_PASS_POINTS_PER_LEVEL)''')

# Pool bonus asli. V236_LB_CONFIGS didefinisikan sesudah
# v138_grant, tetapi lookup global saat runtime sudah ada.
rep('''    # bonus bank lootbox: isi asli belum tertangkap, mini terlabel
    if loot: coins+=admin_setting("passBonusBankCoins"); gems+=admin_setting("passBonusBankGems")''',
'''    # v299 bonus bank: satu hasil dari pool lootbox asli
    # capture lb-info coin_and_gem_bonus_bank_lootbox
    # (gems 40/20/10/5, koin 7500/2500/1500/2000).
    if loot:
        _pool299=list((globals().get("V236_LB_CONFIGS") or {}).get(
            "coin_and_gem_bonus_bank_lootbox",(89,[]))[1])
        _pick299=None
        if _pool299:
            _weights299=[globals().get("v236_lb_weight",lambda _it:1.0)(_it)
                         for _it in _pool299]
            _roll299=random.random()*sum(_weights299)
            for _it299,_w299 in zip(_pool299,_weights299):
                _roll299-=_w299
                if _roll299<=0: _pick299=_it299; break
            if _pick299 is None: _pick299=_pool299[-1]
        if _pick299 is not None and _pick299[5]:
            _mf299=parse_pb(bytes.fromhex(_pick299[5]))
            coins+=f_int(_mf299,1,0); gems+=f_int(_mf299,2,0)
            log_block("pass-v299","bonus pool asli hasil koin+%d gems+%d"%(
                f_int(_mf299,1,0),f_int(_mf299,2,0)))
        else:
            coins+=admin_setting("passBonusBankCoins")
            gems+=admin_setting("passBonusBankGems")''')
# Penanda idempoten eksplisit di komentar helper bonus.
rep('''def v298_bonus_earned(points):''','''def v299_bonus_pool_pick(): return "coin_and_gem_bonus_bank_lootbox"
def v298_bonus_earned(points):''')

# Log reward claim dari received aktual, bukan setting lama.
rep('''                        _rc+=o[8][0]+(admin_setting("passBonusBankCoins") if o[8][5] else 0); _rg+=o[8][1]+(admin_setting("passBonusBankGems") if o[8][5] else 0); _rev+=o[8][2]''',
'''                        _rc+=f_int(parse_pb(received),1,0); _rg+=f_int(parse_pb(received),2,0); _rev+=o[8][2]''')
rep('''                _rc+=_co[0]+(admin_setting("passBonusBankCoins") if _co[5] else 0); _rg+=_co[1]+(admin_setting("passBonusBankGems") if _co[5] else 0); _rev+=_co[2]''',
'''                _rc+=f_int(parse_pb(received),1,0); _rg+=f_int(parse_pb(received),2,0); _rev+=_co[2]''')

# hwn eid6 GiftId, quantity, bonus 600.
rep('''            def _ms(o,level,premium,points_to_complete=None):
                c=o[8]
                _ptc=(max(0,level-1)*V138_PASS_POINTS_PER_LEVEL
                      if points_to_complete is None else int(points_to_complete))
                out=pb_int(2,_ptc)+pb_bool(3,premium)+pb_int(4,level)
                _m=money(coins=c[0],gems=c[1])
                for nm,val in c[2]: _m+=pb_msg(4,pb_str(1,nm)+pb_int(2,int(val)))
                if _m: out+=pb_msg(5,_m)
                out+=pb_packed_ints(6,[i[0] for i in c[3]])
                if c[5]: out+=pb_bool(7,True)+pb_str(10,str(c[5][0][0]))
                out+=pb_packed_ints(11,[p[0] for p in c[4]])
                return out''',
'''            def _ms(o,level,premium,points_to_complete=None,gift_id=0):
                c=o[8]
                _ptc=(max(0,level-1)*V138_PASS_POINTS_PER_LEVEL
                      if points_to_complete is None else int(points_to_complete))
                out=b""
                if gift_id: out+=pb_int(1,int(gift_id))
                out+=pb_int(2,_ptc)+pb_bool(3,premium)+pb_int(4,level)
                _m=money(coins=c[0],gems=c[1])
                for nm,val in c[2]: _m+=pb_msg(4,pb_str(1,nm)+pb_int(2,int(val)))
                if _m: out+=pb_msg(5,_m)
                _items=[]
                for _iid,_qty,_typ in c[3]: _items.extend([int(_iid)]*max(0,int(_qty or 0)))
                out+=pb_packed_ints(6,_items)
                if c[5]: out+=pb_bool(7,True)+pb_str(10,str(c[5][0][0]))
                _pets=[]
                for _ptype,_qty in c[4]: _pets.extend([int(_ptype)]*max(0,int(_qty or 0)))
                out+=pb_packed_ints(11,_pets)
                return out''')
rep('''                    if "free" in o[4]: out+=pb_msg(2,_ms(o,level,False))
                    elif "premium" in o[4]: out+=pb_msg(2,_ms(o,level,True))
                    elif "superPass" in o[4]: out+=pb_msg(4,_ms(o,level,True))''',
'''                    if "free" in o[4]: out+=pb_msg(2,_ms(o,level,False,gift_id=level*10+1))
                    elif "premium" in o[4]: out+=pb_msg(2,_ms(o,level,True,gift_id=level*10+2))
                    elif "superPass" in o[4]: out+=pb_msg(4,_ms(o,level,True,gift_id=level*10+3))''')
rep('''            if _bb: out+=pb_msg(3,_ms(_bb,V138_PASS_MAX_LEVEL,True,V298_BONUS_BASE))''',
'''            if _bb: out+=pb_msg(3,_ms(_bb,V138_PASS_MAX_LEVEL,True,V298_BONUS_EVERY,gift_id=999))''')

# Tutup bypass lb bonus.
rep('''        if not _cfg: _err="Kotak tidak dikenal server mini"
        elif _offer==V235_BUFF_LOOTBOX_OFFER and _milestone is None:''',
'''        if not _cfg: _err="Kotak tidak dikenal server mini"
        elif _offer=="pass_xmas_2026_bonus_bank":
            _err="Kotak Bonus hanya bisa diklaim lewat Event Pass"
        elif _offer==V235_BUFF_LOOTBOX_OFFER and _milestone is None:''')

# Lock claim + pigbank main/clone.
rep('''    if (name in ("ad_boost","rb","tc","fw","hwn","pizza","fruit","gumball","microgame",
                 "genericGameReward","fashionGame","shooter","pp",
                 "crazy-run","crazy_run","petGym","daily_bonus",
                 "A","B","sc","lb")''',
'''    if (name in ("ad_boost","rb","tc","fw","hwn","pizza","fruit","gumball","microgame",
                 "genericGameReward","fashionGame","shooter","pp",
                 "crazy-run","crazy_run","petGym","daily_bonus",
                 "A","B","sc","lb","claim","pigbank/status","pigbank/collect")''')

open(path,"w",encoding="utf-8").write(src)
print("patch v299 OK")
