#!/usr/bin/env python3
"""Patch v212 -> v213: data template dekorasi rumah lengkap.

Dugaan Bartes 31-12 09:58 WIB: data rumah tidak lengkap;
Admin Island asli ada tombol aktifkan dekorasi template,
private tidak ada. Terbukti di katalog: 55 offer memuat item
tipe HOUSE_TEMPLATE id "houseId:1" (2756:1 Admin Island,
2595:1, 4512:1, 6294:1, 7181:1, 10358:1, 228:1), tetapi
OFFER_MAP/IAP_MAP membuang item itu (anv22_admin_template
tinggal item 3556), handler house_template eid0 mengabaikan
houseId f2 dan hanya mengembalikan template hasil Copy,
jadi GetHouseTemplates selalu kosong -> tombol tidak muncul.

v213: peta offer->house template, catat kepemilikan saat
beli, heal dari purchasedOffers + kepemilikan tipe rumah
template (bundle lama sebelum pencatatan), eid0 hormati
houseId dan kembalikan [1], eid1 activate built-in set
template=1 + broadcast ht, tid0 nonaktifkan. Respons visit
f4/f5/f13/slot/layout TIDAK diubah (satu variabel template).
"""
import sys, re as _re
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:120],n,wajib)
    s=s.replace(old,new)
rep("SERVER_VERSION=212","SERVER_VERSION=213")
s=s.replace("pkxd-server-v212","pkxd-server-v213")
s=_re.sub(r"PK XD server v\d+ BESAR","PK XD server v213 BESAR",s,count=1)

# --- peta template + helper kepemilikan, sisip sebelum _purchased_offer_ids
rep("def _purchased_offer_ids(acc):",
'''# v213 template dekorasi bawaan per tipe rumah: katalog
# itemsV2 tipe HOUSE_TEMPLATE id "houseId:1" di 55 offer.
HOUSE_TEMPLATE_BY_HOUSE={228:1,2595:1,2756:1,4512:1,6294:1,7181:1,10358:1}
HOUSE_TEMPLATE_OFFERS={'admin_bundle':2756,'admin_supreme_bundle':2756,'anv22_admin_template':2756,'arch22_admin_furniture':2756,'arcade_house_bundle_coins_imob_20off':2595,'arcade_house_bundle_imob_40off':2595,'xmas23_bundle':6294,'cinnamoroll_house':10358,'cinnamoroll_house_imob':10358,'cinnamoroll_bundle':10358,'go_23_sale_admin_island_house_bundle':2756,'admin_island_house_bundle':2756,'admin_island_house_bundle_imob':2756,'g0_22_admin_island_combo_sale':2756,'admin_island_house_bundle_15off':2756,'admin_island_house_bundle_25off':2756,'admin_island_house_bundle_imob_15off':2756,'admin_island_house_bundle_imob_25off':2756,'anv22_admin_combo':2756,'arch22_admin_island_combo':2756,'anv22_nimda_combo_v2':4512,'anv22_nimda_only_template':4512,'arcade_house_bundle_coins_20off':2595,'anv22_maxine_only_template':2595,'arcade_house_bundle_40off':2595,'cyber_week_arcade_house_combo':2595,'arcade_house_bundle':2595,'anv22_maxine_house_combo':2595,'jaqueli_offer_bundle':6294,'cinnamoroll_major_bundle':10358,'nimda_haunted_house_coins':4512,'mlab23_sale_nimda_house':4512,'nimda_castle_house_imob':4512,'nimda_haunted_house':4512,'nimda_haunted_house_20off':4512,'nimda_haunted_house_60off':4512,'nimda_haunted_house_imob':4512,'nimda_haunted_house_imob_20off':4512,'nimda_haunted_house_imob_60off':4512,'nimda_haunted_house_imob_old_sku':4512,'nimda_haunted_house_old_sku':4512,'nimda_supreme_bundle':4512,'skate_bundle':7181,'skate_minor_girl_bundle':7181,'skate_minor_boy_bundle':7181,'spider_house_wedding_bundle':228,'spider_house_wedding_template':228,'wooden_house_bundle':6294,'wooden_house_bundle_imob':6294,'uzay_offer_bundle':2756,'worty_offer_bundle':6294,'xd_stadium_house':7181,'xd_stadium_house_imob':7181,'xd_stadium_bundle':7181,'ozgus_offer_bundle':4512}
def _house_templates_owned(acc):
    # set "houseId:templateId": catatan beli v213 + heal
    # purchasedOffers + heal kepemilikan tipe rumah template
    # (bundle lama dibeli sebelum pencatatan; rumah template
    # hanya datang lewat bundle berisi HOUSE_TEMPLATE).
    out=set(str(x) for x in ((acc or {}).get("houseTemplatesOwned") or []) if ":" in str(x))
    for oid in _purchased_offer_ids(acc):
        hid=HOUSE_TEMPLATE_OFFERS.get(oid)
        if hid: out.add("%d:%d"%(hid,HOUSE_TEMPLATE_BY_HOUSE[hid]))
    owned=set(int(x) for x in ((acc or {}).get("owned") or []) if str(x).lstrip("-").isdigit())
    for hid,tid in HOUSE_TEMPLATE_BY_HOUSE.items():
        if hid in owned: out.add("%d:%d"%(hid,tid))
    return out
def _purchased_offer_ids(acc):''')

