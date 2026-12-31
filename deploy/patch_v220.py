#!/usr/bin/env python3
"""Patch v219 -> v220: audit semua tipe rumah visit (permintaan Bartes).

Audit katalog 31-12: 69 tipe rumah kandidat (offer rumah katalog +
pohon houses + template + starter) x 3 keadaan layout (baru kosong,
salinan starter, layout kaya rooms13) = 207 visit lewat handler asli.
V219 lolos 207/207 sisi server (f4=f5=userId, f6=tipe, walls/rooms
hadir), tetapi dua sisa rusak:
- Fallback type-only membawa 19 furniture starter ke interior rumah
  yang bagi pemilik kosong (tidak konsisten, data salah).
- Syarat len<=3 rapuh: tipe ID besar / layout rooms tanpa walls
  lolos tanpa jaminan walls+rooms di respons visit.

V220: _house_response menjamin walls+rooms. Bila salah satu absen,
pakai walls/rooms layout tersimpan (atau starter) dilabeli tipe
aktif TANPA ext/int (interior kosong konsisten pemilik). Layout
kaya asli tidak diubah. Var s/getall/kick/f4/f5/slot tidak diubah.
Log house-v220.
"""
import sys, re as _re
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:120],n,wajib)
    s=s.replace(old,new)
rep("SERVER_VERSION=219","SERVER_VERSION=220")
s=s.replace("pkxd-server-v219","pkxd-server-v220")
s=_re.sub(r"PK XD server v\d+ BESAR","PK XD server v220 BESAR",s,count=1)

_old219='''            _ht219=int(_oh.get("type",HOUSE_TYPE) or HOUSE_TYPE)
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
                    _ht219,_src219,len(_cand219),len(_hf.get(2,[])),len(_hf.get(3,[])),len(_hf.get(5,[]))))'''
_new220='''            _ht219=int(_oh.get("type",HOUSE_TYPE) or HOUSE_TYPE)
            if not _hf.get(2) or not _hf.get(3):
                # v220 audit 69 tipe rumah: respons visit WAJIB
                # walls+rooms (type-only len3 error di pengunjung,
                # log 31-12 11:25 WIB). Fallback walls/rooms saja
                # tanpa furniture: interior kosong konsisten
                # pemilik (v219 membawa 19 furniture starter).
                _cand219=None; _src219="starter-kosong"
                for _hex219 in (str(_oh.get("rawHex") or ""),
                                str((_oh.get("layouts") or {}).get(str(_ht219)) or "")):
                    try:
                        _raw219=bytes.fromhex(_hex219)
                        _pf219=parse_pb(_raw219)
                        if _pf219.get(2) and _pf219.get(3):
                            _cand219=_pf219; _src219="tersimpan-kosong"; break
                    except Exception: pass
                if _cand219 is None: _cand219=parse_pb(STARTER_HOUSE_DATA)
                _keep220={2:_cand219.get(2,[]),3:_cand219.get(3,[])}
                if _hf.get(6): _keep220[6]=_hf.get(6)
                elif _cand219.get(6): _keep220[6]=_cand219.get(6)
                _hf=dict(_keep220); _hf[1]=[_ht219]
                log_block("house-v220","respons walls/rooms dijamin type=%d sumber=%s walls=%d rooms=%d ext=0 int=0"%(
                    _ht219,_src219,len(_hf.get(2,[])),len(_hf.get(3,[]))))'''
rep(_old219,_new220)

open(path,"w",encoding="utf-8").write(s)
print("patch v220 OK")
