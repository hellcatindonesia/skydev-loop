#!/usr/bin/env python3
"""Patch v206 -> v207: masuk rumah orang lain error (variabel layout).

Log house-v206 visit Wannabe(slot24)->SkyDev(slot25) type2756
layout_len56 walls1 rooms3 ext0 int0, client error sesudah
get_home_response, nol error server. State Supabase: layouts
SkyDev hanya {'2756':56B fields{1,2,3:3}, '10506':219B} - layout
asli 2756 tidak ada di server. Dump: HouseItem aset punya _rooms
per tipe + CreateDefaultHomeModel, interior prefab per tipe,
Rooms painting diterapkan per indeks. Rooms starter (3) dilabeli
2756 tidak cocok aset 2756.
Satu variabel: layout non-starter yang belum punya layout asli
disajikan TYPE-ONLY (f1 saja, tanpa walls/rooms starter) agar
client memakai painting default aset tipe itu; layout kaya hasil
eid1 pemilik tetap utuh. Slot 25/24 tidak diubah.
"""
import sys, re as _re
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:120],n,wajib)
    s=s.replace(old,new)
rep("SERVER_VERSION=206","SERVER_VERSION=207")
s=s.replace("pkxd-server-v206","pkxd-server-v207")
s=_re.sub(r"PK XD server v\d+ BESAR","PK XD server v207 BESAR",s,count=1)
# 1) layout kosong non-starter = type-only, bukan rooms starter
rep('''def _empty_house_data(ht):
    # v200 layout awal tipe rumah: walls/rooms/sky template saja,
    # TANPA furniture starter. Tipe starter 10506 tetap penuh
    # (tutorial). Rumah baru tidak mewarisi furniture rumah lama.
    if int(ht)==HOUSE_TYPE: return STARTER_HOUSE_DATA
    _hf=parse_pb(STARTER_HOUSE_DATA); _out=pb_int(1,int(ht))
    for _dst in (2,3,6):
        for _ent in _hf.get(_dst,[]):
            if isinstance(_ent,int): _out+=pb_int(_dst,_ent)
            elif isinstance(_ent,(bytes,bytearray)): _out+=pb_msg(_dst,bytes(_ent))
    return _out''',
'''def _empty_house_data(ht):
    # v207 layout non-starter tanpa layout asli = TYPE-ONLY.
    # v200 menyalin walls/rooms template starter (rooms3) lalu
    # melabeli ulang tipe baru; rooms adalah properti aset per
    # tipe (dump HouseItem._rooms/CreateDefaultHomeModel), jadi
    # rooms starter di rumah 2756 membuat interior pengunjung
    # error. Tanpa rooms, client memakai default aset tipe itu.
    # Tipe starter 10506 tetap penuh (tutorial).
    if int(ht)==HOUSE_TYPE: return STARTER_HOUSE_DATA
    return pb_int(1,int(ht))
def _is_starter_template_empty(raw):
    # 56B hasil _empty_house_data v200: walls/rooms starter persis,
    # tanpa ext/int. _is_copied_starter lama gagal mengenalinya
    # karena f5 starter berisi 19 furniture.
    try:
        _a=parse_pb(raw); _b=parse_pb(STARTER_HOUSE_DATA)
        if _a.get(4) or _a.get(5): return False
        return all([bytes(x) if isinstance(x,(bytes,bytearray)) else x for x in _a.get(_d,[])]
                   ==[bytes(x) if isinstance(x,(bytes,bytearray)) else x for x in _b.get(_d,[])]
                   for _d in (2,3))
    except Exception: return False''')
# 2) house_data heal template kosong starter -> type-only
rep('''        if _ht!=HOUSE_TYPE and _is_copied_starter(_use):''',
'''        if _ht!=HOUSE_TYPE and (_is_copied_starter(_use) or _is_starter_template_empty(_use)):''')
# 3) getall: layout template kosong starter -> type-only
rep('''                        if int(_t)!=HOUSE_TYPE and _is_copied_starter(_raw): _raw=_empty_house_data(int(_t))''',
'''                        if int(_t)!=HOUSE_TYPE and (_is_copied_starter(_raw) or _is_starter_template_empty(_raw)): _raw=_empty_house_data(int(_t))''')
# 4) select: layout tersimpan template kosong dianggap belum ada
rep('''                    _lay=_house_relabel(_raw,_hid).hex() if _valid_house_data(_raw) else None''',
'''                    _lay=_house_relabel(_raw,_hid).hex() if _valid_house_data(_raw) and not _is_starter_template_empty(_raw) else None''')
# 5) eid1 placeholder rooms<=1 rumah non-starter tidak disimpan
#    sebagai layout (menimpa type-only jadi rooms1 tidak cocok aset)
rep('''            if _new_rooms<=1 and sum(_placed_counts.values())==0 and (_prev_rooms>=3 or _type!=_prev_type):''',
'''            if _new_rooms<=1 and sum(_placed_counts.values())==0 and (_prev_rooms>=3 or _type!=_prev_type or _type!=HOUSE_TYPE):''')
s=s.replace('log_block("house-v206","visit layout_kosong_nonstarter=','log_block("house-v207","visit layout_kosong_nonstarter=')
open(path,"w",encoding="utf-8").write(s)
print("patch v207 OK")
