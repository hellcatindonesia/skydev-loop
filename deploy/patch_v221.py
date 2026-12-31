#!/usr/bin/env python3
"""Patch v220 -> v221: pemilik error masuk rumah sendiri (log 31-12
11:42-11:45 WIB).

Bukti log analisis v220: Wannabe visit rumah SkyDev type2756 sukses
(respons eid0 dijamin walls/rooms v220), lalu SkyDev ikut masuk
rumah sendiri TANPA frame house apa pun (masuk lokal dari cache
getall/var s) -> error generik, diam 8,36 dtk, tutup EOF. Nol kick
house-v218, nol error server.

Akarnya: jaminan walls+rooms v219/v220 hanya di _house_response
(respons visit eid0). Data rumah aktif yang dipegang client PEMILIK
semuanya type-only len3 tanpa walls/rooms: bulk-vars-login
houseData_len=3 walls=0 rooms=0 (rawHex 806 salinan starter dibuang
house_data()), broadcast var s len3, entri aktif 2756 di getall
eid3 juga len3 (f3_x3: 10506 len219 + 1313 len262 + 2756 len3).
Client pemilik membangun interior dari len3 itu -> error persis pola
pengunjung v218, beda jalur data. Kehadiran Wannabe bukan pemicu;
rumah 2756 sendirian pun akan error.

V221 satu variabel: jaminan walls+rooms dipindah ke pusat
house_data()/_empty_house_data()/_house_jamin_walls_rooms(), jadi
var s, bulk login, getall (aktif + non-aktif), dan respons visit
semuanya membawa walls+rooms. Fallback walls/rooms starter TANPA
furniture (interior kosong konsisten v220); layout kaya asli,
ext/int/sky tersimpan, kick v218, f4/f5/slot tidak diubah.
"""
import sys, re as _re
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:120],n,wajib)
    s=s.replace(old,new)
rep("SERVER_VERSION=220","SERVER_VERSION=221")
s=s.replace("pkxd-server-v220","pkxd-server-v221")
s=_re.sub(r"PK XD server v\d+ BESAR","PK XD server v221 BESAR",s,count=1)

# Helper jaminan + _empty_house_data tidak lagi type-only.
_old_empty='''def _empty_house_data(ht):
    # v207 layout non-starter tanpa layout asli = TYPE-ONLY.
    # v200 menyalin walls/rooms template starter (rooms3) lalu
    # melabeli ulang tipe baru; rooms adalah properti aset per
    # tipe (dump HouseItem._rooms/CreateDefaultHomeModel), jadi
    # rooms starter di rumah 2756 membuat interior pengunjung
    # error. Tanpa rooms, client memakai default aset tipe itu.
    # Tipe starter 10506 tetap penuh (tutorial).
    if int(ht)==HOUSE_TYPE: return STARTER_HOUSE_DATA
    return pb_int(1,int(ht))'''
_new_empty='''def _house_jamin_walls_rooms(raw,ht):
    # v221 jaminan walls+rooms di PUSAT house_data: log 31-12
    # 11:45 WIB pemilik masuk rumah sendiri error karena var s/
    # bulk/getall type-only len3 (jaminan v220 hanya respons
    # visit). Walls/rooms absen -> fallback starter TANPA
    # furniture; ext/int/sky tersimpan dipertahankan.
    _hf=parse_pb(raw)
    if _hf.get(2) and _hf.get(3): return _house_relabel(raw,ht)
    _st=parse_pb(STARTER_HOUSE_DATA); _out=pb_int(1,int(ht))
    for _dst in (2,3,4,5,6):
        _ents=_hf.get(_dst,[]) if _dst>3 or _hf.get(_dst) else _st.get(_dst,[])
        for _ent in _ents:
            if isinstance(_ent,int): _out+=pb_int(_dst,_ent)
            elif isinstance(_ent,(bytes,bytearray)): _out+=pb_msg(_dst,bytes(_ent))
    return _out
def _empty_house_data(ht):
    # v207 dulu TYPE-ONLY, terbantah log v218/v219/v220: client
    # pengunjung DAN pemilik error membangun interior tanpa
    # walls/rooms. v221: walls/rooms starter kosong dilabeli
    # tipe aktif (interior kosong, tanpa furniture starter).
    # Tipe starter 10506 tetap penuh (tutorial).
    if int(ht)==HOUSE_TYPE: return STARTER_HOUSE_DATA
    return _house_jamin_walls_rooms(pb_int(1,int(ht)),ht)'''
rep(_old_empty,_new_empty)

# house_data: layout tersimpan tanpa walls ikut dijamin.
rep('''        if _ht!=HOUSE_TYPE and (_is_copied_starter(_use) or _is_starter_template_empty(_use)):
            # heal salinan starter teracuni v<=199 di tipe baru
            return _empty_house_data(_ht)
        return _house_relabel(_use,_ht)''',
'''        if _ht!=HOUSE_TYPE and (_is_copied_starter(_use) or _is_starter_template_empty(_use)):
            # heal salinan starter teracuni v<=199 di tipe baru
            return _empty_house_data(_ht)
        return _house_jamin_walls_rooms(_use,_ht)  # v221 var s/bulk/getall pemilik''')

# getall layout non-aktif ikut dijamin walls+rooms.
rep("                        _out+=pb_msg(3,_raw); _seen.add(int(_t))",
    "                        _out+=pb_msg(3,_house_jamin_walls_rooms(_raw,int(_t))); _seen.add(int(_t))  # v221")

open(path,"w",encoding="utf-8").write(s)
print("patch v221 OK")
