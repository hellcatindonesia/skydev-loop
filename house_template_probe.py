#!/usr/bin/env python3
# house_visit_probe.py — probe READ-ONLY visit rumah pemain lain di server
# ASLI PK XD. Dua akun bot satu room (B alokasi destinationUserId ke A),
# lalu request baca house saja:
#   B eid0 owner A (visit, f2 saja persis client), B eid3 owner A (getall),
#   baseline A/B eid3+eid0 owner sendiri, A eid0+eid3 owner B (balik).
# Tanpa beli, tanpa edit/lock/select, tanpa ubah state.
# Kredensial via env (GitHub secrets sementara), TIDAK dicetak.
# Game 1.95.4 / protokol 1.95.0.
import asyncio, base64, collections, hashlib, json, os, struct, sys
import threading, time
import lookup_uuid as L
import gift_diag as G

T0 = time.time()
RAW = []          # (t, viewer, frame_bytes) semua frame S->C
REQ = []          # request house yang dikirim
LOCK = threading.Lock()
SECRETS = []      # string yang tidak boleh muncul di output

def now(): return round(time.time() - T0, 3)
def log(*a): print(f"[{now():8.3f}]", *a, flush=True)

# ---------- protobuf generik ----------
def rv(b, i):
    v = s = 0
    while i < len(b):
        c = b[i]; i += 1; v |= (c & 127) << s; s += 7
        if not c & 128: return v, i
    return None, i

def parse_pb(b):
    out = collections.defaultdict(list); i = 0
    while i < len(b):
        tag, i = rv(b, i)
        if tag is None: break
        fn, wt = tag >> 3, tag & 7
        if fn == 0: break
        if wt == 0:
            v, i = rv(b, i)
            if v is None: break
            out[fn].append(v)
        elif wt == 2:
            ln, i = rv(b, i)
            if ln is None or i + ln > len(b): break
            out[fn].append(b[i:i+ln]); i += ln
        elif wt == 5:
            out[fn].append(b[i:i+4]); i += 4
        elif wt == 1:
            out[fn].append(b[i:i+8]); i += 8
        else: break
    return dict(out)

def pb_int(f, v): return bytes([(f << 3) | 0]) + L.varint(v)
def pb_str(f, s):
    b = s.encode(); return bytes([(f << 3) | 2]) + L.varint(len(b)) + b

def s_of(v):
    if isinstance(v, int): return v
    try:
        t = v.decode("utf-8")
        if all(ord(c) >= 32 and ord(c) != 127 for c in t): return t
    except Exception: pass
    return {"bytes_len": len(v), "hex_head": v[:32].hex(),
            "sha8": hashlib.sha256(v).hexdigest()[:8]}

def ringkas_pb(b, depth=0):
    f = parse_pb(b); out = {}
    for fn in sorted(f):
        vals = []
        for v in f[fn][:4]:
            if isinstance(v, (bytes, bytearray)) and depth < 2 and len(v) > 1:
                sub = ringkas_pb(bytes(v), depth + 1)
                vals.append(sub if sub else s_of(bytes(v)))
            else:
                vals.append(s_of(v))
        out[str(fn)] = {"count": len(f[fn]), "vals": vals}
    return out

def house_data_summary(b):
    f = parse_pb(b)
    sky = None
    if 6 in f:
        v = f[6][0]
        sky = ringkas_pb(bytes(v)) if isinstance(v, (bytes, bytearray)) else v
    return {"len": len(b), "sha8": hashlib.sha256(b).hexdigest()[:8],
            "f1_type": f[1][0] if 1 in f else None,
            "walls_f2": len(f.get(2, [])), "rooms_f3": len(f.get(3, [])),
            "ext_f4": len(f.get(4, [])), "int_f5": len(f.get(5, [])),
            "sky_f6": sky,
            "fields": sorted(f),
            "entri0": {str(k): (ringkas_pb(bytes(f[k][0]))
                                if f.get(k) and isinstance(f[k][0], (bytes, bytearray))
                                else (f[k][0] if f.get(k) else None))
                       for k in (2, 3, 4, 5) if f.get(k)}}

