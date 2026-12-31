#!/usr/bin/env python3
"""Patch v209 -> v210: f13 Sky di HouseResponse.

Log diag v209 31-12 08:42 WIB: visit Wannabe slot24 -> SkyDev
slot25 type2756, get_home_response len63 f4=userId pemilik
terkirim di wire, pola gagal sama persis v208 (3x tbulv aaa
lalu diam, tutup eof 6,7dtk, nol HTTP/error). f4 tereliminasi
sebagai penyebab tunggal.

Bedah dump 1.95.0 (dump_1): HouseResponse f13 = Sky
(HouseSky{f1 ItemId}), SkyFieldNumber=13. Komentar v203
"dump hanya f1..f12, f13 sky karangan dibuang" berdasarkan
dump lama; client 1.95 mengenal f13 dan server tidak pernah
mengirimnya. HouseData f6 Sky juga tidak diteruskan
_house_response (hanya f2-f5 -> f8-f11).

Satu variabel: tambah f13. Sky layout pemilik (HouseData f6)
diteruskan verbatim bila ada; bila tidak ada kirim
HouseSky{ItemId=sky tersimpan atau 0} (DEFAULT_SKY_ITEM_ID=0
di dump). f4/f5/f6/f7/layout type-only/slot tidak diubah.
Rooms/walls default 2756 tidak dikarang: angka aset lokal
client, tidak ada di dump/capture.
"""
import sys, re as _re
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:120],n,wajib)
    s=s.replace(old,new)
rep("SERVER_VERSION=209","SERVER_VERSION=210")
s=s.replace("pkxd-server-v209","pkxd-server-v210")
s=_re.sub(r"PK XD server v\d+ BESAR","PK XD server v210 BESAR",s,count=1)
rep("""            _out+=pb_bool(12,_locked_for(oacc,LAST_UID[0]))
            # v203 HouseResponse dump hanya f1..f12; f13 sky
            # karangan dibuang (sky ada di var s HouseData f6).
            return _out""",
    """            _out+=pb_bool(12,_locked_for(oacc,LAST_UID[0]))
            # v210 f13 Sky WAJIB ada di skema 1.95.0 (dump_1
            # HouseResponse SkyFieldNumber=13, HouseSky f1
            # ItemId). v203 membuangnya berdasar dump lama.
            # Sky layout (HouseData f6) diteruskan verbatim;
            # tanpa sky kirim ItemId=sky tersimpan/0 (default
            # dump DEFAULT_SKY_ITEM_ID=0).
            _sky=_hf.get(6,[None])[0]
            if isinstance(_sky,(bytes,bytearray)) and _sky:
                _out+=pb_msg(13,bytes(_sky))
            else:
                _out+=pb_msg(13,pb_int(1,int(_oh.get("sky",0) or 0)))
            return _out""")
open(path,"w",encoding="utf-8").write(s)
print("patch v210 OK")
