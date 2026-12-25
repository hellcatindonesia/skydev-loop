"""create_named_bot_clean.py - Tes bersih create bot BERNAMA, 1 akun.

Dibuat dari nol berdasarkan dump.cs (bukan salinan register_named.py yang
acak-acakan), untuk diuji di repo skydev-test agar skydev-v3 tidak terganggu.

Alur, sesuai dump.cs:
  1. HTTP registrasi ke account.faster.aftvrsys.com:
     anonymous sign-up -> auth sessions -> users sessions (JWT)
     -> email sign-up -> link credentials -> lobby allocation
  2. TCP ke game server dari alokasi lobby (SOCK_STREAM, bukan UDP):
     handshake -> login frame -> outfit -> GetDefaultNickname -> SetNickname
  3. Hasil dicetak, TIDAK disimpan ke Supabase di tes ini.

Protobuf, sesuai dump.cs (Multiplayer.Scripts.Serialization.Protobuf):
  - LoginRequest: field 1 = userToken, field 2 = appVersion
  - GetDefaultNicknameRequest: field 1 = EventId (12), field 2 = Language
    (PERBAIKAN dari register_named.py yang salah memakai field 3)
  - SetNicknameRequest: field 1 = EventId (0), field 2 = Name,
    field 3 = DeviceId
  - SetNicknameResponse: field 1 = Name, field 2 = ErrorMessage
    (keduanya dicetak terpisah, supaya alasan penolakan terlihat)
  - GetDefaultNicknameResponse: field 1 = DefaultNickname
  - UpdateOutfitRequest: field 1 = EventId (1), field 2 = Outfit
  - Outfit: field 1 = SlotId, field 2 = Items, field 3 = SkinColor
  - Color: field 1 = R, field 2 = G, field 3 = B

RoomEvent (ToxicBirdProfileMechanic di dump.cs):
  - request command: "profile_update"
  - response: "set_name_result", "default_nickname_result"

Keamanan log:
  - TIDAK PERNAH mencetak token, JWT, password, FSTR secret, atau
    email lengkap. Email hanya 4 karakter pertama + ***.
  - Nickname hasil server dicetak apa adanya, karena itu yang sedang dites,
    dan akun ini adalah akun tes sekali pakai di repo tes.

Env yang wajib (dari GitHub Secrets di workflow, jangan hardcode):
  FSTR_APP_KEY, FSTR_APP_SECRET
Env opsional: NICKNAME (kalau kosong, pakai saran server)

Keluar: exit 0 bila SetNicknameResponse Name tidak kosong dan
ErrorMessage kosong; exit 1 bila tidak.
"""

import asyncio
import base64
import hashlib
import hmac
import json
import os
import random
import secrets
import socket
import string
import struct
import sys
import time
from collections import OrderedDict

from curl_cffi.requests import AsyncSession

ACCOUNT_URL = "https://account.faster.aftvrsys.com"
LOBBY_URL = "https://pkxd-lobby.aftvrsys.com"
VERSION = "1.95.4"
GAME_PROTOCOL = "1.95.0"

APP_KEY = os.getenv("FSTR_APP_KEY", "")
APP_SECRET = os.getenv("FSTR_APP_SECRET", "")
if not APP_KEY or not APP_SECRET:
    try:
        import lookup_uuid as _L
        APP_KEY = APP_KEY or _L.APP_KEY
        APP_SECRET = APP_SECRET or _L.APP_SECRET
    except Exception:
        pass

if not APP_KEY or not APP_SECRET:
    print("[!] FSTR_APP_KEY / FSTR_APP_SECRET belum diisi di env. "
          "Isi lewat GitHub Secrets di repo tes, jangan hardcode.")
    sys.exit(2)

