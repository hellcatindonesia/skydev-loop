#!/usr/bin/env python3
# Patch v300: XP iklan EP Event Pass bypass cap harian.
# Bukti log AppHost 2027-01-02: Admin poin 2660 (bonus
# 260/600), passXpDaily collected=200/200, epAds=3/3,
# setting passAdsXp=100. Iklan EP pertama memberi +100
# (2560->2660), dua iklan berikutnya earned=0 karena cap
# minigame 200 ikut memblokir iklan. Di game asli XP iklan
# tetap bertambah sesudah cap harian penuh (verdict Bartes).
# - eid10 grant capped=False: poin naik, collectedToday
#   tetap hitungan cap minigame, maks iklan tetap 3/hari.
# - Respons eid10 f2 = XpReward (Current/Earned/Cap/
#   CollectedToday), lalu push progressiveStore.
# - Heal sekali +200 untuk dua iklan yang terlanjur earned=0
#   pada signature persis Admin 2027-01-02 poin2660
#   collected200 epAds3 -> poin2860 bonus460/600.
import sys
path=sys.argv[1]; src=open(path,encoding="utf-8").read()
if "SERVER_VERSION=300" in src and "v300_heal_ep_ads" in src:
    print("v300 sudah terpatch"); raise SystemExit(0)
def rep(old,new,count=1):
    global src
    found=src.count(old)
    if found!=count: raise SystemExit("anchor %r ditemukan %d harapan %d"%(old[:120],found,count))
    src=src.replace(old,new,count)

rep("SERVER_VERSION=299","SERVER_VERSION=300")
rep("=== PK XD server v299 BESAR","=== PK XD server v300 BESAR")
rep('''    ("passAdsXp","XP event pass per iklan EP (mini terlabel, belum capture; maks 3/hari)","Pass & kalender",20,0,100000),''',
'''    ("passAdsXp","XP event pass per iklan EP bypass cap harian (mini terlabel, belum capture; maks 3/hari)","Pass & kalender",20,0,100000),''')
rep('''    capped=False hanya skip berbayar (tidak makan cap harian)."""''',
'''    capped=False untuk skip berbayar dan iklan EP v300
    (tidak makan cap harian minigame)."""''')

# Helper heal sesudah v233_grant_pass_xp, sebelum skip.
rep('''def v233_skip_pass(acc,source):''',
'''def v300_heal_ep_ads(acc):
    # Kompensasi sekali dua iklan EP earned=0 2027-01-02.
    # Signature persis mencegah grant ke akun/keadaan lain;
    # marker persisten mencegah dobel sesudah poin 2860.
    try:
        raw=dict(acc.get("passXpDaily") or {})
        _all,_pst=v138_prog(acc,V138_PASS_STORE)
        if (str(acc.get("nickname") or "")!="Admin#000"
                or str(raw.get("period") or "")!="2027-01-02"
                or int(raw.get("collected",0) or 0)!=200
                or int(raw.get("epAds",0) or 0)!=3
                or int(raw.get("epAdsHealV300",0) or 0)
                or int(_pst["points"])!=2660):
            return False
        fields=v138_add_pass_points(acc,200)
        raw["epAdsHealV300"]=200; fields["passXpDaily"]=raw
        update_account(LAST_UID[0],**fields)
        log_block("passxp-v300","heal iklan EP +200 poin 2660->2860 bonus 260->460/600 collected=200 epAds=3/3")
        return True
    except Exception as _e300:
        log_block("passxp-v300","heal iklan EP gagal %r"%(_e300,))
        return False
def v233_skip_pass(acc,source):''')

# Heal saat progressiveStore pass dibuka; respons langsung
# membawa poin 2860.
rep('''        if _store==V138_PASS_STORE:
            log_block("pass-v179","progressive premium=%s super=%s (tanpa auto-grant)"%(12125 in (acc.get("owned") or []),12127 in (acc.get("owned") or [])))''',
'''        if _store==V138_PASS_STORE:
            if v300_heal_ep_ads(acc): acc=current_account()
            log_block("pass-v179","progressive premium=%s super=%s (tanpa auto-grant)"%(12125 in (acc.get("owned") or []),12127 in (acc.get("owned") or [])))''')

