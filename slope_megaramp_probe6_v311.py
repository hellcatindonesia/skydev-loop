#!/usr/bin/env python3
import asyncio, os, time
import lookup_uuid as L
import gift_diag as G
def varint(v):
    v&=(1<<64)-1; out=bytearray()
    while True:
        b=v&0x7f; v>>=7
        if v: out.append(b|0x80)
        else: out.append(b); return bytes(out)
def fld(n,v): return varint(n<<3)+varint(v)
def msg(n,b): return varint((n<<3)|2)+varint(len(b))+b
def s(n,x): return msg(n,x.encode())
T0=time.time()
def stamp(): return "%.3f"%(time.time()-T0)
async def main():
    creds=os.getenv("PROBE_CREDS_V311","")
    email,_,password=creds.partition(":")
    device="probe-slope-311f"
    L.apply_panel_versions()
    async with L.AsyncSession(impersonate="chrome110", verify=False) as sess:
        jwt, alloc = await L.login_and_allocate(email,password,device,sess)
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
    def drain(label,secs):
        end=time.time()+secs
        while time.time()<end:
            for f in fr.drain(0.3):
                name,d=G.decode_room_event(f)
                if name and any(k in name.lower() for k in ("generic","wa","slope")):
                    print("EV[%s] t=%s name=%s len=%d hex=%s"%(label,stamp(),name,len(d or b""),(d or b"").hex()),flush=True)
    def send(label,payload,wait=2.5):
        print("SEND t=%s %s hex=%s"%(stamp(),label,payload.hex()),flush=True)
        sock.sendall(L.build_room_event_varint("genericGameReward",payload))
        drain(label,wait)
    drain("login",2)
    for gid,score in (("ramp",100),("megaRamp",100),("MegaRamp",100),("minigame_ramp",100),("minigame-ramp",100),("slope_game",100)):
        send("init-%s-%d"%(gid,score),fld(1,0)+s(2,gid),1.5)
        time.sleep(12)
        send("end-%s-%d"%(gid,score),fld(1,1)+s(2,gid)+fld(3,score),3)
    print("HASIL probe3 selesai")
    sock.close(); return 0
if __name__=="__main__":
    raise SystemExit(asyncio.run(main()))
