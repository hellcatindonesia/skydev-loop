#!/usr/bin/env python3
# pet_tutorial_probe.py — probe akun BARU di server PK XD ASLI:
# tangkap urutan frame alur tutorial pet (page/pet, buy pet-pod-starter,
# incubate eid9, accelerate eid8, activate eid4, dex eid22).
# Satu akun baru, satu telur tutorial, tanpa beli berbayar.
# Kredensial dari env TEST_EMAIL/TEST_PASSWORD, tidak pernah dicetak.
import asyncio, json, os, struct, sys, time
import lookup_uuid as L
import gift_diag as G
import register_diag as R
from buyoffer_diag import build_buyoffer_payload

T0 = time.time()
CAP = []

def pb_int(f, v): return bytes([(f << 3) | 0]) + L.varint(v)
def pb_str(f, s):
    b = s.encode(); return bytes([(f << 3) | 2]) + L.varint(len(b)) + b
def pb_msg(f, b): return bytes([(f << 3) | 2]) + L.varint(len(b)) + b

def decode_generic(data, depth=0):
    """Decode protobuf generik rekursif -> struktur JSON-able."""
    out = []
    for fno, wt, v in G._raw_fields(data):
        if wt == 0:
            out.append([fno, "varint", v])
        elif wt == 5:
            out.append([fno, "f32", struct.unpack("<f", v)[0]])
        elif wt == 1:
            out.append([fno, "f64", struct.unpack("<d", v)[0]])
        elif wt == 2:
            item = [fno, "bytes", len(v)]
            try:
                s = v.decode("utf-8")
                if s and all(32 <= ord(c) < 127 or c in "\n\t" for c in s):
                    item.append(s)
            except Exception:
                pass
            if depth < 4 and len(v) > 1:
                sub = decode_generic(v, depth + 1)
                # hanya anggap submessage bila parse menghabiskan byte
                if sub:
                    item.append(sub)
            out.append(item)
    return out

def catat(arah, label, frame):
    name, data = G.decode_room_event(frame)
    rec = {"t": round(time.time() - T0, 3), "arah": arah, "label": label,
           "event": name, "hex": frame.hex()}
    if data:
        rec["data_hex"] = data.hex()
        rec["decode"] = decode_generic(data)
    CAP.append(rec)
    print(f"[{rec['t']:8.3f}] {arah} {label} event={name!r} len={len(frame)}")
    if data:
        print("   decode:", json.dumps(rec["decode"], ensure_ascii=False)[:3000])
    sys.stdout.flush()
    return name, data

def drain(fr, label, seconds):
    for f in fr.drain(seconds):
        if f == b"\x01":
            continue
        catat("S->C", label, f)

def kirim(sock, label, event, data):
    frame = L.build_room_event_varint(event, data)
    catat("C->S", label, frame[4:])
    sock.sendall(frame)

async def main():
    email = os.getenv("TEST_EMAIL", "").strip()
    password = os.getenv("TEST_PASSWORD", "")
    if not email or not password:
        print("[!] TEST_EMAIL/TEST_PASSWORD wajib"); return 1
    L.VERSION, L.GAME_PROTOCOL = "1.95.4", "1.95.0"
    L.HEADERS_BASE = {**L.HEADERS_BASE, "X-Protocol-Version": "1.95.0"}
    R.VERSION, R.GAME_PROTOCOL = "1.95.4", "1.95.0"
    print(f"[*] versi game={L.VERSION} protokol={L.GAME_PROTOCOL}")

    if os.getenv("MODE") in ("lanjut", "hatch"):
        device_id = os.getenv("DEVICE_ID","")
        jwt, alloc = await R.email_login_jwt(email, password, device_id)
        if not jwt:
            print("[!] email login gagal"); return 1
        return await sesi(jwt, alloc, device_id, os.getenv("PET_ID",""))
    reg = await R.http_register()
    if not reg:
        print("[!] registrasi tamu gagal"); return 1
    _e, _p, device_id, guest_jwt, alloc = reg
    print(f"[*] tamu terdaftar device={device_id}")
    print(f"DEVICE_ID={device_id}")

    name_out, err = R.tcp_nickname(guest_jwt, alloc, device_id)
    print(f"[*] nickname: {name_out!r} err={err!r}")
    if not name_out:
        print("[!] SET nickname gagal — berhenti"); return 1

    ok = await R.http_link_email(email, password, device_id, guest_jwt)
    print(f"[*] link email: {ok}")
    jwt, alloc = await R.email_login_jwt(email, password, device_id)
    if not jwt:
        print("[!] email login gagal"); return 1
    return await sesi(jwt, alloc, device_id, "", name_out)

