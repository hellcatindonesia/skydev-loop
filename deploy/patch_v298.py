#!/usr/bin/env python3
# Patch v298: Event Pass bonus bank + Claim All reward window +
# Piggy Bank alur lengkap.
# Bukti:
# - Screenshot Bartes 2027-01-02: poin pass 2660, Kotak Bonus
#   0/600. Database live: bonus_bank sudah purchases=1. Rumus
#   lama avail=floor((points-2400)/600)+1 memberi kotak pertama
#   tepat di 2400; client menghitung unspent=points-2400-600*klaim
#   sehingga 2660-2400-600 negatif -> tampil 0 dan tidak naik
#   sampai 3000. Rumus benar: kotak pertama selesai di 3000,
#   avail=floor((points-2400)/600); marker kelebihan lama
#   di-heal turun ke avail (hadiah lama tidak ditarik).
# - Dump SpecialEventCollectAllPassMilestonesResponse f2 =
#   repeated GrantGiftResponse. Kode lama mengirim satu
#   GamePurchaseResponse; client mengurai sebagai GrantGift
#   sehingga window hadiah kosong/tidak tampil.
# - Probe server asli run 53232145983 (read-only):
#   pigbank/status progress=1.0 reward=1500 koin,
#   adBoosted=2250, collectionsToday absen=0, max=2,
#   cooldown absen, offlineFill=43200, onlineFill=3600.
#   hwn eid6 tidak dijawab server asli; status milestone lokal
#   tetap diperbaiki threshold-nya agar tidak karangan.
import sys

path = sys.argv[1]
src = open(path, encoding="utf-8").read()
if "SERVER_VERSION=298" in src and "v298_pigbank_status" in src:
    print("v298 sudah terpatch")
    raise SystemExit(0)

def rep(old, new, count=1):
    global src
    found = src.count(old)
    if found != count:
        raise SystemExit("anchor %r ditemukan %d, harapan %d" % (old[:120], found, count))
    src = src.replace(old, new, count)

rep("SERVER_VERSION=297", "SERVER_VERSION=298")
rep("=== PK XD server v295 BESAR", "=== PK XD server v298 BESAR")

# Setting Piggy Bank dari probe asli; tetap bisa diubah panel.
# Label bonus bank diperjelas mini karena isi lootbox asli
# coin_and_gem_bonus_bank_lootbox belum tertangkap.
rep('''    ("passBonusBankCoins","Bonus bank pass (koin)","Pass & kalender",5000,0,10000000),
    ("passBonusBankGems","Bonus bank pass (gems)","Pass & kalender",10,0,100000),''',
    '''    ("passBonusBankCoins","Bonus bank pass (koin, mini terlabel; isi lootbox asli belum capture)","Pass & kalender",5000,0,10000000),
    ("passBonusBankGems","Bonus bank pass (gems, mini terlabel; isi lootbox asli belum capture)","Pass & kalender",10,0,100000),
    ("pigBankRewardCoins","Piggy Bank reward penuh (koin, probe asli run 53232145983 = 1500)","Harian",1500,0,10000000),
    ("pigBankAdRewardCoins","Piggy Bank reward penuh sesudah iklan (koin, probe asli = 2250)","Harian",2250,0,10000000),
    ("pigBankMaxCollectionsPerDay","Piggy Bank maks koleksi per hari reset 07:00 WIB (probe asli = 2)","Harian",2,0,100),
    ("pigBankOfflineFillSecs","Piggy Bank isi penuh offline (detik, probe asli = 43200)","Harian",43200,1,31536000),
    ("pigBankOnlineFillSecs","Piggy Bank isi penuh online (detik, probe asli = 3600)","Harian",3600,1,31536000),''')