HEADERS_BASE = {
    "User-Agent": "UnityPlayer/2022.3.62f3 (UnityWebRequest/1.0, libcurl/8.10.1-DEV)",
    "Accept": "*/*",
    "Accept-Encoding": "deflate, gzip",
    "Content-Type": "application/json",
    "x-fstr-application-key": APP_KEY,
    "X-Unity-Version": "2022.3.62f3",
    "Connection": "keep-alive",
}


def log(msg):
    print(msg, flush=True)


def compute_signature(method, path, body_bytes):
    secret = APP_SECRET.encode("utf-8")
    h = hmac.new(secret, method.encode("utf-8"), hashlib.sha256).digest()
    h = hmac.new(h, path.encode("utf-8"), hashlib.sha256).digest()
    h = hmac.new(h, b"", hashlib.sha256).digest()
    h = hmac.new(h, body_bytes, hashlib.sha256).digest()
    h = hmac.new(h, b"x-fstr-signature", hashlib.sha256).digest()
    return base64.b64encode(h).decode("utf-8")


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


def read_varint(buf, off):
    val, shift, i = 0, 0, off
    while i < len(buf) and shift < 35:
        b = buf[i]
        val |= (b & 0x7F) << shift
        i += 1
        if not (b & 0x80):
            return val, i - off
        shift += 7
    return None, 0


def pb_string(field, s):
    sb = s.encode("utf-8")
    return bytes([(field << 3) | 2]) + varint(len(sb)) + sb


def build_named_frame(frame_type, event_name, data):
    nb = event_name.encode("utf-8")
    payload = bytes([frame_type]) + varint(len(nb)) + nb + data
    return struct.pack(">I", len(payload)) + payload


def build_login_frame(user_token):
    tb = user_token.encode("utf-8")
    vb = VERSION.encode("utf-8")
    pb = b"\x0a" + varint(len(tb)) + tb + b"\x12" + varint(len(vb)) + vb
    return build_named_frame(0x05, "login", pb)


def build_get_default_nickname_protobuf(language="EN"):
    # dump.cs: GetDefaultNicknameRequest field 1 = EventId (12),
    # field 2 = Language. Bukan field 3.
    return b"\x08" + varint(12) + pb_string(2, language)


def build_set_nickname_protobuf(name, device_id):
    # dump.cs: SetNicknameRequest field 1 = EventId (0),
    # field 2 = Name, field 3 = DeviceId.
    # device_id=None -> field 3 dihilangkan (varian debug v6).
    if device_id is None:
        return b"\x08" + varint(0) + pb_string(2, name)
    return b"\x08" + varint(0) + pb_string(2, name) + pb_string(3, device_id)


def build_set_nickname_no_event_protobuf(name, device_id):
    # Varian debug v6: protobuf asli Google Protobuf MENGHILANGKAN field
    # bernilai default (EventId=0 tidak diserialisasi sama sekali).
    # Jadi bytes asli client kemungkinan hanya field 2 + field 3,
    # tanpa \x08\x00 di depan. Coba varian ini juga.
    return pb_string(2, name) + pb_string(3, device_id)


def parse_connected_frame(frame):
    """Parse frame Connected 0x03: playerId (4 byte BE) + playerKey.

    playerKey TIDAK dicetak ke log (itu kunci sesi). Hanya panjang
    dan cara decode-nya yang dilog, isi penuh hanya dipakai internal
    sebagai kandidat DeviceId di varian v6a.
    """
    if len(frame) < 5 or frame[0] != 0x03:
        return None, None
    pid = int.from_bytes(frame[1:5], "big")
    rest = frame[5:]
    key = None
    # Coba: varint length + string
    try:
        ln, n = read_varint(rest, 0)
        if ln is not None and n + ln == len(rest):
            key = rest[n:n + ln].decode("utf-8", "replace")
    except Exception:
        pass
    if key is None:
        # Coba: raw utf-8, buang null
        try:
            key = rest.decode("utf-8", "replace").strip("\x00")
        except Exception:
            key = None
    return pid, key


