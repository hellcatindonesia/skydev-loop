#!/usr/bin/env python3
# Probe timeline Builder server asli v325, dua akun satu activity.
# Dua fase: A dulu B menyusul, lalu B dulu A menyusul (akun probe
# asimetris: A penuh, B muda; announce dua arah harus terukur).
# Reader konkuren kedua socket sejak sebelum login, timestamp ms,
# decoder typed BENAR (1=str,2=int,3=byte,4=bool,5=bytes,6=list),
# nilai penuh o/s/aaa/C/PL. Init dipisah per event untuk tahu
# pemicu announce (login vs init_pos vs activity/get vs C).
# Var relay client I/h/A/aaa/ap + PL diuji sesudah dua-duanya masuk.
# Read-only selain var state transient yang memang dikirim client.
import asyncio, hashlib, json, os, struct, threading, time, zlib
import lookup_uuid as L
import gift_diag as G

ACT = "0d2522bd-b29a-4809-af63-5f72263d2deb"
T0 = time.time()
LOCK = threading.Lock()
def stamp(): return "%.3f" % (time.time() - T0)
def out(s):
    with LOCK:
        print(s, flush=True)
def marker(s): out("MARK t=%s %s" % (stamp(), s))

def typed_enc(v):
    if isinstance(v, tuple) and v and v[0] == "byte": return bytes([3, int(v[1]) & 255])
    if isinstance(v, bool): return bytes([4, 1 if v else 0])
    if isinstance(v, int): return bytes([2]) + struct.pack(">i", v)
    if isinstance(v, str): return bytes([1]) + v.encode()
    if isinstance(v, (bytes, bytearray)): return bytes([5]) + bytes(v)
    if isinstance(v, list): return bytes([6]) + b"".join(struct.pack(">i", int(x)) for x in v)
    raise ValueError(v)

def typed_dec(key, d):
    if not d: return "kosong"
    t, body = d[0], d[1:]
    if t == 1:
        s = body.decode("utf-8", "replace")
        if key in ("k", "m", "ap"):
            return "str len=%d sha8=%s" % (len(s), hashlib.sha256(s.encode()).hexdigest()[:8])
        return "str=%r" % s
    if t == 2 and len(body) >= 4: return "int=%d" % struct.unpack(">i", body[:4])[0]
    if t == 3: return "byte=%s" % (body[0] if body else None)
    if t == 4: return "bool=%s" % (bool(body and body[0]))
    if t == 5:
        if len(body) <= 90: return "bytes len=%d hex=%s" % (len(body), body.hex())
        return "bytes len=%d hex64=%s sha8=%s" % (len(body), body[:64].hex(),
                                                  hashlib.sha256(body).hexdigest()[:8])
    if t == 6:
        ints = [struct.unpack(">i", body[i:i+4])[0] for i in range(0, len(body) - 3, 4)]
        if key in ("p", "E"):
            return "list n=%d head=%s" % (len(ints), ints[:16])
        return "list n=%d %s" % (len(ints), ints)
    return "type=%d len=%d hex=%s" % (t, len(d), d[:32].hex())