def house_resp_summary(b):
    f = parse_pb(b); out = {"len": len(b),
                            "sha8": hashlib.sha256(b).hexdigest()[:8],
                            "fields": sorted(f)}
    for fn in (1, 2, 3, 4, 5, 6, 7, 12):
        out[f"f{fn}"] = s_of(f[fn][0]) if fn in f else "ABSEN"
    for fn in (8, 9, 10, 11):
        ents = f.get(fn, [])
        out[f"f{fn}_count"] = len(ents)
        out[f"f{fn}_entri0"] = (ringkas_pb(bytes(ents[0]))
                                if ents and isinstance(ents[0], (bytes, bytearray))
                                else (ents[0] if ents else None))
    if 13 in f:
        v = f[13][0]
        out["f13"] = ringkas_pb(bytes(v)) if isinstance(v, (bytes, bytearray)) else v
    else:
        out["f13"] = "ABSEN"
    out["field_lain"] = [fn for fn in sorted(f) if fn not in range(1, 14)]
    return out

def getall_summary(b):
    f = parse_pb(b)
    layouts = [bytes(x) for x in f.get(3, []) if isinstance(x, (bytes, bytearray))]
    return {"len": len(b), "sha8": hashlib.sha256(b).hexdigest()[:8],
            "fields": sorted(f),
            "f1": s_of(f[1][0]) if 1 in f else "ABSEN",
            "f2": s_of(f[2][0]) if 2 in f else "ABSEN",
            "layouts_f3_count": len(layouts),
            "layouts": [house_data_summary(x) for x in layouts],
            "field_lain": {str(fn): [s_of(v) for v in f[fn][:2]]
                           for fn in sorted(f) if fn not in (1, 2, 3)}}

# ---------- frame / var parsing ----------
def split_batch(frame):
    """Opcode13 = batch subframe [int32BE len][subframe] berurutan."""
    if frame and frame[0] == 13:
        out = []; i = 1
        while i + 4 <= len(frame):
            ln = struct.unpack(">I", frame[i:i+4])[0]; i += 4
            if ln <= 0 or i + ln > len(frame): break
            out.append(frame[i:i+ln]); i += ln
        return out or [frame]
    return [frame]

def ev_name(frame):
    if not frame or frame[0] not in (5, 8): return None, None
    ln, i = rv(frame, 1)
    if ln is None or i + ln > len(frame): return None, None
    return frame[i:i+ln].decode("utf-8", "replace"), frame[i+ln:]