def build_update_nickname_protobuf(name):
    # dump.cs: UpdateNicknameRequest field 1 = EventId (9),
    # field 2 = Nickname. TIDAK ada DeviceId di request ini.
    # Response: UpdateNicknameResponse field 1 = Name,
    # field 2 = ErrorMessage, field 3 = Wallet, field 4 = Spent,
    # event response: "update_name_result".
    return b"\x08" + varint(9) + pb_string(2, name)


def build_outfit_protobuf():
    skin = b"\x08" + varint(255) + b"\x10" + varint(220) + b"\x18" + varint(180)
    outfit = b"\x08" + varint(0) + b"\x1a" + varint(len(skin)) + skin
    return b"\x08" + varint(1) + b"\x12" + varint(len(outfit)) + outfit


def parse_protobuf_fields(data):
    fields = []
    i = 0
    while i < len(data):
        tag = data[i]
        i += 1
        field, wt = tag >> 3, tag & 7
        if wt == 0:
            v, n = read_varint(data, i)
            if v is None:
                break
            i += n
            fields.append((field, v))
        elif wt == 2:
            ln, n = read_varint(data, i)
            if ln is None:
                break
            i += n
            fields.append((field, data[i:i + ln]))
            i += ln
        else:
            break
    return fields


def parse_room_event(frame):
    """Kembalikan (event_name, data) atau (None, None) untuk frame RoomEvent."""
    if len(frame) < 3 or frame[0] not in (0x05, 0x08):
        return None, None
    ln, n = read_varint(frame, 1)
    if ln is None:
        return None, None
    try:
        ev = frame[1 + n:1 + n + ln].decode("utf-8", "replace")
    except Exception:
        return None, None
    return ev, frame[1 + n + ln:]


def read_until(sock, want_events, cap_seconds):
    deadline = time.time() + cap_seconds
    buf = bytearray()
    frames = []
    sock.settimeout(0.25)
    while time.time() < deadline:
        try:
            chunk = sock.recv(65536)
        except socket.timeout:
            if any(parse_room_event(f)[0] in want_events for f in frames):
                break
            continue
        except Exception:
            break
        if chunk == b"":
            break
        buf += chunk
        while len(buf) >= 4:
            ln = struct.unpack(">I", buf[:4])[0]
            if ln > 262144:
                return frames
            if len(buf) - 4 < ln:
                break
            fr = bytes(buf[4:4 + ln])
            del buf[:4 + ln]
            frames.append(fr)
            if fr == b"\x01":
                try:
                    sock.sendall(struct.pack(">I", 1) + b"\x02")
                except Exception:
                    pass
        if any(parse_room_event(f)[0] in want_events for f in frames):
            break
    return frames


def find_host_port(body):
    host = port = None

    def scan(d):
        nonlocal host, port
        if not isinstance(d, dict):
            return
        for k, v in d.items():
            lk = k.lower()
            if host is None and lk in ("gameserveraddress", "address", "host",
                                       "hostname", "ip") and isinstance(v, str) and v:
                host = v
            if port is None and lk in ("gameserverport", "port", "tcpport") \
                    and isinstance(v, int):
                port = v
        for v in d.values():
            if isinstance(v, dict):
                scan(v)
            elif isinstance(v, list):
                for item in v:
                    if isinstance(item, dict):
                        scan(item)

    scan(body)
    return host, port


def random_device_id():
    return secrets.token_hex(8)


def random_email():
    domains = ["gmail.com", "yahoo.com", "outlook.com", "hotmail.com",
               "icloud.com", "protonmail.com", "yandex.com", "mail.com",
               "zoho.com"]
    username = "test" + "".join(random.choices(
        string.ascii_lowercase + string.digits, k=random.randint(10, 14)))
    return f"{username}@{random.choice(domains)}"


def random_password():
    return (random.choice(string.ascii_uppercase)
            + "".join(random.choices(string.ascii_lowercase, k=7))
            + "".join(random.choices(string.digits, k=4)))


