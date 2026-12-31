#!/usr/bin/env python3
# Probe Fortune Wheel server ASLI v249, akun tes Bartes, READ-ONLY:
# fw GetInfo (08 02) + fw GetRewards (kosong) + lb info (eid0)
# -> config roda (nama mengandung fortune/wheel) + lb probability
# per config roda. TANPA Collect: jatah spin tidak dipakai.
import asyncio, json, os, struct, time
import house_template_probe as H
import lookup_uuid as L

RESULT = {"requests": []}

def s(v):
    return v.decode("utf-8", "replace") if isinstance(v, (bytes, bytearray)) else v

def item_decode(b):
    f = H.parse_pb(bytes(b))
    out = {"type": f.get(1, [0])[0], "id": f.get(2, [0])[0],
           "qty": f.get(3, [0])[0], "unique": bool(f.get(5, [0])[0]),
           "presentation": f.get(6, [0])[0],
           "quality": f.get(8, [0])[0], "fields": sorted(f)}
    if 4 in f:
        out["money_hex"] = bytes(f[4][0]).hex()
        mf = H.parse_pb(bytes(f[4][0]))
        out["money_fields"] = {f"f{k}": [x.hex() if isinstance(x, (bytes, bytearray)) else x
                                         for x in v] for k, v in mf.items()}
    if 7 in f:
        pets = []
        for p in f[7]:
            pf = H.parse_pb(bytes(p))
            pets.append({"petId": s(pf[3][0]) if 3 in pf else None,
                         "displayName": s(pf[4][0]) if 4 in pf else None,
                         "type": pf.get(5, [None])[0],
                         "stage": pf.get(6, [None])[0],
                         "fields": sorted(pf),
                         "hex": bytes(p).hex()})
        out["pets"] = pets
    out["hex"] = bytes(b).hex()
    return out

def decode(label, d):
    f = H.parse_pb(d or b"")
    if label == "fw-getinfo":
        return {"eventId": f.get(1, [0])[0],
                "successful": bool(f.get(2, [0])[0]),
                "freeCollected": bool(f.get(3, [0])[0]),
                "adsWatchedCount": f.get(4, [0])[0],
                "fields": sorted(f)}
    if label == "fw-getrewards":
        return {"eventId": f.get(1, [0])[0],
                "successful": bool(f.get(2, [0])[0]),
                "lootBoxConfigIds": [s(x) for x in f.get(3, [])],
                "fields": sorted(f)}
    if label == "lb-info":
        configs = []
        for c in f.get(2, []):
            cf = H.parse_pb(bytes(c))
            name = s(cf[2][0]) if 2 in cf else ""
            configs.append({"lootBoxId": cf.get(1, [0])[0], "name": name,
                            "items": [item_decode(x) for x in cf.get(3, [])]})
        wheel = [c for c in configs
                 if "fortune" in c["name"] or "wheel" in c["name"]]
        return {"successful": bool(f.get(3, [0])[0]),
                "total_configs": len(configs),
                "all_config_names": [(c["lootBoxId"], c["name"], len(c["items"]))
                                     for c in configs],
                "wheel_configs": wheel}
    if label.startswith("lb-probability"):
        items = []
        for e in f.get(2, []):
            ef = H.parse_pb(bytes(e))
            prob = None
            if 2 in ef:
                v = ef[2][0]
                if isinstance(v, float):
                    prob = v
                elif isinstance(v, (bytes, bytearray)) and len(v) == 4:
                    prob = struct.unpack("<f", bytes(v))[0]
            items.append({"item": item_decode(ef[1][0]) if 1 in ef else None,
                          "probability": prob,
                          "entry_hex": bytes(e).hex()})
        return {"eventId": f.get(1, [0])[0],
                "successful": bool(f.get(3, [0])[0]), "items": items}
    return {"fields": sorted(f)}

async def req(acc, label, name, data, expect_names, timeout=15):
    frame = L.build_room_event_varint(name, data)
    t_req = H.now()
    H.REQ.append({"t": t_req, "viewer": acc["label"], "label": label,
                  "data_hex": data.hex()})
    H.log("REQ", label, name, "data_hex", data.hex())
    acc["sock"].sendall(frame)
    got = None; end = time.time() + timeout
    while time.time() < end and got is None:
        for t, sf in H.subframes_since(t_req - 0.05, acc["label"]):
            ev, d = H.ev_name(sf)
            if ev in expect_names:
                got = (t, ev, d or b""); break
        if got is None: await asyncio.sleep(0.1)
    await asyncio.sleep(1.0)
    rec = {"label": label, "req_name": name, "data_hex": data.hex(),
           "resp_ada": bool(got), "resp_name": got[1] if got else None,
           "resp_len": len(got[2]) if got else None,
           "decoded": decode(label, got[2]) if got else None}
    if got and label != "lb-info":
        rec["resp_hex"] = got[2].hex()
    RESULT["requests"].append(rec)
    H.log("RESP", label, got[1] if got else "TIDAK ADA",
          len(got[2]) if got else "")
    if got:
        print("DECODED_JSON " + label + ":" +
              json.dumps(rec["decoded"], ensure_ascii=False), flush=True)
    return rec

async def main():
    email = os.getenv("PROBE_EMAIL", "").strip()
    password = os.getenv("PROBE_PASSWORD", "")
    if not email or not password:
        print("[!] env kredensial wajib"); return 1
    H.SECRETS.extend([email, password])
    L.VERSION, L.GAME_PROTOCOL = "1.95.4", "1.95.0"
    L.HEADERS_BASE = {**L.HEADERS_BASE, "X-Protocol-Version": "1.95.0"}
    accounts = []
    async with L.AsyncSession(impersonate="chrome110", verify=False) as session:
        a = await H.login_account(session, "T", email, password, "")
        if not a:
            print("LOGIN akun tes GAGAL"); return 1
        accounts.append(a)
        await asyncio.sleep(3)
        RESULT["user_id"] = a["user_id"]
        await req(a, "fw-getinfo", "fw", bytes([0x08, 0x02]), {"fw"})
        gr = await req(a, "fw-getrewards", "fw", b"", {"fw"})
        info = await req(a, "lb-info", "lb", H.pb_int(1, 0), {"lb"},
                         timeout=20)
        wheel = []
        if info["decoded"]:
            wheel = info["decoded"].get("wheel_configs") or []
        ids = []
        if gr["decoded"]:
            ids = gr["decoded"].get("lootBoxConfigIds") or []
        print("FW_CONFIG_IDS", ids, flush=True)
        print("WHEEL_CONFIGS", [(c["lootBoxId"], c["name"], len(c["items"]))
                                for c in wheel], flush=True)
        # probability untuk config roda + config id dari fw
        targets = {(c["lootBoxId"], c["name"]) for c in wheel}
        if info["decoded"]:
            by_name = {n: i for i, n, _ in info["decoded"]["all_config_names"]}
            for cid in ids:
                if cid in by_name:
                    targets.add((by_name[cid], cid))
        for lid, cname in sorted(targets):
            await req(a, f"lb-probability-{cname}", "lb",
                      H.pb_int(1, 1) + H.pb_int(2, lid) +
                      H.pb_str(3, cname), {"lb"})
    for acc in accounts:
        acc["reader"].stop_flag.set()
        try: acc["sock"].close()
        except Exception: pass
    blob = json.dumps(RESULT, ensure_ascii=False)
    for sec in H.SECRETS:
        if sec and sec in blob: blob = blob.replace(sec, "<redacted>")
    print("RESULT_JSON:" + blob)
    return 0

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
