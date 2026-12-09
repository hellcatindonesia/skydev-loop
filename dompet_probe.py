#!/usr/bin/env python3
"""Probe read-only: apakah dompet (gems/koin) bisa dibaca SAAT LOGIN,
tanpa membeli apa pun.

Alur: login HTTPS -> alokasi -> TCP -> login frame -> tunggu
JoinedRoom/tbugv -> SendDeviceId -> DENGARKAN semua frame yang
datang selama 20 detik. Semua frame dicatat ke
dompet_probe_log.txt (lengkap, hex) dan ringkasannya tampil di
layar. TIDAK ada RoomEvent buy/spin/claim/pet apa pun di script
ini — file ini secara fisik tidak bisa membeli (pkxd_tool.py
tidak disertakan di zip).

Yang dicari di log:
  1. Klaim JWT hasil login (di-decode lokal, token mentahnya
     tidak pernah dicetak) — adakah field saldo di dalamnya?
  2. Frame tbugv / JoinedRoom sesudah login — adakah snapshot
     variabel awal (dompet = variabel 'wa')?
  3. Frame 0x08 lain selama 20 detik sesudah join — adakah siaran
     variabel 'wa' atau pesan Money (koin/gems/tiket)?

Jalankan di Termux:  bash jalan.sh
"""
import argparse
import asyncio
import base64
import getpass
import json
import os
import sys
import time
import uuid

import lookup_uuid as L
import gift_diag as G
from buyoffer_diag import parse_protobuf

BASE = os.path.dirname(os.path.abspath(__file__))
LOG_PATH = os.path.join(BASE, "dompet_probe_log.txt")
DETIK_DENGAR = 20


def _b64json(seg):
    pad = "=" * (-len(seg) % 4)
    try:
        return json.loads(base64.urlsafe_b64decode(seg + pad))
    except Exception:
        return None


def klaim_jwt(jwt):
    """Decode klaim JWT lokal. Token mentah tidak pernah dikembalikan
    /dicetak — hanya klaimnya."""
    if not jwt or jwt.count(".") != 2:
        return None
    return _b64json(jwt.split(".")[1])


def klasifikasi_frame(frame):
    """(jenis, info, data_protobuf). Jenis: 'room_event', 'tbugv',
    'joinedroom', atau 'lain'."""
    if G._is_tbugv(frame):
        return "tbugv", "frame tbugv", None
    if G._is_joinedroom(frame):
        return "joinedroom", "frame JoinedRoom (0x06 0x01)", None
    nama, data = G.decode_room_event(frame)
    if nama is not None:
        try:
            parsed = parse_protobuf(data)
        except Exception as exc:
            parsed = {"parse_error": str(exc)}
        return "room_event", "RoomEvent %r" % nama, (nama, parsed)
    return "lain", "tipe tak dikenal (byte pertama 0x%02x)" % frame[0], None


def _tulis(log, teks):
    log.append(teks)
    print(teks)


async def _login_dan_sesi(session, email, password, device_id):
    jwt = await L.login_only(email, password, device_id, session)
    if not jwt:
        return None, None, None, None
    alloc = await L.allocate(jwt, session)
    host, port = L.find_host_port(alloc)
    if not host or not port:
        return None, None, jwt, None
    sock, pid = L.tcp_connect(host, port)
    if sock is None:
        return None, None, jwt, None
    sock.sendall(L.build_login_frame(jwt))
    return sock, pid, jwt, (host, port)


def kumpulkan(fr, detik, berhenti=None):
    """Semua frame selama `detik` detik, tanpa membuang apa pun.
    Bila `berhenti(frame)` True untuk satu frame, berhenti lebih
    awal (dipakai fase A: berhenti begitu JoinedRoom/tbugv tiba)."""
    out = []
    akhir = time.time() + detik
    while time.time() < akhir:
        sisa = max(0.1, akhir - time.time())
        try:
            baru = fr.drain(min(1.0, sisa))
        except Exception:
            break
        out.extend(baru)
        if berhenti is not None and any(berhenti(f) for f in baru):
            break
    return out