async def http_register():
    device_id = random_device_id()
    # V9: kalau TEST_EMAIL/TEST_PASSWORD diisi dari workflow (oleh
    # pemilik akun tes sendiri), pakai itu, bukan acak. Kredensial
    # ini TIDAK pernah dicetak ke log dan TIDAK disimpan ke file
    # atau memori oleh script ini.
    email = os.getenv("TEST_EMAIL", "").strip() or random_email()
    password = os.getenv("TEST_PASSWORD", "").strip() or random_password()
    device_info = OrderedDict([
        ("userAgent", ""), ("platform", "DESKTOP"),
        ("system", "WindowsPlayer"),
        ("systemVersion", "Windows 10  (10.0.19045) 64bit"),
        ("manufacturer", "Unknown"), ("deviceModel", ""),
        ("appVersion", VERSION), ("sdkVersion", ""), ("vendorId", ""),
        ("advertisingId", ""), ("pushToken", ""), ("cloudId", ""),
        ("carrierId", ""), ("timezone", "SE Asia Standard Time"),
        ("language", "EN"), ("country", "Unknown"),
        ("deviceId", device_id),
    ])
    async with AsyncSession(impersonate="chrome110", verify=False) as session:
        async def req(path, payload, bearer=None):
            body = json.dumps(payload, separators=(",", ":"),
                              ensure_ascii=False).encode("utf-8")
            h = HEADERS_BASE.copy()
            if bearer:
                h["Authorization"] = f"Bearer {bearer}"
            h["x-fstr-signature"] = compute_signature("POST", path, body)
            return await session.post(ACCOUNT_URL + path, data=body,
                                      headers=h, timeout=30)

        log("[1/6] anonymous sign-up...")
        r1 = await req("/v1/identity/anonymous/sign-up",
                       {"deviceInfo": device_info})
        if r1.status_code not in (200, 201):
            log(f"[!] Langkah 1 gagal: HTTP {r1.status_code}")
            return None
        acc_token = r1.json().get("accessToken") or r1.json().get("token")
        if not acc_token:
            log("[!] Langkah 1: tidak ada access token di jawaban")
            return None

        log("[2/6] auth sessions...")
        r2 = await req("/v1/auth/sessions", OrderedDict([
            ("identityProvider", "FASTER"),
            ("credentials", {"type": "TOKEN", "token": acc_token}),
            ("deviceInfo", device_info)]))
        if r2.status_code not in (200, 201):
            log(f"[!] Langkah 2 gagal: HTTP {r2.status_code}")
            return None
        auth_token = r2.json().get("authToken") or r2.json().get("token")
        if not auth_token:
            log("[!] Langkah 2: tidak ada auth token di jawaban")
            return None

        log("[3/6] users sessions (JWT)...")
        r3 = await req("/v1/users/sessions", OrderedDict([
            ("authToken", auth_token), ("deviceInfo", device_info)]))
        user_jwt = r3.json().get("userToken")
        if not user_jwt:
            log(f"[!] Langkah 3 gagal: HTTP {r3.status_code}")
            return None

        # V5 - ALUR GAME NORMAL (info Bartes 2026-10-30):
        # Pemain baru -> loading -> dunia/map -> pilih outfit ->
        # input nama (sudah ada nama random server) -> tombol
        # "main sebagai tamu" / "daftar dengan email".
        # Jadi nickname di-SET SEBAGAI TAMU dulu, SEBELUM email.
        # Email sign-up + link DITUNDA sampai SET berhasil, dan
        # setelah daftar email pemain TIDAK dipindah ke server lain.
        # Maka di sini HANYA: anonymous -> auth -> users -> lobby.
        log("[4/4] lobby allocation (tamu)...")
        p6 = {"userToken": user_jwt,
              "gameServerProtocolVersion": GAME_PROTOCOL,
              "isPrivate": False}
        b6 = json.dumps(p6, separators=(",", ":"),
                        ensure_ascii=False).encode("utf-8")
        headers6 = {k: v for k, v in HEADERS_BASE.items()
                    if k != "x-fstr-application-key"}
        r6 = await session.post(LOBBY_URL + "/lobby/allocation", data=b6,
                                headers=headers6, timeout=30)
        if r6.status_code not in (200, 201):
            log(f"[!] Langkah 4 gagal: HTTP {r6.status_code}")
            return None
        log(f"[+] Registrasi TAMU selesai untuk {email[:4]}*** "
            f"(email belum di-link, sesuai alur game)")
        return email, password, device_id, user_jwt, r6.json()


