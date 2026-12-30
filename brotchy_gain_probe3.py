#!/usr/bin/env python3
# Probe gain Brotchy tahap 3: selesaikan training pet biasa yang
# masih aktif (accelerate gems + complete), lalu train need Brotchy
# a6066020, baca TrainingData, accelerate, complete.
import asyncio, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lookup_uuid as L
import gift_diag as G
from petgym_diag import _raw_fields, _str_field

def dec(data, depth=0):
    import struct
    out=[]
    for fno,wt,v in _raw_fields(data):
        if wt==0: out.append([fno, v-(1<<64) if v>=(1<<63) else v])
        elif wt in (1,5): out.append([fno, v])
        elif wt==2:
            item=[fno,"bytes",len(v)]
            try:
                s=v.decode()
                if s and all(32<=ord(c)<127 for c in s): item.append(s)
            except Exception: pass
            if depth<3 and len(v)>1:
                sub=dec(v,depth+1)
                if sub: item.append(sub)
            out.append(item)
    return out

BROTCHY="a6066020-3412-4751-88fb-ae94228fdecd"
NORMAL="8718234f-0fbd-466f-a861-98006574c311"
def pb_int(f,v): return bytes([(f<<3)|0])+L.varint(v)
def pb_str(f,s):
    b=s.encode(); return bytes([(f<<3)|2])+L.varint(len(b))+b

async def main():
    email=os.environ.get("DB_EMAIL","").strip(); password=os.environ.get("DB_PASSWORD","")
    L.VERSION,L.GAME_PROTOCOL="1.95.4","1.95.0"
    L.HEADERS_BASE={**L.HEADERS_BASE,"X-Protocol-Version":"1.95.0"}
    async with L.AsyncSession(impersonate="chrome110",verify=False) as session:
        jwt,alloc=await L.login_and_allocate(email,password,"brotchy-gain-probe",session)
        assert alloc
        host,port=L.find_host_port(alloc)
        sock,pid=L.tcp_connect(host,port)
        sock.sendall(L.build_login_frame(jwt))
        fr=G.FrameReader(sock)
        fr.read_until(lambda f:G._is_tbugv(f) or G._is_joinedroom(f),3)
        time.sleep(1)
        sock.sendall(L.build_room_event_varint("Analytics/deviceId",b"brotchy-gain-probe"))
        def drain(sec,label):
            end=time.time()+sec
            while time.time()<end:
                for f in fr.drain(0.5):
                    n,d=G.decode_room_event(f)
                    if n in ("petGym","pet_brotchy") and d:
                        print(f"[{label}] {n} len={len(d)} hex={d.hex()}")
                        print(" decode:",json.dumps(dec(d))[:4000]); sys.stdout.flush()
        def send(name,payload,label,sec=6):
            print(f"C->S {label} {name} {payload.hex()}")
            sock.sendall(L.build_room_event_varint(name,payload)); drain(sec,label)
        send("petGym",bytes.fromhex("0801"),"status-awal")
        # percepat gems training pet biasa sampai habis (harga turun)
        for i in range(4):
            send("petGym",bytes.fromhex("0802")+pb_int(2,1)+pb_str(3,NORMAL),f"accel-gems-normal-{i}")
        send("petGym",bytes.fromhex("0801"),"status-normal-akhir")
        send("petGym",bytes.fromhex("0803")+pb_str(2,NORMAL),"complete-normal",8)
        send("petGym",pb_int(1,4)+pb_str(2,BROTCHY),"trainable-needs",8)
        send("petGym",pb_str(2,BROTCHY)+pb_str(3,"d3dc3e6e-00d0-4a92-a0ac-29c0b36dbb25"),"train-need-brotchy",8)
        send("petGym",bytes.fromhex("0801"),"status-brotchy")
        send("petGym",bytes.fromhex("0802")+pb_str(3,BROTCHY),"accel-ads-brotchy")
        send("petGym",bytes.fromhex("0801"),"status-brotchy-2")
        send("petGym",bytes.fromhex("0803")+pb_str(2,BROTCHY),"complete-brotchy",8)
        send("pet_brotchy",pb_int(1,0)+pb_str(3,BROTCHY),"probabilities-akhir",6)
        sock.close()
    print("PROBE3_SELESAI")
asyncio.run(main())
