#!/usr/bin/env python3
"""Patch v211 -> v212: house visit f4=userId dengan layout asli.

Log v211 31-12 09:11 WIB: SkyDev ganti rumah lewat eid1 mode
edit type=1313, layout asli client walls=1 rooms=13 len=262
tersimpan + broadcast var s. Wannabe visit eid0 dijawab len300
f4=f5='SkyDev#000' f6=1313 f7=25 f8 walls f9 roomsx13 f12=0
f13={ItemId=0}; client diam lalu tutup sendiri, nol error
server. Layout tereliminasi sebagai penyebab tunggal.

Tes f4=userId v209/v210 selalu berpasangan layout type-only
len3 rooms0 (dua variabel rusak), jadi belum mengeliminasi f4.
Identitas client berbasis userId: request eid0 HouseOwnerId=
userId, CurrentInternalHouseOwnerUserId, _housesByOwner,
_ownerNicknameById; SendGetHomeRequest(userName) mengirim ke
HouseOwnerId. Satu variabel bersih dari kegagalan terakhir:
f4=userId pemilik, f5 nickname, layout/slot/f13 persis sama.
"""
import sys, re as _re
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:120],n,wajib)
    s=s.replace(old,new)
rep("SERVER_VERSION=211","SERVER_VERSION=212")
s=s.replace("pkxd-server-v211","pkxd-server-v212")
s=_re.sub(r"PK XD server v\d+ BESAR","PK XD server v212 BESAR",s,count=1)
rep("""            # v211 variabel house berikutnya: f4 HouseOwnerName
            # kembali nickname#kode DENGAN f13 Sky terpasang.
            # v208 f4 nickname tanpa f13 gagal; v209/v210 f4
            # userId gagal; kombinasi nickname+f13 belum diuji.
            # Nama field dump memang HouseOwnerName + ctor
            # GetHomeRequestResponse(ownerName). Layout/slot tetap.
            _out=pb_bool(1,True)+pb_str(2,"")+pb_bool(3,bool(_oh.get("editing")) and session_by_uid(oacc.get("userId")) is not None)+pb_str(4,_nick)+pb_str(5,_nick)""",
    """            # v212 f4 HouseOwnerName = userId pemilik, diuji
            # ulang di atas layout ASLI (log v211 type1313
            # rooms13 len262 f4 nickname tetap error; tes
            # f4 userId v209/v210 layout-nya type-only len3
            # rooms0, dua variabel rusak). Identitas client
            # berbasis userId: eid0 HouseOwnerId=userId,
            # CurrentInternalHouseOwnerUserId, _housesByOwner.
            # f5 nickname, layout/slot/f13 tidak diubah.
            _out=pb_bool(1,True)+pb_str(2,"")+pb_bool(3,bool(_oh.get("editing")) and session_by_uid(oacc.get("userId")) is not None)+pb_str(4,str(oacc.get("userId") or ""))+pb_str(5,_nick)""")
open(path,"w",encoding="utf-8").write(s)
print("patch v212 OK")
