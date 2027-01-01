#!/usr/bin/env python
# Launcher kompatibel Python 2/3 untuk AppHost.
# Panel menjalankan "python bot.py" (Python 2.7); main.py butuh
# Python 3.6+ (sudah dipatch kompatibel: tanpa walrus/removesuffix/
# capture_output/fromisoformat, ThreadingHTTPServer fallback).
# Launcher memprobe semua kandidat python3, memilih versi tertinggi,
# mencetak versinya, lalu exec ke main.py.
import glob
import os
import subprocess
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE)
MAIN = os.path.join(BASE, "main.py")

def probe(cand):
    try:
        out = subprocess.check_output(
            [cand, "-c", "import sys;print('%d.%d.%d'%sys.version_info[:3])"],
            stderr=subprocess.STDOUT)
        ver = tuple(int(x) for x in out.decode().strip().split("."))
        return ver
    except Exception:
        return None

if sys.version_info[0] < 3:
    candidates = []
    for pattern in ("/usr/local/bin/python3*", "/usr/bin/python3*",
                    "/opt/*/bin/python3*", "/usr/local/opt/*/bin/python3*"):
        for path in sorted(glob.glob(pattern)):
            if path not in candidates and "config" not in path:
                candidates.append(path)
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        if folder:
            cand = os.path.join(folder, "python3")
            if cand not in candidates:
                candidates.append(cand)
    best = None
    for cand in candidates:
        if os.path.isfile(cand) and os.access(cand, os.X_OK):
            ver = probe(cand)
            print("bot.py: kandidat %s versi %s" % (cand, ver))
            if ver and ver >= (3, 6) and (best is None or ver > best[0]):
                best = (ver, cand)
    sys.stdout.flush()
    if best:
        print("bot.py: python %s -> exec %s (python %s) main.py" % (
            sys.version.split()[0], best[1], ".".join(str(x) for x in best[0])))
        sys.stdout.flush()
        os.execv(best[1], [best[1], "-u", MAIN])
    print("bot.py: python3 >= 3.6 TIDAK ditemukan di image ini.")
    print("bot.py: ganti Docker Image di Startup ke varian python_3.11/3.12, lalu Start lagi.")
    sys.exit(1)

print("bot.py: python %s langsung main.py" % sys.version.split()[0])
sys.stdout.flush()
import runpy
runpy.run_path(MAIN, run_name="__main__")