# Heal saat hwn dibuka sebelum _xp dihitung; eid7 membawa
# push progressive + XpReward current 2860.
rep('''        acc=current_account(); _all,_st=v138_prog(acc,V138_PASS_STORE)
        _xp=_st["points"]; _lvl,_lp=v138_unlocked(V138_PASS_STORE,_st)''',
'''        acc=current_account(); _heal300=v300_heal_ep_ads(acc)
        if _heal300: acc=current_account()
        _all,_st=v138_prog(acc,V138_PASS_STORE)
        _xp=_st["points"]; _lvl,_lp=v138_unlocked(V138_PASS_STORE,_st)''')
rep('''            log_block("passxp-v233","hwn eid7 GetXp current=%d cap=%d collected=%d epAds=%d/3 ecAds=%d/3"%(_xp,v233_xp_cap(_st7),_st7["collected"],_st7["epAds"],_st7["ecAds"]))
            return name,pb_int(1,7)+pb_msg(2,v233_xp_reward_bytes(acc,0,_st7))''',
'''            log_block("passxp-v233","hwn eid7 GetXp current=%d cap=%d collected=%d epAds=%d/3 ecAds=%d/3"%(_xp,v233_xp_cap(_st7),_st7["collected"],_st7["epAds"],_st7["ecAds"]))
            _rep7=(name,pb_int(1,7)+pb_msg(2,v233_xp_reward_bytes(acc,0,_st7)))
            if _heal300: return [v138_progress_updated(V138_PASS_STORE,acc),_rep7]
            return _rep7''')

# Inti v300: iklan EP bypass cap, respons XpReward, push
# progressiveStore sesudah grant.
rep('''        if eid==10:
            # v233 eid10 = EP XP maks 3/hari, lewat cap harian;
            # slot iklan hanya terpakai bila XP benar masuk.
            _st10=v233_pass_daily(acc)
            if _st10["epAds"]>=V233_EP_ADS_MAX:
                log_block("passxp-v233","hwn eid10 EP DITOLAK cap iklan habis epAds=%d/3"%_st10["epAds"])
                return name,pb_int(1,10)+pb_int(2,0)
            _f10,_earn10,_st10b=v233_grant_pass_xp(acc,admin_setting("passAdsXp"),"iklan-EP-eid10")
            _st10b["epAds"]+=1  # v291 slot iklan terpakai walau cap XP penuh
            _f10["passXpDaily"]=_st10b; update_account(LAST_UID[0],**_f10)
            log_block("passxp-v233","hwn eid10 EP earned=%d epAds=%d/3 (nilai mini terlabel)"%(_earn10,_st10b["epAds"]))
            _rep10=[(name,pb_int(1,10)+pb_int(2,_earn10))]
            if _earn10>0: _rep10.append(v138_progress_updated(V138_PASS_STORE,current_account()))
            return _rep10''',
'''        if eid==10:
            # v300 eid10 = EP XP maks 3/hari BYPASS cap harian
            # minigame (collectedToday tidak naik). Respons f2
            # XpReward + push progressiveStore agar Kotak Bonus
            # langsung bertambah di client.
            _st10=v233_pass_daily(acc)
            if _st10["epAds"]>=V233_EP_ADS_MAX:
                log_block("passxp-v300","hwn eid10 EP DITOLAK cap iklan habis epAds=%d/3"%_st10["epAds"])
                return name,pb_int(1,10)+pb_msg(2,v233_xp_reward_bytes(acc,0,_st10))
            _f10,_earn10,_st10b=v233_grant_pass_xp(acc,admin_setting("passAdsXp"),"iklan-EP-eid10",capped=False)
            _st10b["epAds"]+=1
            _f10["passXpDaily"]=_st10b; update_account(LAST_UID[0],**_f10)
            _acc10=current_account(); _all10,_pst10=v138_prog(_acc10,V138_PASS_STORE)
            log_block("passxp-v300","hwn eid10 EP bypass-cap earned=%d poin=%d bonus=%d/600 collected=%d/%d epAds=%d/3"%(
                _earn10,_pst10["points"],
                v298_bonus_unspent(_pst10["points"],_pst10["purchases"].get(V298_BONUS_OFFER,0)),
                _st10b["collected"],v233_xp_cap(_st10b),_st10b["epAds"]))
            return [(name,pb_int(1,10)+pb_msg(2,v233_xp_reward_bytes(_acc10,_earn10,_st10b))),
                    v138_progress_updated(V138_PASS_STORE,_acc10)]''')

open(path,"w",encoding="utf-8").write(src)
print("patch v300 OK")
