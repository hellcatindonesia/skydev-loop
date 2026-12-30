#!/usr/bin/env python3
"""Patch v185 -> v186: endpoint hapus log bertanda tangan.

Bartes meminta log menumpuk dibersihkan sebelum login lagi agar
debugging MustHaveUnknown mudah. Endpoint POST /admin/api/log/clear
wajib tanda tangan HMAC deployKey yang sama dengan deploy/restart
(PIN panel saja tidak cukup). Yang dibersihkan hanya log-terakhir.txt,
rotasinya, dan captures/*.txt bila ada; database/config/cache katalog
tidak disentuh. Sesudah bersih ditulis satu baris penanda kecil.
"""
import sys
path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
s = open(path, encoding="utf-8").read()
def rep(old, new, wajib=1):
    global s
    n = s.count(old); assert n == wajib, "pola %r ketemu %d wajib %d" % (old[:80], n, wajib)
    s = s.replace(old, new)
rep("SERVER_VERSION=185", "SERVER_VERSION=186")
s = s.replace('"pkxd-server-v185"', '"pkxd-server-v186"')
rep("=== PK XD server v185 BESAR", "=== PK XD server v186 BESAR")
# Fungsi pembersih log, tepat sesudah log_block.
rep('''    print("[%s] #%d %s" % (stamp(), n, kind), flush=True)
    return name
''',
'''    print("[%s] #%d %s" % (stamp(), n, kind), flush=True)
    return name

def _clear_logs():
    # v186: kosongkan log aktif + rotasi + captures lama secara aman.
    # Lock yang sama dengan log_block agar tidak balapan dengan thread
    # yang sedang menulis. Database/config/cache tidak disentuh.
    files=[LOG_FILE]+[LOG_FILE+".%d"%i for i in range(2,LOG_KEEP+2)]
    cleared=0; touched=0
    with _lock:
        for fp in files:
            try:
                cleared+=os.path.getsize(fp); touched+=1
                with open(fp,"w",encoding="utf-8"): pass
            except FileNotFoundError:
                pass
            except Exception:
                pass
        try:
            for name in os.listdir(CAP_DIR):
                if not name.endswith(".txt"): continue
                fp=os.path.join(CAP_DIR,name)
                try:
                    cleared+=os.path.getsize(fp); touched+=1; os.remove(fp)
                except Exception:
                    pass
        except Exception:
            pass
        _counter[0]=0
    log_block("log-v186","log dibersihkan atas permintaan Bartes sebelum login debugging; byte_dihapus=%d file=%d"%(cleared,touched))
    try: after=os.path.getsize(LOG_FILE)
    except Exception: after=0
    try:
        with open(LOG_FILE,encoding="utf-8",errors="replace") as f: lines=len(f.read().splitlines())
    except Exception: lines=0
    return {"ok":True,"server":"pkxd-server-v186","clearedBytes":cleared,
            "filesTouched":touched,"logBytes":after,"logLines":lines}
''')
# Daftarkan route ke grup wajib tanda tangan deployKey.
rep('if path_only in ("/admin/api/deploy","/admin/api/restart","/admin/api/rollback"):',
    'if path_only in ("/admin/api/deploy","/admin/api/restart","/admin/api/rollback","/admin/api/log/clear"):')
rep('''        try:
            if path_only=="/admin/api/restart":''',
'''        try:
            if path_only=="/admin/api/log/clear":
                _res=_clear_logs()
                _send(200,json.dumps(_res).encode(),"application/json"); return True
            if path_only=="/admin/api/restart":''')
open(path, "w", encoding="utf-8").write(s)
print("patch v186 ok", len(s.encode()))