def typed_val(d):
    if not d: return {"type": None}
    t, v = d[0], d[1:]
    if t == 1: return {"type": "str", "val": v.decode("utf-8", "replace")}
    if t == 2: return {"type": "int",
                       "val": struct.unpack(">i", v[:4])[0] if len(v) >= 4 else v.hex()}
    if t == 3: return {"type": "byte", "val": v[0] if v else None}
    if t == 4: return {"type": "bool", "val": bool(v[0]) if v else None}
    if t == 5: return {"type": "bytes", "len": len(v),
                       "sha8": hashlib.sha256(v).hexdigest()[:8],
                       "house_data": house_data_summary(v)}
    if t == 6: return {"type": "intlist", "count": len(v) // 4}
    return {"type": t, "len": len(v), "hex_head": v[:24].hex()}

def var_entries(frame):
    """Hasilkan (pid, key, typed_bytes, sumber) dari tbulv/tbugv/tbulvb."""
    name, d = ev_name(frame)
    if name in ("tbulv", "tbugv") and d and len(d) >= 8:
        pid, klen = struct.unpack(">ii", d[:8])
        if 0 < klen < 32 and 8 + klen <= len(d):
            yield pid, d[8:8+klen].decode("utf-8", "replace"), d[8+klen:], name
    elif name == "tbulvb" and d and len(d) >= 4:
        pid = struct.unpack(">i", d[:4])[0]; i = 4
        while i + 4 <= len(d):
            klen = struct.unpack(">i", d[i:i+4])[0]; i += 4
            if klen < 0 or i + klen > len(d): break
            key = d[i:i+klen].decode("utf-8", "replace"); i += klen
            if i + 4 > len(d): break
            vlen = struct.unpack(">i", d[i:i+4])[0]; i += 4
            if vlen < 0 or i + vlen > len(d): break
            yield pid, key, d[i:i+vlen], name
            i += vlen

class Reader(threading.Thread):
    def __init__(self, viewer, sock):
        super().__init__(daemon=True)
        self.viewer = viewer; self.fr = G.FrameReader(sock)
        self.stop_flag = threading.Event()
    def run(self):
        while not self.stop_flag.is_set():
            try: frames = self.fr.drain(0.5)
            except Exception: break
            for f in frames:
                if f == b"\x01": continue
                with LOCK: RAW.append((now(), self.viewer, f))

def subframes_since(t0, viewer):
    with LOCK: snap = list(RAW)
    out = []
    for t, v, f in snap:
        if v == viewer and t >= t0:
            for sf in split_batch(f): out.append((t, sf))
    return out

def wait_event(viewer, names, timeout=8):
    t0 = now(); end = time.time() + timeout
    while time.time() < end:
        for t, sf in subframes_since(t0 - 0.05, viewer):
            name, data = ev_name(sf)
            if name in names:
                return t, name, data, sf
        time.sleep(0.1)
    return None

def jwt_user_id(jwt):
    try:
        payload = jwt.split(".")[1]
        payload += "=" * (-len(payload) % 4)
        claims = json.loads(base64.urlsafe_b64decode(payload))
        log("JWT claim keys:", sorted(claims.keys()))
        for k in ("sub", "userId", "user_id", "id", "uid"):
            if claims.get(k): return str(claims[k])
    except Exception as e:
        log("JWT decode gagal:", type(e).__name__)
    return None

async def allocate_dest(session, jwt, dest_user_id):
    body = {"userToken": jwt, "gameServerProtocolVersion": L.GAME_PROTOCOL,
            "isPrivate": False, "destinationUserId": dest_user_id}
    b = json.dumps(body, separators=(",", ":")).encode()
    r = await session.post(L.LOBBY_URL + "/lobby/allocation", data=b,
                           headers=L.HEADERS_BASE.copy(), timeout=20)
    log("allocation destinationUserId status:", r.status_code)
    try: return r.json()
    except Exception: return {}

def gsid_parts(alloc):
    gsid = (alloc or {}).get("gameServerId", "") if isinstance(alloc, dict) else ""
    parts = str(gsid).split("::")
    return {"gameServerId": gsid,
            "server": parts[1] if len(parts) >= 2 else None,
            "room": parts[2] if len(parts) >= 3 else None}

async def login_account(session, label, email, password, device_id, dest=None):
    jwt = await L.login_only(email, password, device_id, session)
    if not jwt:
        log(label, "login GAGAL"); return None
    SECRETS.append(jwt)
    user_id = jwt_user_id(jwt)
    alloc = await (allocate_dest(session, jwt, dest) if dest
                   else L.allocate(jwt, session))
    host, port = L.find_host_port(alloc)
    log(label, "userId:", user_id, "alloc:", gsid_parts(alloc),
        "host/port ada:", bool(host and port))
    if not host or not port: return None
    sock, pid = L.tcp_connect(host, port)
    if sock is None:
        log(label, "TCP GAGAL"); return None
    reader = Reader(label, sock); reader.start()
    sock.sendall(L.build_login_frame(jwt))
    log(label, "login frame terkirim, pid:", pid)
    await asyncio.sleep(6)
    frame = L.build_room_event_varint("Analytics/deviceId", device_id.encode())
    sock.sendall(frame)
    await asyncio.sleep(3)
    return {"label": label, "user_id": user_id, "pid": pid, "sock": sock,
            "reader": reader, "alloc": gsid_parts(alloc),
            "device_id_len": len(device_id)}

def kirim_house(acc, label, eid, owner_id):
    # eid0 persis client: f1 dihilangkan (0), hanya f2=HouseOwnerId.
    # eid3 persis client: f1=3 + f2=owner.
    data = pb_str(2, owner_id) if eid == 0 else pb_int(1, eid) + pb_str(2, owner_id)
    frame = L.build_room_event_varint("house", data)
    rec = {"t": now(), "viewer": acc["label"], "label": label, "eid": eid,
           "owner_id": owner_id, "data_hex": data.hex(),
           "frame_hex": frame[4:].hex()}
    REQ.append(rec)
    log("REQ", label, "dari", acc["label"], "eid", eid, "owner", owner_id)
    acc["sock"].sendall(frame)
    return rec

async def house_req(acc, label, eid, owner_id, expect):
    kirim_house(acc, label, eid, owner_id)
    got = None
    end = time.time() + 8
    t_req = REQ[-1]["t"]
    while time.time() < end and got is None:
        for t, sf in subframes_since(t_req - 0.05, acc["label"]):
            name, data = ev_name(sf)
            if name == expect:
                got = (t, name, data, sf); break
        if got is None: await asyncio.sleep(0.1)
    if got:
        log("RESP", label, got[1], "len", len(got[2] or b""),
            "dt", round(got[0] - t_req, 3))
    else:
        log("RESP", label, "TIDAK ADA dalam 8 dtk (expect", expect, ")")
    await asyncio.sleep(1.5)
    return got

async def template_req(acc, house_id):
    data = pb_int(2, house_id)  # eid0 dihilangkan (proto3)
    frame = L.build_room_event_varint("house_template", data)
    t_req = now(); REQ.append({"t":t_req,"viewer":acc["label"],"label":f"template-get-{house_id}","eid":0,"data_hex":data.hex()})
    log("REQ template-get", acc["label"], "houseId", house_id)
    acc["sock"].sendall(frame)
    got=None; end=time.time()+6
    while time.time()<end and got is None:
        for t,sf in subframes_since(t_req-0.05, acc["label"]):
            name,data2=ev_name(sf)
            if name=="user_templates":
                got=(t,name,data2); break
        if got is None: await asyncio.sleep(0.1)
    if got:
        f=parse_pb(got[2] or b"")
        log("RESP template-get", acc["label"], house_id, "len", len(got[2] or b""), "hex", (got[2] or b"").hex(), "fields", {k:v for k,v in f.items()})
    else:
        log("RESP template-get", acc["label"], house_id, "TIDAK ADA")
    await asyncio.sleep(1.0)
    return got

def analyze(accounts):
    by_label = {a["label"]: a for a in accounts}
    pids = {a["pid"]: a["label"] for a in accounts}
    user_ids = {a["user_id"]: a["label"] for a in accounts}
    out = {"accounts": [{"label": a["label"], "user_id": a["user_id"],
                         "pid": a["pid"], "alloc": a["alloc"]}
                        for a in accounts],
           "requests": REQ, "vars": {}, "house_frames": [],
           "opcodes": {}, "events": {}, "selected_frames": []}
    with LOCK: snap = list(RAW)
    for viewer in by_label:
        opc = collections.Counter(); evc = collections.Counter()
        vars_seen = {}
        for t, v, f in snap:
            if v != viewer: continue
            for sf in split_batch(f):
                opc[sf[0] if sf else None] += 1
                name, data = ev_name(sf)
                if name: evc[name] += 1
                if sf and sf[0] in (6, 9, 10, 11, 12):
                    out["selected_frames"].append(
                        {"t": t, "viewer": viewer, "opcode": sf[0],
                         "hex": sf.hex()})
                if name in ("get_home_response", "get_all_houses_response",
                            "edit_home_response"):
                    rec = {"t": t, "viewer": viewer, "event": name,
                           "data_hex": (data or b"").hex(),
                           "frame_hex": sf.hex()}
                    rec["summary"] = (getall_summary(data or b"")
                                      if name == "get_all_houses_response"
                                      else house_resp_summary(data or b"")
                                      if name == "get_home_response"
                                      else {"len": len(data or b""),
                                            "hex": (data or b"").hex()})
                    out["house_frames"].append(rec)
                for pid, key, tval, sumber in var_entries(sf):
                    if pid not in pids or key not in ("i", "s", "ht", "k", "m", "r"):
                        continue
                    slot = vars_seen.setdefault(
                        f"{pids[pid]}(pid{pid})", {}).setdefault(key, [])
                    entry = {"t": t, "sumber": sumber, "value": typed_val(tval)}
                    if key == "s" and len(tval) <= 21000:
                        entry["typed_hex"] = tval.hex()
                    if not slot or slot[-1]["value"] != entry["value"]:
                        slot.append(entry)
        out["opcodes"][viewer] = {str(k): v for k, v in sorted(
            opc.items(), key=lambda x: str(x[0]))}
        out["events"][viewer] = dict(evc.most_common())
        out["vars"][viewer] = vars_seen
    # ringkasan var i/s/ht/k/m per viewer x pemilik
    ringkas = {}
    for viewer, per_owner in out["vars"].items():
        ringkas[viewer] = {}
        for owner, keys in per_owner.items():
            ringkas[viewer][owner] = {}
            for key in ("i", "s", "ht", "k", "m", "r"):
                entries = keys.get(key, [])
                if not entries:
                    ringkas[viewer][owner][key] = "ABSEN"
                else:
                    e = entries[0]
                    val = e["value"]
                    if key == "s" and val.get("house_data"):
                        hd = val["house_data"]
                        val = {"len": val["len"], "sha8": val["sha8"],
                               "type": hd["f1_type"], "walls": hd["walls_f2"],
                               "rooms": hd["rooms_f3"], "ext": hd["ext_f4"],
                               "int": hd["int_f5"], "sky_f6": hd["sky_f6"]}
                    ringkas[viewer][owner][key] = {
                        "pertama": val, "sumber": e["sumber"], "t": e["t"],
                        "jumlah_berubah": len(entries)}
    out["vars_ringkas"] = ringkas
    out["user_id_labels"] = user_ids
    return out

async def main():
    email_a = os.getenv("PROBE_A_EMAIL", "").strip()
    pass_a = os.getenv("PROBE_A_PASSWORD", "")
    email_b = os.getenv("PROBE_B_EMAIL", "").strip()
    pass_b = os.getenv("PROBE_B_PASSWORD", "")
    dev_a = os.getenv("DEVICE_ID_A", "")
    dev_b = os.getenv("DEVICE_ID_B", "")
    if not all([email_a, pass_a, email_b, pass_b]):
        print("[!] env kredensial wajib"); return 1
    SECRETS.extend([email_a, pass_a, email_b, pass_b])
    L.VERSION, L.GAME_PROTOCOL = "1.95.4", "1.95.0"
    L.HEADERS_BASE = {**L.HEADERS_BASE, "X-Protocol-Version": "1.95.0"}
    log("versi game/protokol:", L.VERSION, L.GAME_PROTOCOL)
    accounts = []
    async with L.AsyncSession(impersonate="chrome110", verify=False) as session:
        a = await login_account(session, "A", email_a, pass_a, dev_a)
        if not a: return 1
        accounts.append(a)
        b = await login_account(session, "B", email_b, pass_b, dev_b,
                                dest=a["user_id"])
        if not b:
            log("B gagal login/alokasi destinationUserId")
        else:
            accounts.append(b)
            log("satu room?", a["alloc"], b["alloc"])
            await asyncio.sleep(4)
            for acc in accounts:
                await house_req(acc, acc["label"]+"-eid3-getall-own", 3, acc["user_id"], "get_all_houses_response")
                for hid in (228,2595,2756,4512,6294,7181,10358,10506,1313):
                    await template_req(acc, hid)
            await asyncio.sleep(4)
    for acc in accounts:
        acc["reader"].stop_flag.set()
        try: acc["sock"].close()
        except Exception: pass
    hasil = analyze(accounts)
    print("=" * 60)
    print("HASIL vars_ringkas:", json.dumps(hasil["vars_ringkas"],
                                            ensure_ascii=False))
    for hf in hasil["house_frames"]:
        print("HOUSE_FRAME", hf["t"], hf["viewer"], hf["event"],
              json.dumps(hf["summary"], ensure_ascii=False)[:4000])
    print("OPCODES:", json.dumps(hasil["opcodes"]))
    print("EVENTS:", json.dumps(hasil["events"])[:3000])
    blob = json.dumps(hasil, ensure_ascii=False)
    for s in SECRETS:
        if s and s in blob:
            blob = blob.replace(s, "<redacted>")
            print("[!] redaksi secret dari output dilakukan")
    print("CAPTURE_JSON:" + blob)
    return 0

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
