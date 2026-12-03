"""Diag World Store Buy v2 (1 bot, pkxdshop) — BELI 1x, TANPA ULANG.

v2 = v1 + perbaikan parser SAJA (kiriman sama persis): decode_frame
memakai posisi baru read_varint (v1 geser 1 byte, respons "backpack"/
"vhc" terlewat), parser mentoleransi EventId=0 yang dihilangkan
protobuf, dan mode --read-only (hanya baca GetVehicles, tanpa beli)
untuk verifikasi sesudah tanpa kirim ulang.

Membuktikan jalur beli toko dunia (NPC di map) yang TIDAK pakai offerId:

  Holdable: RoomEvent "backpack", BackpackPurchaseRequest protobuf:
      f1 EventId varint (BackpackEventId Purchase=0)
      f2 StoreTreeId string ("holdables-store-1_94_0")
      f3 Items repeated int32 (packed)
      f4 Quantities repeated int32 (packed)
    Respons: PurchaseBackpackResponse:
      f1 EventId, f2 Success bool, f3 ErrorMessage string, f4 Spent,
      f5 Wallet, f6 Pets, f7 ItemIds.

  Kendaraan: RoomEvent "vhc", PurchaseVehiclesRequest protobuf:
      f1 EventId varint (VehiclesEventId PurchaseVehicles=6)
      f2 ItemQuantityMap map<int,int> (id -> jumlah)
      f3 StoreTreeId string ("vehicles-store-0_2_72")
    Respons: PurchaseVehiclesResponse:
      f1 EventId, f2 IsSuccess bool, f3 Vehicles, f4 Cost, f5 Wallet,
      f6 FailureReason.

Urutan: baca daftar kendaraan (GetVehicles, read-only) -> beli 1 holdable
-> beli 1 kendaraan -> baca daftar kendaraan lagi (verifikasi, read-only).
TIDAK ada kirim ulang: kirim yang timeout bisa saja sudah diproses server;
hasil dinilai dari respons + daftar sesudah, bukan dari kirim ulang.
Batas: masing-masing 1 item, jumlah 1, tanpa retry.
"""

import argparse
import asyncio
import json
import os
import time

import lookup_uuid as L
from gift_diag import FrameReader, _is_tbugv, _is_joinedroom


def varint(n):
    out = bytearray()
    while True:
        b = n & 0x7F
        n >>= 7
        if n:
            out.append(b | 0x80)
        else:
            out.append(b)
            return bytes(out)


def read_varint(buf, pos):
    out = 0
    shift = 0
    while pos < len(buf):
        b = buf[pos]
        pos += 1
        out |= (b & 0x7F) << shift
        if not (b & 0x80):
            return out, pos
        shift += 7
    return None, pos


def pb_fields(data):
    pos = 0
    out = []
    while pos < len(data):
        tag, pos = read_varint(data, pos)
        if tag is None:
            break
        f, wt = tag >> 3, tag & 7
        if f == 0:
            break
        if wt == 0:
            v, pos = read_varint(data, pos)
            if v is None:
                break
            out.append((f, 0, v))
        elif wt == 2:
            ln, pos = read_varint(data, pos)
            if ln is None or pos + ln > len(data):
                break
            out.append((f, 2, data[pos:pos + ln]))
            pos += ln
        elif wt == 5:
            if pos + 4 > len(data):
                break
            out.append((f, 5, data[pos:pos + 4]))
            pos += 4
        elif wt == 1:
            if pos + 8 > len(data):
                break
            out.append((f, 1, data[pos:pos + 8]))
            pos += 8
        else:
            break
    return out


def s(b):
    try:
        return b.decode("utf-8")
    except Exception:
        return b.decode("utf-8", "replace")


def packed_ints(values):
    body = b"".join(varint(v) for v in values)
    return body


def req_get_vehicles():
    return b"\x08\x00"


def req_backpack_buy(tree_id, items, quantities):
    tb = tree_id.encode("utf-8")
    out = bytearray(b"\x08\x00")
    out += b"\x12" + varint(len(tb)) + tb
    body = packed_ints(items)
    out += b"\x1a" + varint(len(body)) + body
    body = packed_ints(quantities)
    out += b"\x22" + varint(len(body)) + body
    return bytes(out)


def req_vehicles_buy(tree_id, item_quantities):
    tb = tree_id.encode("utf-8")
    out = bytearray(b"\x08\x06")
    for item_id, qty in item_quantities.items():
        entry = b"\x08" + varint(item_id) + b"\x10" + varint(qty)
        out += b"\x12" + varint(len(entry)) + entry
    out += b"\x1a" + varint(len(tb)) + tb
    return bytes(out)


def decode_frame(frame):
    # FORMAT BENAR (gift_diag.decode_room_event): read_varint lokal
    # mengembalikan (nilai, POSISI BARU) -> nama mulai di frame[n].
    # v1 memakai 1+n -> geser 1 byte, respons "backpack"/"vhc" terlewat.
    if not frame:
        return None, b""
    if frame[0] == 0x08 and len(frame) >= 2:
        ln, n = read_varint(frame, 1)
        if ln is not None and n + ln <= len(frame):
            try:
                name = frame[n:n + ln].decode("utf-8")
            except Exception:
                name = None
            return name, frame[n + ln:]
    return None, frame


