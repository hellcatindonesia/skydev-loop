#!/usr/bin/env python3
# Probe lifecycle leaderboard rnk Skating server asli v313:
# sesi1 ranking -> sendScore 43.5 -> ranking -> disconnect
# sesi2 (akun sama) ranking -> sendScore 44.5 -> ranking
# Pertanyaan: entri sesi1 bersih saat off/relogin, atau persisten?
import asyncio, os, struct, time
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
def flt(n,x): return varint((n<<3)|5)+struct.pack("<f",x)
T0=time.time()
def stamp(): return "%.3f"%(time.time()-T0)

async def session(email,password,device,label,score):
    L.apply_panel_versions()
    async with L.AsyncSession(impersonate="chrome110", verify=False) as sess:
        jwt, alloc = await L.login_and_allocate(email,password,device,sess)
    if not alloc:
        print("HASIL %s login gagal"%label,flush=True); return False
    host,port=L.find_host_port(alloc); print(label,"alokasi",host,port,flush=True)
    sock,pid=L.tcp_connect(host,port); print(label,"pid",pid,flush=True)
    sock.sendall(L.build_login_frame(jwt))
    fr=G.FrameReader(sock)
    got,closed=fr.read_until(lambda f:G._is_tbugv(f) or G._is_joinedroom(f),5)
    print(label,"login window",bool(got),closed,flush=True)
    time.sleep(1)
    sock.sendall(L.build_room_event_varint("Analytics/deviceId",device.encode()))
    def drain(lab,secs):
        end=time.time()+secs
        while time.time()<end:
            for f in fr.drain(0.3):
                name,d=G.decode_room_event(f)
                if name and "rnk" in name.lower():
                    print("EV[%s] t=%s name=%s len=%d hex=%s"%(lab,stamp(),name,len(d or b""),(d or b"").hex()),flush=True)
    def send(lab,payload,wait=3):
        print("SEND t=%s %s hex=%s"%(stamp(),lab,payload.hex()),flush=True)
        sock.sendall(L.build_room_event_varint("rnk",payload))
        drain(lab,wait)
    drain(label+"-login",2)
    send(label+"-ranking-awal",fld(1,0)+s(3,"Skating"))
    send(label+"-sendscore-%s"%score,fld(1,1)+flt(2,score)+s(3,"Skating")+fld(4,0),4)
    send(label+"-ranking-sesudah",fld(1,0)+s(3,"Skating"))
    sock.close()
    print(label,"disconnect",flush=True)
    return True

async def main():
    creds=os.getenv("PROBE_CREDS_V313","")
    email,sep,password=creds.partition(":")
    ok=await session(email,password,"probe-rnk-313a","sesi1",43.5)
    if not ok: return 1
    time.sleep(6)
    ok=await session(email,password,"probe-rnk-313b","sesi2",44.5)
    print("HASIL probe leaderboard v313 selesai")
    return 0 if ok else 1
if __name__=="__main__":
    raise SystemExit(asyncio.run(main()))
