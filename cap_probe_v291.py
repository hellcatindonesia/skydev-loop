#!/usr/bin/env python3
# Probe READ-ONLY server ASLI PK XD v291: batas iklan/tiket.
# HANYA request info:
#  tc CapGetInfoRequest eid0 (f2 CallbackId, f3 CapSpecification),
#  tc RequestMaxCap eid2 (f2 CapSpecification),
#  rb RoundBoost GetInfo eid0 (f1=0),
#  ad_boost RewardInfo eid0 (f2 Type).
# JANGAN: tc eid1 UpdateInfo/AdWatched, rb UpdateInfo/UseBoost,
# ad_boost Watched. Akun tes Bartes via env secret sementara.
import asyncio, json, os
import house_template_probe as H
import lookup_uuid as L
RESULT = {"requests": [], "events": []}
WATCH = ("tc", "rb", "ad_boost")

def pb_msg(f, b):
    return bytes([(f << 3) | 2]) + L.varint(len(b)) + b

def sint(v):
    return v - (1 << 64) if isinstance(v, int) and v >= (1 << 63) else v

def dec(d, depth=0):
    f = H.parse_pb(d or b""); out = {"fields": sorted(f)}
    for k in sorted(f):
        vals = []
        for x in f[k][:40]:
            if isinstance(x, (bytes, bytearray)):
                try:
                    vals.append(x.decode("utf-8"))
                except Exception:
                    vals.append({"hex": x.hex(),
                                 "sub": dec(bytes(x), depth + 1) if depth < 3 else None})
            else:
                vals.append(sint(x))
        out[str(k)] = vals
    return out

def collect(t0):
    rows = []
    for t, sf in H.subframes_since(t0, "T"):
        ev, d = H.ev_name(sf)
        if ev in WATCH:
            rows.append({"t": round(t, 3), "event": ev, "len": len(d or b""),
                         "decoded": dec(d), "hex": (d or b"").hex()})
    return rows

async def main():
    email = os.getenv("PROBE_EMAIL", "").strip()
    password = os.getenv("PROBE_PASSWORD", "")
    if not email or not password:
        print("[!] env kredensial wajib"); return 1
    H.SECRETS.extend([email, password])
    L.VERSION, L.GAME_PROTOCOL = "1.95.4", "1.95.0"
    L.HEADERS_BASE = {**L.HEADERS_BASE, "X-Protocol-Version": "1.95.0"}
    seen = set()
    def drain(t0, label):
        found = []
        for r in collect(t0):
            key = (r["t"], r["event"], r["hex"])
            if key not in seen:
                seen.add(key)
                r["phase"] = label
                RESULT["events"].append(r); found.append(r)
                print(label, json.dumps(r), flush=True)
        return found
    async with L.AsyncSession(impersonate="chrome110", verify=False) as session:
        jwt = await L.login_only(email, password, "", session)
        if not jwt:
            print("LOGIN GAGAL"); return 1
        H.SECRETS.append(jwt)
        alloc = await L.allocate(jwt, session)
        host, port = L.find_host_port(alloc)
        RESULT["alloc"] = {k: alloc.get(k) for k in
                           ("successful", "gameServerId", "gameServerEngine",
                            "gameServerProtocolVersion", "gameServerAddress",
                            "gameServerHosts", "gameServerPort",
                            "gameServerUdpPort", "gameServerType",
                            "gameServerDatacenterId") if k in alloc}
        print("ALLOC", json.dumps(RESULT["alloc"]), flush=True)
        if not host or not port:
            print("ALLOCATE GAGAL host/port kosong"); return 1
        sock, pid = L.tcp_connect(host, port)
        reader = H.Reader("T", sock); reader.start()
        t_init = H.now()
        sock.sendall(L.build_login_frame(jwt)); await asyncio.sleep(6)
        sock.sendall(L.build_room_event_varint("Analytics/deviceId", b""))
        await asyncio.sleep(3)
        drain(t_init, "EV_INIT")

        async def kirim(label, event, data, wait=2.0):
            t_req = H.now()
            RESULT["requests"].append({"t": t_req, "label": label,
                                       "event": event, "data_hex": data.hex()})
            print("REQ", label, event, data.hex(), flush=True)
            sock.sendall(L.build_room_event_varint(event, data))
            await asyncio.sleep(wait)
            got = drain(t_req, "EV_" + label)
            print("RESP_COUNT", label, len(got), flush=True)
            return got

        specs = [(0, ""), (0, "Xmas2026"), (1, ""), (2, ""),
                 (3, ""), (3, "MeteorOres"), (3, "Screws")]
        def spec_bytes(typ, sub):
            return H.pb_int(1, typ) + H.pb_str(2, sub)
        # 1) tc CapGetInfoRequest eid0 f2 CallbackId f3 CapSpecification
        for i, (typ, sub) in enumerate(specs):
            cb = 9101 + i
            data = H.pb_int(1, 0) + H.pb_int(2, cb) + pb_msg(3, spec_bytes(typ, sub))
            await kirim(f"tc_getinfo_t{typ}_{sub or 'kosong'}_cb{cb}", "tc", data)
        # 2) tc RequestMaxCap eid2 f2 CapSpecification (read-only)
        for typ, sub in specs:
            data = H.pb_int(1, 2) + pb_msg(2, spec_bytes(typ, sub))
            await kirim(f"tc_maxcap_t{typ}_{sub or 'kosong'}", "tc", data)
        # 3) rb RoundBoost GetInfo eid0, request hanya f1=0
        await kirim("rb_getinfo", "rb", H.pb_int(1, 0), wait=3.0)
        # 4) ad_boost RewardInfo eid0 f2 Type
        for typ in (0, 1, 2, 5, 6, 14, 15, 16, 17, 19, 21):
            data = H.pb_int(1, 0) + H.pb_int(2, typ)
            await kirim(f"adboost_info_t{typ}", "ad_boost", data)
        await asyncio.sleep(3)
        drain(t_init, "EV_AKHIR")
        reader.stop_flag.set(); sock.close()
    print("HASIL requests=", len(RESULT["requests"]),
          "events=", len(RESULT["events"]), flush=True)
    blob = json.dumps(RESULT, ensure_ascii=False)
    for sec in H.SECRETS:
        if sec and sec in blob:
            blob = blob.replace(sec, "<redacted>")
    print("RESULT_JSON:" + blob)
    return 0

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
