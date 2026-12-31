#!/usr/bin/env python3
# Probe READ-ONLY merge pet server ASLI v230 (private server v229+).
# Akun tes Bartes via env secret sementara, tidak dicetak.
# HANYA request baca: pet eid33 MergeRecipesRequest -> resp41,
# pet eid32 MergePlusConfigRequest -> resp40, lalu eid33 ulang
# (cek grant baterai kunjungan pertama hanya sekali).
# TIDAK merge (eid31/34 tidak dikirim), TIDAK beli, TIDAK habiskan mata uang.
# Snapshot wallet (var wa) + owned (var p, pasangan id/qty) sebelum/sesudah
# tiap request; semua event di jendela request dicatat.
# Skema wire dump 1.95.0 (dump_1_vw4o.cs):
#  MergeRecipesResponse{1 eventId, 2 recipes rep MergeRecipe}
#  MergeRecipe{1 id,2 ingredients rep,3 sameType,4 sameMutation,
#              5 batteryId,6 batteryCost,7 price Money,8 result}
#  MergeIngredient{1 petTypes rep int,2 level MergeLevel(0 Teen,1 Mutated,
#              2 MergePlus),3 mutationRule(0 Any,1 Classic,2 Named),
#              4 mutationName}
#  MergeResult{1 petType opt,2 mutationLevel,3 mutationRule(0 RandomClassic,
#              1 PlayerChoice,2 Fixed,3 KeepInput),4 boosted double,
#              5 mutationName}
#  MergePlusConfigResponse{1 eventId,2 classic MergePlusBatteryCost,
#              3 eventCosts rep,4 price Money}
#  MergePlusBatteryCost{1 mutationName,2 batteryId,3 quantity}
#  Money{1 coins,2 gems,3 tickets, ...field lain dicatat apa adanya}
import asyncio, json, os, struct, time
import house_template_probe as H
import lookup_uuid as L

RESULT = {"snapshots": {}, "requests": [], "diffs": {}}
LEVEL = {0: "Teen", 1: "Mutated", 2: "MergePlus"}
ING_RULE = {0: "AnyMutation", 1: "ClassicMutation", 2: "NamedMutation"}
RES_RULE = {0: "RandomClassicMutation", 1: "PlayerChoiceMutation",
            2: "FixedMutation", 3: "KeepInputMutation"}

def latest_vars(viewer, pid):
    out = {}
    with H.LOCK: snap = list(H.RAW)
    for t, v, f in snap:
        if v != viewer: continue
        for sf in H.split_batch(f):
            for p, key, tval, sumber in H.var_entries(sf):
                if p == pid: out[key] = (t, tval, sumber)
    return out

def money_decode(b):
    f = H.parse_pb(b or b"")
    out = {f"f{k}": [x if isinstance(x, int) else bytes(x).hex()
                     for x in f[k]] for k in sorted(f)}
    out["coins_f1"] = f.get(1, [0])[0] if isinstance(f.get(1, [0])[0], int) else None
    out["gems_f2"] = f.get(2, [0])[0] if isinstance(f.get(2, [0])[0], int) else None
    out["tickets_f3"] = f.get(3, [0])[0] if isinstance(f.get(3, [0])[0], int) else None
    return out

def snapshot(acc, label):
    vs = latest_vars(acc["label"], acc["pid"])
    snap = {"t": H.now(), "var_keys": sorted(vs)}
    e = vs.get("wa")
    if e and e[1] and e[1][0] == 5:
        snap["wallet"] = money_decode(e[1][1:])
        snap["wallet_t"] = e[0]
    e = vs.get("p")
    if e and e[1] and e[1][0] == 6:
        raw = e[1][1:]
        ints = [struct.unpack(">i", raw[i:i+4])[0]
                for i in range(0, len(raw) - 3, 4)]
        pairs = {}
        for i in range(0, len(ints) - 1, 2):
            pairs[str(ints[i])] = ints[i + 1]
        snap["owned_pairs"] = pairs
        snap["owned_count"] = len(pairs)
        snap["owned_t"] = e[0]
    e = vs.get("m")
    if e: snap["nickname"] = H.typed_val(e[1]).get("val")
    RESULT["snapshots"][label] = snap
    H.log("SNAPSHOT", label, "wallet",
          {k: snap.get("wallet", {}).get(k)
           for k in ("coins_f1", "gems_f2", "tickets_f3")},
          "owned_count", snap.get("owned_count"))
    return snap

