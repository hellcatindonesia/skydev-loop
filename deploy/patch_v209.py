#!/usr/bin/env python3
"""Patch v208 -> v209: f4 HouseOwnerName = userId pemilik.

Log diag208 31-12 08:30 WIB: visit Wannabe slot24 -> SkyDev
slot25 type2756, get_home_response len37 f1=1 f2='' f3=0
f4=f5='SkyDev#000' f6=2756 f7=25 f12=0 tanpa f8-f11.
Pengunjung hanya kirim tbulv aaa 3x (dt 8/187/426ms) lalu
tutup eof 8,7dtk, nol error server, nol HTTP. Frame terakhir
masuk tbulv, keluar get_home_response.

Bedah dump: identitas pemilik jalur teleport = HouseOwnerId,
CurrentInternalHouseOwnerUserId, _ownerNicknameById (id !=
nickname); request eid0 client sendiri mengirim owner_field
= userId pemilik. f4 yang kami kirim nickname#kode tidak
cocok id yang dituju -> callback membuang respons/error.
Ini menjelaskan layout 56B relabel DAN type-only sama-sama
gagal: f4/f5 sama di kedua varian. Slot sudah bervariasi
25/24 dan 24/23 tetap gagal, bukan tersangka utama.

Satu variabel: f4 = userId pemilik persis, f5 tetap nickname,
layout type-only + slot 25/24 tidak diubah.
"""
import sys, re as _re
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:120],n,wajib)
    s=s.replace(old,new)
rep("SERVER_VERSION=208","SERVER_VERSION=209")
s=s.replace("pkxd-server-v208","pkxd-server-v209")
s=_re.sub(r"PK XD server v\d+ BESAR","PK XD server v209 BESAR",s,count=1)
rep("""            _out=pb_bool(1,True)+pb_str(2,"")+pb_bool(3,bool(_oh.get("editing")) and session_by_uid(oacc.get("userId")) is not None)+pb_str(4,_nick)+pb_str(5,_nick)""",
    """            # v209 f4 HouseOwnerName = userId pemilik (dump:
            # HouseOwnerId/CurrentInternalHouseOwnerUserId, id !=
            # nickname; request eid0 owner_field=userId). f4 lama
            # nickname#kode -> callback pengunjung error.
            _out=pb_bool(1,True)+pb_str(2,"")+pb_bool(3,bool(_oh.get("editing")) and session_by_uid(oacc.get("userId")) is not None)+pb_str(4,str(oacc.get("userId") or ""))+pb_str(5,_nick)""")
open(path,"w",encoding="utf-8").write(s)
print("patch v209 OK")