# Helper v298 disisipkan sebelum v138_prog. Semua dependensi
# (admin_setting, _v198_*, SESSIONS, pet_data, money) sudah
# terdefinisi sebelum titik ini.
rep('''V138_PASS_POINTS_PER_LEVEL=100; V138_PASS_MAX_LEVEL=25
def v138_prog(acc,store):''',
    '''V138_PASS_POINTS_PER_LEVEL=100; V138_PASS_MAX_LEVEL=25
# --- v298 Event Pass bonus + Piggy Bank ---
V298_BONUS_OFFER="pass_xmas_2026_bonus_bank"
V298_BONUS_BASE=2400; V298_BONUS_EVERY=600
def v298_bonus_earned(points):
    # Kotak pertama selesai sesudah 600 poin di atas 2400
    # (3000), bukan tepat saat mencapai 2400.
    return max(0,(int(points or 0)-V298_BONUS_BASE)//V298_BONUS_EVERY)
def v298_bonus_unspent(points,claims):
    return max(0,int(points or 0)-V298_BONUS_BASE-
               V298_BONUS_EVERY*max(0,int(claims or 0)))
def v298_persist_bonus_heal(acc):
    # Persist marker heal saat client membuka pass/progress.
    # Tanpa ini marker lama=1 di 2660 akan terlihat sah lagi
    # tepat di 3000 dan kotak pertama tidak pernah bisa klaim.
    try:
        raw=dict(((acc.get("progressiveStores") or {}).get(V138_PASS_STORE) or {}).get("purchases") or {})
        allp,st=v138_prog(acc,V138_PASS_STORE)
        if int(raw.get(V298_BONUS_OFFER,0) or 0)!=int(st["purchases"].get(V298_BONUS_OFFER,0) or 0):
            allp[V138_PASS_STORE]=st
            update_account(LAST_UID[0],progressiveStores=allp)
            log_block("pass-v298","bonus heal persisten points=%d marker %d->%d unspent=%d"%(
                st["points"],int(raw.get(V298_BONUS_OFFER,0) or 0),
                int(st["purchases"].get(V298_BONUS_OFFER,0) or 0),
                v298_bonus_unspent(st["points"],st["purchases"].get(V298_BONUS_OFFER,0))))
            return True
    except Exception as _e298:
        log_block("pass-v298","bonus heal gagal %r"%(_e298,))
    return False
def v298_grant_gift_bytes(content,received,new_pets,acc_after=None):
    # GrantGiftResponse: f1 Gift Money, f2 Items[] id diulang
    # per qty, f3 VehicleItems[], f4 Wallet, f6 Pets[].
    items=[]; vehicles=[]
    for iid,qty,typ in (content[3] if content else []):
        target=vehicles if str(typ).upper()=="VEHICLE" else items
        target.extend([int(iid)]*max(0,int(qty or 0)))
    out=b""
    if received: out+=pb_msg(1,received)
    out+=pb_packed_ints(2,items)
    out+=pb_packed_ints(3,vehicles)
    out+=pb_msg(4,wallet_money(acc_after))
    for pet in (new_pets or []):
        out+=pb_msg(6,pet_data(pet,path="grant-gift-v298"))
    return out
def v298_lootbox_results_bytes(loot_claims):
    # ClaimOffersResponse f5 repeated OpenMultipleLootBoxesResult
    # {f1 LootBoxResults[] OpenLootBoxResult{f1 Rewards[]
    # LootBoxItem}, f2 AcquiredRewards[] LootBoxItem}.
    # LootBoxItemType: Money=1 Item=2 Pet=3 Vehicle=4.
    out=b""
    for content,received,new_pets in (loot_claims or []):
        rewards=[]
        if received:
            rewards.append(pb_int(1,1)+pb_int(3,1)+pb_msg(4,received))
        for iid,qty,typ in (content[3] if content else []):
            rewards.append(pb_int(1,4 if str(typ).upper()=="VEHICLE" else 2)+
                           pb_int(2,int(iid))+pb_int(3,max(1,int(qty or 1))))
        for pet in (new_pets or []):
            rewards.append(pb_int(1,3)+pb_int(2,int(pet.get("type",0) or 0))+
                           pb_int(3,1)+pb_msg(7,pet_data(pet,path="lootbox-v298")))
        if not rewards: continue
        one=b"".join(pb_msg(1,r) for r in rewards)
        multi=pb_msg(1,one)+b"".join(pb_msg(2,r) for r in rewards)
        out+=pb_msg(5,multi)
    return out
def v298_pigbank_cfg():
    return {
        "reward":max(0,admin_setting("pigBankRewardCoins")),
        "adReward":max(0,admin_setting("pigBankAdRewardCoins")),
        "max":max(0,admin_setting("pigBankMaxCollectionsPerDay")),
        "offline":max(1,admin_setting("pigBankOfflineFillSecs")),
        "online":max(1,admin_setting("pigBankOnlineFillSecs")),
    }
def v298_pigbank_online(uid):
    try:
        with _sess_lock:
            return any(str(x.get("uid") or "")==str(uid) and x.get("joined")
                       for x in SESSIONS.values())
    except Exception:
        return False
def v298_pigbank_state(acc,now=None,online=None):
    # State persisten acc.pigBank:
    # {period,collectionsToday,progress,lastAccrualAt,
    #  lastCollectAt,totalCollections}
    # Progress diakru dari lastAccrualAt: tarif online bila ada
    # sesi joined akun ini saat status/collect dipanggil, selain
    # itu tarif offline. Status/collect selalu menulis titik
    # akru baru, jadi main+clone tidak menggandakan waktu.
    now=int(time.time()) if now is None else int(now)
    cfg=v298_pigbank_cfg()
    raw=dict(acc.get("pigBank") or {}) if isinstance(acc.get("pigBank"),dict) else {}
    period=_v198_period_key(now)
    st={
        "period":str(raw.get("period") or period),
        "collectionsToday":max(0,int(raw.get("collectionsToday",0) or 0)),
        "progress":max(0.0,min(1.0,float(raw.get("progress",0) or 0))),
        "lastAccrualAt":int(raw.get("lastAccrualAt",0) or 0),
        "lastCollectAt":int(raw.get("lastCollectAt",0) or 0),
        "totalCollections":max(0,int(raw.get("totalCollections",0) or 0)),
        "onlineProgress":max(0.0,min(1.0,float(raw.get("onlineProgress",0) or 0))),
        "offlineProgress":max(0.0,min(1.0,float(raw.get("offlineProgress",0) or 0))),
    }
    if abs((st["onlineProgress"]+st["offlineProgress"])-st["progress"])>0.000001:
        # State lama/panel: atribusi tidak diketahui, taruh di
        # offline agar total tetap sama dengan progress.
        st["offlineProgress"]=st["progress"]; st["onlineProgress"]=0.0
    if st["period"]!=period:
        st["period"]=period; st["collectionsToday"]=0
    if not st["lastAccrualAt"]:
        # Akun lama/baru: mulai kosong dari sekarang. Tidak
        # memberi progress karangan untuk waktu sebelum fitur ada.
        st["lastAccrualAt"]=now
    elapsed=max(0,now-st["lastAccrualAt"])
    if elapsed and st["progress"]<1.0:
        is_online=v298_pigbank_online(acc.get("userId")) if online is None else bool(online)
        fill=cfg["online"] if is_online else cfg["offline"]
        _delta=min(1.0-st["progress"],elapsed/float(fill))
        st["progress"]=max(0.0,min(1.0,st["progress"]+_delta))
        if is_online: st["onlineProgress"]=min(1.0,st["onlineProgress"]+_delta)
        else: st["offlineProgress"]=min(1.0,st["offlineProgress"]+_delta)
    st["lastAccrualAt"]=now
    return st,cfg
def v298_pigbank_cooldown(st,cfg,now=None):
    now=int(time.time()) if now is None else int(now)
    if cfg["max"]<=0 or st["collectionsToday"]>=cfg["max"]:
        return _v198_next_reset(now)
    return 0
def v298_pigbank_status(acc,now=None,online=None):
    now=int(time.time()) if now is None else int(now)
    st,cfg=v298_pigbank_state(acc,now=now,online=online)
    cooldown=v298_pigbank_cooldown(st,cfg,now)
    # Bentuk probe asli: f1 success, f3 progress float,
    # f4 reward Money, f5 ad Money, f7 max, f9 offline,
    # f10 online; f2/f6/f8 default absen bila kosong/0.
    out=pb_bool(1,True)+pb_float(3,st["progress"])
    out+=pb_msg(4,money(coins=cfg["reward"]))
    out+=pb_msg(5,money(coins=cfg["adReward"]))
    if st["collectionsToday"]: out+=pb_int(6,st["collectionsToday"])
    out+=pb_int(7,cfg["max"])
    if cooldown: out+=pb_int(8,cooldown)
    out+=pb_int(9,cfg["offline"])+pb_int(10,cfg["online"])
    return out,st,cfg,cooldown
def v298_pigbank_collect(acc,watched_ads,now=None,online=None):
    # Return (ok,error,reward,fields,st,cfg,offline_value,online_value).
    # Koleksi hanya saat penuh, maks cfg.max per periode
    # 07:00 WIB. Reward proporsional tidak dipakai karena
    # status asli memisahkan Progress dari Reward penuh dan
    # client IsComplete/CanCollectToday; pecah sebelum penuh
    # ditolak tanpa mengubah progress/collections.
    now=int(time.time()) if now is None else int(now)
    st,cfg=v298_pigbank_state(acc,now=now,online=online)
    if cfg["max"]<=0 or st["collectionsToday"]>=cfg["max"]:
        return False,"Jatah Piggy Bank hari ini habis",0,{"pigBank":st},st,cfg,0,0
    if st["progress"]<1.0:
        return False,"Piggy Bank belum penuh",0,{"pigBank":st},st,cfg,0,0
    reward=cfg["adReward"] if watched_ads else cfg["reward"]
    _offline_value=int(round(reward*max(0.0,min(1.0,st.get("offlineProgress",0)))))
    _online_value=int(reward-_offline_value)
    st["progress"]=0.0; st["onlineProgress"]=0.0; st["offlineProgress"]=0.0
    st["lastAccrualAt"]=now; st["lastCollectAt"]=now
    st["collectionsToday"]+=1; st["totalCollections"]+=1
    fields={"pigBank":st,
            "coins":int(acc.get("coins",0) or 0)+int(reward)}
    return True,"",int(reward),fields,st,cfg,_offline_value,_online_value
def v138_prog(acc,store):''')