def diff_snap(a_label, b_label):
    a, b = RESULT["snapshots"][a_label], RESULT["snapshots"][b_label]
    d = {}
    wa, wb = a.get("wallet", {}), b.get("wallet", {})
    d["wallet"] = {k: [wa.get(k), wb.get(k)] for k in set(wa) | set(wb)
                   if wa.get(k) != wb.get(k)}
    pa, pb = a.get("owned_pairs", {}), b.get("owned_pairs", {})
    d["owned_berubah"] = {k: [pa.get(k), pb.get(k)]
                          for k in set(pa) | set(pb) if pa.get(k) != pb.get(k)}
    RESULT["diffs"][f"{a_label}->{b_label}"] = d
    H.log("DIFF", a_label, "->", b_label, json.dumps(d, ensure_ascii=False))
    return d

def s(v):
    return v.decode("utf-8", "replace") if isinstance(v, (bytes, bytearray)) else v

def ingredient_decode(b):
    f = H.parse_pb(b)
    types = []
    for v in f.get(1, []):
        if isinstance(v, int): types.append(v)
        else:
            i = 0
            while i < len(v):
                x, i = H.rv(bytes(v), i)
                if x is None: break
                types.append(x)
    lvl = f.get(2, [0])[0]
    rule = f.get(3, [0])[0]
    return {"petTypes": types, "level": lvl,
            "level_nama": LEVEL.get(lvl), "mutationRule": rule,
            "mutationRule_nama": ING_RULE.get(rule),
            "mutationName": s(f[4][0]) if 4 in f else None}

def result_decode(b):
    f = H.parse_pb(b)
    boosted = None
    if 4 in f:
        v = f[4][0]
        boosted = (struct.unpack("<d", bytes(v))[0]
                   if isinstance(v, (bytes, bytearray)) and len(v) == 8 else v)
    rule = f.get(3, [0])[0]
    return {"petType": f.get(1, [None])[0],
            "mutationLevel": f.get(2, [0])[0],
            "mutationRule": rule, "mutationRule_nama": RES_RULE.get(rule),
            "boostedPercentage": boosted,
            "mutationName": s(f[5][0]) if 5 in f else None}

def recipe_decode(b):
    f = H.parse_pb(b)
    return {"id": s(f[1][0]) if 1 in f else None,
            "ingredients": [ingredient_decode(bytes(x))
                            for x in f.get(2, [])],
            "sameType": bool(f.get(3, [0])[0]),
            "sameMutation": bool(f.get(4, [0])[0]),
            "batteryId": f.get(5, [0])[0],
            "batteryCost": f.get(6, [0])[0],
            "price": money_decode(bytes(f[7][0])) if 7 in f else None,
            "result": result_decode(bytes(f[8][0])) if 8 in f else None,
            "fields": sorted(f)}

def battery_cost_decode(b):
    f = H.parse_pb(b)
    return {"mutationName": s(f[1][0]) if 1 in f else None,
            "batteryId": f.get(2, [0])[0],
            "quantity": f.get(3, [0])[0]}

def window_events(acc, t_req):
    """Semua subframe sejak request: pet penuh, var milik sendiri ringkas,
    event lain nama+len (+hex bila kecil)."""
    out = []
    for t, sf in H.subframes_since(t_req - 0.05, acc["label"]):
        name, d = H.ev_name(sf)
        if name == "pet":
            f = H.parse_pb(d or b"")
            out.append({"t": t, "event": "pet",
                        "resp_eid": f.get(1, [None])[0],
                        "len": len(d or b""), "data_hex": (d or b"").hex()})
        elif name in ("tbulv", "tbugv", "tbulvb"):
            for pid, key, tval, sumber in H.var_entries(sf):
                if pid != acc["pid"]: continue
                ent = {"t": t, "event": name, "var_key": key,
                       "typed": H.typed_val(tval)}
                if key == "wa" and tval and tval[0] == 5:
                    ent["wallet"] = money_decode(tval[1:])
                if key == "p" and tval and tval[0] == 6:
                    raw = tval[1:]
                    ints = [struct.unpack(">i", raw[i:i+4])[0]
                            for i in range(0, len(raw) - 3, 4)]
                    ent["owned_count"] = len(ints) // 2
                out.append(ent)
        elif name:
            ent = {"t": t, "event": name, "len": len(d or b"")}
            if d and len(d) <= 512: ent["data_hex"] = d.hex()
            out.append(ent)
        else:
            out.append({"t": t, "opcode": sf[0] if sf else None,
                        "len": len(sf)})
    return out

