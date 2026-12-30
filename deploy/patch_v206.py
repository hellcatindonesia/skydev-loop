#!/usr/bin/env python3
"""Patch v205 -> v206: infinity loading masuk rumah.

Akar terbukti: patch v205 menyisipkan komentar di tengah ekspresi
_house_response, sehingga f4 HouseOwnerName, f5 Name, f6 HouseType,
f7 SlotId tertelan komentar Python. Wire yang terkirim hanya
f1/f2/f3 + f8 walls + f9 rooms + f12 locked; client membangun
HomeModel type=0 slot=0, loader interior tidak pernah selesai,
client diam sesudah get_home_response (log visit layout_len56,
tutup 22 detik kemudian frame terakhir house/get_home_response).
Log server tetap mencetak type2756/slot25 dari state akun.
Patch memulihkan f4-f7 persis v204, syarat editing-online v205
dipertahankan, komentar di baris sendiri. Layout/slot tidak diubah.
"""
import sys, re as _re
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:120],n,wajib)
    s=s.replace(old,new)
rep("SERVER_VERSION=205","SERVER_VERSION=206")
s=s.replace("pkxd-server-v205","pkxd-server-v206")
s=_re.sub(r"PK XD server v\d+ BESAR","PK XD server v206 BESAR",s,count=1)
rep('''            _out=pb_bool(1,True)+pb_str(2,"")+pb_bool(3,bool(_oh.get("editing")) and session_by_uid(oacc.get("userId")) is not None)  # v205 editing basi offline+pb_str(4,_nick)+pb_str(5,_nick)+pb_int(6,f_int(_hf,1,HOUSE_TYPE))+pb_int(7,_slot_of(oacc.get("userId") or LAST_UID[0]))''',
'''            # v206 f4-f7 WAJIB terkirim (v205 tertelan komentar:
            # client terima HouseType=0 SlotId=0 -> infinity loading)
            _out=pb_bool(1,True)+pb_str(2,"")+pb_bool(3,bool(_oh.get("editing")) and session_by_uid(oacc.get("userId")) is not None)+pb_str(4,_nick)+pb_str(5,_nick)+pb_int(6,f_int(_hf,1,HOUSE_TYPE))+pb_int(7,_slot_of(oacc.get("userId") or LAST_UID[0]))''')
s=s.replace('log_block("house-v205","visit layout_kosong_nonstarter=','log_block("house-v206","visit layout_kosong_nonstarter=')
open(path,"w",encoding="utf-8").write(s)
print("patch v206 OK")