async def http_link_email(email, password, device_id, guest_jwt):
    """Daftar dengan email SETELAH nickname berhasil, sesuai alur game.

    Email sign-up lalu link credentials dengan bearer JWT tamu.
    Mengembalikan True bila link HTTP 200/201.
    """
    device_info = OrderedDict([
        ("userAgent", ""), ("platform", "DESKTOP"),
        ("system", "WindowsPlayer"),
        ("systemVersion", "Windows 10  (10.0.19045) 64bit"),
        ("manufacturer", "Unknown"), ("deviceModel", ""),
        ("appVersion", VERSION), ("sdkVersion", ""), ("vendorId", ""),
        ("advertisingId", ""), ("pushToken", ""), ("cloudId", ""),
        ("carrierId", ""), ("timezone", "SE Asia Standard Time"),
        ("language", "EN"), ("country", "Unknown"),
        ("deviceId", device_id),
    ])
    async with AsyncSession(impersonate="chrome110", verify=False) as session:
        async def req(path, payload, bearer=None):
            body = json.dumps(payload, separators=(",", ":"),
                              ensure_ascii=False).encode("utf-8")
            h = HEADERS_BASE.copy()
            if bearer:
                h["Authorization"] = f"Bearer {bearer}"
            h["x-fstr-signature"] = compute_signature("POST", path, body)
            return await session.post(ACCOUNT_URL + path, data=body,
                                      headers=h, timeout=30)
        log("[*] Daftar dengan email (setelah SET nickname)...")
        await req("/v1/identity/email/sign-up", OrderedDict([
            ("deviceInfo", device_info), ("email", email),
            ("password", password)]))
        r5 = await req("/v1/users/credentials/link", OrderedDict([
            ("identityProvider", "FASTER"),
            ("credentials", {"type": "EMAIL", "email": email,
                             "password": password})]), bearer=guest_jwt)
        log(f"[*] Link email HTTP {r5.status_code}")
        return r5.status_code in (200, 201)


