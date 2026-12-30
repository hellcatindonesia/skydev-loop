#!/usr/bin/env python3
# Probe gain gym Brotchy ASLI tahap 2: beli kapsul robot starter 1
# (12.500 koin), incubate, accelerate hatch gems, open pod,
# petGym trainable needs eid4, train need, status, complete.
import asyncio, json, os, struct, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lookup_uuid as L
import gift_diag as G
from petgym_diag import build_pet_page_request, _raw_fields, _str_field, extract_pets_from_event
from buyoffer_diag import build_buyoffer_payload
from brotchy_gain_probe import dec

def pb_int(f,v): return bytes([(f<<3)|0])+L.varint(v)
def pb_str(f,s):
    b=s.encode(); return bytes([(f<<3)|2])+L.varint(len(b))+b

async def main():
    email=os.environ.get("DB_EMAIL","").strip()
    password=os.environ.get("DB_PASSWORD","")
    L.VERSION,L.GAME_PROTOCOL="1.95.4","1.95.0"
    L.HEADERS_BASE={**L.HEADERS_BASE,"X-Protocol-Version":"1.95.0"}
    async with L.AsyncSession(impersonate="chrome110",verify=False) as session:
        jwt,alloc=await L.login_and_allocate(email,password,"brotchy-gain-probe",session)
        assert alloc,"login gagal"
        host,port=L.find_host_port(alloc)
        sock,pid=L.tcp_connect(host,port)
        sock.sendall(L.build_login_frame(jwt))
        fr=G.FrameReader(sock)
        fr.read_until(lambda f:G._is_tbugv(f) or G._is_joinedroom(f),3)
        time.sleep(1)
        sock.sendall(L.build_room_event_varint("Analytics/deviceId",b"brotchy-gain-probe"))
        seen=[]
        def drain(sec,label):
            end=time.time()+sec
            while time.time()<end:
                for f in fr.drain(0.5):
                    n,d=G.decode_room_event(f)
                    if n and d:
                        seen.append((n,d))
                        print(f"[{label}] {n} len={len(d)}")
                        print(" decode:",json.dumps(dec(d))[:3500]); sys.stdout.flush()
        def send(name,payload,label,sec=6):
            print(f"C->S {label} {name} {payload.hex()}")
            sock.sendall(L.build_room_event_varint(name,payload))
            drain(sec,label)
        send("pet",build_pet_page_request(),"page-awal",5)
        send("buy",build_buyoffer_payload("pet_shop_robt_starter_1",4,"pet-shop","brotchy_pet_shop"),"buy-robot",8)
        pet_id=None
        for n,d in seen:
            if n=="d":
                for fno,wt,v in _raw_fields(d):
                    if fno==11 and wt==2:
                        for f2,w2,v2 in _raw_fields(bytes(v)):
                            if f2==3 and w2==2: pet_id=bytes(v2).decode()
        print("PET_ID_KAPSUL",pet_id)
        assert pet_id,"tidak ada petId kapsul dari buy"
        send("pet",pb_int(1,9)+pb_str(2,pet_id),"incubate",6)
        send("pet",pb_int(1,8)+pb_str(2,pet_id)+pb_int(3,0),"accelerate-hatch-gems",8)
        send("pet",pb_int(1,7)+pb_str(2,pet_id),"openpod",8)
        send("pet",pb_int(1,4)+pb_str(2,pet_id),"activate",5)
        send("pet_brotchy",pb_int(1,0)+pb_str(2,"")+pb_str(3,pet_id),"probabilities",6)
        send("petGym",pb_int(1,4)+pb_str(2,pet_id),"trainable-needs",8)
        # activity id pertama dari respons needs
        act=None
        for n,d in seen:
            if n=="petGym":
                for fno,wt,v in _raw_fields(d):
                    if fno==3 and wt==2:
                        for f2,w2,v2 in _raw_fields(bytes(v)):
                            if f2==1 and w2==2:
                                try: act=bytes(v2).decode()
                                except Exception: pass
        print("ACTIVITY_ID",act)
        if act:
            send("petGym",pb_str(2,pet_id)+pb_str(3,act),"train-need",8)
            send("petGym",bytes.fromhex("0801"),"status-training",6)
            send("petGym",bytes.fromhex("0802")+pb_str(3,pet_id),"accel-ads",6)
            send("petGym",bytes.fromhex("0801"),"status-2",6)
            send("petGym",bytes.fromhex("0803")+pb_str(2,pet_id),"complete",8)
        sock.close()
    print("PROBE2_SELESAI")
asyncio.run(main())
