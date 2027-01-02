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
    device="probe-slope-311b"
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
    seen=[]
    def drain(label,secs):
        end=time.time()+secs
        while time.time()<end:
            for f in fr.drain(0.3):
                name,d=G.decode_room_event(f)
                if name and any(k in name.lower() for k in ("slope","generic","ll","minigame","queued","wa")):
                    print("EV[%s] t=%s name=%s len=%d hex=%s"%(label,stamp(),name,len(d or b""),(d or b"").hex()),flush=True)
                    seen.append((name,d))
    def send(route,label,payload,wait=2.0):
        print("SEND t=%s route=%s %s hex=%s"%(stamp(),route,label,payload.hex()),flush=True)
        sock.sendall(L.build_room_event_varint(route,payload))
        drain(label,wait)
    drain("login",2)
    route=None
    for cand in ("slopeGame","SlopeGame","minigame/slopeGame","slope-minigame","queuedMinigame","slope_game"):
        before=len(seen)
        send(cand,"possible",fld(1,4),1.5)
        send(cand,"getstate",fld(1,3),1.5)
        if len(seen)>before:
            route=cand; break
    print("ROUTE slope responsif:",route,flush=True)
    for lobby in ("SlopeQueueLobby","SlopeMatchLobby","WatchGameLobby"):
        send("ll","ll-"+lobby,s(2,lobby),2)
    if route:
        send(route,"join",fld(1,0),3)
        drain("tunggu-lobby-match",75)
        send(route,"getstate2",fld(1,3),2)
        send(route,"finish",fld(1,2),3)
        drain("sesudah-finish",10)
        send(route,"quit",fld(1,1),2)
    # generic Init->End: bentuk reward + durasi minimum asli
    send("genericGameReward","init-slope",fld(1,0)+s(2,"slope"),2)
    time.sleep(3)
    send("genericGameReward","end-slope",fld(1,1)+s(2,"slope")+fld(3,100),3)
    send("genericGameReward","init-mega-ramp",fld(1,0)+s(2,"mega-ramp"),2)
    time.sleep(3)
    send("genericGameReward","end-mega-ramp",fld(1,1)+s(2,"mega-ramp")+fld(3,250),3)
    print("HASIL probe2 selesai events",len(seen))
    sock.close(); return 0
if __name__=="__main__":
    raise SystemExit(asyncio.run(main()))