# Heal marker bonus kelebihan di v138_prog: purchases bonus
# tidak boleh melebihi kotak yang benar-benar selesai.
rep('''    if store==V138_PASS_STORE:  # migrasi state v129 eventPass xp/tier
        old=dict(acc.get("eventPass") or {})
        st["points"]=max(st["points"],int(old.get("xp",0) or 0),max(0,int(old.get("tier",0) or 0)-1)*V138_PASS_POINTS_PER_LEVEL)  # tier v129 = level
    return allp,st''',
    '''    if store==V138_PASS_STORE:  # migrasi state v129 eventPass xp/tier
        old=dict(acc.get("eventPass") or {})
        st["points"]=max(st["points"],int(old.get("xp",0) or 0),max(0,int(old.get("tier",0) or 0)-1)*V138_PASS_POINTS_PER_LEVEL)  # tier v129 = level
        # v298 heal: rumus lama memberi bonus di 2400. Marker
        # di atas kotak selesai diturunkan agar progress client
        # (points-2400-600*klaim) kembali naik; hadiah lama
        # tidak ditarik dan klaim berikut tetap sekali per 600.
        _bonus_done=int(st["purchases"].get(V298_BONUS_OFFER,0) or 0)
        _bonus_earned=v298_bonus_earned(st["points"])
        if _bonus_done>_bonus_earned:
            if _bonus_earned: st["purchases"][V298_BONUS_OFFER]=_bonus_earned
            else: st["purchases"].pop(V298_BONUS_OFFER,None)
            st["bonusBankHealV298"]={"points":st["points"],
                "from":_bonus_done,"to":_bonus_earned}
            allp[store]=st
    return allp,st''')