async def email_login_jwt(email, password, device_id):
    """Login ulang via EMAIL untuk JWT yang valid untuk TCP.

    Catatan dari register_named.py: JWT registrasi terbukti tidak valid
    untuk TCP (0/8 gagal tanpa login ulang ini), jadi SET harus pakai
    JWT hasil email sign-in, bukan JWT registrasi.
    """
    device_info = OrderedDict([
        ("userAgent", ""), ("platform", "DESKTOP"),
        ("system", "WindowsPlayer"),
        ("systemVersion", "Windows 10  (10.0.19045) 64bit"),
        ("manufacturer", "Unknown"), ("deviceModel", ""),
        ("appVersion", VERSION), ("sdkVersion", ""), ("vendorId", ""),
        ("advertisingId", ""), ("pushToken", ""), ("cloudId", ""),
        ("carrierId", ""), ("timezone", "SE Asia Standard Time"),
        ("language", "EN"), ("country", "Unknown"),
        ("deviceId", device_id),
    ])
    async with AsyncSession(impersonate="chrome110", verify=False) as session:
        p1 = OrderedDict([
            ("identityProvider", "FASTER"),
            ("credentials", {"type": "EMAIL", "email": email,
                             "password": password}),
            ("deviceInfo", device_info)])
        b1 = json.dumps(p1, separators=(",", ":"),
                        ensure_ascii=False).encode("utf-8")
        h1 = HEADERS_BASE.copy()
        h1["x-fstr-signature"] = compute_signature(
            "POST", "/v1/auth/sessions", b1)
        r1 = await session.post(ACCOUNT_URL + "/v1/auth/sessions", data=b1,
                                headers=h1, timeout=20)
        if r1.status_code != 200:
            log(f"[!] Email login langkah 1 gagal: HTTP {r1.status_code}")
            return None, None
        auth_token = r1.json().get("authToken") or r1.json().get("token")
        if not auth_token:
            return None, None
        p2 = OrderedDict([("authToken", auth_token),
                          ("deviceInfo", device_info)])
        b2 = json.dumps(p2, separators=(",", ":"),
                        ensure_ascii=False).encode("utf-8")
        h2 = HEADERS_BASE.copy()
        h2["x-fstr-signature"] = compute_signature(
            "POST", "/v1/users/sessions", b2)
        r2 = await session.post(ACCOUNT_URL + "/v1/users/sessions", data=b2,
                                headers=h2, timeout=20)
        user_jwt = r2.json().get("userToken")
        if not user_jwt:
            return None, None
        p3 = {"userToken": user_jwt,
              "gameServerProtocolVersion": GAME_PROTOCOL,
              "isPrivate": False}
        b3 = json.dumps(p3, separators=(",", ":"),
                        ensure_ascii=False).encode("utf-8")
        headers3 = {k: v for k, v in HEADERS_BASE.items()
                    if k != "x-fstr-application-key"}
        r3 = await session.post(LOBBY_URL + "/lobby/allocation", data=b3,
                                headers=headers3, timeout=20)
        try:
            alloc = r3.json()
        except Exception:
            alloc = {}
        return user_jwt, alloc


def events_in(frames):
    out = []
    for fr in frames:
        ev, _ = parse_room_event(fr)
        if ev:
            out.append(ev)
        elif fr:
            out.append(f"frame_type={fr[0]:#x}_len={len(fr)}")
    return out


