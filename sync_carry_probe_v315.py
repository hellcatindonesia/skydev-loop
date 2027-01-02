#!/usr/bin/env python3
# Probe server asli v315: sinkronisasi posisi pendatang + carry occupy.
# A login, kirim C di jalan. B login destinationUserId=A; selama B
# baru login A bergerak ke samping rumah lalu diam. Catat frame C
# yang B terima (seq/xyz/waktu), lalu A gerak lagi.
# Sesudah itu consent carry A->B, B accept, A occupy slot hash
# int32 negatif persis frame client Bartes, catat balasan n dua arah,
# GetCache, free slot.
import asyncio, base64, json, os, struct, time, zlib
import lookup_uuid as L
import gift_diag as G

def varint(v):
    v &= (1 << 64) - 1; out = bytearray()
    while True:
        b = v & 0x7f; v >>= 7
        if v: out.append(b | 0x80)
        else: out.append(b); return bytes(out)
def fld(n, v): return varint(n << 3) + varint(v)
def msg(n, b): return varint((n << 3) | 2) + varint(len(b)) + b
def s(n, x): return msg(n, str(x).encode())
def boolean(n, x): return fld(n, 1 if x else 0)
T0 = time.time()
def stamp(): return "%.3f" % (time.time() - T0)

def jwt_uid(jwt):
    p = jwt.split(".")[1]; p += "=" * (-len(p) % 4)
    d = json.loads(base64.urlsafe_b64decode(p))
    for k in ("sub", "userId", "user_id", "uid", "id"):
        if d.get(k): return str(d[k])
    return ""

async def allocate_to_user(session, jwt, dest):
    body = {"userToken": jwt, "gameServerProtocolVersion": L.GAME_PROTOCOL,
            "isPrivate": False, "destinationUserId": dest}
    b = json.dumps(body, separators=(",", ":")).encode()
    r = await session.post(L.LOBBY_URL + "/lobby/allocation", data=b,
                           headers=L.HEADERS_BASE.copy(), timeout=20)
    print("alloc dest status", r.status_code, flush=True)
    try: return r.json()
    except Exception: return {}

class Bot:
    def __init__(self, label):
        self.label = label; self.sock = None; self.fr = None
        self.uid = ""; self.gsid = ""; self.host = ""; self.port = 0
    async def login(self, email, password, device, dest=None):
        L.apply_panel_versions()
        async with L.AsyncSession(impersonate="chrome110", verify=False) as sess:
            jwt = await L.login_only(email, password, device, sess)
            if not jwt: print(self.label, "login gagal"); return False
            self.uid = jwt_uid(jwt)
            alloc = await (allocate_to_user(sess, jwt, dest) if dest
                           else L.allocate(jwt, sess))
        if not alloc: print(self.label, "alloc gagal"); return False
        self.gsid = str(alloc.get("gameServerId") or "")
        self.host, self.port = L.find_host_port(alloc)
        print(self.label, "uid", self.uid, "gsid", self.gsid,
              "host", self.host, self.port, "t=" + stamp(), flush=True)
        self.sock, pid = L.tcp_connect(self.host, self.port)
        print(self.label, "pid", pid, flush=True)
        self.sock.sendall(L.build_login_frame(jwt))
        self.fr = G.FrameReader(self.sock)
        got, closed = self.fr.read_until(
            lambda f: G._is_tbugv(f) or G._is_joinedroom(f), 6)
        print(self.label, "login window", bool(got), closed, "t=" + stamp(), flush=True)
        self.sock.sendall(L.build_room_event_varint(
            "Analytics/deviceId", device.encode()))
        return True
    def drain(self, lab, secs, watch=("C", "consent", "n", "carryPlayer", "tbulvb")):
        end = time.time() + secs
        while time.time() < end:
            for f in self.fr.drain(0.25):
                if f and f[0] in (9, 11):
                    print("EV[%s/%s] t=%s opcode=%d len=%d hex=%s" % (
                        self.label, lab, stamp(), f[0], len(f), f[:40].hex()), flush=True)
                    continue
                name, d = G.decode_room_event(f)
                if name in watch:
                    extra = ""
                    if name == "C" and d:
                        try:
                            raw = zlib.decompress(d, -15)
                            recs = []
                            for i in range(0, len(raw) - 17, 18):
                                r = raw[i:i + 18]
                                xyz = struct.unpack(">ffff", r[2:18])
                                recs.append("slot=%d seq=%d xyz=(%.1f,%.1f,%.1f) rot=%.1f"
                                            % (r[0], r[1], xyz[0], xyz[1], xyz[2], xyz[3]))
                            extra = " records=" + ";".join(recs) + " tail=%s" % raw[-(len(raw) % 18):].hex() if len(raw) % 18 else " records=" + ";".join(recs)
                        except Exception as e:
                            extra = " deflate_gagal=%r" % (e,)
                    print("EV[%s/%s] t=%s name=%s len=%d hex=%s%s" % (
                        self.label, lab, stamp(), name, len(d or b""),
                        (d or b"")[:120].hex(), extra), flush=True)
    def send(self, route, lab, payload):
        print("SEND[%s] t=%s %s %s hex=%s" % (
            self.label, stamp(), route, lab, payload.hex()), flush=True)
        self.sock.sendall(L.build_room_event_varint(route, payload))
    def send_c(self, seq, xyz, rot=52.3, teleported=0):
        data = bytes([teleported, seq & 255]) + struct.pack(">ffff", xyz[0], xyz[1], xyz[2], rot)
        print("SEND[%s] t=%s C seq=%d xyz=%s teleported=%d" % (
            self.label, stamp(), seq, xyz, teleported), flush=True)
        self.sock.sendall(L.build_room_event_varint("C", data))
    def close(self):
        try: self.sock.close()
        except Exception: pass

