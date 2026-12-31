#!/usr/bin/env python3
"""Patch v218 -> v219: masuk rumah error lagi (bukan kick v218).

Bukti log VPS sesi 11:24-11:25 WIB (run analisis 52901271561):
- TIDAK ada blok house-v218 sama sekali: kick edit_home_response
  tidak pernah terkirim sesi itu. Frame house hanya eid3 getall x2
  dan eid0 visit x1. Jadi v218 bukan penyebab regresi.
- Rumah SkyDev sekarang type=2756 (Admin Island), rawHex_len=806
  (salinan template starter dilabeli 2756), tetapi house_data()
  membuangnya (_is_copied_starter) -> houseData_len=3 type-only.
  Visit Wannabe menerima get_home_response len83 hanya
  f1/f4/f5/f6=2756/f7=25, tanpa walls/rooms/furniture, lalu
  client diam dan tutup sendiri 8 dtk, nol error server.
- v217 berhasil masuk rumah berlayout ASLI (1313 rooms13).
  Type-only len3 belum pernah berhasil dimasuki pengunjung;
  semua kegagalan v207-v216 rumah 2756 type-only confounded
  f5 nickname, sekarang f5 sudah benar dan tetap error ->
  type-only adalah variabel rusak yang tersisa: client
  pengunjung tidak punya walls/rooms untuk membangun interior.

v219 satu variabel: _house_response bila layout aktif type-only
non-starter, pakai layout penuh tersimpan (rawHex/layouts[type],
806 salinan starter dilabeli tipe aktif); bila tidak ada, template
starter dilabeli tipe aktif. Var s/getall/kick/f4/f5/slot tidak
diubah. Log house-v219 mencatat sumber layout respons.
"""
import sys, re as _re
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:120],n,wajib)
    s=s.replace(old,new)
rep("SERVER_VERSION=218","SERVER_VERSION=219")
s=s.replace("pkxd-server-v218","pkxd-server-v219")
s=_re.sub(r"PK XD server v\d+ BESAR","PK XD server v219 BESAR",s,count=1)

rep('''        def _house_response(oacc):
            _oh=dict(oacc.get("house") or {}); _hf=parse_pb(house_data(oacc))''',
    '''        def _house_response(oacc):
            _oh=dict(oacc.get("house") or {}); _hd219=house_data(oacc); _hf=parse_pb(_hd219)
            _ht219=int(_oh.get("type",HOUSE_TYPE) or HOUSE_TYPE)
            if len(_hd219)<=3 and _ht219!=HOUSE_TYPE:
                # v219: type-only len3 membuat client pengunjung
                # error (log 31-12 11:25 WIB type2756 len83 tanpa
                # walls/rooms). Pakai layout penuh tersimpan
                # dilabeli tipe aktif; tanpa itu template starter
                # dilabeli tipe aktif agar interior bisa dibangun.
                _cand219=None; _src219="starter-relabel"
                for _hex219 in (str(_oh.get("rawHex") or ""),
                                str((_oh.get("layouts") or {}).get(str(_ht219)) or "")):
                    try:
                        _raw219=bytes.fromhex(_hex219)
                        if _valid_house_data(_raw219):
                            _cand219=_house_relabel(_raw219,_ht219); _src219="tersimpan"; break
                    except Exception: pass
                if _cand219 is None:
                    _cand219=_house_relabel(STARTER_HOUSE_DATA,_ht219)
                _hf=parse_pb(_cand219)
                log_block("house-v219","respons layout type-only diganti penuh type=%d sumber=%s len=%d walls=%d rooms=%d int=%d"%(
                    _ht219,_src219,len(_cand219),len(_hf.get(2,[])),len(_hf.get(3,[])),len(_hf.get(5,[]))))''')

open(path,"w",encoding="utf-8").write(s)
print("patch v219 OK")