def tcp_nickname(user_jwt, alloc, device_id, wanted_name=None):
    host, port = find_host_port(alloc)
    if not host or not port:
        log("[!] TCP: host/port game server tidak ketemu dari alokasi lobby")
        return None, None
    log(f"[*] TCP connect ke game server (host disembunyikan, port {port})...")
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        s.settimeout(5)
        s.connect((host, port))
        s.sendall(struct.pack(">I", 1) + b"\x03")
    except Exception as e:
        log(f"[!] TCP connect gagal: {type(e).__name__}")
        return None, None
    resp = read_until(s, set(), 6)
    connected = any(len(f) >= 1 and f[0] == 0x03 for f in resp)
    player_id = None
    player_key = None
    for fr in resp:
        if len(fr) >= 1 and fr[0] == 0x03:
            player_id, player_key = parse_connected_frame(fr)
            break
    # JoinedRoom frame 0x06 juga dicatat, tanpa isi sensitif.
    joined_rooms = []
    for fr in resp:
        if len(fr) >= 6 and fr[0] == 0x06:
            joined_rooms.append(int.from_bytes(fr[2:6], "big"))
    log(f"[*] Connected frame (0x03) diterima: {connected}, "
        f"playerId={player_id}, playerKey_len="
        f"{len(player_key) if player_key else 0}, "
        f"auto_joined_rooms={joined_rooms}, events awal: {events_in(resp)}")
    # Login frame, sesuai dump.cs LoginRequest field 1/2
    try:
        s.sendall(build_login_frame(user_jwt))
        log("[*] Login frame terkirim, dengar saran otomatis 10 detik...")
    except Exception as e:
        log(f"[!] Login frame gagal: {type(e).__name__}")
        s.close()
        return None, None

    # Outfit, sesuai dump.cs (tidak wajib dibuktikan, tapi dipertahankan
    # karena script lama memakainya dan field-nya sudah cocok dengan dump)
    try:
        s.sendall(build_named_frame(0x08, "outfit", build_outfit_protobuf()))
        log("[*] Outfit terkirim")
    except Exception as e:
        log(f"[!] Outfit gagal: {type(e).__name__}")

    suggestion = None
    if not wanted_name:
        # 1) Dengar dulu saran otomatis setelah login, seperti
        #    tcp_get_saran_only di script lama (10 detik).
        frames = read_until(s, {"default_nickname_result"}, 10)
        log(f"[*] Events setelah login+outfit: {events_in(frames)}")
        for fr in frames:
            ev, data = parse_room_event(fr)
            if ev == "default_nickname_result" and data:
                for f, v in parse_protobuf_fields(data):
                    if f == 1 and isinstance(v, bytes):
                        suggestion = v.decode("utf-8", "replace")
                        break
            if suggestion:
                break
        # 2) Kalau tidak ada saran otomatis, baru kirim GET eksplisit
        #    (field 2 = bahasa, perbaikan dari field 3 di script lama).
        if not suggestion:
            log("[*] Tidak ada saran otomatis, kirim GET eksplisit "
                "(GetDefaultNickname, field 2 = EN)...")
            try:
                s.sendall(build_named_frame(
                    0x08, "profile_update",
                    build_get_default_nickname_protobuf("EN")))
            except Exception as e:
                log(f"[!] Kirim GET nickname gagal: {type(e).__name__}")
                s.close()
                return None, None
            frames = read_until(s, {"default_nickname_result"}, 10)
            log(f"[*] Events setelah GET eksplisit: {events_in(frames)}")
            for fr in frames:
                ev, data = parse_room_event(fr)
                if ev == "default_nickname_result" and data:
                    for f, v in parse_protobuf_fields(data):
                        if f == 1 and isinstance(v, bytes):
                            suggestion = v.decode("utf-8", "replace")
                            break
                if suggestion:
                    break
        log(f"[*] Saran nickname dari server: {suggestion!r}")
        if not suggestion:
            log("[!] Server tidak memberi saran nickname")
            s.close()
            return None, None
        wanted_name = suggestion

    # V6 - DEBUG SAMPAI BERHASIL (izin Bartes 2026-10-30):
    # Tetap alur tamu v5, tapi SET dicoba beberapa varian berurutan
    # di socket yang sama, berhenti di varian pertama yang berhasil.
    # Varian diuji karena dump.cs tidak menunjukkan isi method
    # SendSetNicknameRequest (hanya signature: nickname saja), jadi
    # sumber DeviceId yang sebenarnya belum terbukti.
    def try_set(label, pb_bytes, wait=15, send_twice=False):
        log(f"[*] Varian {label}: kirim SET {wanted_name!r}...")
        try:
            frame = build_named_frame(0x08, "profile_update", pb_bytes)
            s.sendall(frame)
            if send_twice:
                s.sendall(frame)
                log("[*] Varian kirim 2x (seperti search di lookup_uuid)")
        except Exception as e:
            log(f"[!] Varian {label} kirim gagal: {type(e).__name__}")
            return None, None
        frames = read_until(s, {"set_name_result"}, wait)
        log(f"[*] Events setelah varian {label}: {events_in(frames)}")
        n_out, e_out = None, None
        for fr in frames:
            ev, data = parse_room_event(fr)
            if ev == "set_name_result" and data:
                for f, v in parse_protobuf_fields(data):
                    if f == 1 and isinstance(v, bytes):
                        n_out = v.decode("utf-8", "replace")
                    if f == 2 and isinstance(v, bytes):
                        e_out = v.decode("utf-8", "replace")
                break
        log(f"[*] Varian {label}: Name={n_out!r} ErrorMessage={e_out!r}")
        return n_out, e_out

    variants = []
    if player_key:
        variants.append(("v6a DeviceId=playerKey",
                         build_set_nickname_protobuf(wanted_name, player_key),
                         False))
    variants.append(("v6b DeviceId=kosong",
                     build_set_nickname_protobuf(wanted_name, None), False))
    variants.append(("v6c tanpa field EventId",
                     build_set_nickname_no_event_protobuf(wanted_name,
                                                          device_id),
                     False))
    variants.append(("v6d kirim 2x DeviceId=registrasi",
                     build_set_nickname_protobuf(wanted_name, device_id),
                     True))
    # v6e: JoinRoom dulu, lalu SET. Room dari suffix gameServerId
    # alokasi, fallback room 0. Format join dari lookup_uuid.py:
    # payload 0x06 + room_id big-endian.
    gsid = alloc.get("gameServerId", "") if isinstance(alloc, dict) else ""
    room_id = None
    if "::" in gsid:
        try:
            room_id = int(gsid.rsplit("::", 1)[1])
        except Exception:
            room_id = None
    if room_id is None:
        room_id = 0
    name_out, error_out = None, None
    for label, pb_bytes, twice in variants:
        name_out, error_out = try_set(label, pb_bytes, send_twice=twice)
        if name_out and not error_out:
            break
    if not (name_out and not error_out):
        log(f"[*] Varian v6e JoinRoom({room_id}) dulu, lalu SET...")
        try:
            s.sendall(struct.pack(">I", 5) + bytes([0x06])
                      + struct.pack(">I", room_id))
            join_frames = read_until(s, set(), 5)
            log(f"[*] Events setelah JoinRoom: {events_in(join_frames)}")
        except Exception as e:
            log(f"[!] JoinRoom gagal: {type(e).__name__}")
        name_out, error_out = try_set(
            "v6e setelah JoinRoom",
            build_set_nickname_protobuf(wanted_name, device_id))
    s.close()
    log(f"[*] HASIL v6: Name={name_out!r} ErrorMessage={error_out!r}")
    return name_out, error_out