async def main():
    lines = [x for x in os.getenv("PROBE_CREDS_V315", "").splitlines() if x.strip()]
    if len(lines) < 2:
        print("HASIL kredensial probe kurang"); return 1
    creds = []
    for line in lines[:2]:
        email, sep, password = line.partition(":")
        creds.append((email, password))
    a, b = Bot("A"), Bot("B")
    try:
        if not await a.login(creds[0][0], creds[0][1], "probe-sync-315a"): return 1
        a.drain("login-a", 2)
        # A di jalan, bergerak pelan
        for i, x in enumerate([-76.57, -74.0, -71.0]):
            a.send_c(1 + i, (x, -26.34, -192.63)); time.sleep(0.4)
        a.drain("a-di-jalan", 1)
        # B login menyusul ke room A
        if not await b.login(creds[1][0], creds[1][1], "probe-sync-315b", dest=a.uid):
            return 1
        # Selama B loading: A pindah ke samping rumah lalu diam
        for i, x in enumerate([-60.0, -45.0, -30.0, -15.0, -5.0]):
            a.send_c(4 + i, (x, -20.0, -180.0)); time.sleep(0.4)
        print("A diam di samping rumah t=" + stamp(), flush=True)
        b.drain("b-loading-a-diam", 4)
        a.drain("a-diam", 0.5)
        # A gerak lagi satu langkah
        a.send_c(9, (-3.0, -20.0, -180.0))
        b.drain("b-a-gerak-lagi", 3)
        # Carry: A undang B, B terima
        a.send("consent", "invite-carry", s(2, a.uid) + s(3, b.uid))
        b.drain("b-invite-masuk", 3)
        a.drain("a-sesudah-invite", 0.5)
        b.send("consent", "accept-carry",
               fld(1, 1) + s(2, a.uid) + s(3, b.uid) + boolean(4, True) + fld(5, 0))
        a.drain("a-sesudah-accept", 2)
        b.drain("b-sesudah-accept", 1)
        # A occupy slot hash int32 negatif persis client Bartes
        sid = -1307824273
        a.send("slot_interaction", "occupy",
               fld(2, sid) + s(3, b.uid) + s(4, "world"))
        a.drain("a-sesudah-occupy", 2)
        b.drain("b-sesudah-occupy", 2)
        b.send("slot_interaction", "getcache-a", fld(1, 2) + s(3, a.uid))
        b.drain("b-getcache", 2)
        a.send("slot_interaction", "free", fld(1, 1) + fld(2, sid))
        a.drain("a-sesudah-free", 2)
        b.drain("b-sesudah-free", 2)
        print("HASIL probe v315 selesai", flush=True)
        return 0
    finally:
        a.close(); b.close()

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
