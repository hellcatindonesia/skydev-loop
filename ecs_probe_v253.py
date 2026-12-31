#!/usr/bin/env python3
# Probe ECS FurnitureProp server asli: snapshot -> spawn item starter
# milik bot -> tangkap frame/result -> despawn entity hasil.
import asyncio, json, os, time
import lookup_uuid as L
import gift_diag as G

def varint(v):
    v &= (1 << 64) - 1
    out = bytearray()
    while True:
        b = v & 0x7f; v >>= 7
        if v: out.append(b | 0x80)
        else: out.append(b); return bytes(out)
def fld(n, v): return varint(n << 3) + varint(v)
def msg(n, b): return varint((n << 3) | 2) + varint(len(b)) + b

def parse(data):
    out = {}; i = 0
    while i < len(data):
        tag, i = _rv(data, i); n, wt = tag >> 3, tag & 7
        if wt == 0:
            v, i = _rv(data, i)
        elif wt == 2:
            ln, i = _rv(data, i); v = data[i:i+ln]; i += ln
        elif wt == 5:
            v = data[i:i+4]; i += 4
        elif wt == 1:
            v = data[i:i+8]; i += 8
        else:
            break
        out.setdefault(n, []).append(v)
    return out
def _rv(data, i):
    r = 0; s = 0
    while True:
        b = data[i]; i += 1; r |= (b & 0x7f) << s
        if not b & 0x80: return r, i
        s += 7

async def main():
    email = os.getenv("DB_EMAIL", ""); password = os.getenv("DB_PASSWORD", "")
    device = os.getenv("DB_DEVICE_ID", "") or "probe-ecs-v253"
    L.apply_panel_versions()
    async with L.AsyncSession(impersonate="chrome110", verify=False) as s:
        jwt, alloc = await L.login_and_allocate(email, password, device, s)
    if not alloc:
        print("HASIL login gagal"); return 1
    host, port = L.find_host_port(alloc); print("alokasi", host, port)
    sock, pid = L.tcp_connect(host, port); print("pid", pid)
    sock.sendall(L.build_login_frame(jwt))
    fr = G.FrameReader(sock)
    got, closed = fr.read_until(lambda f: G._is_tbugv(f) or G._is_joinedroom(f), 3)
    print("login window", bool(got), closed)
    time.sleep(1)
    sock.sendall(L.build_room_event_varint("Analytics/deviceId", device.encode()))
    seen = []
    def drain(secs, label):
        end = time.time() + secs
        while time.time() < end:
            for f in fr.drain(0.5):
                name, d = G.decode_room_event(f)
                if name == "ecs" and d:
                    pf = parse(d)
                    info = {k: (v[0].hex() if isinstance(v[0], bytes) else v[0]) for k, v in pf.items()}
                    print("ECS", label, "len", len(d), "fields", json.dumps(info)[:600], "hex", d.hex(), flush=True)
                    seen.append(d)
    # snapshot
    sock.sendall(L.build_room_event_varint("ecs", fld(1, 1) + fld(2, 1)))
    drain(6, "snapshot")
    # spawn item starter 10536 (dimiliki akun baru qty2), posisi Bartes
    inner = fld(1, 10536) + fld(2, 124500) + fld(3, 54018) + fld(4, 261273) + fld(5, 44919) + fld(6, 0)
    cmd = fld(1, 0) + fld(2, 777) + fld(3, 1) + msg(4, msg(1, inner))
    print("kirim spawn", cmd.hex())
    sock.sendall(L.build_room_event_varint("ecs", cmd))
    drain(8, "spawn")
    # cari entity dari result req777
    entity = 0
    for d in seen:
        pf = parse(d)
        if pf.get(1, [0])[0] == 1 and pf.get(2, [0])[0] == 777:
            entity = pf.get(6, [0])[0]
    print("entity hasil", entity)
    if entity:
        cmd2 = fld(1, 0) + fld(2, 778) + fld(3, 1) + msg(5, fld(1, entity))
        sock.sendall(L.build_room_event_varint("ecs", cmd2))
        drain(6, "despawn")
    print("HASIL ecs_frames", len(seen))
    sock.close(); return 0

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
