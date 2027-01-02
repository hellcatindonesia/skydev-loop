#!/usr/bin/env python3
# Probe server ASLI: alur apply furniture ECS (spawn->edit->transform).
# Kredensial dari secret PROBE_CREDS_V312 (email:password), tidak di-print.
import asyncio, json, os, struct, time
import lookup_uuid as L
import gift_diag as G

def varint(v):
    v&= (1<<64)-1; out=bytearray()
    while True:
        b=v&0x7f; v>>=7
        if v: out.append(b|0x80)
        else: out.append(b); return bytes(out)
def fld(n,v): return varint(n<<3)+varint(v)
def msg(n,b): return varint((n<<3)|2)+varint(len(b))+b
def sgn(v): return varint(v & ((1<<64)-1))

T0=time.time()
def stamp(): return "%.3f"%(time.time()-T0)

async def main():
    creds=os.getenv("PROBE_CREDS_V312","")
    email,_,password=creds.partition(":")
    device="probe-ecs-apply-312"
    L.apply_panel_versions()
    async with L.AsyncSession(impersonate="chrome110", verify=False) as s:
        jwt, alloc = await L.login_and_allocate(email,password,device,s)
    if not alloc:
        print("HASIL login gagal"); return 1
    host,port=L.find_host_port(alloc); print("alokasi",host,port,flush=True)
    sock,pid=L.tcp_connect(host,port); print("pid",pid,flush=True)
    sock.sendall(L.build_login_frame(jwt))
    fr=G.FrameReader(sock)
    got,closed=fr.read_until(lambda f:G._is_tbugv(f) or G._is_joinedroom(f),5)
    print("login window",bool(got),closed,flush=True)
    time.sleep(1)
    sock.sendall(L.build_room_event_varint("Analytics/deviceId",device.encode()))

    entity=[0]
    def drain(label,secs):
        end=time.time()+secs
        while time.time()<end:
            for f in fr.drain(0.3):
                name,d=G.decode_room_event(f)
                if name=="ecs" and d:
                    print("ECS[%s] t=%s len=%d hex=%s"%(label,stamp(),len(d),d.hex()),flush=True)
                    # result: f1=1 f6 fixed32 entity
                    try:
                        fields=G._raw_fields(d)
                        f1=[v for n,w,v in fields if n==1 and w==0]
                        f6=[v for n,w,v in fields if n==6]
                        if f1==[1] and f6:
                            raw=f6[0]
                            if isinstance(raw,(bytes,bytearray)) and len(raw)==4:
                                entity[0]=struct.unpack("<I",bytes(raw))[0]
                            elif isinstance(raw,int):
                                entity[0]=raw
                            print("ENTITY",entity[0],flush=True)
                    except Exception as e:
                        print("parse result err",repr(e),flush=True)
    def send(label,payload,wait=2.0):
        print("SEND[%s] t=%s hex=%s"%(label,stamp(),payload.hex()),flush=True)
        sock.sendall(L.build_room_event_varint("ecs",payload))
        drain(label,wait)

    drain("login",2)
    send("snapshot1",fld(1,1)+fld(2,1),3)
    # spawn item 6221 purchase=1 store home-store-1_93_0, pos mm
    inner=(fld(1,10531)+fld(2,194909)+fld(3,67581)+fld(4,610020)
           +fld(5,43517)+fld(6,0)+fld(8,0)+msg(9,b"home-store-1_93_0"))
    send("spawn",fld(2,1)+fld(3,1)+msg(4,msg(1,inner)),3)
    if not entity[0]:
        print("HASIL spawn tanpa entity"); sock.close(); return 1
    eid=entity[0]
    def setcomp(req,field,payload):
        body=bytes([0x0d])+struct.pack("<I",eid)+msg(field,payload)
        return fld(2,req)+fld(3,1)+msg(6,body)
    send("editSpawning",setcomp(2,5,fld(1,3)+fld(2,1)),1.5)
    send("editPose",setcomp(3,6,fld(1,15000)+fld(2,30000)+fld(3,43517)),1.5)
    send("editPose2",setcomp(4,6,fld(1,12000)+fld(2,8202)+fld(3,43517)),1.5)
    # transform final = apply (pos mm mentah seperti client)
    tf=fld(1,194909)+fld(2,67581)+fld(3,610020)+fld(4,43517)
    send("transformApply",setcomp(5,4,tf),3)
    send("snapshot2",fld(1,1)+fld(2,1),3)
    send("editMoving",setcomp(6,5,fld(1,2)+fld(2,1)),1.5)
    send("editPose3",setcomp(9,6,fld(1,12000)+fld(2,8202)+fld(3,43517)),1.5)
    send("transformApply2",setcomp(7,4,tf),3)
    send("editNone",setcomp(10,5,fld(1,0)+fld(2,1)),1.5)
    send("snapshot3",fld(1,1)+fld(2,1),3)
    # despawn: f5 msg{ f1 fixed32 entity }
    send("despawn",fld(2,8)+fld(3,1)+msg(5,bytes([0x0d])+struct.pack("<I",eid)),2)
    print("HASIL probe selesai entity",eid)
    sock.close(); return 0
if __name__=="__main__":
    raise SystemExit(asyncio.run(main()))
