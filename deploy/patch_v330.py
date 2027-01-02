#!/usr/bin/env python3
"""Patch v329 -> v330 sisa step-by-step dari analisis katalog.

- Urutan file katalog kadang acak (snow 03,01,02,06,04,05);
  nomor langkah ada di suffix offerId. Prerequisite v330
  urut suffix numerik, bukan urutan file.
- Isi step berulang (Care Bears pet sama 6 step, fairy pet
  sama, spa/kitsuni duplikat): validator OneTime client
  membaca kepemilikan isi dan bisa mengunci step berikut
  walau progress server benar. Tag OneTime* dilepas hanya
  dari katalog step-by-step tersaji; sekali-beli tetap
  ditegakkan server dari purchasedOffers/sbsPurchased.
- Bonus event hilang: xmas26_step_by_step_01 500 Xmas2026
  dan viral_dance_29_step_by_step_03 150 lewat OFFER_MAP
  yang hanya memberi koin/gems; jalur dinamis salah baca
  currencyName/value. Keduanya diperbaiki + f8 received.
Harga tetap 1 gem/langkah sesuai perintah Bartes.
"""
import sys
src=open(sys.argv[1],encoding="utf-8").read(); out=src
def rep(old,new,n=1):
    global out
    assert out.count(old)==n,(old[:120],out.count(old))
    out=out.replace(old,new)
rep("SERVER_VERSION=329","SERVER_VERSION=330")

# prerequisite urut suffix numerik
rep('''            if _gid329 and _ids329:
                _SBS_GROUPS329[_gid329]=_ids329''',
'''            if _gid329 and _ids329:
                def _step_no330(_oid):
                    _m=re.search(r"(\\d+)$",_oid)
                    return int(_m.group(1)) if _m else 0
                _ids329=sorted(_ids329,key=_step_no330)
                _SBS_GROUPS329[_gid329]=_ids329''')

# helper bonus event katalog
rep('''def _sbs_known329(offer):''',
'''def _event_bonus330(idx):
    _out={}
    for _ev in ((idx or {}).get("eventCurrencies") or []):
        if not isinstance(_ev,dict): continue
        _nm=str(_ev.get("name") or _ev.get("currencyName") or
                _ev.get("currency") or _ev.get("id") or "")
        _val=int(_ev.get("amount") or _ev.get("value") or
                 _ev.get("quantity") or 0)
        if _nm and _val: _out[_nm]=_out.get(_nm,0)+_val
    return _out
def _sbs_known329(offer):''')

# lepas tag OneTime dari katalog SBS tersaji
rep('''    # v329 langkah SBS tampil semua; status Purchased dari
    # SBS eid0, bukan disembunyikan karena isi dimiliki.
    if _store_key296(store)=="step-by-step": return 0''',
'''    # v329 langkah SBS tampil semua; status Purchased dari
    # SBS eid0, bukan disembunyikan karena isi dimiliki.
    # v330 tag OneTime* dilepas dari sajian SBS: validator
    # client membaca kepemilikan isi (pet sama antar-step)
    # dan mengunci step berikut; sekali-beli tetap server.
    if _store_key296(store)=="step-by-step":
        def _strip330(x):
            if isinstance(x,dict):
                _d=x.get("display")
                if isinstance(_d,dict) and isinstance(_d.get("tags"),list):
                    _d["tags"]=[t for t in _d["tags"] if t not in _ONE_TIME_TAGS]
                for _v in x.values(): _strip330(_v)
            elif isinstance(x,list):
                for _v in x: _strip330(_v)
        _strip330(obj)
        return 0''')