class Bot:
    def __init__(self, label):
        self.label = label; self.sock = None; self.pid = None
        self.seq = 0; self.alive = False; self.thread = None
    def describe(self, f):
        op = f[0]
        if op == 6 and len(f) >= 6:
            return "JoinedRoom b1=%d room=%d pids=%s hex=%s" % (
                f[1], struct.unpack(">i", f[2:6])[0],
                [struct.unpack(">i", f[i:i+4])[0] for i in range(6, len(f) - 3, 4)], f.hex())
        if op == 9 and len(f) >= 9:
            return "op9 room=%d pid=%d hex=%s" % (
                struct.unpack(">i", f[1:5])[0], struct.unpack(">i", f[5:9])[0], f.hex())
        if op in (11, 12) and len(f) >= 5:
            return "op%d arg=%d hex=%s" % (op, struct.unpack(">i", f[1:5])[0], f.hex())
        if op == 13:
            parts = []; i = 1
            while i + 4 <= len(f):
                ln = struct.unpack(">i", f[i:i+4])[0]; i += 4
                if ln <= 0 or i + ln > len(f):
                    parts.append("SISA_RUSAK i=%d ln=%d" % (i, ln)); break
                parts.append(self.describe(f[i:i+ln])); i += ln
            return "op13batch n=%d [%s]" % (len(parts), " | ".join(parts))
        if op == 3 and len(f) >= 5:
            return "op3-connected pid=%d" % struct.unpack(">i", f[1:5])[0]
        # generic event: [op][varint namelen][name][data]
        try:
            ln, m = L.read_varint(f, 1)
            name = f[1+m:1+m+ln].decode("utf-8") if ln is not None and 0 < ln < 64 else None
            if name and all(32 <= ord(c) < 127 for c in name):
                d = f[1+m+ln:]
            else:
                name, d = None, f[1:]
        except Exception:
            name, d = None, f[1:]
        if name in ("tbulv", "tbugv") and len(d) >= 8:
            pid = struct.unpack(">i", d[:4])[0]
            klen = struct.unpack(">i", d[4:8])[0]
            key = d[8:8+klen].decode("utf-8", "replace")
            return "op%d %s pid=%d key=%s %s" % (op, name, pid, key, typed_dec(key, d[8+klen:]))
        if name == "tbulvb" and len(d) >= 4:
            pid = struct.unpack(">i", d[:4])[0]; i = 4; parts = []
            while i + 4 <= len(d):
                klen = struct.unpack(">i", d[i:i+4])[0]; i += 4
                key = d[i:i+klen].decode("utf-8", "replace"); i += klen
                if i + 4 > len(d): break
                vlen = struct.unpack(">i", d[i:i+4])[0]; i += 4
                parts.append("%s:%s" % (key, typed_dec(key, d[i:i+vlen]))); i += vlen
            return "op%d tbulvb pid=%d n=%d %s" % (op, pid, len(parts), " ".join(parts))
        if name == "C":
            extra = ""
            try:
                dec = zlib.decompressobj(-15).decompress(d)
                extra = " dec19=%s" % dec.hex()
                if len(dec) >= 19:
                    extra += " slot=%d seq=%d xyzrot=%s tail=%d" % (
                        dec[0], dec[1], tuple(round(x, 2) for x in struct.unpack(">ffff", dec[2:18])), dec[18])
            except Exception as e:
                extra = " dec_gagal=%r" % (e,)
            return "op%d C len=%d hex=%s%s" % (op, len(d), d.hex(), extra)
        if name == "PL":
            extra = ""
            if len(d) == 22:
                extra = " slot=%d seq=%d xyzrot=%s layer=%d" % (
                    d[0], d[1], tuple(round(x, 2) for x in struct.unpack(">ffff", d[2:18])),
                    struct.unpack(">i", d[18:22])[0])
            return "op%d PL len=%d hex=%s%s" % (op, len(d), d.hex(), extra)
        if name:
            return "op%d %s len=%d hex=%s%s" % (
                op, name, len(d), d[:48].hex(),
                "" if len(d) <= 48 else " sha8=" + hashlib.sha256(d).hexdigest()[:8])
        return "op%d len=%d hex=%s" % (op, len(f), f[:48].hex())
    def reader(self):
        buf = bytearray()
        self.sock.settimeout(0.2)
        while self.alive:
            try:
                chunk = self.sock.recv(65536)
            except Exception:
                continue
            if not chunk:
                out("EV[%s] t=%s SOCKET_TUTUP" % (self.label, stamp())); break
            buf.extend(chunk)
            while len(buf) >= 4:
                ln = struct.unpack(">I", buf[:4])[0]
                if ln > 1048576:
                    out("EV[%s] FRAME_RUSAK len=%d" % (self.label, ln)); return
                if len(buf) - 4 < ln: break
                fr = bytes(buf[4:4+ln]); del buf[:4+ln]
                if fr == b"\x01":
                    try: self.sock.sendall(struct.pack(">I", 1) + b"\x02")
                    except Exception: pass
                    continue
                self.seq += 1
                out("EV[%s#%d] t=%s %s" % (self.label, self.seq, stamp(), self.describe(fr)))
    async def join(self, email, password, device, phase):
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
        gsid = str(resp.get("gameServerId") or "")
        marker("%s %s alloc room_suffix=%s type=%s" % (phase, self.label, gsid.rsplit("::", 1)[-1], resp.get("gameServerType")))
        host, port = L.find_host_port(resp)
        self.sock, self.pid = L.tcp_connect(host, port)
        marker("%s %s tcp pid=%s" % (phase, self.label, self.pid))
        self.alive = True
        self.thread = threading.Thread(target=self.reader, daemon=True)
        self.thread.start()
        self.sock.sendall(L.build_login_frame(jwt))
        marker("%s %s >>login, tunggu 4dtk tanpa init" % (phase, self.label))
        time.sleep(4)
        for nm in ("init_pos", "init_day_night", "preset", "fetch_events", "activity/get"):
            marker("%s %s >>%s" % (phase, self.label, nm))
            self.sock.sendall(L.build_room_event_varint(nm, b""))
            time.sleep(1.2)
        time.sleep(1.5)
        self.send_c(1, 1, -182.2, 439.5, -217.3)
        time.sleep(2)
    def send_c(self, tele, seq, x, y, z):
        data = bytes([tele, seq]) + struct.pack(">ffff", x, y, z, 270.0)
        marker("%s >>C tele=%d seq=%d xyz=(%.1f,%.1f,%.1f)" % (self.label, tele, seq, x, y, z))
        self.sock.sendall(L.build_room_event_varint("C", data))
    def send_var(self, key, value):
        kb = key.encode()
        data = struct.pack(">i", len(kb)) + kb + typed_enc(value)
        marker("%s >>tbulv key=%s %s" % (self.label, key, typed_dec(key, typed_enc(value))))
        self.sock.sendall(L.build_room_event_varint("tbulv", data))
    def send_pl(self, layer, seq, x, y, z):
        data = struct.pack(">i", layer) + bytes([seq]) + struct.pack(">ffff", x, y, z, 270.0)
        marker("%s >>PL layer=%d seq=%d xyz=(%.1f,%.1f,%.1f) hex=%s" % (self.label, layer, seq, x, y, z, data.hex()))
        self.sock.sendall(L.build_room_event_varint("PL", data))
    def close(self):
        self.alive = False
        try: self.sock.close()
        except Exception: pass

