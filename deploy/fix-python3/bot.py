#!/usr/bin/env python
# Launcher kompatibel Python 2/3.
# Panel AppHost menjalankan "python bot.py" dan python di image
# menunjuk Python 2.7, sedangkan main.py butuh Python 3
# (print(..., flush=True) = SyntaxError di Python 2).
# Bila launcher ini jalan di Python 2, ia exec ulang ke python3.
import glob
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
os.chdir(BASE)
MAIN = os.path.join(BASE, "main.py")

if sys.version_info[0] < 3:
    candidates = [
        "/usr/local/bin/python3",
        "/usr/bin/python3",
        "/usr/local/bin/python3.13",
        "/usr/local/bin/python3.12",
        "/usr/local/bin/python3.11",
        "/usr/local/bin/python3.10",
        "/usr/bin/python3.12",
        "/usr/bin/python3.11",
        "/usr/bin/python3.10",
    ]
    # Tambahkan python3* apa pun yang ada di PATH / folder bin umum.
    for pattern in ("/usr/local/bin/python3*", "/usr/bin/python3*"):
        for path in sorted(glob.glob(pattern)):
            if path not in candidates:
                candidates.append(path)
    for folder in os.environ.get("PATH", "").split(os.pathsep):
        if folder:
            cand = os.path.join(folder, "python3")
            if cand not in candidates:
                candidates.append(cand)
    for cand in candidates:
        if os.path.isfile(cand) and os.access(cand, os.X_OK):
            print("bot.py: python %s -> exec %s main.py" % (sys.version.split()[0], cand))
            sys.stdout.flush()
            os.execv(cand, [cand, "-u", MAIN])
    print("bot.py: python3 TIDAK ditemukan di image ini.")
    print("bot.py: python sekarang %s" % sys.version.replace("\n", " "))
    print("bot.py: isi /usr/local/bin: %s" % sorted(glob.glob("/usr/local/bin/python*")))
    print("bot.py: isi /usr/bin: %s" % sorted(glob.glob("/usr/bin/python*")))
    print("bot.py: ganti Docker Image di Startup ke varian python_3.x, lalu Start lagi.")
    sys.exit(1)

import runpy
runpy.run_path(MAIN, run_name="__main__")
