#!/usr/bin/env python3
# account_full_probe.py — probe data akun LENGKAP HappyCricket di server asli.
# Read-only: login, tangkap semua frame, kirim request baca yang client asli
# kirim (page/pet, pet eid, onboarding baca, profile, progression, dll).
# Tanpa beli, tanpa hatch, tanpa ubah state. Kredensial env, tidak dicetak.
import asyncio, json, os, struct, sys, time
import lookup_uuid as L
import gift_diag as G
import register_diag as R

T0 = time.time(); CAP = []
def pb_int(f, v): return bytes([(f << 3) | 0]) + L.varint(v)
def pb_str(f, s):
    b = s.encode(); return bytes([(f << 3) | 2]) + L.varint(len(b)) + b
def pb_msg(f, b): return bytes([(f << 3) | 2]) + L.varint(len(b)) + b

def decode_generic(data, depth=0):
    out = []
    for fno, wt, v in G._raw_fields(data):
        if wt == 0: out.append([fno, "varint", v])
        elif wt == 5: out.append([fno, "f32", struct.unpack("<f", v)[0]])
        elif wt == 1: out.append([fno, "f64", struct.unpack("<d", v)[0]])
        elif wt == 2:
            item = [fno, "bytes", len(v)]
            try:
                s = v.decode("utf-8")
                if s and all(32 <= ord(c) < 127 or c in "\n\t" for c in s):
                    item.append(s)
            except Exception: pass
            if depth < 4 and len(v) > 1:
                sub = decode_generic(v, depth + 1)
                if sub: item.append(sub)
            out.append(item)
    return out

def catat(arah, label, frame):
    name, data = G.decode_room_event(frame)
    rec = {"t": round(time.time()-T0,3), "arah": arah, "label": label,
           "event": name, "hex": frame.hex()}
    if data:
        rec["data_hex"] = data.hex()
        rec["decode"] = decode_generic(data)
    CAP.append(rec)
    print(f"[{rec['t']:8.3f}] {arah} {label} event={name!r} len={len(frame)}")
    if data: print("   decode:", json.dumps(rec["decode"], ensure_ascii=False)[:2500])
    sys.stdout.flush(); return name, data

def drain(fr, label, seconds):
    for f in fr.drain(seconds):
        if f != b"\x01": catat("S->C", label, f)

def kirim(sock, label, event, data):
    frame = L.build_room_event_varint(event, data)
    catat("C->S", label, frame[4:]); sock.sendall(frame)

async def main():
    email = os.getenv("TEST_EMAIL","").strip(); password = os.getenv("TEST_PASSWORD","")
    device_id = os.getenv("DEVICE_ID","")
    if not email or not password: print("[!] env wajib"); return 1
    L.VERSION, L.GAME_PROTOCOL = "1.95.4", "1.95.0"
    L.HEADERS_BASE = {**L.HEADERS_BASE, "X-Protocol-Version": "1.95.0"}
    R.VERSION, R.GAME_PROTOCOL = "1.95.4", "1.95.0"
    jwt, alloc = await R.email_login_jwt(email, password, device_id)
    if not jwt: print("[!] login gagal"); return 1
    # alokasi: kunci saja + host/port, token tidak dicetak
    print("ALLOC_KEYS:", sorted(alloc.keys()) if isinstance(alloc, dict) else type(alloc))
    def redact(o):
        if isinstance(o, dict):
            return {k: ("<redacted>" if any(x in k.lower() for x in
                    ("token","jwt","secret","password")) else redact(v))
                    for k,v in o.items()}
        if isinstance(o, list): return [redact(x) for x in o]
        return o
    print("ALLOC_REDACTED:", json.dumps(redact(alloc))[:3000])
    host, port = L.find_host_port(alloc)
    print(f"[*] alokasi {host}:{port}")
    sock, pid = L.tcp_connect(host, port)
    if sock is None: print("[!] TCP gagal"); return 1
    fr = G.FrameReader(sock)
    sock.sendall(L.build_login_frame(jwt)); print("[*] login frame terkirim")
    drain(fr, "login-window", 8)
    kirim(sock, "send-device-id", "Analytics/deviceId", device_id.encode())
    drain(fr, "sesudah-device-id", 3)
    # request baca persis pola client asli (log mini v55)
    page_req = bytes.fromhex("186422131211656767732d73746f72652d305f315f3836")
    kirim(sock, "page-pet", "page/pet", page_req); drain(fr, "page-pet-resp", 5)
    for eid in (6,19,24,13,12,22,28):
        kirim(sock, f"pet-eid{eid}", "pet", pb_int(1,eid)); drain(fr, f"pet-eid{eid}-resp", 3)
    for label,event,data in [
        ("profile-5","profile_update",pb_int(1,5)),
        ("profile-10","profile_update",pb_int(1,10)),
        ("progression","progression",pb_str(2,"1.0.0")),
        ("friends","friends",b""),
        ("fetch-events","fetch_events",b""),
        ("time","time",b""),
        ("outfit","outfit",b""),
        ("powerup","powerup",pb_int(1,1)),
        ("petneed","petneed",pb_int(1,1)),
        ("clan-14","clan",pb_int(1,14)),
        ("clan-11","clan",pb_int(1,11)),
    ]:
        kirim(sock,label,event,data); drain(fr,label+"-resp",3)
    drain(fr,"ekor",5)
    sock.close()
    print("="*60); print(f"HASIL frame={len(CAP)}")
    print("CAPTURE_JSON:" + json.dumps(CAP))
    return 0

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