def main():
    global DETIK_DENGAR
    ap = argparse.ArgumentParser()
    ap.add_argument("--email", default="")
    ap.add_argument("--password", default="")
    ap.add_argument("--device-id", default="")
    ap.add_argument("--detik", type=int, default=DETIK_DENGAR)
    args = ap.parse_args()
    DETIK_DENGAR = max(5, args.detik)
    try:
        L.apply_panel_versions()  # versi.txt menang, seperti tool lain
    except Exception:
        pass
    print("== Probe dompet saat login (read-only, tanpa beli) ==")
    print("Versi game/protokol:", L.VERSION, "/", L.GAME_PROTOCOL)
    email = (args.email or input("Email: ").strip().lower())
    password = args.password or getpass.getpass()
    device_id = args.device_id or uuid.uuid4().hex
    log = []
    _tulis(log, "== probe mulai %s ==" % time.strftime("%Y-%m-%d %H:%M:%S"))
    _tulis(log, "versi: %s / %s" % (L.VERSION, L.GAME_PROTOCOL))

    async def _jalan():
        async with L.AsyncSession(impersonate="chrome110",
                                  verify=False) as session:
            return await _login_dan_sesi(session, email, password,
                                         device_id)
    try:
        sock, pid, jwt, hostport = asyncio.run(_jalan())
    except Exception as exc:
        _tulis(log, "LOGIN/ALOKASI GAGAL: %s" % exc)
        sock, pid, jwt, hostport = None, None, None, None
    if sock is None:
        _tulis(log, "Tidak dapat sesi. Berhenti.")
        with open(LOG_PATH, "w", encoding="utf-8") as fh:
            fh.write("\n".join(log) + "\n")
        return 1

    _tulis(log, "Login OK, alokasi: %s, playerId=%s" % (hostport, pid))
    klaim = klaim_jwt(jwt)
    _tulis(log, "Klaim JWT (token mentah TIDAK dicetak):")
    _tulis(log, json.dumps(klaim, ensure_ascii=False, indent=1)
           if klaim is not None else "  (tidak bisa di-decode)")

    fr = G.FrameReader(sock)
    _tulis(log, "-- fase A: tunggu JoinedRoom/tbugv (maks 15 dtk) --")
    semua = kumpulkan(fr, 15, berhenti=lambda f: G._is_tbugv(f)
                      or G._is_joinedroom(f))
    gabung = any(G._is_tbugv(f) or G._is_joinedroom(f) for f in semua)
    _tulis(log, "frame fase A: %d, JoinedRoom/tbugv: %s"
           % (len(semua), "YA" if gabung else "TIDAK"))
    if any(G._is_tbugv(f) for f in semua):
        time.sleep(1)
    try:
        sock.sendall(L.build_room_event_varint(
            "Analytics/deviceId", device_id.encode("utf-8")))
        _tulis(log, "SendDeviceId terkirim.")
    except Exception as exc:
        _tulis(log, "SendDeviceId gagal: %s" % exc)
    _tulis(log, "-- fase B: dengarkan %d dtk sesudah join --" % DETIK_DENGAR)
    semua.extend(kumpulkan(fr, DETIK_DENGAR))
    try:
        sock.close()
    except Exception:
        pass

    _tulis(log, "TOTAL frame tertangkap: %d" % len(semua))
    hitung = {}
    for i, frame in enumerate(semua):
        jenis, info, parsed = klasifikasi_frame(frame)
        hitung[jenis] = hitung.get(jenis, 0) + 1
        ringkas = "  [%d] %s, %d byte: %s" % (i, jenis, len(frame), info)
        _tulis(log, ringkas)
        if len(frame) <= 512:
            _tulis(log, "      hex: %s" % frame.hex())
        else:
            _tulis(log, "      hex(64 awal): %s..." % frame[:64].hex())
        if parsed is not None:
            nama, data = parsed
            _tulis(log, "      parse %r: %s"
                   % (nama, json.dumps(data, ensure_ascii=False,
                                       default=str)[:1500]))
    _tulis(log, "RINGKASAN jenis frame: %s" % json.dumps(hitung))
    _tulis(log, "SELESAI. Tidak ada pembelian yang dikirim.")
    with open(LOG_PATH, "w", encoding="utf-8") as fh:
        fh.write("\n".join(log) + "\n")
    print("Log lengkap: dompet_probe_log.txt")
    return 0


if __name__ == "__main__":
    sys.exit(main())
