#!/usr/bin/env python3
# DIAG beli aksesoris pet 1x di server ASLI — bukti frame checkout persis.
# Item utama 2199 (1000 koin, pohon pets-inventory-0_2_92). Bila var p
# saat login membuktikan 2199 sudah dimiliki, pilih item koin-1000 lain
# dari peta harga pohon yang sama (probe run 52537401783) yang belum
# dimiliki. Bila saldo koin terbaca < 1000, TIDAK beli.
# Kirim RoomEvent "buy" TEPAT 1x (f2 Items packed, f3 StoreIds, tanpa
# f1 EventId=0). Tangkap SEMUA frame ~10 dtk sesudah kirim: urutan,
# nama event, hex, decode d field demi field (hadir vs absen), dan var
# pendamping tbulv/tbugv (p/wa/ap dll, pid sendiri vs pemain lain).
# Kredensial dari env, TIDAK pernah dicetak.
import argparse
import asyncio
import json
import os
import struct
import sys
import time

import lookup_uuid as L
import gift_diag as G
import buy_diag as B

STORE_ID = "pets-inventory-0_2_92"
# Item koin 1000 di pohon pets-inventory-0_2_92 (peta harga v103 dari
# probe server asli run 52537401783). 2199 = pilihan utama.
CANDIDATES_1000 = [2199, 2196, 993, 1000, 1007, 1008, 1013, 1014, 1021]
PRICE_COINS = 1000
POST_BUY_SECONDS = 10.0
LOGIN_CAPTURE_SECONDS = 10.0


def decode_event_frame(frame):
    """(type_byte, event_name|None, payload_bytes). Event 0x05/0x08:
    varint len nama + nama + payload. Lainnya: payload = sisa frame."""
    if not frame:
        return None, None, b""
    t = frame[0]
    if t in (0x05, 0x08) and len(frame) >= 2:
        ln, m = L.read_varint(frame, 1)
        if ln is not None and 1 + m + ln <= len(frame):
            try:
                name = frame[1 + m:1 + m + ln].decode("utf-8")
            except Exception:
                name = None
            if name is not None:
                return t, name, frame[1 + m + ln:]
    return t, None, frame[1:]


def decode_typed(data):
    """Typed value user-variable: 1=str, 2=int32BE, 3=byte, 4=bool,
    5=bytes, 6=list int32BE. Kembalikan (type, value)."""
    if not data:
        return None, None
    t = data[0]
    body = data[1:]
    if t == 1:
        return t, body.decode("utf-8", "replace")
    if t == 2 and len(body) >= 4:
        return t, struct.unpack(">i", body[:4])[0]
    if t == 3 and body:
        return t, body[0]
    if t == 4 and body:
        return t, bool(body[0])
    if t == 5:
        return t, body
    if t == 6:
        vals = [struct.unpack(">i", body[i:i + 4])[0]
                for i in range(0, len(body) - 3, 4)]
        return t, vals
    return t, body


def decode_var_payload(payload):
    """Payload tbulv/tbugv: int32BE pid + int32BE keyLen + key + typed."""
    if len(payload) < 8:
        return None
    pid = struct.unpack(">i", payload[:4])[0]
    klen = struct.unpack(">i", payload[4:8])[0]
    if klen < 0 or 8 + klen > len(payload):
        return None
    try:
        key = payload[8:8 + klen].decode("utf-8")
    except Exception:
        return None
    ttype, value = decode_typed(payload[8 + klen:])
    return {"pid": pid, "key": key, "typed_type": ttype, "value": value}


def money_summary(buf):
    try:
        return B.parse_money(buf)
    except Exception as exc:
        return {"parse_error": str(exc), "hex": buf.hex()}


def var_summary(var, own_pid, focus_item=None):
    """Ringkasan JSON-able satu var; p/wa/ap diurai, lain dipotong."""
    if var is None:
        return None
    key, ttype, value = var["key"], var["typed_type"], var["value"]
    out = {"pid": var["pid"], "own": var["pid"] == own_pid,
           "key": key, "typed_type": ttype}
    if key == "p" and isinstance(value, list):
        pairs = [(value[i], value[i + 1])
                 for i in range(0, len(value) - 1, 2)]
        out["pairs_count"] = len(pairs)
        out["odd_tail"] = value[-1] if len(value) % 2 else None
        if focus_item is not None:
            out["focus_item_qty"] = dict(pairs).get(focus_item)
        out["candidates_owned"] = {
            str(c): dict(pairs).get(c) for c in CANDIDATES_1000}
    elif key == "wa" and isinstance(value, (bytes, bytearray)):
        out["money"] = money_summary(bytes(value))
        out["value_hex"] = bytes(value).hex()
    elif isinstance(value, (bytes, bytearray)):
        out["value_len"] = len(value)
        out["value_hex_head"] = bytes(value)[:64].hex()
    elif isinstance(value, list):
        out["value_len"] = len(value)
        out["value_head"] = value[:20]
    elif isinstance(value, str):
        out["value"] = value[:200]
    else:
        out["value"] = value
    return out


