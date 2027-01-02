#!/usr/bin/env python3
# Probe presence Builder server asli v322, dua akun satu activity.
# A masuk activity, init+activity/get, kirim C; B masuk activity
# sama, init+get, kirim C; A/B gerak C lagi. Semua frame spawn
# lawan dicatat: op6/9/10/11/12, tbulv pid+key+nilai ringkas,
# tbulvb keys, C/PL hex. Read-only, tidak mengubah data.
import asyncio, json, os, struct, time, zlib
import lookup_uuid as L
import gift_diag as G

ACT = "0d2522bd-b29a-4809-af63-5f72263d2deb"
T0 = time.time()
def stamp(): return "%.2f" % (time.time() - T0)

def typed_sum(d):
    if not d: return "kosong"
    t = d[0]
    if t == 0 and len(d) >= 5: return "int=%d" % struct.unpack(">i", d[1:5])[0]
    if t == 1: return "bool=%s" % (len(d) > 1 and d[1] != 0)
    if t == 2 and len(d) >= 5:
        ln = struct.unpack(">i", d[1:5])[0]
        return "str len=%d %r" % (ln, d[5:5+min(ln,40)])
    if t == 3: return "byte=%s" % (d[1] if len(d) > 1 else None)
    if t == 4 and len(d) >= 5: return "float=%s" % struct.unpack(">f", d[1:5])[0]
    return "type=%d len=%d hex=%s" % (t, len(d), d[:24].hex())

class Bot:
    def __init__(self, label):
        self.label = label; self.sock = None; self.fr = None; self.pid = None
    async def login(self, email, password, device):
        L.apply_panel_versions()
        async with L.AsyncSession(impersonate="chrome110", verify=False) as s:
            jwt, _ = await L.login_and_allocate(email, password, device, s)
            assert jwt, "login gagal"
            body = {"userToken": jwt, "activityId": ACT,
                    "gameServerProtocolVersion": L.GAME_PROTOCOL,
                    "datacenterId": "blr1"}
            r = await s.post(L.LOBBY_URL + "/lobby/activity/allocation",
                             data=json.dumps(body).encode(),
                             headers=L.HEADERS_BASE.copy(), timeout=20)
            resp = r.json()
        print(self.label, "alloc gsid", resp.get("gameServerId"),
              "type", resp.get("gameServerType"), flush=True)
        host, port = L.find_host_port(resp)
        self.sock, self.pid = L.tcp_connect(host, port)
        print(self.label, "pid", self.pid, flush=True)
        self.sock.sendall(L.build_login_frame(jwt))
        self.fr = G.FrameReader(self.sock)
        self.drain("login", 4)
        for nm in ("init_pos", "init_day_night", "preset",
                   "fetch_events", "activity/get"):
            self.sock.sendall(L.build_room_event_varint(nm, b""))
        print(self.label, "init+activity/get terkirim t=%s" % stamp(), flush=True)
        self.drain("init", 4)
    def send_c(self, x, y, z, seq):
        data = bytes([1, seq]) + struct.pack(">ffff", x, y, z, 270.0)
        self.sock.sendall(L.build_room_event_varint("C", data))
        print(self.label, ">>C xyz=(%.1f,%.1f,%.1f) seq=%d t=%s" % (x, y, z, seq, stamp()), flush=True)
    def drain(self, lab, secs):
        end = time.time() + secs
        while time.time() < end:
            for f in self.fr.drain(0.3):
                if not f: continue
                op = f[0]
                name, d = G.decode_room_event(f)
                if op == 6 and len(f) >= 6:
                    print("EV[%s/%s] t=%s JoinedRoom room=%d pids=%s" % (
                        self.label, lab, stamp(), struct.unpack(">i", f[2:6])[0],
                        [struct.unpack(">i", f[i:i+4])[0] for i in range(6, len(f)-3, 4)]), flush=True)
                elif op in (9, 10, 11, 12):
                    print("EV[%s/%s] t=%s op%d len=%d hex=%s" % (
                        self.label, lab, stamp(), op, len(f), f.hex()), flush=True)
                elif name == "tbulv" and d and len(d) >= 8:
                    pid = struct.unpack(">i", d[:4])[0]
                    klen = struct.unpack(">i", d[4:8])[0]
                    key = d[8:8+klen].decode("utf-8", "replace")
                    print("EV[%s/%s] t=%s tbulv pid=%d key=%s %s" % (
                        self.label, lab, stamp(), pid, key, typed_sum(d[8+klen:])), flush=True)
                elif name == "tbulvb" and d and len(d) >= 4:
                    pid = struct.unpack(">i", d[:4])[0]; i = 4; keys = []
                    while i + 4 <= len(d):
                        klen = struct.unpack(">i", d[i:i+4])[0]; i += 4
                        key = d[i:i+klen].decode("utf-8", "replace"); i += klen
                        if i + 4 > len(d): break
                        vlen = struct.unpack(">i", d[i:i+4])[0]; i += 4
                        keys.append("%s:%s" % (key, typed_sum(d[i:i+vlen]))); i += vlen
                    print("EV[%s/%s] t=%s tbulvb pid=%d %s" % (
                        self.label, lab, stamp(), pid, " ".join(keys)), flush=True)
                elif name in ("C", "PL"):
                    raw = d or b""
                    extra = ""
                    if name == "C":
                        try:
                            dec = zlib.decompressobj(-15).decompress(raw)
                            extra = " decompressed=%s" % dec.hex()
                            if len(dec) >= 18:
                                extra += " slot=%d seq=%d xyzrot=%s" % (
                                    dec[0], dec[1], struct.unpack(">ffff", dec[2:18]))
                        except Exception as e:
                            extra = " decompress_gagal=%r" % (e,)
                    print("EV[%s/%s] t=%s %s len=%d hex=%s%s" % (
                        self.label, lab, stamp(), name, len(raw), raw.hex(), extra), flush=True)
                elif name:
                    print("EV[%s/%s] t=%s name=%s len=%d" % (
                        self.label, lab, stamp(), name, len(d or b"")), flush=True)
                else:
                    print("EV[%s/%s] t=%s op%d len=%d" % (
                        self.label, lab, stamp(), op, len(f)), flush=True)
    def close(self):
        try: self.sock.close()
        except Exception: pass

async def main():
    lines = [x for x in os.getenv("PROBE_CREDS_V322", "").splitlines() if x.strip()]
    if len(lines) < 2:
        print("HASIL kredensial probe kurang"); return 1
    creds = []
    for line in lines[:2]:
        email, sep, password = line.partition(":")
        creds.append((email, password))
    a, b = Bot("A"), Bot("B")
    try:
        await a.login(creds[0][0], creds[0][1], "probe-ugc-322a")
        a.send_c(-182.2, 439.5, -217.3, 1)
        a.drain("a-c-pertama", 2)
        await b.login(creds[1][0], creds[1][1], "probe-ugc-322b")
        a.drain("a-b-masuk", 3)
        b.send_c(-180.0, 439.5, -215.0, 1)
        a.drain("a-b-c", 3); b.drain("b-c", 1)
        a.send_c(-175.0, 439.5, -210.0, 2)
        b.drain("b-a-gerak", 3)
        b.send_c(-170.0, 439.5, -205.0, 2)
        a.drain("a-b-gerak", 3)
    finally:
        a.close(); b.close()
    print("PROBE_V322_OK", flush=True)
    return 0

asyncio.run(main())