# Rumus avail bonus di claim_one.
rep('''    if bonus:
        need,every=bonus; done=int(st["purchases"].get(offer,0) or 0)
        avail=max(0,(st["points"]-int(need))//max(1,int(every))+1) if st["points"]>=int(need) else 0
        if done>=avail: return False,"bonus_not_available",{},{},b"",[],gid''',
    '''    if bonus:
        need,every=bonus; done=int(st["purchases"].get(offer,0) or 0)
        # v298: need=2400 adalah awal interval, every=600
        # poin untuk menyelesaikan satu kotak.
        avail=max(0,(st["points"]-int(need))//max(1,int(every)))
        if done>=avail: return False,"bonus_not_available",{},{},b"",[],gid''')

# Status milestone hwn eid6: threshold kumulatif asli dan
# bonus bank 2400, bukan level*100 / 2500.
rep('''            def _ms(o,level,premium):
                c=o[8]; out=pb_int(2,level*V138_PASS_POINTS_PER_LEVEL)+pb_bool(3,premium)+pb_int(4,level)''',
    '''            def _ms(o,level,premium,points_to_complete=None):
                c=o[8]
                _ptc=(max(0,level-1)*V138_PASS_POINTS_PER_LEVEL
                      if points_to_complete is None else int(points_to_complete))
                out=pb_int(2,_ptc)+pb_bool(3,premium)+pb_int(4,level)''')
