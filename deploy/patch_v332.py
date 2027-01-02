#!/usr/bin/env python3
"""Patch v331 -> v332: SBS urutan katalog + counter misi ownership.

SBS: log live 2027-01-02 16:57-16:58 WIB langkah color
01-07 sukses, lalu CanPurchase color_step_by_step_11
can=False dibeli=7. Urutan katalog asli grup warna
01..07,11,08,09,10 (_11 = langkah ke-8 client), tetapi
v330 mengurutkan ulang grup menurut suffix angka sehingga
prerequisite _11 = _08,_09,_10. Urutan client = urutan
katalog; sort suffix dihapus.

Misi: houses_count hanya owned n {10506,621,226,227,228}-1
(maks 4, goal 5 mustahil; rumah bundle 2756/2595/4512/
6294/7181/10358 tidak terhitung). Lifestyle hanya daun
pohon avatar 1_91 slot tertentu (4.309 item avatar-slot
datapack GRANT_ITEMS tidak terklasifikasi) dan starter
dikurangi penuh. Furnitur/aksesoris pet kamus beku pohon
lama. Recompute exact tidak jalan sesudah BuyOffer.
Eligible KPI exact mempertahankan nilai lama saat nilai
turun. activity_visits dobel (pemilik + trigger pengunjung)
dan kunjungan owner sendiri ikut terhitung.
"""
import sys
src=open(sys.argv[1],encoding="utf-8").read(); out=src
def rep(old,new,n=1):
    global out
    assert out.count(old)==n,(old[:140],out.count(old))
    out=out.replace(old,new)
rep("SERVER_VERSION=331","SERVER_VERSION=332")

# --- SBS: urutan grup = urutan katalog, bukan suffix ---
rep('''            if _gid329 and _ids329:
                def _step_no330(_oid):
                    _m=re.search(r"(\\d+)$",_oid)
                    return int(_m.group(1)) if _m else 0
                _ids329=sorted(_ids329,key=_step_no330)
                _SBS_GROUPS329[_gid329]=_ids329''',
'''            if _gid329 and _ids329:
                # v332 urutan langkah = urutan katalog persis
                # (log 2027-01-02: color 01..07 lalu _11 langkah
                # ke-8, sesudahnya _08,_09,_10; sort suffix v330
                # membuat CanPurchase _11 False -> unknown error).
                _SBS_GROUPS329[_gid329]=_ids329''')

# --- lifestyle: universe avatar-slot datapack + starter jujur ---
rep('''    for _sid,_parts in (globals().get("OUTFIT_PARTS") or {}).items():
        _sets.add(int(_sid))
        for _p in _parts: _cloth.add(int(_p))''',
'''    for _sid,_parts in (globals().get("OUTFIT_PARTS") or {}).items():
        _sets.add(int(_sid))
        for _p in _parts: _cloth.add(int(_p))
    # v332 GRANT_ITEMS = 5.891 item slot avatar datapack client;
    # pohon avatar 1_91 hanya mengklasifikasi 1.582 di antaranya,
    # pakaian bundle/katalog lama terhitung 0. Tidak tumpang
    # tindih HOME_IDS/VEHICLE_IDS/HOUSE_TYPES (terverifikasi).
    for _gid332 in (globals().get("GRANT_ITEMS") or []):
        _cloth.add(int(_gid332))''')
rep('''    _n=len(_owned_sets)+len((_owned&_cloth)-_covered-_owned_sets)
    return max(0,_n-len(_starter))''',
'''    _counted332=_owned_sets|((_owned&_cloth)-_covered-_owned_sets)
    # v332 starter dikurangi hanya yang benar-benar terhitung,
    # bukan len(_starter) penuh (undercount bila tertutup set).
    return max(0,len(_counted332-_starter))''')

