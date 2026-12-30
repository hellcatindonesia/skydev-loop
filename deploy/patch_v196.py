#!/usr/bin/env python3
"""Patch v195 -> v196: persistensi + broadcast tipe/layout rumah.

Log VPS 20:35 WIB: relay var s SkyDev terkirim_ke=1 len=33,
tetapi isi type=10506 rawHex_len=16 rooms=1 int=0 (placeholder).
Pemain lain melihat rumah normal; relogin rumah kembali default.
Akar: HOUSE_TYPES hanya {10506,621,226,227,228}. Tipe rumah
dari offer katalog di luar daftar itu (mis. rumah UFO) ditolak
select eid7, dipaksa 10506 di update eid1, lalu
ensure_account_fields (jalan tiap account_by_uid) mereset
house.type ke 10506 dan membuang rawHex f1 tak dikenal --
jadi ganti rumah tidak pernah persisten dan broadcast var s
selalu rumah default placeholder 16 byte.

Perbaikan:
1. Tipe rumah yang dimiliki akun diterima apa pun ID-nya
   (select/update/valid/normalize), bukan whitelist 5 ID.
2. Update placeholder rooms<=1 placed=0 tidak menimpa layout,
   tetapi tipe barunya TETAP disimpan + layout lama dilabeli
   ulang f1=tipe baru lalu di-broadcast.
3. house_data menyembuhkan rawHex placeholder dari layout
   terkaya tersimpan / starter, dilabeli tipe aktif, agar
   relogin + spawn pemain lain menampilkan rumah yang dipilih.
"""
import sys
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:100],n,wajib)
    s=s.replace(old,new)

rep("SERVER_VERSION=195","SERVER_VERSION=196")
s=s.replace("pkxd-server-v195","pkxd-server-v196")
rep("=== PK XD server v195 BESAR","=== PK XD server v196 BESAR")

# 1) normalize: jangan reset tipe rumah tak dikenal ke default
rep('''    _hh=dict(acc.get("house") or {}); _ht=int(_hh.get("type",0) or 0)
    if _ht and _ht not in HOUSE_TYPES:
        _hh["type"]=10506; changed=True; print("!! v95 house.type rusak %d -> 10506"%_ht,flush=True)''',
'''    _hh=dict(acc.get("house") or {}); _ht=int(_hh.get("type",0) or 0)
    # v196: tipe rumah dari offer katalog di luar HOUSE_TYPES
    # (mis. UFO) sah selama dimiliki/tercatat; v<=195 meresetnya
    # ke 10506 tiap account_by_uid -> relogin rumah default.''')
rep("            if f_int(_hf,1,0) in HOUSE_TYPES: _house_keep.add(f_int(_hf,1,0))",
    "            if f_int(_hf,1,0)>0: _house_keep.add(f_int(_hf,1,0))  # v196 tipe offer apa pun dijaga di owned")

# 2) valid + house_data heal placeholder / relabel tipe aktif
rep('''        return bool(t in HOUSE_TYPES and hf.get(3))  # v165 rumah beli 621/226/227/228 sah''',
'''        return bool(t>0 and hf.get(3))  # v196 tipe rumah offer apa pun sah, bukan whitelist 5 ID''')
old_hd='''def house_data(acc=None):
    acc=acc or {}; h=acc.get("house") or {}
    if h.get("rawHex"):
        try:
            raw=bytes.fromhex(str(h["rawHex"]))
            if _valid_house_data(raw):
                # v193: f1 HouseData wajib sama house.type; layout
                # lama berlabel tipe lain membuat pemain lain
                # melihat rumah normal padahal pemilik sudah ganti.
                _ht=int(h.get("type",0) or 0); _hf=parse_pb(raw)
                if _ht in HOUSE_TYPES and f_int(_hf,1,0)!=_ht:
                    _out=pb_int(1,_ht)
                    for _dst in (2,3,4,5,6):
                        for _ent in _hf.get(_dst,[]):
                            if isinstance(_ent,int): _out+=pb_int(_dst,_ent)
                            elif isinstance(_ent,(bytes,bytearray)): _out+=pb_msg(_dst,bytes(_ent))
                    if _valid_house_data(_out): return _out
                return raw
        except Exception: pass
    return STARTER_HOUSE_DATA'''
new_hd='''def _house_relabel(raw,ht):
    _hf=parse_pb(raw); _out=pb_int(1,int(ht))
    for _dst in (2,3,4,5,6):
        for _ent in _hf.get(_dst,[]):
            if isinstance(_ent,int): _out+=pb_int(_dst,_ent)
            elif isinstance(_ent,(bytes,bytearray)): _out+=pb_msg(_dst,bytes(_ent))
    return _out if _valid_house_data(_out) else raw
def _house_richness(raw):
    try:
        _hf=parse_pb(raw)
        return (len(_hf.get(3,[])),len(_hf.get(4,[]))+len(_hf.get(5,[])),len(raw))
    except Exception: return (0,0,0)
def house_data(acc=None):
    acc=acc or {}; h=acc.get("house") or {}
    _ht=int(h.get("type",0) or 0) or HOUSE_TYPE
    _cands=[]
    for _hex in [h.get("rawHex")]+list((h.get("layouts") or {}).values()):
        try:
            _raw=bytes.fromhex(str(_hex or ""))
            if _valid_house_data(_raw): _cands.append(_raw)
        except Exception: pass
    if _cands:
        # v196: rawHex placeholder rooms=1 int=0 (16 byte, log
        # 20:35) tidak boleh menang atas layout kaya tersimpan;
        # f1 wajib tipe aktif agar broadcast/spawn/relogin sama.
        _best=max(_cands,key=_house_richness)
        _cur=_cands[0]
        _use=_best if _house_richness(_best)>_house_richness(_cur) else _cur
        if _house_richness(_use)[0]<=1 and _house_richness(_use)[1]==0:
            _use=STARTER_HOUSE_DATA
        return _house_relabel(_use,_ht)
    return _house_relabel(STARTER_HOUSE_DATA,_ht)'''
