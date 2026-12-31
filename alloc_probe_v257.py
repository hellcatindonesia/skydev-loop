#!/usr/bin/env python3
# Probe allocation server ASLI v257, akun tes, READ-ONLY HTTP saja:
# login -> allocation publik (isPrivate=false) -> allocation
# destinationUserId=diri (isPrivate=false) -> allocation isPrivate=true.
# TANPA join TCP. Cetak hanya field aman: successful, gameServerType,
# gameServerOwnerId (sama dgn uid sendiri? kosong?), gameServerId bentuk.
import asyncio, json, os
import house_template_probe as H
import lookup_uuid as L

def ringkas(label, alloc, uid):
    alloc = alloc if isinstance(alloc, dict) else {}
    owner = alloc.get("gameServerOwnerId")
    gsid = str(alloc.get("gameServerId") or "")
    out = {"label": label, "keys": sorted(alloc.keys()),
           "successful": alloc.get("successful"),
           "gameServerType": alloc.get("gameServerType"),
           "gameServerEngine": alloc.get("gameServerEngine"),
           "ownerId_ada": owner is not None,
           "ownerId_kosong": owner == "",
           "ownerId_sama_uid_sendiri": bool(owner) and owner == uid,
           "ownerId_len": len(owner) if isinstance(owner, str) else None,
           "gsid_bentuk": "::".join("X" if p else "" for p in gsid.split("::")),
           "gsid_room": gsid.split("::")[2] if len(gsid.split("::")) >= 3 else None,
           "failureReason": alloc.get("failureReason")}
    print("ALLOC_RINGKAS " + json.dumps(out, ensure_ascii=False), flush=True)
    return out

async def alloc_body(session, jwt, body):
    b = json.dumps(body, separators=(",", ":")).encode()
    r = await session.post(L.LOBBY_URL + "/lobby/allocation", data=b,
                           headers=L.HEADERS_BASE.copy(), timeout=20)
    print("allocation status:", r.status_code, flush=True)
    try: return r.json()
    except Exception: return {}

async def main():
    email = os.getenv("PROBE_EMAIL", "").strip()
    password = os.getenv("PROBE_PASSWORD", "")
    if not email or not password:
        print("[!] env kredensial wajib"); return 1
    H.SECRETS.extend([email, password])
    L.VERSION, L.GAME_PROTOCOL = "1.95.4", "1.95.0"
    L.HEADERS_BASE = {**L.HEADERS_BASE, "X-Protocol-Version": "1.95.0"}
    async with L.AsyncSession(impersonate="chrome110", verify=False) as session:
        jwt = await L.login_only(email, password, "", session)
        if not jwt:
            print("LOGIN akun tes GAGAL"); return 1
        H.SECRETS.append(jwt)
        uid = H.jwt_user_id(jwt)
        print("uid_ada:", bool(uid), flush=True)
        base = {"userToken": jwt, "gameServerProtocolVersion": L.GAME_PROTOCOL}
        a1 = await alloc_body(session, jwt, {**base, "isPrivate": False})
        ringkas("publik-isPrivate-false", a1, uid)
        await asyncio.sleep(2)
        a2 = await alloc_body(session, jwt, {**base, "isPrivate": False,
                                             "destinationUserId": uid})
        ringkas("dest-diri-isPrivate-false", a2, uid)
        await asyncio.sleep(2)
        a3 = await alloc_body(session, jwt, {**base, "isPrivate": True})
        ringkas("pribadi-isPrivate-true", a3, uid)
    return 0

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
