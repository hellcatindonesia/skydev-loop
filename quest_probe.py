#!/usr/bin/env python3
# quest_probe.py — probe data QUEST HappyCricket di server asli.
# Read-only murni: login + Analytics/deviceId (setup sesi, sama seperti
# account_full_probe), lalu HANYA tiga request baca:
#   "quests"      eid0 RetrieveQuests  pb_int(1,0)
#   "onboarding"  eid2                 pb_int(1,2)+pb_str(2,"ID")
#   "socialQuest" eid1                 pb_int(1,1)
# Tanpa collect, tanpa trigger, tanpa ubah state. Kredensial env, tidak dicetak.
import asyncio, json, os, struct, sys, time
import lookup_uuid as L
import gift_diag as G
import register_diag as R

T0 = time.time(); CAP = []
def pb_int(f, v): return bytes([(f << 3) | 0]) + L.varint(v)
def pb_str(f, s):
    b = s.encode(); return bytes([(f << 3) | 2]) + L.varint(len(b)) + b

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
            if depth < 6 and len(v) > 1:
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
    if data: print("   decode:", json.dumps(rec["decode"], ensure_ascii=False)[:20000])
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
    print("ALLOC_KEYS:", sorted(alloc.keys()) if isinstance(alloc, dict) else type(alloc))
    host, port = L.find_host_port(alloc)
    print(f"[*] alokasi {host}:{port}")
    sock, pid = L.tcp_connect(host, port)
    if sock is None: print("[!] TCP gagal"); return 1
    fr = G.FrameReader(sock)
    sock.sendall(L.build_login_frame(jwt)); print("[*] login frame terkirim")
    drain(fr, "login-window", 8)
    kirim(sock, "send-device-id", "Analytics/deviceId", device_id.encode())
    drain(fr, "sesudah-device-id", 3)
    # HANYA tiga request baca quest
    kirim(sock, "quests-eid0", "quests", pb_int(1,0))
    drain(fr, "quests-eid0-resp", 6)
    kirim(sock, "onboarding-eid2", "onboarding", pb_int(1,2)+pb_str(2,"ID"))
    drain(fr, "onboarding-eid2-resp", 6)
    kirim(sock, "socialQuest-eid1", "socialQuest", pb_int(1,1))
    drain(fr, "socialQuest-eid1-resp", 6)
    drain(fr, "ekor", 5)
    sock.close()
    print("="*60); print(f"HASIL frame={len(CAP)}")
    print("CAPTURE_JSON:" + json.dumps(CAP))
    return 0

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