def decode_d_fields(data):
    """Decode respons 'd' field demi field, urutan + hadir/absen persis."""
    fields = []
    for fno, wt, v in B._fields(data):
        rec = {"field": fno, "wire_type": wt}
        if wt == 0:
            rec["varint"] = v
            if fno == 1:
                rec["bool"] = bool(v)
        elif wt == 2:
            rec["len"] = len(v)
            rec["hex"] = v.hex()
            if fno == 2 or fno == 7:
                rec["string"] = v.decode("utf-8", "replace")
            elif fno in (4, 5, 8):
                rec["money"] = money_summary(v)
            elif fno == 6:
                items = []
                i = 0
                while i < len(v):
                    item, i = B._read_varint(v, i)
                    items.append(item)
                rec["items"] = items
        else:
            rec["hex"] = v.hex() if isinstance(v, (bytes, bytearray)) else v
        fields.append(rec)
    present = [f["field"] for f in fields]
    return {"fields_in_order": fields, "present": present,
            "absent_1_8": [n for n in range(1, 9) if n not in present],
            "parsed": B.parse_buy_response(data)}


class Capture:
    def __init__(self, own_pid):
        self.own_pid = own_pid
        self.t0 = time.time()
        self.seq = 0
        self.own_p_pairs = None
        self.own_wa = None
        self.own_ap = None

    def record(self, frame, phase, focus_item=None, full_hex=True):
        self.seq += 1
        t = round(time.time() - self.t0, 3)
        ftype, name, payload = decode_event_frame(frame)
        rec = {"seq": self.seq, "t": t, "phase": phase,
               "type": ftype, "event": name, "frame_len": len(frame),
               "payload_len": len(payload),
               "frame_hex": frame.hex() if full_hex else frame[:96].hex(),
               "hex_truncated": not full_hex}
        if name in ("tbulv", "tbugv"):
            var = decode_var_payload(payload)
            rec["var"] = var_summary(var, self.own_pid, focus_item)
            if var and var["pid"] == self.own_pid:
                if var["key"] == "p" and isinstance(var["value"], list):
                    vals = var["value"]
                    self.own_p_pairs = [(vals[i], vals[i + 1])
                                        for i in range(0, len(vals) - 1, 2)]
                elif var["key"] == "wa" and isinstance(
                        var["value"], (bytes, bytearray)):
                    self.own_wa = money_summary(bytes(var["value"]))
                elif var["key"] == "ap":
                    self.own_ap = var["value"]
        elif name == "d":
            rec["payload_hex"] = payload.hex()
            try:
                rec["d_decode"] = decode_d_fields(payload)
            except Exception as exc:
                rec["d_decode_error"] = f"{type(exc).__name__}: {exc}"
        print(f"[frame {rec['seq']:03d} t={t:7.3f} {phase}] "
              f"type=0x{ftype:02x} event={name!r} len={len(frame)} "
              f"payload_len={len(payload)}")
        if rec.get("var"):
            print("    var:", json.dumps(rec["var"], ensure_ascii=False))
        if name == "d":
            print("    d payload_hex:", payload.hex())
            print("    d decode:", json.dumps(
                rec.get("d_decode"), ensure_ascii=False))
        # Hex penuh untuk frame relevan; frame pemain lain (tbulv bukan
        # pid sendiri) cukup head agar log tidak banjir — tetap tercatat
        # urutan/nama/panjangnya, dan hex_truncated menandainya.
        print("    frame_hex:", rec["frame_hex"])
        sys.stdout.flush()
        return rec

    def drain_phase(self, fr, phase, seconds, focus_item=None,
                    stop_when=None):
        """Drain `seconds` detik; catat tiap frame. stop_when(cap)->bool
        boleh menghentikan lebih awal (dipakai fase login saja)."""
        recs = []
        end = time.time() + seconds
        while time.time() < end:
            for f in fr.drain(0.5):
                _t, name, payload = decode_event_frame(f)
                full = True
                if name in ("tbulv", "tbugv"):
                    var = decode_var_payload(payload)
                    if var and var["pid"] != self.own_pid:
                        full = False
                recs.append(self.record(f, phase, focus_item, full))
            if stop_when is not None and stop_when(self):
                break
        return recs