def parse_money(data):
    got = {}
    for f, wt, v in pb_fields(data):
        got[f"f{f}"] = s(v) if wt == 2 else v
    return got


def parse_backpack_response(data):
    # EventId=0 (Purchase) DIHILANGKAN protobuf (nilai default), jadi
    # respons sukses mulai di f2. Jangan syaratkan f1.
    res = {"raw_hex": data.hex()[:2000]}
    seen = False
    for f, wt, v in pb_fields(data):
        if f == 1 and wt == 0:
            res["eventId"] = v
            seen = True
        elif f == 2 and wt == 0:
            res["success"] = bool(v)
            seen = True
        elif f == 3 and wt == 2:
            res["error"] = s(v)
            seen = True
        elif f == 4 and wt == 2:
            res["spent"] = parse_money(v)
        elif f == 5 and wt == 2:
            res["wallet"] = parse_money(v)
        elif f == 7 and wt == 2:
            body = v
            ids, pos = [], 0
            while pos < len(body):
                n, pos = read_varint(body, pos)
                if n is None:
                    break
                ids.append(n)
            res["itemIds"] = ids
    return res if seen else None


def parse_vehicles_response(data, want_event):
    fields = pb_fields(data)
    ev = [v for (f, wt, v) in fields if f == 1 and wt == 0]
    if want_event == 0:
        # GetVehiclesResponse: EventId=0 dihilangkan protobuf -> respons
        # mulai di f2. Terima bila f1==0 ATAU f1 tak ada tapi f2 ada.
        has_f2 = any(f == 2 and wt == 0 for (f, wt, v) in fields)
        if ev and ev[0] != 0:
            return None
        if not ev and not has_f2:
            return None
    else:
        if not ev or ev[0] != want_event:
            return None
    res = {"eventId": ev[0] if ev else 0, "raw_hex": data.hex()[:2000]}
    for f, wt, v in fields:
        if f == 2 and wt == 0:
            res["isSuccess"] = bool(v)
        elif f == 3 and wt == 2:
            res["vehicles_raw"] = v.hex()[:200]
            res["vehicles_count"] = res.get("vehicles_count", 0) + 1
        elif f == 4 and wt == 2:
            res["cost"] = parse_money(v)
        elif f == 5 and wt == 2:
            res["wallet"] = parse_money(v)
        elif f == 6 and wt == 0:
            res["failureReason"] = v
    return res


def drain_collect(fr, seconds, sink):
    names = {}
    for frame in fr.drain(seconds):
        name, data = decode_frame(frame)
        key = name if name is not None else "<tanpa-nama>"
        names[key] = names.get(key, 0) + 1
        sink.append({"event": name, "hex": data.hex()[:300]})
    return names


