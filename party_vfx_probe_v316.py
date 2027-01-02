#!/usr/bin/env python3
# Probe House Party server asli v314, dua akun probe.
# Urutan: current/list/get -> A start public -> B list/get/accept
# -> A invite B (invite Party) -> B decline -> A invite lagi
# -> B accept invite -> A stop -> B list/get -> B start private
# -> A list/get/accept -> B stop. Semua frame party/invite dicatat.
import asyncio, base64, json, os, time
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
    try:
        p = jwt.split(".")[1]; p += "=" * (-len(p) % 4)
        d = json.loads(base64.urlsafe_b64decode(p))
        for k in ("sub", "userId", "user_id", "uid", "id"):
            if d.get(k): return str(d[k])
        print("JWT keys", sorted(d.keys()), flush=True)
    except Exception as e:
        print("JWT decode gagal", repr(e), flush=True)
    return ""

class Bot:
    def __init__(self, label):
        self.label = label; self.sock = None; self.fr = None
        self.uid = ""; self.gsid = ""; self.host = ""; self.port = 0
    async def login(self, email, password, device, dest_uid=None):
        L.apply_panel_versions()
        async with L.AsyncSession(impersonate="chrome110", verify=False) as sess:
            if dest_uid:
                jwt = await L.login_only(email, password, device, sess)
                alloc = None
                if jwt:
                    import json as _json
                    body = {"userToken": jwt,
                            "gameServerProtocolVersion": L.GAME_PROTOCOL,
                            "isPrivate": False,
                            "destinationUserId": dest_uid}
                    r = await sess.post(
                        L.LOBBY_URL + "/lobby/allocation",
                        data=_json.dumps(body, separators=(",", ":")).encode(),
                        headers=L.HEADERS_BASE.copy(), timeout=20)
                    print(self.label, "alloc-dest status", r.status_code, flush=True)
                    try: alloc = r.json()
                    except Exception: alloc = {}
            else:
                jwt, alloc = await L.login_and_allocate(email, password, device, sess)
        if not alloc:
            print(self.label, "login gagal", flush=True); return False
        self.uid = jwt_uid(jwt)
        self.gsid = str(alloc.get("gameServerId") or "")
        self.host, self.port = L.find_host_port(alloc)
        print(self.label, "uid", self.uid, "gsid", self.gsid,
              "host", self.host, self.port, flush=True)
        self.sock, pid = L.tcp_connect(self.host, self.port)
        print(self.label, "pid", pid, flush=True)
        self.sock.sendall(L.build_login_frame(jwt))
        self.fr = G.FrameReader(self.sock)
        got, closed = self.fr.read_until(
            lambda f: G._is_tbugv(f) or G._is_joinedroom(f), 6)
        print(self.label, "login window", bool(got), closed, flush=True)
        time.sleep(1)
        self.sock.sendall(L.build_room_event_varint(
            "Analytics/deviceId", device.encode()))
        self.drain("login", 2)
        return True
    def drain(self, lab, secs):
        end = time.time() + secs
        while time.time() < end:
            for f in self.fr.drain(0.3):
                name, d = G.decode_room_event(f)
                if name and ("party" in name.lower() or "invite" in name.lower()):
                    print("EV[%s/%s] t=%s name=%s len=%d hex=%s" % (
                        self.label, lab, stamp(), name, len(d or b""),
                        (d or b"").hex()), flush=True)
    def send(self, route, lab, payload, wait=3):
        print("SEND[%s] t=%s %s %s hex=%s" % (
            self.label, stamp(), route, lab, payload.hex()), flush=True)
        self.sock.sendall(L.build_room_event_varint(route, payload))
        self.drain(lab, wait)
    def close(self):
        try: self.sock.close()
        except Exception: pass

def friend_data(uid, nickname):
    return (s(1, uid) + s(2, nickname) +
            msg(3, fld(1, 255) + fld(2, 208) + fld(3, 176)) +
            boolean(4, True))
def start_payload(bot, private):
    data = msg(1, friend_data(bot.uid, bot.label)) + s(3, bot.gsid)
    return fld(1, 1) + msg(2, data) + boolean(3, private)

async def main():
    lines = [x for x in os.getenv("PROBE_CREDS_V316", "").splitlines() if x.strip()]
    if len(lines) < 2:
        print("HASIL kredensial probe kurang"); return 1
    creds = []
    for line in lines[:2]:
        email, sep, password = line.partition(":")
        creds.append((email, password))
    a, b = Bot("A"), Bot("B")
    try:
        if not await a.login(creds[0][0], creds[0][1], "probe-party-316a"):
            return 1
        if not await b.login(creds[1][0], creds[1][1], "probe-party-316b", dest_uid=a.uid):
            return 1
        print("GSID sama:", a.gsid == b.gsid, a.gsid, b.gsid, flush=True)
        b.send("party", "current-awal-b", fld(1, 0))
        a.send("party", "start-public", start_payload(a, False), 4)
        b.drain("b-sesudah-a-start-public", 3)
        b.send("party", "current-b-party-aktif", fld(1, 0), 4)
        a.send("party", "current-a-party-aktif", fld(1, 0), 4)
        a.send("party", "stop-public", fld(1, 3), 4)
        b.drain("b-sesudah-a-stop-public", 3)
        b.send("party", "current-b-sesudah-stop", fld(1, 0))
        a.send("party", "start-private", start_payload(a, True), 4)
        b.drain("b-sesudah-a-start-private", 3)
        b.send("party", "current-b-private-aktif", fld(1, 0), 4)
        a.send("party", "stop-private", fld(1, 3), 4)
        b.drain("b-sesudah-a-stop-private", 3)
        # Newcomer: A start public, B relogin total.
        a.send("party", "start-public-2", start_payload(a, False), 4)
        b.close(); time.sleep(2)
        b2 = Bot("B2")
        if await b2.login(creds[1][0], creds[1][1], "probe-party-316b2", dest_uid=a.uid):
            b2.drain("b2-login-party-aktif", 3)
            b2.send("party", "current-b2-newcomer", fld(1, 0), 4)
            a.send("party", "stop-public-2", fld(1, 3), 4)
            b2.drain("b2-sesudah-a-stop-2", 3)
            b2.send("party", "current-b2-sesudah-stop", fld(1, 0))
            b2.close()
        print("HASIL probe party vfx v316 selesai", flush=True)
        return 0
    finally:
        for bot in (a, b):
            try:
                if bot.sock:
                    bot.send("party", "cleanup-stop", fld(1, 3), 1)
            except Exception:
                pass
            bot.close()

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