async def probe_once(session, email, password, device_id, item_id,
                     store_id):
    hasil = {"store_id": store_id, "requested_item": item_id,
             "chosen_item": None, "login_ok": False, "buy_sent": False,
             "request_payload_hex": None, "request_frame_hex": None,
             "wallet_before": None, "wallet_after": None,
             "owned_before_candidates": None, "error": None,
             "login_frames": [], "prebuy_frames": [], "postbuy_frames": []}
    user_jwt, alloc = await L.login_and_allocate(email, password,
                                                 device_id, session)
    if not alloc:
        hasil["error"] = "login/alokasi gagal"
        print("[!] login/alokasi gagal.")
        return hasil
    hasil["login_ok"] = True
    host, port = L.find_host_port(alloc)
    if not host or not port:
        hasil["error"] = "host/port tidak ketemu di allocation"
        print("[!] host/port tidak ketemu.")
        return hasil
    print(f"[+] alokasi OK: {host}:{port}")
    sock, pid = L.tcp_connect(host, port)
    if sock is None:
        hasil["error"] = "TCP connect gagal"
        print("[!] TCP connect gagal.")
        return hasil
    print(f"[+] Connected: playerId={pid}.")
    cap = Capture(pid)
    try:
        sock.sendall(L.build_login_frame(user_jwt))
        print("[+] login frame terkirim; tangkap frame login "
              f"(maks {LOGIN_CAPTURE_SECONDS:.0f} dtk, berhenti bila "
              "p+wa sendiri sudah terbaca + jeda)...")
        fr = G.FrameReader(sock)
        # Berhenti awal hanya bila p DAN wa sendiri sudah ada dan sudah
        # lewat >=3 dtk sejak login (bulk vars biasanya satu gelombang).
        login_start = time.time()
        hasil["login_frames"] = cap.drain_phase(
            fr, "login", LOGIN_CAPTURE_SECONDS, focus_item=item_id,
            stop_when=lambda c: (c.own_p_pairs is not None
                                 and c.own_wa is not None
                                 and time.time() - login_start >= 3.0))
        print(f"[*] fase login selesai: {len(hasil['login_frames'])} frame; "
              f"p_sendiri={'ada' if cap.own_p_pairs is not None else 'tidak terbaca'}"
              f" ({len(cap.own_p_pairs) if cap.own_p_pairs else 0} pasangan), "
              f"wa_sendiri={cap.own_wa}, ap_sendiri={cap.own_ap!r}")

        # SendDeviceId seperti pola buy_diag, lalu jeda singkat.
        send_dev = device_id or "probe-petacc-001"
        try:
            sock.sendall(L.build_room_event_varint(
                "Analytics/deviceId", send_dev.encode("utf-8")))
            print("[+] SendDeviceId terkirim ('Analytics/deviceId').")
        except Exception as exc:
            print(f"[!] kirim SendDeviceId gagal: {exc}")
        hasil["prebuy_frames"] = cap.drain_phase(
            fr, "prebuy", 1.5, focus_item=item_id)

        hasil["wallet_before"] = cap.own_wa
        owned = dict(cap.own_p_pairs) if cap.own_p_pairs else None
        if owned is not None:
            hasil["owned_before_candidates"] = {
                str(c): owned.get(c) for c in CANDIDATES_1000}
        print(f"[*] saldo sebelum (wa): {hasil['wallet_before']}")
        print(f"[*] owned kandidat 1000-koin sebelum: "
              f"{hasil['owned_before_candidates']}")

        # Pilih item: utama 2199; bila terbukti dimiliki, kandidat
        # 1000-koin pertama yang belum dimiliki.
        chosen = item_id
        if owned is not None and owned.get(item_id):
            chosen = next((c for c in CANDIDATES_1000
                           if not owned.get(c)), None)
            print(f"[*] item {item_id} sudah dimiliki "
                  f"(qty={owned.get(item_id)}); kandidat pengganti "
                  f"1000-koin belum dimiliki: {chosen}")
            if chosen is None:
                hasil["error"] = ("semua kandidat 1000-koin sudah "
                                  "dimiliki; tidak beli")
                print("[!] " + hasil["error"])
                return hasil
        hasil["chosen_item"] = chosen

        if (hasil["wallet_before"] is not None
                and hasil["wallet_before"].get("coins", 0) < PRICE_COINS):
            hasil["error"] = (f"saldo koin {hasil['wallet_before'].get('coins')} "
                              f"< {PRICE_COINS}; tidak beli")
            print("[!] " + hasil["error"])
            return hasil

        payload = B.build_buy_payload([chosen], store_id)
        frame = L.build_room_event_varint("buy", payload)
        hasil["request_payload_hex"] = payload.hex()
        hasil["request_frame_hex"] = frame[4:].hex()
        print(f"[*] BUY item {chosen} store {store_id!r} TEPAT 1x: "
              f"payload ({len(payload)} B) {payload.hex()}")
        print(f"[*] frame buy (tanpa prefix panjang): {frame[4:].hex()}")
        cap.t0 = time.time()  # t=0 tepat sebelum kirim buy
        sock.sendall(frame)
        hasil["buy_sent"] = True
        print(f"[*] buy terkirim; tangkap SEMUA frame "
              f"{POST_BUY_SECONDS:.0f} dtk...")
        hasil["postbuy_frames"] = cap.drain_phase(
            fr, "postbuy", POST_BUY_SECONDS, focus_item=chosen)
        hasil["wallet_after"] = cap.own_wa
        print(f"[*] saldo sesudah (wa terakhir): {hasil['wallet_after']}")
    finally:
        try:
            sock.close()
        except Exception:
            pass
    return hasil


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--email", default=os.getenv("PETACC_EMAIL", ""))
    ap.add_argument("--password", default=os.getenv("PETACC_PASSWORD", ""))
    ap.add_argument("--device-id", default=os.getenv("PETACC_DEVICE_ID", ""))
    ap.add_argument("--item-id", type=int,
                    default=int(os.getenv("PETACC_ITEM_ID", "2199") or 2199))
    ap.add_argument("--store-id",
                    default=os.getenv("PETACC_STORE_ID", STORE_ID))
    ap.add_argument("--dry-run", action="store_true")
    args = ap.parse_args()

    payload = B.build_buy_payload([args.item_id], args.store_id)
    print("========== RENCANA BELI AKSESORIS PET (1x) ==========")
    print(f"Item utama: {args.item_id} (1000 koin)  Store: {args.store_id!r}")
    print(f"Kandidat pengganti bila dimiliki: {CANDIDATES_1000}")
    print(f"Payload BUY ({len(payload)} B): {payload.hex()}")
    print("=====================================================")
    if args.dry_run:
        # Uji decode d sintetis bentuk mini: f1,f2'',f3=0,f4,f5,f6,f7,f8
        def _msg(f, b):
            return bytes([(f << 3) | 2]) + B._varint_bytes(len(b)) + b
        def _money(coins, gems):
            out = b""
            if coins:
                out += b"\x08" + B._varint_bytes(coins)
            if gems:
                out += b"\x10" + B._varint_bytes(gems)
            return out
        synth = (b"\x08\x01" + _msg(2, b"") + b"\x18\x00"
                 + _msg(4, _money(109900, 115))
                 + _msg(5, _money(1000, 0))
                 + _msg(6, B._varint_bytes(2199))
                 + _msg(7, b"pet_equip_screen_checkout")
                 + _msg(8, b""))
        print("dry-run decode d sintetis:",
              json.dumps(decode_d_fields(synth), ensure_ascii=False))
        print("[*] DRY-RUN: tidak ada jaringan game, selesai.")
        return 0
    if not args.email or not args.password:
        print("[!] email/password bot wajib diisi (mode live).")
        return 1
    L.apply_panel_versions()
    async with L.AsyncSession(impersonate="chrome110",
                              verify=False) as session:
        try:
            hasil = await probe_once(session, args.email, args.password,
                                     args.device_id, args.item_id,
                                     args.store_id)
        except Exception as exc:
            import traceback
            traceback.print_exc()
            hasil = {"error": f"{type(exc).__name__}: {exc}",
                     "buy_sent": False}
    print("")
    print("========== HASIL BELI AKSESORIS PET ==========")
    print(f"chosen_item: {hasil.get('chosen_item')}")
    print(f"buy_sent: {hasil.get('buy_sent')}")
    print(f"request_payload_hex: {hasil.get('request_payload_hex')}")
    print(f"wallet_before: {hasil.get('wallet_before')}")
    print(f"wallet_after: {hasil.get('wallet_after')}")
    print(f"owned_before_candidates: {hasil.get('owned_before_candidates')}")
    d_frames = [r for r in hasil.get("postbuy_frames", [])
                if r.get("event") == "d"]
    for r in d_frames:
        print(f"d seq={r['seq']} t={r['t']} payload_hex={r.get('payload_hex')}")
        print("d decode:", json.dumps(r.get("d_decode"),
                                      ensure_ascii=False))
    print("postbuy urutan:", [(r["seq"], r["t"], r["type"], r["event"])
                              for r in hasil.get("postbuy_frames", [])])
    if hasil.get("error"):
        print(f"Error: {hasil['error']}")
    print("==============================================")
    print("PETACC_JSON:" + json.dumps(hasil, ensure_ascii=False,
                                      separators=(",", ":")))
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