async def sesi(jwt, alloc, device_id, pet_id_preset='', name_out=''):
    host, port = L.find_host_port(alloc)
    print(f"[*] alokasi {host}:{port}")
    sock, pid = L.tcp_connect(host, port)
    if sock is None:
        print("[!] TCP gagal"); return 1
    fr = G.FrameReader(sock)
    sock.sendall(L.build_login_frame(jwt))
    print("[*] login frame terkirim")
    drain(fr, "login-window", 5)
    kirim(sock, "send-device-id", "Analytics/deviceId", device_id.encode())
    drain(fr, "sesudah-device-id", 3)

    # 1) page/pet + eid pra-telur seperti client asli
    inner = pb_int(1, 0) + pb_str(2, "eggs-store-0_1_86")
    page_req = pb_int(1, 0) + pb_str(2, "") + pb_int(3, 100) + pb_msg(4, inner)
    kirim(sock, "page-pet-awal", "page/pet", page_req)
    drain(fr, "page-pet-awal-resp", 5)
    for eid in (6, 19, 24, 13, 12, 22):
        kirim(sock, f"pet-eid{eid}-pra", "pet", pb_int(1, eid))
        drain(fr, f"pet-eid{eid}-pra-resp", 3)

    # 2) buy pet-pod-starter (gratis tutorial), kecuali mode lanjut
    if not pet_id_preset:
        payload = build_buyoffer_payload("pet-pod-starter", 1, "pet-shop-v1",
                                         "regular-pet-pods")
        kirim(sock, "buy-pet-pod-starter", "buy", payload)
        drain(fr, "buy-resp", 6)

    # cari petId dari tangkapan (UUID di frame d/pet)
    import re
    pet_id = pet_id_preset or None
    for rec in CAP:
        if rec["event"] != "d":
            continue
        for fno, wt, v in G._raw_fields(bytes.fromhex(rec["data_hex"])):
            if fno == 11 and wt == 2:
                for f2, wt2, v2 in G._raw_fields(v):
                    if f2 == 3 and wt2 == 2:
                        pet_id = v2.decode()
    print(f"[*] petId kandidat terakhir: {pet_id}")
    if not pet_id:
        print("[!] tidak ada petId dari buy — berhenti di sini")
        print("CAPTURE_JSON:" + json.dumps(CAP))
        return 0

    if os.getenv("MODE") == "hatch":
        # telur sudah incubate dari run sebelumnya, progress=1
        kirim(sock, "openpod-eid7", "pet", pb_int(1, 7) + pb_str(2, pet_id))
        drain(fr, "openpod-resp14+sesudah", 10)
    else:
        # 3) incubate eid9 (f2 petId)
        kirim(sock, "incubate-eid9", "pet", pb_int(1, 9) + pb_str(2, pet_id))
        drain(fr, "incubate-resp27", 5)
        # 4) accelerate eid8 (f2 petId, f3 type=0)
        kirim(sock, "accelerate-eid8", "pet",
              pb_int(1, 8) + pb_str(2, pet_id) + pb_int(3, 0))
        drain(fr, "accelerate-resp15+sesudah", 8)

    # 5) activate eid4
    kirim(sock, "activate-eid4", "pet", pb_int(1, 4) + pb_str(2, pet_id))
    drain(fr, "activate-resp12", 5)

    # 6) dex + page sesudah hatch
    kirim(sock, "dex-eid22-sesudah", "pet", pb_int(1, 22))
    drain(fr, "dex-resp", 4)
    kirim(sock, "page-pet-sesudah", "page/pet", page_req)
    drain(fr, "page-pet-sesudah-resp", 5)
    kirim(sock, "pet-eid6-sesudah", "pet", pb_int(1, 6))
    drain(fr, "pet-eid6-sesudah-resp", 4)

    sock.close()
    print("=" * 60)
    print(f"HASIL PROBE: nickname={name_out!r} petId={pet_id} frame={len(CAP)}")
    print("CAPTURE_JSON:" + json.dumps(CAP))
    return 0

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
