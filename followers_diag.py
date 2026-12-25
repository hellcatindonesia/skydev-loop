#!/usr/bin/env python3
# DIAG READ-ONLY daftar followers akun target (2026-12-25, Bartes).
# Tujuan: lihat respons mentah server untuk daftar followers akun yang
# datanya rusak (Mayamooツ#63435, total tampil 2) — bedakan bug UI vs
# bug data server. HANYA GET; tidak ada follow/unfollow.
import asyncio
import json
import os

import lookup_uuid as L

TARGET_NAME = os.getenv("TARGET_NAME", "Mayamooツ#63435")
FOLLOW_URL = "https://gsn-follow.aftvrsys.com"


async def main():
    L.apply_panel_versions()
    bot = {
        "email": os.environ["DB_EMAIL"],
        "password": os.environ["DB_PASSWORD"],
        "device_id": os.getenv("DB_DEVICE_ID") or "probe-followers-001",
    }
    async with L.AsyncSession(impersonate="chrome110", verify=False) as session:
        hit = None
        for attempt in range(1, 4):
            print(f"[*] Lookup {TARGET_NAME} percobaan {attempt}")
            hit = await L.lookup_once(session, bot, TARGET_NAME)
            if hit:
                break
        if not hit:
            print("HASIL_JSON:" + json.dumps({"error": "lookup gagal"}))
            return
        uid = hit["uuid"]
        print(f"[+] UUID target: {uid} nama kanonis: {hit['name']!r}")

        jwt = await L.login_only(bot["email"], bot["password"],
                                 bot["device_id"], session)
        if not jwt:
            print("HASIL_JSON:" + json.dumps({"error": "login gagal"}))
            return
        headers = L.HEADERS_BASE.copy()
        headers["Authorization"] = f"Bearer {jwt}"

        candidates = [
            f"/api/v1/follow/{uid}/followers",
            f"/api/v1/follow/{uid}/followers?batchSize=50",
            f"/api/v1/follow/{uid}/followers?olderThan=0&batchSize=50",
            f"/api/v1/follow/{uid}/followers/count",
            f"/api/v1/follow/{uid}",
            f"/api/v1/users/{uid}/followers",
            f"/api/v1/follow/{uid}/following?batchSize=5",
        ]
        hasil = {"uuid": uid, "nama": hit["name"], "respons": []}
        for path in candidates:
            try:
                r = await session.get(FOLLOW_URL + path, headers=headers,
                                      timeout=20)
                body = r.text or ""
                print(f"[*] GET {path} -> {r.status_code} "
                      f"({len(body)} byte)")
                print(body[:2000])
                print("---")
                hasil["respons"].append({
                    "path": path, "status": r.status_code,
                    "byte": len(body), "cuplikan": body[:2000],
                })
            except Exception as exc:
                print(f"[-] GET {path} error: {type(exc).__name__}: {exc}")
                hasil["respons"].append({"path": path, "error": str(exc)})
        print("HASIL_JSON:" + json.dumps(hasil, ensure_ascii=False))


if __name__ == "__main__":
    asyncio.run(main())
