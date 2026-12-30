#!/usr/bin/env python3
# Probe gain gym ASLI: train pet biasa, baca TrainingData lengkap
# (f8 MilestoneCount f11 ExperiencePerMilestone f13 Projected
#  f15 FinalExperience), accelerate iklan 3x, complete.
import asyncio, json, os, struct, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lookup_uuid as L
import gift_diag as G
from petgym_diag import build_pet_page_request, _raw_fields, _str_field

def dec(data, depth=0):
    out=[]
    for fno,wt,v in _raw_fields(data):
        if wt==0:
            sv=v-(1<<64) if v>=(1<<63) else v
            out.append([fno,sv])
        elif wt==5: out.append([fno,struct.unpack("<f",v)[0]])
        elif wt==1: out.append([fno,struct.unpack("<d",v)[0]])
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
        def wait(name,timeout=20):
            end=time.time()+timeout
            while time.time()<end:
                for f in fr.drain(0.5):
                    n,d=G.decode_room_event(f)
                    if n==name and d:
                        print(f"[{name}] len={len(d)} hex={d.hex()}")
                        print(" decode:",json.dumps(dec(d))[:4000]); sys.stdout.flush()
                        return d
            print(f"[!] timeout {name}"); return None
        def send(name,payload):
            print(f"C->S {name} {payload.hex()}")
            sock.sendall(L.build_room_event_varint(name,payload))
        # list pets
        send("pet",build_pet_page_request())
        pets=[]
        end=time.time()+8
        while time.time()<end and not pets:
            for f in fr.drain(0.5):
                n,d=G.decode_room_event(f)
                if n=="pet" and d:
                    for fno,wt,v in _raw_fields(d):
                        if fno==3 and wt==2:
                            for f2,w2,v2 in _raw_fields(bytes(v)):
                                if f2==4 and w2==2:
                                    pet={}
                                    for f3,w3,v3 in _raw_fields(bytes(v2)):
                                        if w3==2:
                                            try: pet[f3]=bytes(v3).decode()
                                            except Exception: pass
                                        elif w3==0:
                                            pet[f3]=v3-(1<<64) if v3>=(1<<63) else v3
                                    pets.append(pet)
        for p in pets:
            print("PET id=%s type=%s stage=%s xp=%s level=%s brotchy=%s"%(
                p.get(3),p.get(12),p.get(6),p.get(13),p.get(22),p.get(21)))
        target=None
        for p in pets:
            if p.get(6)==7: target=p; break
        if not target:
            for p in pets:
                if p.get(6) in (2,3): target=p; break
        assert target,"tidak ada pet trainable"
        pet_id=target[3]
        print("TARGET",pet_id,"type",target.get(12),"stage",target.get(6),"xp",target.get(13))
        send("petGym",bytes.fromhex("0801")); wait("petGym")
        send("petGym",_str_field(2,pet_id)); wait("petGym")  # TrainPet eid0
        send("petGym",bytes.fromhex("0801")); wait("petGym")  # status
        for i in range(3):
            send("petGym",bytes.fromhex("0802")+_str_field(3,pet_id))  # accel ads
            wait("petGym"); time.sleep(1)
        send("petGym",bytes.fromhex("0803")+_str_field(2,pet_id))  # complete
        wait("petGym")
        sock.close()
    print("PROBE_SELESAI")
asyncio.run(main())