# --- catat kepemilikan template saat beli offer template
rep('''        raw[str(offer)]=int(raw.get(str(offer),0) or 0)+1
        update_account(LAST_UID[0],purchasedOffers=raw)''',
'''        raw[str(offer)]=int(raw.get(str(offer),0) or 0)+1
        _upd={"purchasedOffers":raw}
        _thid=HOUSE_TEMPLATE_OFFERS.get(str(offer))
        if _thid:
            _own=list(acc.get("houseTemplatesOwned") or [])
            _key="%d:%d"%(_thid,HOUSE_TEMPLATE_BY_HOUSE[_thid])
            if _key not in _own: _own.append(_key)
            _upd["houseTemplatesOwned"]=_own
            log_block("house-v213","template %s tercatat dari offer %r"%(_key,offer))
        update_account(LAST_UID[0],**_upd)''')

# --- handler house_template: hormati houseId, built-in, log
rep('''        acc=current_account(); house=dict(acc.get("house") or {})
        _tpl=dict(acc.get("houseTemplates") or {})
        if eid==0:
            return "user_templates",pb_packed_ints(1,sorted(int(x) for x in _tpl if str(x).isdigit()))
        if eid==2:
            _tid=max([int(x) for x in _tpl if str(x).isdigit()]+[0])+1
            _tpl[str(_tid)]=house_data(acc).hex()
            update_account(LAST_UID[0],houseTemplates=_tpl)
            log_block("house-v165","template copy id=%d total=%d"%(_tid,len(_tpl)))
            return "copy_house_template_response",b""
        if eid==1:
            _tid=f_int(f,3,0) or f_int(f,2,0)
            if str(_tid) not in _tpl:
                log_block("house-v165","template activate %d tidak ada"%_tid)
                return "activate_house_template_response",b""''',
'''        acc=current_account(); house=dict(acc.get("house") or {})
        _tpl=dict(acc.get("houseTemplates") or {})
        _tpl_house=dict(acc.get("houseTemplatesHouse") or {})
        if eid==0:
            # v213 GetHouseTemplatesRequest f2=houseId; jawab
            # template bawaan milik akun untuk rumah itu +
            # template copy rumah itu. Kosong = tombol hilang.
            _hid=f_int(f,2,0) or int(house.get("type",HOUSE_TYPE) or HOUSE_TYPE)
            _ids=set()
            _bt=HOUSE_TEMPLATE_BY_HOUSE.get(_hid)
            if _bt and ("%d:%d"%(_hid,_bt)) in _house_templates_owned(acc): _ids.add(_bt)
            for _k in _tpl:
                if str(_k).isdigit() and int(_tpl_house.get(str(_k),_hid) or _hid)==_hid: _ids.add(int(_k))
            log_block("house-v213","template get houseId=%d ids=%s aktif=%s"%(_hid,sorted(_ids),house.get("template")))
            return "user_templates",pb_packed_ints(1,sorted(_ids))
        if eid==2:
            _tid=max([int(x) for x in _tpl if str(x).isdigit()]+[1])+1
            _tpl[str(_tid)]=house_data(acc).hex()
            _tpl_house[str(_tid)]=int(house.get("type",HOUSE_TYPE) or HOUSE_TYPE)
            update_account(LAST_UID[0],houseTemplates=_tpl,houseTemplatesHouse=_tpl_house)
            log_block("house-v213","template copy id=%d houseId=%s total=%d"%(_tid,_tpl_house[str(_tid)],len(_tpl)))
            return "copy_house_template_response",b""
        if eid==1:
            # ActivateTemplateRequest f2=houseId f3=templateId
            _hid=f_int(f,2,0) or int(house.get("type",HOUSE_TYPE) or HOUSE_TYPE)
            _tid=f_int(f,3,0)
            if _tid==0:
                house["template"]=-1
                update_account(LAST_UID[0],house=house)
                log_block("house-v213","template nonaktif houseId=%d ht=0"%_hid)
                return [("activate_house_template_response",b"")]+house_broadcasts(current_account())
            if HOUSE_TEMPLATE_BY_HOUSE.get(_hid)==_tid and ("%d:%d"%(_hid,_tid)) in _house_templates_owned(acc):
                # template bawaan: dekorasi dari aset client,
                # server catat aktif + broadcast ht=_tid
                house["template"]=_tid
                update_account(LAST_UID[0],house=house)
                log_block("house-v213","template bawaan aktif houseId=%d templateId=%d ht=%d"%(_hid,_tid,_tid))
                return [("activate_house_template_response",b"")]+house_broadcasts(current_account())
            if str(_tid) not in _tpl:
                log_block("house-v213","template activate houseId=%d templateId=%d tidak ada"%(_hid,_tid))
                return "activate_house_template_response",b""''')
open(path,"w",encoding="utf-8").write(s)
print("patch v213 OK")