# --- helper rumah dimiliki + kamus furnitur/aksesoris diperluas ---
rep('''def _v295_claimable_ids():''',
'''def _houses_owned332(acc):
    # v332 satu definisi rumah dimiliki untuk KPI/getall/select:
    # tipe pohon + tipe template bundle + layout tersimpan +
    # tipe aktif + rumah dari offer template yang pernah dibeli.
    _acc=acc or {}; _owned={int(x) for x in (_acc.get("owned") or [])
                             if str(x).lstrip("-").isdigit()}
    _universe=set(globals().get("HOUSE_TYPES") or set())
    _universe|=set((globals().get("HOUSE_TEMPLATE_BY_HOUSE") or {}).keys())
    _out=_owned&_universe
    _house=_acc.get("house") or {}
    for _k in (_house.get("layouts") or {}):
        try:
            if int(_k)>0: _out.add(int(_k))
        except Exception: pass
    try:
        if int(_house.get("type",0) or 0)>0: _out.add(int(_house["type"]))
    except Exception: pass
    _tmpl=globals().get("HOUSE_TEMPLATE_OFFERS") or {}
    for _oid in _purchased_offer_ids(_acc):
        if _oid in _tmpl: _out.add(int(_tmpl[_oid]))
    return _out
_HOME_IDS332_CACHE=[-1,set()]
def _home_ids332():
    # v332 furnitur: HOME_IDS pohon home + daun pohon home
    # tertanam + item DEFAULT offer toko furniture terindeks
    # (furnitur bundle katalog baru ikut terhitung).
    _idx=globals().get("_OFFER_INDEX") or {}
    if _HOME_IDS332_CACHE[0]==len(_idx): return _HOME_IDS332_CACHE[1]
    _out=set(globals().get("HOME_IDS") or set())
    for _tid,_t in (globals().get("STORE_TREES") or {}).items():
        if "home" in _tid:
            for _leaf in _t[3]: _out.add(int(_leaf[0]))
    for _oid,_e in _idx.items():
        if "furniture" in (_e.get("stores") or []):
            for _it in (_e.get("itemsV2") or []):
                if str(_it.get("itemType") or "DEFAULT").upper()=="DEFAULT":
                    try: _out.add(int(str(_it.get("itemId") or "0").split(":")[0]))
                    except Exception: pass
    _out-=set(globals().get("HOUSE_TYPES") or set())
    _out-=set((globals().get("HOUSE_TEMPLATE_BY_HOUSE") or {}).keys())
    _HOME_IDS332_CACHE[0]=len(_idx); _HOME_IDS332_CACHE[1]=_out
    return _out
def _pet_acc_ids332():
    _out=set((globals().get("PET_ACC_PRICES") or {}).keys())
    for _tid,_t in (globals().get("STORE_TREES") or {}).items():
        if "pets-inventory" in _tid or "pet-inventory" in _tid:
            for _leaf in _t[3]: _out.add(int(_leaf[0]))
    return _out
def _v295_claimable_ids():''')

# --- KPI recompute memakai definisi baru + log breakdown ---
rep('''    pushes=[]; owned=set(int(x) for x in (acc.get("owned") or []) if x)
    houses=len([i for i in owned if i in HOUSE_TYPES])
    p=v129_kpi_set(current_account(),"houses_count",max(0,houses-1),exact=True); pushes += [p] if p else []
    _counts=acc.get("ownedCounts") or {}
    furn=sum(int(_counts.get(str(i),1) or 0) for i in owned if i in HOME_IDS)
    _starter_furn=sum(int(STARTER_COUNTS.get(str(i),1) or 1)
                      for i in STARTER_OWNED if i in HOME_IDS)''',
'''    pushes=[]; owned=set(int(x) for x in (acc.get("owned") or []) if x)
    _houses332=_houses_owned332(acc)
    p=v129_kpi_set(current_account(),"houses_count",len(_houses332-{10506}),exact=True); pushes += [p] if p else []
    _counts=acc.get("ownedCounts") or {}
    _home332=_home_ids332()
    furn=sum(int(_counts.get(str(i),1) or 0) for i in owned if i in _home332)
    _starter_furn=sum(int(STARTER_COUNTS.get(str(i),1) or 1)
                      for i in STARTER_OWNED if i in _home332)''')
rep('''    _pet_acc=len([i for i in owned if i in PET_ACC_PRICES])''',
'''    _pet_acc=len([i for i in owned if i in _pet_acc_ids332()])''')
rep('''    _lvl_floor=sum(max(0,int(x.get("level",1) or 1)-1) for x in pets)
    p=v129_kpi_set(current_account(),"pet_level_up_count",_lvl_floor); pushes += [p] if p else []
    return pushes''',
'''    _lvl_floor=sum(max(0,int(x.get("level",1) or 1)-1) for x in pets)
    p=v129_kpi_set(current_account(),"pet_level_up_count",_lvl_floor); pushes += [p] if p else []
    log_block("kpi-v332","houses=%s lifestyle=%d house_items=%d pet_items=%d pet_unique=%d"%(
        sorted(_houses332),_life,max(0,furn-_starter_furn),_pet_acc,
        len({int(x.get("type",0) or 0) for x in pets if x.get("type")})))
    return pushes''')

# --- eligible KPI exact tidak mempertahankan nilai lama ---
rep('''def prog_kpi_eligible(acc,kid):
    vals=acc.get("kpiValues") or {}; lv=(acc.get("kpiLevels") or {}).get(kid) or {}
    cur=max(0,int(lv.get("current",0) or 0))
    by_value=sum(1 for goal,_ in prog_goals(kid) if goal and int(vals.get(kid,0) or 0)>=goal)
    return cur,max(cur,int(lv.get("eligible",cur) or cur),by_value)''',
'''_KPI_EXACT332={"houses_count","house_items_count","house_likes_count",
 "pet_unique_count","pet_items_count","lifestyle_items_count"}
def prog_kpi_eligible(acc,kid):
    vals=acc.get("kpiValues") or {}; lv=(acc.get("kpiLevels") or {}).get(kid) or {}
    cur=max(0,int(lv.get("current",0) or 0))
    by_value=sum(1 for goal,_ in prog_goals(kid) if goal and int(vals.get(kid,0) or 0)>=goal)
    # v332 KPI exact: eligible mengikuti nilai sekarang; nilai
    # turun (item/pet dihapus) menurunkan eligible, bintang
    # acknowledged (current) tidak ditarik.
    if kid in _KPI_EXACT332: return cur,max(cur,by_value)
    return cur,max(cur,int(lv.get("eligible",cur) or cur),by_value)''')