rep('''            _bb=v138_find_offer(V138_PASS_STORE,"","pass_xmas_2026_bonus_bank")[1]
            if _bb: out+=pb_msg(3,_ms(_bb,V138_PASS_MAX_LEVEL,True))''',
    '''            _bb=v138_find_offer(V138_PASS_STORE,"","pass_xmas_2026_bonus_bank")[1]
            if _bb: out+=pb_msg(3,_ms(_bb,V138_PASS_MAX_LEVEL,True,V298_BONUS_BASE))''')

# CollectAll hwn eid21: satu GrantGiftResponse per milestone.
rep('''        if eid==21:
            # CollectAll milestone pass yang terbuka+belum klaim,
            # reward ASLI per offer (bukan 1000 koin/tier v129).
            _new=[]; _pairs=[]; _rc=0; _rg=0; _rev=[]
            for gid,minpts,offers in V138_CLAIM_STORES[V138_PASS_STORE]["groups"]:
                for o in offers:
                    if o[9]!="CLAIMABLE": continue
                    ok,err,_f,pairs,received,_pets,_g=v138_claim_one(current_account(),V138_PASS_STORE,gid,o[0])
                    if ok:
                        update_account(LAST_UID[0],**_f); _new.append(o[0]); _pairs+=pairs
                        _rc+=o[8][0]+(admin_setting("passBonusBankCoins") if o[8][5] else 0); _rg+=o[8][1]+(admin_setting("passBonusBankGems") if o[8][5] else 0); _rev+=o[8][2]
            _rew=pb_bool(1,True)+pb_msg(4,wallet_money())+pb_msg(5,money())+pb_packed_ints(6,_pairs)+pb_msg(8,money(coins=_rc,gems=_rg))
            log_block("pass-v138","collect-all klaim=%d %s reward=%dkoin/%dgems"%((len(_new)),_new,_rc,_rg))
            return [(name,pb_int(1,21)+pb_msg(2,_rew)+pb_bool(3,True)),
                    var_broadcast("p",p_var(sorted(current_account().get("owned") or []),current_account().get("ownedCounts"))),
                    var_broadcast("wa",wallet_money()),v138_progress_updated(V138_PASS_STORE,current_account())]''',
    '''        if eid==21:
            # v298 CollectAll: f2 repeated GrantGiftResponse,
            # satu per milestone yang benar-benar terklaim.
            # Grant tetap lewat v138_claim_one + update per
            # offer, jadi relogin/klik ulang tidak dobel.
            _new=[]; _rewards=b""; _rc=0; _rg=0; _rev=[]; _pet_count=0; _pet_ids=[]
            for gid,minpts,offers in V138_CLAIM_STORES[V138_PASS_STORE]["groups"]:
                for o in offers:
                    if o[9]!="CLAIMABLE": continue
                    ok,err,_f,pairs,received,_pets,_g=v138_claim_one(current_account(),V138_PASS_STORE,gid,o[0])
                    if ok:
                        update_account(LAST_UID[0],**_f); _new.append(o[0])
                        _rewards+=pb_msg(2,v298_grant_gift_bytes(
                            o[8],received,_pets,current_account()))
                        _pet_count+=len(_pets); _pet_ids.extend(str(_pet.get("petId") or "") for _pet in _pets)
                        _rc+=o[8][0]+(admin_setting("passBonusBankCoins") if o[8][5] else 0); _rg+=o[8][1]+(admin_setting("passBonusBankGems") if o[8][5] else 0); _rev+=o[8][2]
            _acc21=current_account(); _all21,_st21=v138_prog(_acc21,V138_PASS_STORE)
            _bonus_done21=int(_st21["purchases"].get(V298_BONUS_OFFER,0) or 0)
            log_block("pass-v298","collect-all klaim=%d %s reward=%dkoin/%dgems pets=%d bonus_points=%d bonus_done=%d bonus_unspent=%d"%(
                len(_new),_new,_rc,_rg,_pet_count,_st21["points"],_bonus_done21,
                v298_bonus_unspent(_st21["points"],_bonus_done21)))
            _marks21=[("__mark__",("PAGE_SENT:"+_pid).encode())
                      for _pid in _pet_ids if _pid]  # pet GrantGift sudah masuk client
            return [(name,pb_int(1,21)+_rewards+pb_bool(3,True))]+_marks21+[
                    var_broadcast("p",p_var(sorted(_acc21.get("owned") or []),_acc21.get("ownedCounts"))),
                    var_broadcast("wa",wallet_money()),v138_progress_updated(V138_PASS_STORE,_acc21)]''')

