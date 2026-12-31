#!/usr/bin/env python3
# Probe READ-ONLY: lookup akun utama Bartes, house eid0 owner dia,
# tangkap layout rumah aktifnya (calon preset template bila aktif).
# Tanpa beli/edit/select/activate. Kredensial env secrets, tidak dicetak.
import asyncio, json, os, sys, time
import house_template_probe as H
import lookup_uuid as L

NAMES = ["MR・ノNEON늑BUNNY", "NEON BUNNY", "MR・ノNEON늑BUNNY#431", "SkyDev#431", "BUNNY#431"]

async def main():
    email = os.getenv("PROBE_A_EMAIL", "").strip()
    password = os.getenv("PROBE_A_PASSWORD", "")
    dev = os.getenv("DEVICE_ID_A", "")
    if not email or not password:
        print("[!] env kredensial wajib"); return 1
    H.SECRETS.extend([email, password])
    L.VERSION, L.GAME_PROTOCOL = "1.95.4", "1.95.0"
    L.HEADERS_BASE = {**L.HEADERS_BASE, "X-Protocol-Version": "1.95.0"}
    async with L.AsyncSession(impersonate="chrome110", verify=False) as session:
        a = await H.login_account(session, "A", email, password, dev)
        if not a:
            return 1
        hit = None
        for name in NAMES:
            frame = L.build_room_event_varint("friends", L.build_search_protobuf(name))
            t0 = H.now()
            a["sock"].sendall(frame); a["sock"].sendall(frame)
            end = time.time() + 12
            while time.time() < end and not hit:
                for t, sf in H.subframes_since(t0 - 0.05, "A"):
                    dec = L.decode_search_result(sf)
                    if dec and dec.get("success") and dec.get("uuid"):
                        hit = dec; break
                if not hit:
                    await asyncio.sleep(0.2)
            H.log("lookup", name, "->", hit)
            if hit:
                break
        if not hit:
            print("LOOKUP GAGAL semua varian nama"); return 2
        owner = hit["uuid"]
        await H.house_req(a, "visit-main-eid0", 0, owner, "get_home_response")
        await asyncio.sleep(3)
        a["reader"].stop_flag.set()
        try: a["sock"].close()
        except Exception: pass
        hasil = H.analyze([a])
        print("HASIL vars_ringkas:", json.dumps(hasil["vars_ringkas"], ensure_ascii=False))
        for hf in hasil["house_frames"]:
            print("HOUSE_FRAME", hf["t"], hf["viewer"], hf["event"],
                  json.dumps(hf["summary"], ensure_ascii=False)[:4000])
            print("HOUSE_DATA_HEX", hf["data_hex"])
        blob = json.dumps(hasil, ensure_ascii=False)
        for s in H.SECRETS:
            if s and s in blob:
                blob = blob.replace(s, "<redacted>")
        print("CAPTURE_JSON:" + blob)
    return 0

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
