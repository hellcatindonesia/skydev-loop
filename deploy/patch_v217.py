#!/usr/bin/env python3
"""Patch v216 -> v217: HouseResponse persis wire server asli.

Probe asli dua bot 2026-12-31 run 52898024880 (visit B->A dan
kontrol A->A byte-identik len886 sha8 becbccb0):
urutan field wire [1,4,5,6,7,8,9,9,9,11x19]
- f1=1, f2 ABSEN, f3 ABSEN (tidak editing)
- f4=userId pemilik DAN f5=userId pemilik (bukan nickname#kode)
- f6=type, f7=var i pemilik (slot global)
- f8/f9/f10/f11 hanya yang tak kosong
- f12 ABSEN (tidak terkunci), f13 ABSEN (sky absen di layout)
GetAll asli: f1=1 f2 ABSEN f3 layouts; eid3 owner lain dibalas
ke PEMILIK, requester diam.
v216 beda: f2='' f3=0 f5=nickname f12=0 f13 Sky ItemId=0 hadir.
Client pengunjung error generik sesudah respons itu (log
10:51). v217 menyamakan wire persis asli (proto3: default
dihilangkan; f3/f12 hanya bila true, f13 hanya sky terpasang).
"""
import sys, re as _re
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:120],n,wajib)
    s=s.replace(old,new)
rep("SERVER_VERSION=216","SERVER_VERSION=217")
s=s.replace("pkxd-server-v216","pkxd-server-v217")
s=_re.sub(r"PK XD server v\d+ BESAR","PK XD server v217 BESAR",s,count=1)

# 1) _house_response persis wire asli probe 52898024880.
rep('''            _out=pb_bool(1,True)+pb_str(2,"")+pb_bool(3,bool(_oh.get("editing")) and session_by_uid(oacc.get("userId")) is not None)+pb_str(4,str(oacc.get("userId") or ""))+pb_str(5,_nick)+pb_int(6,f_int(_hf,1,HOUSE_TYPE))+pb_int(7,_slot_of(oacc.get("userId") or LAST_UID[0]))''',
    '''            # v217 wire ASLI probe 52898024880: f1=1, f2/f3
            # ABSEN (proto3 default), f4=f5=userId pemilik
            # (f5 BUKAN nickname; v<=216 nickname -> client
            # pengunjung error generik sesudah respons).
            _out=pb_bool(1,True)
            if bool(_oh.get("editing")) and session_by_uid(oacc.get("userId")) is not None:
                _out+=pb_bool(3,True)
            _out+=pb_str(4,str(oacc.get("userId") or ""))+pb_str(5,str(oacc.get("userId") or ""))+pb_int(6,f_int(_hf,1,HOUSE_TYPE))+pb_int(7,_slot_of(oacc.get("userId") or LAST_UID[0]))''')
rep('''            _out+=pb_bool(12,_locked_for(oacc,LAST_UID[0]))''',
    '''            if _locked_for(oacc,LAST_UID[0]): _out+=pb_bool(12,True)  # v217 f12 absen bila tidak terkunci (asli)''')
rep('''            _sky=_hf.get(6,[None])[0]
            if isinstance(_sky,(bytes,bytearray)) and _sky:
                _out+=pb_msg(13,bytes(_sky))
            else:
                _out+=pb_msg(13,pb_int(1,int(_oh.get("sky",0) or 0)))''',
    '''            _sky=_hf.get(6,[None])[0]
            if isinstance(_sky,(bytes,bytearray)) and _sky and f_int(parse_pb(bytes(_sky)),1,0):
                _out+=pb_msg(13,bytes(_sky))
            elif int(_oh.get("sky",0) or 0):
                _out+=pb_msg(13,pb_int(1,int(_oh.get("sky",0) or 0)))
            # v217 sky absen/0 -> f13 ABSEN persis asli (probe:
            # layout tanpa sky, respons tanpa f13; v210-v216
            # mengirim Sky ItemId=0 eksplisit).''')

# 2) GetAll: f2 absen sukses; owner lain -> respons ke pemilik,
#    requester diam (asli). Gagal tetap f1=0+f2 pesan.
rep('''            _oh=dict(_oacc.get("house") or {}); _out=pb_bool(1,True)+pb_str(2,"")''',
    '''            _oh=dict(_oacc.get("house") or {}); _out=pb_bool(1,True)  # v217 f2 absen persis asli''')
rep('''            diag208("house","getall owner=%s respons len=%d ringkas=%s hex=%s"%(
                str(_oacc.get("userId"))[:8],len(_out),v57_pb_summary(_out),_v208_hex(_out)))
            return rn,_out''',
    '''            diag208("house","getall owner=%s respons len=%d ringkas=%s hex=%s"%(
                str(_oacc.get("userId"))[:8],len(_out),v57_pb_summary(_out),_v208_hex(_out)))
            if _owner and _owner!=str(LAST_UID[0]):
                # v217 ASLI probe: eid3 owner lain dibalas ke
                # PEMILIK, requester diam 8 dtk dua arah.
                _osess=session_by_uid(_oacc.get("userId"))
                if _osess and _osess.get("send"):
                    try: _osess["send"](frame(event(8,rn,_out)))
                    except Exception: pass
                log_block("house-v217","getall owner lain -> respons ke pemilik, requester diam (asli)")
                return False
            return rn,_out''')

# 3) Ack house sukses tanpa f2 kosong (proto3 default).
s=s.replace('return [(rn,pb_bool(1,True)+pb_str(2,""))]+house_broadcasts(current_account())',
            'return [(rn,pb_bool(1,True))]+house_broadcasts(current_account())  # v217 f2 absen')
rep('''            return rn,pb_bool(1,True)+pb_str(2,"")
        if eid==7:''',
    '''            return rn,pb_bool(1,True)  # v217 f2 absen
        if eid==7:''')

open(path,"w",encoding="utf-8").write(s)
print("patch v217 OK")