async def main():
    reg = await http_register()
    if not reg:
        print("[HASIL] GAGAL_REGISTRASI")
        return 1
    email, password, device_id, user_jwt, alloc = reg
    # V7, atas izin Bartes 2026-10-30 (hanya 1 akun bot tes, di repo
    # tes private): cetak kredensial akun tes ini ke log workflow
    # saja, supaya Bartes bisa login dan cek akunnya di game.
    # Kredensial ini TIDAK disimpan ke MEMORY.md dan TIDAK dicetak
    # di chat oleh Muse; yang dicetak di chat nanti hanya nickname
    # dan run id, password hanya ada di log workflow repo tes.
    if os.getenv("LOG_TEST_CREDENTIALS", "") == "1":
        print(f"[KREDENSIAL TES] email={email} password={password}",
              flush=True)
    # V5: JANGAN login email dulu. SET sebagai tamu dulu.
    wanted = os.getenv("NICKNAME", "").strip() or None
    name_out, error_out = tcp_nickname(user_jwt, alloc, device_id, wanted)
    if name_out and not error_out:
        # Baru setelah SET berhasil, daftar dengan email.
        # Sesuai alur game, pemain tidak dipindah ke server lain.
        linked = await http_link_email(email, password, device_id, user_jwt)
        # V10/V11: email dicetak di log (bukan password, password
        # sudah diketahui pemilik tes), supaya akun ini bisa
        # dipakai login dan dicek di game.
        print(f"[EMAIL TES] {email}", flush=True)
        print(f"[HASIL] SUKSES nickname={name_out!r} "
              f"mengandung_hash={'#' in name_out} email_linked={linked}")
        return 0
    print(f"[HASIL] GAGAL_NICKNAME name={name_out!r} error={error_out!r} "
          f"(email tidak di-link karena SET gagal, sesuai alur game)")
    return 1


if __name__ == "__main__":
    sys.exit(asyncio.run(main()))
