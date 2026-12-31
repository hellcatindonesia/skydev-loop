#!/usr/bin/env python3
# Probe READ-ONLY BuffStatus/reward pizza+buah server ASLI v235.
# Akun tes Bartes via env secret sementara, tidak dicetak.
# Request baca saja: sc eid0 Status, pizza eid2 Create (tanpa Start/
# Finish), fruit eid0 Request (tanpa Start, count tidak berkurang),
# hwn eid7 GetXp, tc eid0 cap info. TIDAK menyelesaikan minigame,
# TIDAK beli, TIDAK habiskan mata uang.
import asyncio, json, os, struct, time
import house_template_probe as H
import lookup_uuid as L

RESULT = {"requests": []}

def s(v):
    return v.decode("utf-8", "replace") if isinstance(v, (bytes, bytearray)) else v

def floats(b):
    f = H.parse_pb(b or b"")
    out = {}
    for k in sorted(f):
        vals = []
        for v in f[k]:
            if isinstance(v, (bytes, bytearray)) and len(v) == 4:
                vals.append(struct.unpack("<f", bytes(v))[0])
            elif isinstance(v, (bytes, bytearray)) and len(v) == 8:
                vals.append(struct.unpack("<d", bytes(v))[0])
            else:
                vals.append(v)
        out[f"f{k}"] = vals
    return out

def buff_decode(b):
    if b is None: return None
    f = H.parse_pb(bytes(b))
    return {"buffsAvailable": f.get(1, [0])[0],
            "buffsSpent": f.get(2, [0])[0],
            "hasBonusBuffs": bool(f.get(3, [0])[0]),
            "coefficients": floats(bytes(f[4][0])) if 4 in f else None,
            "fields": sorted(f)}

def money_decode(b):
    if b is None: return None
    f = H.parse_pb(bytes(b))
    out = {}
    for k in sorted(f):
        out[f"f{k}"] = [x if isinstance(x, int) else
                        (s(x) if isinstance(x, (bytes, bytearray)) and
                         all(32 <= c < 127 for c in x) else bytes(x).hex())
                        for x in f[k]]
    return out

def rewards_decode(b):
    if b is None: return None
    f = H.parse_pb(bytes(b))
    out = {}
    for k in sorted(f):
        rf = H.parse_pb(bytes(f[k][0]))
        out[f"f{k}"] = {"money": money_decode(rf[1][0]) if 1 in rf else None,
                        "fields": sorted(rf)}
    return out

def decode(label, d):
    f = H.parse_pb(d or b"")
    if label == "sc-status":
        return {"successful": bool(f.get(1, [0])[0]),
                "error": s(f[2][0]) if 2 in f else None,
                "buffStatus": buff_decode(f[3][0]) if 3 in f else None,
                "lootboxMilestones": [list(x) if isinstance(x,(bytes,bytearray)) else x for x in f.get(4, [])],
                "lootBoxOfferId": s(f[5][0]) if 5 in f else None,
                "fields": sorted(f)}
    if label == "pizza-create":
        return {"rewards": rewards_decode(f[1][0]) if 1 in f else None,
                "buffStatus": buff_decode(f[2][0]) if 2 in f else None,
                "fields": sorted(f)}
    if label == "fruit-request":
        return {"questId": s(f[1][0]) if 1 in f else None,
                "items_raw": [bytes(x).hex() if isinstance(x, (bytes, bytearray)) else x for x in f.get(2, [])],
                "amounts_raw": [bytes(x).hex() if isinstance(x, (bytes, bytearray)) else x for x in f.get(3, [])],
                "rewards": rewards_decode(f[4][0]) if 4 in f else None,
                "timeout": f.get(5, [None])[0],
                "xpToReceive": f.get(6, [None])[0],
                "buffStatus": buff_decode(f[7][0]) if 7 in f else None,
                "fields": sorted(f)}
    if label == "hwn-getxp":
        xp = H.parse_pb(bytes(f[2][0])) if 2 in f else {}
        return {"eid": f.get(1, [None])[0],
                "xpReward": {f"f{k}": xp[k] for k in sorted(xp)},
                "fields": sorted(f)}
    if label == "tc-cap":
        return {f"f{k}": [s(x) if isinstance(x, (bytes, bytearray)) else x
                           for x in f[k]] for k in sorted(f)}
    return {"fields": sorted(f)}

async def req(acc, label, name, data, expect_names, timeout=10):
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
    await asyncio.sleep(1.5)
    rec = {"label": label, "req_name": name, "data_hex": data.hex(),
           "resp_ada": bool(got),
           "resp_name": got[1] if got else None,
           "resp_len": len(got[2]) if got else None,
           "resp_hex": got[2].hex() if got else None,
           "decoded": decode(label, got[2]) if got else None}
    RESULT["requests"].append(rec)
    H.log("RESP", label, got[1] if got else "TIDAK ADA",
          len(got[2]) if got else "")
    if got:
        print(f"RESP_HEX {label} {got[1]} hex={got[2].hex()}", flush=True)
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
        await req(a, "sc-status", "sc", H.pb_int(1, 0), {"sc"})
        await req(a, "pizza-create", "pizza", H.pb_int(1, 2),
                  {"pizza_created"})
        await req(a, "fruit-request", "fruit",
                  H.pb_int(1, 0) + H.pb_int(3, 1),
                  {"fruit-quest-created", "fruit-quest-limit"})
        await req(a, "hwn-getxp", "hwn", H.pb_int(1, 7), {"hwn"})
        # tc cap info: eid0 f2 ? f3 spec{f1,f2} (bentuk dari log client)
        for _spec_id in (0, 1, 2, 3):
            spec = H.pb_int(1, _spec_id) + H.pb_int(2, 0)
            tc_data = H.pb_int(1, 0) + bytes([(3 << 3) | 2, len(spec)]) + spec
            await req(a, "tc-cap", "tc", tc_data, {"tc"})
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