# --- activity_visits: hanya tamu, bukan owner, bukan trigger ---
rep('''                if _counted:
                    _rec["visits"]=int(_rec.get("visits",0) or 0)+1''',
'''                if _counted and not _owner:
                    # v332 kunjungan owner ke activity sendiri
                    # tidak menaikkan KPI/visits.
                    _rec["visits"]=int(_rec.get("visits",0) or 0)+1''')
rep('''            # v293 activity_visits = tamu Builder UGC, bukan
            # selesai minigame (log 07:33 naik 20 dari Parade).
            if trigger in ("ACTIVITY_VISITED","ON_ACTIVITY_VISIT","UGC_ACTIVITY_VISITED","ON_VISIT_ACTIVITY"):
                _p=v129_kpi_add(current_account(),"activity_visits_count",1)
                if _p: _extra.append(_p)''',
'''            # v332 activity_visits hanya dihitung ke PEMILIK
            # saat tamu masuk (ugc activity/get); trigger
            # pengunjung tidak lagi +1 ke pengunjung (dobel).''')

# --- recompute tertunda sesudah BuyOffer ---
rep('''def schedule_milestone_push(kid,delay=3.0):''',
'''def schedule_kpi_recompute332(delay=3.0):
    # v332 BuyOffer tidak recompute KPI exact (rumah/pakaian/
    # furnitur basi sampai relogin). Jadwalkan recompute+push
    # 3dtk sesudah checkout, pola schedule_milestone_push.
    gen=SESSION_GEN[0]; uid=LAST_UID[0]; send0=LAST_SEND[0]
    def run():
        try:
            time.sleep(delay)
            if not session_alive(uid,send0,gen): return
            for _push in v129_kpi_recompute(current_account()):
                if _push: send0(frame(event(8,_push[0],_push[1])))
        except Exception as e:
            log_block("kpi-v332","recompute tunda GAGAL err=%r"%e)
    _spawn(run)
    return True
def schedule_milestone_push(kid,delay=3.0):''')
rep('''            offer=f_str(f,2); store=f_str(f,4); group=f_str(f,5)
            log_block("buy-offer","offer=%r store=%r group=%r revision=%d"%(offer,store,group,f_int(f,3)))''',
'''            offer=f_str(f,2); store=f_str(f,4); group=f_str(f,5)
            log_block("buy-offer","offer=%r store=%r group=%r revision=%d"%(offer,store,group,f_int(f,3)))
            schedule_kpi_recompute332()''')

# --- getall/select rumah memakai definisi yang sama ---
rep('''    _out+=pb_msg(3,house_data(acc))
    return _out''',
'''    _out+=pb_msg(3,house_data(acc))
    # v332 rumah terbeli yang belum pernah dipilih tetap
    # tampil di daftar (layout kosong), bukan hanya layouts.
    for _t332 in sorted(_houses_owned332(acc)):
        if _t332==_aktif: continue
        if str(_t332) in (_oh.get("layouts") or {}): continue
        _out+=pb_msg(3,_house_jamin_walls_rooms(_empty_house_data(_t332),_t332))
    return _out''')
rep('''            _out+=pb_msg(3,house_data(_oacc)); _seen.add(_aktif)  # v205 aktif sama persis visit''',
'''            _out+=pb_msg(3,house_data(_oacc)); _seen.add(_aktif)  # v205 aktif sama persis visit
            for _t332 in sorted(_houses_owned332(_oacc)):
                if _t332 in _seen: continue
                _out+=pb_msg(3,_house_jamin_walls_rooms(_empty_house_data(_t332),_t332)); _seen.add(_t332)''')

rep('''            _house_ok295=(_type==HOUSE_TYPE or _type==int(house.get("type",HOUSE_TYPE) or HOUSE_TYPE)
                          or (_type in set(acc.get("owned") or [])
                              and (_type in HOUSE_TYPES or _type in HOUSE_TEMPLATE_BY_HOUSE
                                   or str(_type) in (house.get("layouts") or {}))))''',
'''            _house_ok295=(_type==HOUSE_TYPE or _type==int(house.get("type",HOUSE_TYPE) or HOUSE_TYPE)
                          or _type in _houses_owned332(acc))''')
rep('''            _house_ok295=(_hid==HOUSE_TYPE or _hid==int(house.get("type",HOUSE_TYPE) or HOUSE_TYPE)
                          or (_hid in set(acc.get("owned") or [])
                              and (_hid in HOUSE_TYPES or _hid in HOUSE_TEMPLATE_BY_HOUSE
                                   or str(_hid) in (house.get("layouts") or {}))))''',
'''            _house_ok295=(_hid==HOUSE_TYPE or _hid==int(house.get("type",HOUSE_TYPE) or HOUSE_TYPE)
                          or _hid in _houses_owned332(acc))''')

open(sys.argv[2],"w",encoding="utf-8").write(out)
print("patch v332 OK")