async def probe_once(session, email, password, device_id,
                     holdable_id, vehicle_id, wait_seconds,
                     read_only=False):
    hasil = {"email": email, "login_ok": False, "frames": [],
             "get_before": None, "backpack_buy": None,
             "vehicles_buy": None, "get_after": None}
    user_jwt, alloc = await L.login_and_allocate(
        email, password, device_id, session)
    if not alloc:
        print("[!] login/alokasi gagal.")
        return hasil
    host, port = L.find_host_port(alloc)
    if not host or not port:
        print("[!] host/port tidak ketemu di allocation.")
        return hasil
    print(f"[*] alokasi OK: {host}:{port}")
    sock, _pid = L.tcp_connect(host, port)
    if sock is None:
        print("[!] TCP connect gagal.")
        return hasil
    hasil["login_ok"] = True
    try:
        sock.sendall(L.build_login_frame(user_jwt))
    except Exception as exc:
        print(f"[!] kirim login frame gagal: {exc}")
        return hasil
    fr = FrameReader(sock)
    print("[*] tunggu jendela login (tbugv/JoinedRoom, maks 3 dtk)...")
    got, closed = fr.read_until(
        lambda f: _is_tbugv(f) or _is_joinedroom(f), 3)
    if closed:
        print("[!] koneksi tertutup saat tunggu login.")
        return hasil
    if got is not None and _is_tbugv(got):
        print("[*] tbugv diterima — observasi 1 dtk lagi.")
        time.sleep(1)
    elif got is not None:
        print("[*] JoinedRoom diterima.")
    else:
        print("[*] timeout jendela login (koneksi hidup) — lanjut kirim.")
    try:
        sock.sendall(L.build_room_event_varint(
            "Analytics/deviceId", device_id.encode("utf-8")))
        print("[+] SendDeviceId terkirim ('Analytics/deviceId').")
    except Exception as exc:
        print(f"[!] kirim SendDeviceId gagal: {exc}")

    def send(ev_name, payload, label):
        print(f"[*] kirim {label} ev={ev_name!r} ({len(payload)} B): "
              f"{payload.hex()}")
        sock.sendall(L.build_room_event_varint(ev_name, payload))

    # Fase A: baca kendaraan (read-only).
    send("vhc", req_get_vehicles(), "GET vehicles")
    before = []
    names = drain_collect(fr, wait_seconds, before)
    hasil["frames"].append({"fase": "get_before", "names": names,
                            "sample": before[:6]})
    for rec in before:
        parsed = parse_vehicles_response(bytes.fromhex(rec["hex"]), 0)
        if parsed is not None:
            hasil["get_before"] = parsed
            print(f"    [!!] GET vehicles: {json.dumps(parsed)}")
            break
    print(f"    -> frame: {names}")

    # Fase B: beli 1 holdable (tanpa ulang). Dilewati bila read-only.
    if not read_only:
        send("backpack",
             req_backpack_buy("holdables-store-1_94_0",
                              [holdable_id], [1]),
             f"BUY holdable item {holdable_id} x1")
        during = []
        names = drain_collect(fr, wait_seconds, during)
        hasil["frames"].append({"fase": "backpack_buy", "names": names,
                                "sample": during[:6]})
        for rec in during:
            parsed = parse_backpack_response(bytes.fromhex(rec["hex"]))
            if parsed is not None:
                hasil["backpack_buy"] = parsed
                print(f"    [!!] backpack buy: {json.dumps(parsed)}")
                break
        print(f"    -> frame: {names}")

    # Fase C: beli 1 kendaraan (tanpa ulang). Dilewati bila read-only.
    if not read_only:
        send("vhc",
             req_vehicles_buy("vehicles-store-0_2_72", {vehicle_id: 1}),
             f"BUY vehicle item {vehicle_id} x1")
        during = []
        names = drain_collect(fr, wait_seconds, during)
        hasil["frames"].append({"fase": "vehicles_buy", "names": names,
                                "sample": during[:6]})
        for rec in during:
            parsed = parse_vehicles_response(bytes.fromhex(rec["hex"]), 6)
            if parsed is not None:
                hasil["vehicles_buy"] = parsed
                print(f"    [!!] vehicles buy: {json.dumps(parsed)}")
                break
        print(f"    -> frame: {names}")

    # Fase D: baca kendaraan lagi (verifikasi, read-only).
    send("vhc", req_get_vehicles(), "GET vehicles (sesudah)")
    after = []
    names = drain_collect(fr, wait_seconds, after)
    hasil["frames"].append({"fase": "get_after", "names": names,
                            "sample": after[:6]})
    for rec in after:
        parsed = parse_vehicles_response(bytes.fromhex(rec["hex"]), 0)
        if parsed is not None:
            hasil["get_after"] = parsed
            print(f"    [!!] GET vehicles sesudah: {json.dumps(parsed)}")
            break
    print(f"    -> frame: {names}")

    try:
        sock.close()
    except Exception:
        pass
    return hasil


async def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--email", default=os.getenv("WSB_EMAIL", ""))
    ap.add_argument("--password", default=os.getenv("WSB_PASSWORD", ""))
    ap.add_argument("--device-id",
                    default=os.getenv("WSB_DEVICE_ID", "")
                    or "9f31c2d4-probe-device")
    ap.add_argument("--holdable-id", type=int,
                    default=int(os.getenv("WSB_HOLDABLE_ID", "2418")))
    ap.add_argument("--vehicle-id", type=int,
                    default=int(os.getenv("WSB_VEHICLE_ID", "3553")))
    ap.add_argument("--wait", type=int,
                    default=int(os.getenv("WSB_WAIT", "20")))
    ap.add_argument("--read-only", action="store_true",
                    default=os.getenv("WSB_READ_ONLY", "") == "1")
    args = ap.parse_args()
    if not args.email or not args.password:
        print("[!] email/password bot wajib diisi.")
        return 1
    print(f"[*] Diag World Store Buy v2 — bot {args.email} | "
          f"holdable={args.holdable_id} vehicle={args.vehicle_id} | "
          f"tunggu {args.wait} dtk/fase | read_only={args.read_only}")
    L.QUIET = False
    t0 = time.time()
    async with L.AsyncSession(impersonate="chrome110",
                              verify=False) as session:
        hasil = await probe_once(
            session, args.email, args.password, args.device_id,
            args.holdable_id, args.vehicle_id, args.wait,
            read_only=args.read_only)
    print("=" * 56)
    print("HASIL WORLD STORE BUY DIAG v2")
    print(f"  Login OK: {hasil['login_ok']}")
    print(f"  GET sebelum: {json.dumps(hasil['get_before'])}")
    print(f"  Backpack buy: {json.dumps(hasil['backpack_buy'])}")
    print(f"  Vehicles buy: {json.dumps(hasil['vehicles_buy'])}")
    print(f"  GET sesudah: {json.dumps(hasil['get_after'])}")
    print(f"  Waktu total: {time.time() - t0:.0f} detik")
    print("WORLDSTORE_JSON:" + json.dumps(hasil, ensure_ascii=False)[:20000])
    print("=" * 56)
    return 0


if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