# OFFER_MAP cabang itemsV2: bonus event
rep('''                    _f248,_pairs248,_np248,_d248=_grant248(acc,_idx191.get("itemsV2") or [])
                    update_account(LAST_UID[0],coins=_coins_bal-_coins+_cb,gems=_gems_bal-_gems+_gb,**_f248)''',
'''                    _f248,_pairs248,_np248,_d248=_grant248(acc,_idx191.get("itemsV2") or [])
                    _evb330=_event_bonus330(_idx191); _evbal330=event_balances(acc)
                    for _nm330,_val330 in _evb330.items():
                        _evbal330[_nm330]=int(_evbal330.get(_nm330,0) or 0)+_val330
                    _f248=dict(_f248); _f248["eventCurrencies"]=_evbal330
                    update_account(LAST_UID[0],coins=_coins_bal-_coins+_cb,gems=_gems_bal-_gems+_gb,**_f248)''')
rep('''                    out=pb_bool(1,True)+pb_str(2,"")+pb_int(3,0)+pb_msg(4,wallet_money())+pb_msg(5,money(coins=_coins,gems=_gems))+pb_packed_ints(6,_pairs248)+pb_str(7,offer)+pb_msg(8,money(coins=_cb,gems=_gb))+_pod_frames248''',
'''                    _recv330=money(coins=_cb,gems=_gb)
                    for _nm330,_val330 in sorted(_evb330.items()):
                        _recv330+=pb_msg(4,pb_str(1,_nm330)+pb_int(2,_val330))
                    out=pb_bool(1,True)+pb_str(2,"")+pb_int(3,0)+pb_msg(4,wallet_money())+pb_msg(5,money(coins=_coins,gems=_gems))+pb_packed_ints(6,_pairs248)+pb_str(7,offer)+pb_msg(8,_recv330)+_pod_frames248''')

# OFFER_MAP cabang fallback: bonus event
rep('''                    update_account(LAST_UID[0],owned=sorted(_owned),ownedCounts=_counts,vehicles=_veh246,coins=_coins_bal-_coins+_cb,gems=_gems_bal-_gems+_gb)
                    _record_purchased_offer(offer)
                    out=pb_bool(1,True)+pb_str(2,"")+pb_int(3,0)+pb_msg(4,wallet_money())+pb_msg(5,money(coins=_coins,gems=_gems))+pb_packed_ints(6,_pairs246)+pb_str(7,offer)+pb_msg(8,money(coins=_cb,gems=_gb))''',
'''                    _evb330=_event_bonus330(_idx191); _evbal330=event_balances(acc)
                    for _nm330,_val330 in _evb330.items():
                        _evbal330[_nm330]=int(_evbal330.get(_nm330,0) or 0)+_val330
                    update_account(LAST_UID[0],owned=sorted(_owned),ownedCounts=_counts,vehicles=_veh246,coins=_coins_bal-_coins+_cb,gems=_gems_bal-_gems+_gb,eventCurrencies=_evbal330)
                    _record_purchased_offer(offer)
                    _recv330=money(coins=_cb,gems=_gb)
                    for _nm330,_val330 in sorted(_evb330.items()):
                        _recv330+=pb_msg(4,pb_str(1,_nm330)+pb_int(2,_val330))
                    out=pb_bool(1,True)+pb_str(2,"")+pb_int(3,0)+pb_msg(4,wallet_money())+pb_msg(5,money(coins=_coins,gems=_gems))+pb_packed_ints(6,_pairs246)+pb_str(7,offer)+pb_msg(8,_recv330)''')

# jalur dinamis: baca currencyName/value
rep('''                    _evbal=event_balances(acc)
                    for _ev in (_idx191.get("eventCurrencies") or []):
                        _nm=str(_ev.get("name") or _ev.get("currency") or _ev.get("id") or "")
                        if _nm: _evbal[_nm]=int(_evbal.get(_nm,0) or 0)+int(_ev.get("amount") or _ev.get("quantity") or 0)''',
'''                    _evbal=event_balances(acc)
                    for _nm,_val in _event_bonus330(_idx191).items():
                        _evbal[_nm]=int(_evbal.get(_nm,0) or 0)+_val''')

open(sys.argv[2],"w",encoding="utf-8").write(out)
print("patch v330 OK")
