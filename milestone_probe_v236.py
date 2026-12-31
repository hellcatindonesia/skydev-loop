#!/usr/bin/env python3
# Probe milestone lootbox buff server ASLI v236, akun tes Bartes.
# Alur: sc status -> lb info/probability (baca) -> selesaikan pizza
# (create/start/tunggu/finish tanpa iklan) sampai milestone buff
# berikutnya (maks 3x) -> sc lagi -> bila milestone tercapai run ini,
# klaim kotak lewat lb BuyLootBox painter-lootbox-parent rev5.
# Semua respons dicetak hex + decode ringkas. Kredensial env secret
# sementara, tidak dicetak.
import asyncio, json, os, time
import house_template_probe as H
import lookup_uuid as L

RESULT = {"requests": []}
MILESTONES = [3, 6, 10]

def s(v):
    return v.decode("utf-8", "replace") if isinstance(v, (bytes, bytearray)) else v

def generic(b):
    if b is None: return None
    f = H.parse_pb(bytes(b))
    out = {}
    for k in sorted(f):
        vals = []
        for v in f[k]:
            if isinstance(v, (bytes, bytearray)):
                t = s(v)
                vals.append(t if t and all(32 <= ord(c) < 127 for c in t)
                            else bytes(v).hex())
            else:
                vals.append(v)
        out[f"f{k}"] = vals
    return out

def buff_decode(b):
    if b is None: return None
    f = H.parse_pb(bytes(b))
    return {"available": f.get(1, [0])[0], "spent": f.get(2, [0])[0],
            "fields": sorted(f)}

def quest_reward_decode(b):
    if b is None: return None
    f = H.parse_pb(bytes(b))
    out = {"fields": sorted(f),
           "money": generic(f[1][0]) if 1 in f else None,
           "earnedPetXp": f.get(3, [None])[0],
           "currentPetXp": f.get(4, [None])[0]}
    if 2 in f:
        lf = H.parse_pb(bytes(f[2][0]))
        out["lootbox"] = {"fields": sorted(lf),
                          "lootBoxId": lf.get(1, [None])[0],
                          "money": generic(lf[2][0]) if 2 in lf else None,
                          "items_raw": [bytes(x).hex() if isinstance(x, (bytes, bytearray)) else x
                                        for x in lf.get(3, [])]}
    return out

def decode(label, d):
    f = H.parse_pb(d or b"")
    if label.startswith("sc-"):
        return {"buffStatus": buff_decode(f[3][0]) if 3 in f else None,
                "milestones_raw": [bytes(x).hex() if isinstance(x, (bytes, bytearray)) else x
                                   for x in f.get(4, [])],
                "offer": s(f[5][0]) if 5 in f else None,
                "fields": sorted(f)}
    if label.startswith("pizza-started"):
        return {"questId": s(f[1][0]) if 1 in f else None,
                "xpToReceive": f.get(3, [None])[0],
                "fields": sorted(f)}
    if label.startswith("pizza-finished"):
        return {"questId": s(f[1][0]) if 1 in f else None,
                "wallet": generic(f[3][0]) if 3 in f else None,
                "questReward": quest_reward_decode(f[4][0]) if 4 in f else None,
                "scoreReward": generic(f[5][0]) if 5 in f else None,
                "fields": sorted(f)}
    return generic(d)

async def req(acc, label, name, data, expect_names, timeout=12):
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
    await asyncio.sleep(1.2)
    rec = {"label": label, "req_name": name, "data_hex": data.hex(),
           "resp_ada": bool(got), "resp_name": got[1] if got else None,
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

def spent_of(rec):
    try:
        return int(rec["decoded"]["buffStatus"]["spent"])
    except Exception:
        return None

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
        sc0 = await req(a, "sc-awal", "sc", H.pb_int(1, 0), {"sc"})
        spent = spent_of(sc0)
        print("BUFF_SPENT_AWAL", spent, flush=True)
        # lb baca: info eid0, probability eid1 id49 painter
        await req(a, "lb-info", "lb", H.pb_int(1, 0), {"lb"})
        await req(a, "lb-probability", "lb",
                  H.pb_int(1, 1) + H.pb_int(2, 49) +
                  H.pb_str(3, "painter"), {"lb"})
        if spent is None:
            print("spent tidak terbaca, berhenti"); return 1
        nxt = next((m for m in MILESTONES if m > spent), None)
        if nxt is None:
            print("milestone habis hari ini spent", spent); return 0
        need = min(3, nxt - spent)
        print("MILESTONE_BERIKUTNYA", nxt, "finish_perlu", need, flush=True)
        reached = False
        for i in range(need):
            await req(a, f"pizza-create-{i+1}", "pizza",
                      H.pb_int(1, 2), {"pizza_created"})
            start_data = (H.pb_int(1, 0) + H.pb_int(2, 120) +
                          H.pb_int(3, 1) +
                          bytes([0x22, 3, 1, 2, 3]))
            st = await req(a, f"pizza-started-{i+1}", "pizza",
                           start_data, {"pizza_started"})
            qid = (st["decoded"] or {}).get("questId")
            if not qid:
                print("questId kosong, berhenti"); break
            await asyncio.sleep(7)
            fin_data = (H.pb_int(1, 1) +
                        H.pb_str(2, qid) +
                        H.pb_int(3, 60) + H.pb_int(4, 1) +
                        H.pb_int(6, 1))
            await req(a, f"pizza-finished-{i+1}", "pizza",
                      fin_data, {"pizza_finished"})
            sc = await req(a, f"sc-sesudah-{i+1}", "sc",
                           H.pb_int(1, 0), {"sc"})
            spent = spent_of(sc)
            print("BUFF_SPENT_SESUDAH", i + 1, spent, flush=True)
            if spent is not None and spent >= nxt:
                reached = True; break
        RESULT["milestone_reached"] = reached
        if reached:
            buy_data = (H.pb_int(1, 2) +
                        H.pb_str(2, "painter-lootbox-parent") +
                        H.pb_int(3, 5))
            await req(a, "lb-buy-painter", "lb", buy_data, {"lb"},
                      timeout=15)
            await req(a, "sc-akhir", "sc", H.pb_int(1, 0), {"sc"})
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