rep(old_hd,new_hd)

# 3) broadcast log tipe/rooms persis yang dikirim
rep('''    acc=acc or current_account(); house=acc.get("house") or {}
    return [var_broadcast("s",house_data(acc)),''',
'''    acc=acc or current_account(); house=acc.get("house") or {}
    _hd=house_data(acc); _hf=parse_pb(_hd)
    log_block("house-v196","broadcast s type=%d f1=%d rooms=%d len=%d nick=%s"%(int(house.get("type",0) or 0),f_int(_hf,1,0),len(_hf.get(3,[])),len(_hd),acc.get("nickname") or ""))
    return [var_broadcast("s",_hd),''')

# 4) update eid1: terima tipe milik akun; placeholder simpan tipe
rep('''            _type=f_int(f,2,0) or int(house.get("type",HOUSE_TYPE) or HOUSE_TYPE)
            if _type not in HOUSE_TYPES: _type=int(house.get("type",HOUSE_TYPE) or HOUSE_TYPE)''',
'''            _type=f_int(f,2,0) or int(house.get("type",HOUSE_TYPE) or HOUSE_TYPE)
            # v196: tipe offer apa pun sah bila dimiliki akun
            # (admin beli gratis masuk owned); whitelist lama
            # memaksa rumah UFO kembali 10506.
            if _type not in HOUSE_TYPES and _type not in set(acc.get("owned") or []) and _type!=int(house.get("type",HOUSE_TYPE) or HOUSE_TYPE):
                _type=int(house.get("type",HOUSE_TYPE) or HOUSE_TYPE)''')
rep('''            _new_rooms=len(parse_pb(_hd).get(3,[])); _prev_rooms=len(_base.get(3,[]))
            if _type==_prev_type and _new_rooms<=1 and _prev_rooms>=3:
                log_block("house-v193","update placeholder DITOLAK rooms %d->%d type=%d req_len=%d layout lama dipertahankan"%(_prev_rooms,_new_rooms,_type,len(data)))
                return [(rn,pb_bool(1,True)+pb_str(2,""))]+house_broadcasts(current_account())''',
'''            _new_rooms=len(parse_pb(_hd).get(3,[])); _prev_rooms=len(_base.get(3,[]))
            if _new_rooms<=1 and sum(_placed_counts.values())==0 and (_prev_rooms>=3 or _type!=_prev_type):
                # v196 placeholder sesudah ganti rumah: layout
                # lama dipertahankan TETAPI tipe baru disimpan +
                # dilabeli ulang, lalu broadcast. v193 menolak
                # seluruhnya sehingga tipe tidak pernah persisten.
                house["type"]=_type
                house["rawHex"]=_house_relabel(house_data(acc),_type).hex()
                house=_save_layout(house)
                update_account(LAST_UID[0],house=house)
                log_block("house-v196","update placeholder rooms %d->%d type %d->%d req_len=%d layout dipertahankan tipe disimpan"%(_prev_rooms,_new_rooms,_prev_type,_type,len(data)))
                return [(rn,pb_bool(1,True)+pb_str(2,""))]+house_broadcasts(current_account())''')

# 5) select eid7: tipe milik akun apa pun
rep('''            if _hid not in HOUSE_TYPES or _hid not in set(acc.get("owned") or []):''',
'''            if _hid<=0 or (_hid not in HOUSE_TYPES and _hid not in set(acc.get("owned") or [])):  # v196 rumah offer milik akun sah''')
rep('log_block("house-v165","select type=%d layout_pulih=%s broadcast clone"%(_hid,bool(_lay)))',
    'log_block("house-v196","select type=%d layout_pulih=%s broadcast clone"%(_hid,bool(_lay)))')

# 6) pulihkan tipe hilang dari kunci layouts bila rawHex placeholder
rep("""    if _hh.get("rawHex"):
        try:
            if not _valid_house_data(bytes.fromhex(str(_hh["rawHex"]))):""",
"""    # v196 pemulihan: type sudah terlanjur 10506 + rawHex
    # placeholder, tetapi layouts masih menyimpan kunci tipe
    # rumah offer yang dipilih -> adopsi lagi tipe itu.
    try:
        _raw0=bytes.fromhex(str(_hh.get("rawHex") or ""))
        _ph0=(not _raw0) or len(parse_pb(_raw0).get(3,[]))<=1
    except Exception: _ph0=True
    if _ph0 and int(_hh.get("type",0) or 0) in (0,10506):
        for _lk in (_hh.get("layouts") or {}):
            try: _lt=int(_lk)
            except Exception: continue
            if _lt>0 and _lt not in HOUSE_TYPES:
                _hh["type"]=_lt; changed=True
                print("!! v196 house.type dipulihkan dari layouts -> %d"%_lt,flush=True)
                break
    if _hh.get("rawHex"):
        try:
            if not _valid_house_data(bytes.fromhex(str(_hh["rawHex"]))):""")

open(path,"w",encoding="utf-8").write(s)
print("patch v196 ok")