async def phase(name, first, second, creds):
    marker("=== FASE %s: %s dulu, %s menyusul ===" % (name, first.label, second.label))
    await first.join(creds[first.label][0], creds[first.label][1],
                     "probe-ugc-325%s%s" % (name, first.label.lower()), name)
    await second.join(creds[second.label][0], creds[second.label][1],
                      "probe-ugc-325%s%s" % (name, second.label.lower()), name)
    marker("%s dua-duanya masuk, gerak C" % name)
    first.send_c(0, 2, -175.0, 439.5, -210.0); time.sleep(2)
    second.send_c(0, 2, -170.0, 439.5, -205.0); time.sleep(2)
    first.send_c(0, 3, -172.0, 439.5, -208.0); time.sleep(1.5)
    marker("%s uji relay var client dari %s" % (name, second.label))
    for k, v in (("I", False), ("h", False), ("A", 0),
                 ("aaa", bytes([0, 0, 0, 1, 0, 0, 0, 0])), ("ap", "")):
        second.send_var(k, v); time.sleep(0.8)
    time.sleep(1.5)
    marker("%s uji relay var client dari %s" % (name, first.label))
    for k, v in (("I", False), ("h", False), ("A", 0),
                 ("aaa", bytes([0, 0, 0, 2, 0, 0, 0, 0])), ("ap", "")):
        first.send_var(k, v); time.sleep(0.8)
    time.sleep(1.5)
    marker("%s uji PL dari %s" % (name, second.label))
    second.send_pl(0, 7, -168.0, 439.5, -203.0); time.sleep(2.5)
    marker("%s %s tutup socket" % (name, second.label))
    second.close(); time.sleep(2.5)
    marker("%s %s tutup socket" % (name, first.label))
    first.close(); time.sleep(1)

async def main():
    lines = [x for x in os.getenv("PROBE_CREDS_V325", "").splitlines() if x.strip()]
    if len(lines) < 2:
        print("HASIL kredensial probe kurang"); return 1
    creds = {}
    for label, line in zip(("A", "B"), lines[:2]):
        email, sep, password = line.partition(":")
        creds[label] = (email, password)
    await phase("1", Bot("A"), Bot("B"), creds)
    time.sleep(3)
    await phase("2", Bot("B"), Bot("A"), creds)
    print("PROBE_V325_OK", flush=True)
    return 0

asyncio.run(main())
