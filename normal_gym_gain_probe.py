#!/usr/bin/env python3
# Probe gain gym pet BIASA asli: page pet (xp/level/stage),
# pilih pet stage2 xp<120, 3 sesi train -> accelerate gems ->
# complete, page sesudah tiap sesi. Bukti gain per sesi + level5.
import asyncio, json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import lookup_uuid as L
import gift_diag as G
from petgym_diag import build_pet_page_request, _raw_fields, _str_field
from brotchy_gain_probe import dec

def pb_int(f,v): return bytes([(f<<3)|0])+L.varint(v)
def pb_str(f,s):
    b=s.encode(); return bytes([(f<<3)|2])+L.varint(len(b))+b

def pets_from(data):
    out=[]
    for fno,wt,v in _raw_fields(data):
        if fno==4 and wt==2:
            pet={}
            for f2,w2,v2 in _raw_fields(bytes(v)):
                if w2==2:
                    try: pet[f2]=bytes(v2).decode()
                    except Exception: pet[f2]=bytes(v2).hex()
                else: pet[f2]=v2
            if pet.get(3): out.append(pet)
    return out

async def main():
    email=os.environ.get("DB_EMAIL","").strip(); password=os.environ.get("DB_PASSWORD","")
    L.VERSION,L.GAME_PROTOCOL="1.95.4","1.95.0"
    L.HEADERS_BASE={**L.HEADERS_BASE,"X-Protocol-Version":"1.95.0"}
    async with L.AsyncSession(impersonate="chrome110",verify=False) as session:
        jwt,alloc=await L.login_and_allocate(email,password,"normal-gym-gain-probe",session)
        assert alloc
        host,port=L.find_host_port(alloc)
        sock,pid=L.tcp_connect(host,port)
        sock.sendall(L.build_login_frame(jwt))
        fr=G.FrameReader(sock)
        fr.read_until(lambda f:G._is_tbugv(f) or G._is_joinedroom(f),3)
        time.sleep(1)
        sock.sendall(L.build_room_event_varint("Analytics/deviceId",b"normal-gym-gain-probe"))
        seen=[]
        def drain(sec,label):
            end=time.time()+sec
            while time.time()<end:
                for f in fr.drain(0.5):
                    n,d=G.decode_room_event(f)
                    if n in ("pet","petGym") and d:
                        seen.append((n,d))
                        print(f"[{label}] {n} len={len(d)} hex={d.hex()[:600]}")
                        print(" decode:",json.dumps(dec(d))[:2500]); sys.stdout.flush()
        def send(name,payload,label,sec=6):
            print(f"C->S {label} {name} {payload.hex()}")
            sock.sendall(L.build_room_event_varint(name,payload)); drain(sec,label)
        def page(label):
            seen.clear(); send("pet",build_pet_page_request(),label,6)
            pets=[]
            for n,d in seen:
                if n=="pet": pets+=pets_from(d)
            for p in pets:
                print("PET id=%s type=%s stage=%s xp=%s level=%s hatched=%s training=%s"%(
                    p.get(3),p.get(12),p.get(6),p.get(13,0),p.get(22),p.get(20),p.get(19)))
            return pets
        pets=page("page-awal")
        send("petGym",bytes.fromhex("0801"),"status-awal")
        target=None
        for p in pets:
            if p.get(6)==2 and int(p.get(13,0) or 0)<120:
                target=p; break
        assert target,"tidak ada pet stage2 xp<120"
        pet_id=target[3]
        print("TARGET",pet_id,"type",target.get(12),"stage",target.get(6),"xp",target.get(13,0),"level",target.get(22))
        for sesi in (1,2,3):
            send("petGym",pb_str(2,pet_id),f"train-sesi{sesi}",8)
            send("petGym",bytes.fromhex("0801"),f"status-sesi{sesi}")
            send("petGym",bytes.fromhex("0802")+pb_int(2,1)+pb_str(3,pet_id),f"accel-gems-sesi{sesi}",8)
            send("petGym",bytes.fromhex("0801"),f"status-sesudah-accel{sesi}")
            send("petGym",bytes.fromhex("0803")+pb_str(2,pet_id),f"complete-sesi{sesi}",8)
            pets=page(f"page-sesudah-sesi{sesi}")
            cur=[p for p in pets if p.get(3)==pet_id]
            print("HASIL_SESI",sesi,cur)
        sock.close()
    print("PROBE_NORMAL_GYM_SELESAI")
asyncio.run(main())
