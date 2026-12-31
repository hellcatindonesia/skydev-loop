#!/usr/bin/env python3
"""Patch v213 -> v214: frame pendamping registrasi rumah pemilik saat visit.

Bukti log v213 sesi 10:17 WIB + audit kode/dump:
- Layout visit identik getall sendiri (1313 len262 rooms13),
  respons visit f1-f13 lengkap; f4 userId/nickname dan f13
  sky sudah tereliminasi, template kosong bukan penyebab
  (pemilik masuk rumah sendiri jalan dengan template kosong).
- Masuk rumah sendiri TIDAK memakai eid0: client memakai
  cache getall login + var s/i/h/ht lokal.
- Visit adalah satu-satunya jalur rumah TANPA frame
  pendamping; ensure_spawn hasil=False (spawn_known) sehingga
  var pemilik i/s/ht/k/m/h tidak dikirim ulang saat visit.
  Registrasi BufferedExternalHouseView/_housesByOwner di
  client pengunjung tidak dijamin segar saat callback
  get_home_response memuat interior -> error sebelum tahap
  house_template/npc (pengunjung tidak pernah mengirimnya).

v214 satu variabel: tepat sebelum get_home_response visit,
kirim ulang var pemilik i/s/ht/k/m/h (pid pemilik, urutan
spawn capture) ke pengunjung saja. Respons f4/f5/f13/slot/
layout tidak diubah.
"""
import sys, re as _re
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:120],n,wajib)
    s=s.replace(old,new)
rep("SERVER_VERSION=213","SERVER_VERSION=214")
s=s.replace("pkxd-server-v213","pkxd-server-v214")
s=_re.sub(r"PK XD server v\d+ BESAR","PK XD server v214 BESAR",s,count=1)

anchor='''                    _resync,("pid=%s slot=%s joined=%s world_spawned=%s"%(_osess.get("pid"),_osess.get("slot"),bool(_osess.get("joined")),bool(_osess.get("world_spawned")))) if _osess else "OFFLINE/tidak ada sesi"))'''
assert s.count(anchor)==1, s.count(anchor)
pendamping=anchor+'''
                # v214 FRAME PENDAMPING visit (log v213 10:17 +
                # audit dump): layout/respons visit lengkap dan
                # identik getall, tetapi visit satu-satunya
                # jalur rumah tanpa frame pendamping dan
                # ensure_spawn=False (spawn_known) -> var
                # pemilik tidak disegarkan saat callback
                # get_home_response memuat interior. Kirim
                # ulang i/s/ht/k/m/h pid pemilik ke pengunjung
                # saja sebelum respons; f4/f5/f13/slot/layout
                # tidak diubah (satu variabel).
                _pendamping=0
                try:
                    with _sess_lock: _vsess=dict(SESSIONS.get(ctx_pid()) or {})
                    _vsend=_vsess.get("send"); _opid=int((_osess or {}).get("pid") or 0)
                    if _vsend and _opid:
                        for _k214,_v214 in (("i",("byte",_slot_of(_oacc.get("userId")))),("s",_hd),("ht",max(0,int(_oh2.get("template",0) or 0))),("k",str(_oacc.get("userId") or "")),("m",_oacc.get("nickname") or ""),("h",bool(_oh2.get("editing",False)))):
                            _kb214=_k214.encode()
                            _vsend(frame(event(8,"tbulv",struct.pack(">i",_opid)+struct.pack(">i",len(_kb214))+_kb214+typed(_v214))))
                            _pendamping+=1
                except Exception as _e214:
                    log_block("house-v214","pendamping visit GAGAL %r"%(_e214,))
                log_block("house-v214","visit pendamping var pemilik i/s/ht/k/m/h terkirim=%d ke pengunjung pid=%s owner_pid=%s slot=%s"%(_pendamping,ctx_pid(),(_osess or {}).get("pid"),_slot_of(_oacc.get("userId"))))'''
s=s.replace(anchor,pendamping)
open(path,"w",encoding="utf-8").write(s)
print("patch v214 OK")
