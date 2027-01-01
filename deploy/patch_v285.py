#!/usr/bin/env python3
"""v285: endpoint backup pindah hosting bertanda tangan.

POST /admin/api/backup hanya menerima HMAC deployKey yang sama
dengan deploy/restart. Respons zip berisi main.py yang sedang
jalan, database.json konsisten di bawah _state_lock,
vps-config.json, state.json lama bila ada, config/*.json bila
ada, dan manifest hash/count tanpa nilai secret. Endpoint ini
dibuat agar backup sebelum pindah AppHost tidak bergantung pada
SFTP/file manager dan secret tidak pernah masuk log/chat.
"""
import sys
path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
src = open(path, encoding="utf-8").read()

def rep(old, new, count=1):
    global src
    assert src.count(old) == count, (old[:100], src.count(old), count)
    src = src.replace(old, new)

rep("import os, re, sys, random, socket, struct, threading, time, json, uuid, hashlib, base64, hmac, secrets, traceback, collections, zlib, urllib.request, urllib.error\n",
    "import os, re, sys, random, socket, struct, threading, time, json, uuid, hashlib, base64, hmac, secrets, traceback, collections, zlib, urllib.request, urllib.error, io, zipfile\n")
rep("SERVER_VERSION=284\n", "SERVER_VERSION=285\n")
# Semua label versi server/user-agent/health mengikuti v285.
assert src.count("pkxd-server-v284") >= 5
src = src.replace("pkxd-server-v284", "pkxd-server-v285")
rep('print("=== PK XD server v284 BESAR - deploy/restart/rollback bertanda tangan jarak jauh ===", flush=True)',
    'print("=== PK XD server v285 BESAR - deploy/restart/rollback/backup bertanda tangan jarak jauh ===", flush=True)')

backup_fn = '''
def _backup_export285():
    """Zip backup konsisten; manifest tanpa nilai secret."""
    with _state_lock:
        st = load_state()
        save_state(st)
        wanted = [
            ("main.py", os.path.abspath(__file__)),
            ("database.json", STATE_FILE),
            ("vps-config.json", os.path.join(BASE, "vps-config.json")),
            ("state.json", LEGACY_STATE_FILE),
        ]
        cfgdir = os.path.join(BASE, "config")
        try:
            for name in sorted(os.listdir(cfgdir)):
                p = os.path.join(cfgdir, name)
                if name.endswith(".json") and os.path.isfile(p) and os.path.getsize(p) <= 5*1024*1024:
                    wanted.append(("config/" + name, p))
        except Exception:
            pass
        files = {}
        for arc, p in wanted:
            try:
                with open(p, "rb") as f:
                    files[arc] = f.read()
            except Exception:
                if arc in ("main.py", "database.json", "vps-config.json"):
                    raise
        db = json.loads(files["database.json"].decode("utf-8"))
        cfg = json.loads(files["vps-config.json"].decode("utf-8"))
        manifest = {
            "format": "pkxd-private-server-backup-v285",
            "createdAtEpoch": int(time.time()),
            "serverVersion": SERVER_VERSION,
            "database": {
                "accounts": len(db.get("accounts") or {}),
                "pendingEmails": len(db.get("pendingEmails") or {}),
                "generation": db.get("generation"),
                "topLevelKeys": sorted(db.keys()),
            },
            "configKeys": {
                str(k): {"present": bool(v), "length": len(str(v)) if isinstance(v, str) else None}
                for k, v in sorted(cfg.items())
            },
            "files": {
                arc: {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
                for arc, data in sorted(files.items())
            },
            "excluded": ["catalog-cache", "image-cache", "logs", "captures", ".pylibs"],
        }
        bio = io.BytesIO()
        with zipfile.ZipFile(bio, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for arc, data in sorted(files.items()):
                z.writestr(arc, data)
            z.writestr("manifest-backup.json", json.dumps(manifest, indent=2, sort_keys=True).encode())
        return bio.getvalue(), manifest

'''
rep("def _admin_online_uids():\n", backup_fn + "def _admin_online_uids():\n")

rep('if path_only in ("/admin/api/deploy","/admin/api/restart","/admin/api/rollback","/admin/api/log/clear","/admin/api/supabase-config"):',
    'if path_only in ("/admin/api/deploy","/admin/api/restart","/admin/api/rollback","/admin/api/log/clear","/admin/api/supabase-config","/admin/api/backup"):')
rep('''        try:
            if path_only=="/admin/api/supabase-config":''',
    '''        try:
            if path_only=="/admin/api/backup":
                _req=json.loads(body.decode("utf-8") or "{}")
                if _req.get("maksud")!="backup-pindah-apphost":
                    raise ValueError("maksud backup tidak dikenal")
                _payload,_manifest=_backup_export285()
                log_block("backup-v285","export OK byte=%d akun=%d sha256=%s"%(
                    len(_payload),_manifest["database"]["accounts"],
                    hashlib.sha256(_payload).hexdigest()))
                _send(200,_payload,"application/zip",extra=[
                    ("Content-Disposition",'attachment; filename="pkxd-backup-v285.zip"'),
                    ("X-Backup-Sha256",hashlib.sha256(_payload).hexdigest())])
                return True
            if path_only=="/admin/api/supabase-config":''')

open(path, "w", encoding="utf-8").write(src)
print("patch_v285 ok")