# Route claim eid0/eid1: tambahkan OpenLootBoxesResult f5
# untuk lootbox/pet yang terklaim, dan tandai pet terkirim.
rep('''        _claimed=[]; _pairs=[]; _rc=_rg=0; _rev=[]; _pets=[]; _err=""
        for _g,_o in _todo:
            ok,err,_f,pairs,received,new_pets,gid=v138_claim_one(current_account(),_store,_g,_o)
            if ok:
                update_account(LAST_UID[0],**_f); _claimed.append((gid,_o)); _pairs+=pairs; _pets+=new_pets
                _co=v138_find_offer(_store,gid,_o)[1][8]
                _rc+=_co[0]+(admin_setting("passBonusBankCoins") if _co[5] else 0); _rg+=_co[1]+(admin_setting("passBonusBankGems") if _co[5] else 0); _rev+=_co[2]
            elif eid==0: _err=err''',
    '''        _claimed=[]; _pairs=[]; _rc=_rg=0; _rev=[]; _pets=[]; _err=""; _loot_claims=[]
        for _g,_o in _todo:
            ok,err,_f,pairs,received,new_pets,gid=v138_claim_one(current_account(),_store,_g,_o)
            if ok:
                update_account(LAST_UID[0],**_f); _claimed.append((gid,_o)); _pairs+=pairs; _pets+=new_pets
                _co=v138_find_offer(_store,gid,_o)[1][8]
                if _co[5] or new_pets: _loot_claims.append((_co,received,new_pets))
                _rc+=_co[0]+(admin_setting("passBonusBankCoins") if _co[5] else 0); _rg+=_co[1]+(admin_setting("passBonusBankGems") if _co[5] else 0); _rev+=_co[2]
            elif eid==0: _err=err''')
