#!/usr/bin/env python3
# Probe MinigameTotem (mgt) server ASLI v256, akun tes Bartes, READ-ONLY:
# tangkap push mgt saat login + request GetActiveTotems (eid0, data kosong
# proto3) -> ActiveTotemsResponse eid1 daftar TotemEntry
# {f1 LobbyType, f2 VariantId, f3 Placement}. Tanpa join matchmaking.
import asyncio, json, os, time
import house_template_probe as H
import lookup_uuid as L

RESULT = {"requests": []}

def s(v):
    return v.decode("utf-8", "replace") if isinstance(v, (bytes, bytearray)) else v

def decode_mgt(d):
    f = H.parse_pb(d or b"")
    totems = []
    for e in f.get(2, []):
        ef = H.parse_pb(bytes(e))
        totems.append({"lobbyType": ef.get(1, [0])[0],
                       "variantId": s(ef[2][0]) if 2 in ef else "",
                       "placement": ef.get(3, [0])[0],
                       "fields": sorted(ef), "hex": bytes(e).hex()})
    return {"eventId": f.get(1, [0])[0], "totems": totems,
            "fields": sorted(f)}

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
        await asyncio.sleep(4)
        RESULT["user_id"] = a["user_id"]
        # push mgt spontan saat login?
        push = []
        for t, sf in H.subframes_since(0, "T"):
            ev, d = H.ev_name(sf)
            if ev == "mgt":
                push.append({"t": t, "len": len(d or b""),
                             "decoded": decode_mgt(d or b""),
                             "hex": (d or b"").hex()})
        RESULT["push_login"] = push
        print("PUSH_LOGIN_MGT", json.dumps(push, ensure_ascii=False), flush=True)
        # request GetActiveTotems: eid0 -> data kosong; varian eksplisit 08 00
        for label, data in (("mgt-kosong", b""), ("mgt-eid0", bytes([0x08, 0x00]))):
            frame = L.build_room_event_varint("mgt", data)
            t_req = H.now()
            a["sock"].sendall(frame)
            got = None; end = time.time() + 12
            while time.time() < end and got is None:
                for t, sf in H.subframes_since(t_req - 0.05, "T"):
                    ev, d = H.ev_name(sf)
                    if ev == "mgt":
                        got = (t, d or b""); break
                if got is None: await asyncio.sleep(0.1)
            rec = {"label": label, "data_hex": data.hex(),
                   "resp_ada": bool(got),
                   "resp_len": len(got[1]) if got else None,
                   "decoded": decode_mgt(got[1]) if got else None,
                   "resp_hex": got[1].hex() if got else None}
            RESULT["requests"].append(rec)
            print("DECODED_JSON " + label + ":" +
                  json.dumps(rec["decoded"], ensure_ascii=False), flush=True)
            await asyncio.sleep(1.0)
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
