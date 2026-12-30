#!/usr/bin/env python3
# DIAG ECS FurnitureProp snapshot server asli (read-only).
import asyncio, json, os, time
import lookup_uuid as L
import gift_diag as G

def varint(v):
    out=bytearray()
    while True:
        b=v&0x7f; v>>=7
        if v: out.append(b|0x80)
        else: out.append(b); return bytes(out)
def fld(n,v): return bytes([n<<3])+varint(v)

async def main():
    email=os.getenv("DB_EMAIL",""); password=os.getenv("DB_PASSWORD","")
    device=os.getenv("DB_DEVICE_ID","") or "probe-ecs-001"
    L.apply_panel_versions()
    async with L.AsyncSession(impersonate="chrome110", verify=False) as s:
        jwt, alloc = await L.login_and_allocate(email,password,device,s)
    if not alloc:
        print("HASIL login gagal"); return 1
    host,port=L.find_host_port(alloc); print("alokasi",host,port)
    sock,pid=L.tcp_connect(host,port); print("pid",pid)
    sock.sendall(L.build_login_frame(jwt))
    fr=G.FrameReader(sock)
    got,closed=fr.read_until(lambda f:G._is_tbugv(f) or G._is_joinedroom(f),3)
    print("login window", bool(got), closed)
    time.sleep(1)
    sock.sendall(L.build_room_event_varint("Analytics/deviceId",device.encode()))
    # snapshot: f1 eid=1, f2 archetype=1
    payload=fld(1,1)+fld(2,1)
    print("kirim ecs snapshot",payload.hex())
    sock.sendall(L.build_room_event_varint("ecs",payload))
    if os.getenv("DB_SPAWN_ITEM"):
        item=int(os.environ["DB_SPAWN_ITEM"])
        spawn=fld(1,item)+fld(2,1000)+fld(3,2000)+fld(4,3000)+fld(5,0)+fld(6,0)+fld(8,1)+bytes([(9<<3)|2])+varint(len(b"home-store-1_93_0"))+b"home-store-1_93_0"
        cmd=fld(2,777)+fld(3,1)+bytes([(4<<3)|2])+varint(len(spawn))+spawn
        print("kirim ecs spawn item",item,cmd.hex())
        sock.sendall(L.build_room_event_varint("ecs",cmd))
    end=time.time()+15; seen=[]
    while time.time()<end:
        for f in fr.drain(0.5):
            name,d=G.decode_room_event(f)
            if name=="ecs" and d:
                print("ECS_FRAME len",len(d),"hex",d.hex(),flush=True)
                seen.append(d.hex())
    print("HASIL ecs_frames",len(seen))
    print("ECS_JSON:"+json.dumps(seen))
    sock.close(); return 0
if __name__=="__main__":
    raise SystemExit(asyncio.run(main()))