async def pet_req(acc, label, eid, expect_resp, timeout=10):
    data = H.pb_int(1, eid)
    frame = L.build_room_event_varint("pet", data)
    t_req = H.now()
    H.REQ.append({"t": t_req, "viewer": acc["label"], "label": label,
                  "eid": eid, "data_hex": data.hex()})
    H.log("REQ", label, "pet eid", eid, "data_hex", data.hex())
    acc["sock"].sendall(frame)
    got = None; end = time.time() + timeout
    while time.time() < end and got is None:
        for t, sf in H.subframes_since(t_req - 0.05, acc["label"]):
            name, d = H.ev_name(sf)
            if name != "pet": continue
            f = H.parse_pb(d or b"")
            if f.get(1, [None])[0] == expect_resp:
                got = (t, d or b""); break
        if got is None: await asyncio.sleep(0.1)
    await asyncio.sleep(2.5)  # beri waktu grant/var susulan masuk
    rec = {"label": label, "eid": eid, "expect_resp": expect_resp,
           "t_req": t_req,
           "resp_ada": bool(got),
           "resp_t": got[0] if got else None,
           "resp_len": len(got[1]) if got else None,
           "resp_hex": got[1].hex() if got else None,
           "window": window_events(acc, t_req)}
    if got and expect_resp == 41:
        f = H.parse_pb(got[1])
        rec["decoded"] = {"eventId": f.get(1, [None])[0],
                          "recipes": [recipe_decode(bytes(x))
                                      for x in f.get(2, [])],
                          "fields": sorted(f)}
    if got and expect_resp == 40:
        f = H.parse_pb(got[1])
        rec["decoded"] = {
            "eventId": f.get(1, [None])[0],
            "classicMutationCost": (battery_cost_decode(bytes(f[2][0]))
                                    if 2 in f else None),
            "eventMutationCosts": [battery_cost_decode(bytes(x))
                                   for x in f.get(3, [])],
            "price": money_decode(bytes(f[4][0])) if 4 in f else None,
            "fields": sorted(f)}
    RESULT["requests"].append(rec)
    H.log("RESP", label, "resp", expect_resp,
          "ADA len" if got else "TIDAK ADA", len(got[1]) if got else "",
          "dt", round(got[0] - t_req, 3) if got else None)
    if got:
        print(f"RESP_HEX {label} resp{expect_resp} hex={got[1].hex()}",
              flush=True)
        print("DECODED_JSON " + label + ":" +
              json.dumps(rec.get("decoded"), ensure_ascii=False), flush=True)
    return rec

async def main():
    email = os.getenv("PROBE_EMAIL", "").strip()
    password = os.getenv("PROBE_PASSWORD", "")
    if not email or not password:
        print("[!] env kredensial wajib"); return 1
    H.SECRETS.extend([email, password])
    L.VERSION, L.GAME_PROTOCOL = "1.95.4", "1.95.0"
    L.HEADERS_BASE = {**L.HEADERS_BASE, "X-Protocol-Version": "1.95.0"}
    H.log("versi game/protokol:", L.VERSION, L.GAME_PROTOCOL)
    accounts = []
    async with L.AsyncSession(impersonate="chrome110", verify=False) as session:
        a = await H.login_account(session, "T", email, password, "")
        if not a:
            print("LOGIN akun tes GAGAL"); return 1
        accounts.append(a)
        await asyncio.sleep(3)
        RESULT["user_id"] = a["user_id"]; RESULT["alloc"] = a["alloc"]
        snapshot(a, "awal")
        await pet_req(a, "eid33-merge-recipes", 33, 41)
        snapshot(a, "sesudah-eid33")
        diff_snap("awal", "sesudah-eid33")
        await pet_req(a, "eid32-merge-plus-config", 32, 40)
        snapshot(a, "sesudah-eid32")
        diff_snap("sesudah-eid33", "sesudah-eid32")
        await pet_req(a, "eid33-ulang", 33, 41)
        snapshot(a, "sesudah-eid33-ulang")
        diff_snap("sesudah-eid32", "sesudah-eid33-ulang")
        diff_snap("awal", "sesudah-eid33-ulang")
    for acc in accounts:
        acc["reader"].stop_flag.set()
        try: acc["sock"].close()
        except Exception: pass
    blob = json.dumps(RESULT, ensure_ascii=False)
    for s_ in H.SECRETS:
        if s_ and s_ in blob: blob = blob.replace(s_, "<redacted>")
    print("RESULT_JSON:" + blob)
    return 0

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