rep('''        out=pb_int(1,eid)+pb_str(2,_store)+pb_msg(3,_result)
        for gid,_o in _claimed: out+=pb_msg(4,pb_str(1,gid)+pb_str(2,_o))
        log_block("claim-v138","eid=%d store=%s group=%s offer=%s ok=%s err=%s klaim=%s reward=%dkoin/%dgems hex=%s"%(eid,_store,_group,_offer,_ok,_err or "-",[o for _g,o in _claimed],_rc,_rg,data[:160].hex()))''',
    '''        out=pb_int(1,eid)+pb_str(2,_store)+pb_msg(3,_result)
        for gid,_o in _claimed: out+=pb_msg(4,pb_str(1,gid)+pb_str(2,_o))
        out+=v298_lootbox_results_bytes(_loot_claims)
        log_block("claim-v298","eid=%d store=%s group=%s offer=%s ok=%s err=%s klaim=%s reward=%dkoin/%dgems loot_results=%d hex=%s"%(eid,_store,_group,_offer,_ok,_err or "-",[o for _g,o in _claimed],_rc,_rg,len(_loot_claims),data[:160].hex()))''')

# Piggy Bank handler persisten.
rep('''    if name=="pigbank/status": return name,pb_bool(1,True)+pb_str(2,"")+pb_float(3,0)+pb_msg(4,money())+pb_msg(5,money())+pb_int(7,3)
    if name=="pigbank/collect": return name,pb_bool(1,False)+pb_str(2,"Tidak tersedia di server mini")+pb_msg(3,money())+pb_msg(4,money())''',
    '''    if name=="pigbank/status":
        acc=current_account(); _out,_st,_cfg,_cool=v298_pigbank_status(acc)
        update_account(LAST_UID[0],pigBank=_st)
        log_block("pigbank-v298","status progress=%.6f reward=%d ad=%d collections=%d/%d cooldown=%s offline=%d online=%d"%(
            _st["progress"],_cfg["reward"],_cfg["adReward"],
            _st["collectionsToday"],_cfg["max"],_cool or "-",
            _cfg["offline"],_cfg["online"]))
        return name,_out
    if name=="pigbank/collect":
        acc=current_account(); _watched=bool(f_int(f,1,0))
        _ok,_err,_reward,_fields,_st,_cfg,_offline_value,_online_value=v298_pigbank_collect(acc,_watched)
        update_account(LAST_UID[0],**_fields)
        _acc_after=current_account()
        # PigBankCollectResponse f1 success f2 error f3 reward
        # f4 wallet f5 currencyValueOffline f6 currencyValueOnline
        # f7 collectionsToday. Nilai offline/online = reward
        # penuh jalur masing-masing dari probe status.
        _out=pb_bool(1,_ok)
        if _err: _out+=pb_str(2,_err)
        _out+=pb_msg(3,money(coins=_reward if _ok else 0))
        _out+=pb_msg(4,wallet_money(_acc_after))
        if _offline_value: _out+=pb_int(5,_offline_value)
        if _online_value: _out+=pb_int(6,_online_value)
        if _st["collectionsToday"]: _out+=pb_int(7,_st["collectionsToday"])
        log_block("pigbank-v298","collect ok=%s err=%s watchedAds=%s reward=%d offlineValue=%d onlineValue=%d progress=%.6f collections=%d/%d coins=%d"%(
            _ok,_err or "-",_watched,_reward,_offline_value,_online_value,_st["progress"],
            _st["collectionsToday"],_cfg["max"],
            int(_acc_after.get("coins",0) or 0)))
        if _ok:
            return [(name,_out),var_broadcast("wa",wallet_money(_acc_after))]
        return name,_out''')

# Panel passPurchases jangan tampilkan marker bonus kelebihan lama.
rep('''        "passPurchases":dict(_pass.get("purchases") or {}),''',
    '''        "passPurchases":{k:(min(int(v or 0),max(0,(_pass_pts-2400)//600)) if k=="pass_xmas_2026_bonus_bank" else v) for k,v in (_pass.get("purchases") or {}).items()},''')
