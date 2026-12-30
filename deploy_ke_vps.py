#!/usr/bin/env python3
"""Deploy main.py ke VPS PK XD lewat endpoint bertanda tangan v175.

Kunci TIDAK pernah ditulis di file/chat: ambil dari env
PKXD_DEPLOY_KEY (secure vault Muse / GitHub Actions secret).

Contoh:
  PKXD_DEPLOY_KEY=... python3 deploy_ke_vps.py deploy main.py
  PKXD_DEPLOY_KEY=... python3 deploy_ke_vps.py log
  PKXD_DEPLOY_KEY=... python3 deploy_ke_vps.py restart
  PKXD_DEPLOY_KEY=... python3 deploy_ke_vps.py rollback
URL dasar default alias bot-hosting, ganti lewat env PKXD_VPS_URL.
"""
import hashlib, hmac, json, os, secrets, sys, time, urllib.request

BASE = os.environ.get("PKXD_VPS_URL", "https://skydev.apps.bot-hosting.cloud").rstrip("/")
KEY = os.environ.get("PKXD_DEPLOY_KEY", "")

def signed(path, body=b"", method="POST"):
    if len(KEY) < 32:
        sys.exit("PKXD_DEPLOY_KEY belum diset / kurang dari 32 karakter")
    ts = str(int(time.time())); nonce = secrets.token_hex(16)
    sig = hmac.new(KEY.encode(), ("%s.%s." % (ts, nonce)).encode() + body,
                   hashlib.sha256).hexdigest()
    req = urllib.request.Request(BASE + path, data=body if method == "POST" else None,
        method=method, headers={"X-PKXD-Admin": "1", "X-Deploy-Timestamp": ts,
        "X-Deploy-Nonce": nonce, "X-Deploy-Signature": sig,
        "Content-Type": "application/octet-stream"})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())

def health():
    with urllib.request.urlopen(BASE + "/health", timeout=15) as r:
        return json.loads(r.read().decode())

def tunggu_health(versi=None, detik=60):
    t0 = time.time()
    while time.time() - t0 < detik:
        try:
            h = health()
            if versi is None or h.get("version") == versi:
                return h
        except Exception:
            pass
        time.sleep(2)
    raise SystemExit("health tidak menjawab versi %s dalam %d detik" % (versi, detik))

def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "health"
    if mode == "health":
        print(json.dumps(health()))
    elif mode == "deploy":
        data = open(sys.argv[2] if len(sys.argv) > 2 else "main.py", "rb").read()
        print("deploy %d byte sha256=%s" % (len(data), hashlib.sha256(data).hexdigest()))
        j = signed("/admin/api/deploy", data)
        print(json.dumps(j))
        print("health sesudah restart:", json.dumps(tunggu_health(j.get("keVersi"))))
    elif mode in ("restart", "rollback"):
        j = signed("/admin/api/" + mode, b"{}")
        print(json.dumps(j))
        print("health sesudah restart:", json.dumps(tunggu_health(j.get("rollbackKeVersi"))))
    elif mode == "clear-log":
        # v186: kosongkan log VPS; respons hanya hitungan byte/baris.
        j = signed("/admin/api/log/clear", b"{}")
        print(json.dumps(j))
    elif mode == "log-meta":
        # Hitungan saja, isi log tidak dicetak (repo workflow publik).
        j = signed("/admin/api/log?lines=5000", b"", method="GET")
        lines = j.get("lines") or []
        print(json.dumps({"ok": j.get("ok"), "server": j.get("server"),
                          "logMode": j.get("logMode"), "linesReturned": len(lines),
                          "charsReturned": sum(len(x) + 1 for x in lines)}))
    elif mode == "log":
        j = signed("/admin/api/log", b"", method="GET")
        print("\n".join(j.get("lines") or []))
    elif mode == "state":
        j = signed("/admin/api/state", b"", method="GET")
        print(json.dumps(j.get("status") or j, indent=1))
    else:
        sys.exit("mode: deploy|restart|rollback|clear-log|log-meta|log|state|health")

if __name__ == "__main__":
    main()