# Panel: ringkasan pigBank + edit progress/collect reset.
rep('''        "dailyBonus":dict(acc.get("dailyBonus") or {}),
        "dailyBox":dict(acc.get("dailyBox") or {}),
        "fortuneWheel":dict(acc.get("fortuneWheel") or {}),''',
    '''        "dailyBonus":dict(acc.get("dailyBonus") or {}),
        "dailyBox":dict(acc.get("dailyBox") or {}),
        "fortuneWheel":dict(acc.get("fortuneWheel") or {}),
        "pigBank":dict(acc.get("pigBank") or {}),''')
rep('''                if "fortuneFreeCollected" in obj or "fortuneAdsWatched" in obj:
                    fortune=v249_fw_state(acc)
                    if "fortuneFreeCollected" in obj:
                        fortune["freeCollected"]=bool(obj.get("fortuneFreeCollected"))
                    if "fortuneAdsWatched" in obj:
                        fortune["adsWatched"]=max(0,min(1000,_admin_int(obj,"fortuneAdsWatched",0)))
                    acc["fortuneWheel"]=fortune''',
    '''                if "fortuneFreeCollected" in obj or "fortuneAdsWatched" in obj:
                    fortune=v249_fw_state(acc)
                    if "fortuneFreeCollected" in obj:
                        fortune["freeCollected"]=bool(obj.get("fortuneFreeCollected"))
                    if "fortuneAdsWatched" in obj:
                        fortune["adsWatched"]=max(0,min(1000,_admin_int(obj,"fortuneAdsWatched",0)))
                    acc["fortuneWheel"]=fortune
                if any(k in obj for k in ("pigBankProgressPct","pigBankCollectionsToday")):
                    pig,_pig_cfg=v298_pigbank_state(acc)
                    if "pigBankProgressPct" in obj:
                        pig["progress"]=max(0.0,min(1.0,_admin_int(obj,"pigBankProgressPct",0)/100.0))
                        pig["offlineProgress"]=pig["progress"]; pig["onlineProgress"]=0.0
                        pig["lastAccrualAt"]=int(time.time())
                    if "pigBankCollectionsToday" in obj:
                        pig["collectionsToday"]=max(0,min(1000,_admin_int(obj,"pigBankCollectionsToday",0)))
                    acc["pigBank"]=pig''')
rep(''' const daily=a.passXpDaily||{},buff=a.sourceCapBuff||{},bonus=a.dailyBonus||{},box=a.dailyBox||{},fortune=a.fortuneWheel||{};''',
    ''' const daily=a.passXpDaily||{},buff=a.sourceCapBuff||{},bonus=a.dailyBonus||{},box=a.dailyBox||{},fortune=a.fortuneWheel||{},pig=a.pigBank||{};''')
rep(''' ${field('Iklan roda ditonton','fortuneAdsWatched',fortune.adsWatched||0,{type:'number',min:0})}
 </div></section>''',
    ''' ${field('Iklan roda ditonton','fortuneAdsWatched',fortune.adsWatched||0,{type:'number',min:0})}
 ${field('Piggy Bank progress (%)','pigBankProgressPct',Math.round((pig.progress||0)*100),{type:'number',min:0,max:100})}
 ${field('Piggy Bank koleksi hari ini','pigBankCollectionsToday',pig.collectionsToday||0,{type:'number',min:0})}
 </div></section>''')
rep('''fortuneFreeCollected:bool('fortuneFreeCollected'),fortuneAdsWatched:n('fortuneAdsWatched'),onboardingDone''',
    '''fortuneFreeCollected:bool('fortuneFreeCollected'),fortuneAdsWatched:n('fortuneAdsWatched'),pigBankProgressPct:n('pigBankProgressPct'),pigBankCollectionsToday:n('pigBankCollectionsToday'),onboardingDone''')

open(path, "w", encoding="utf-8").write(src)
print("patch v298 OK")
