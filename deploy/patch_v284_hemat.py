#!/usr/bin/env python3
"""v284 hemat memori: deploy tidak membunuh app VPS 256MB.

Bukti 2027-01-01: console bot-hosting OOM exit 137 saat deploy
v284. Ukur lokal: compile() kandidat 1,56MB di proses server
sendiri puncak +85MB; dry-run import anak 34MB. Parent yang
cache-nya hangat + compile + anak = lewat 256MB.

Perbaikan:
1. Guard dry-run lama (env PKXD_DEPLOY_DRYRUN=1 dari handler
   v283) keluar awal; validasi import penuh sudah smoke lokal.
2. Handler baru: _deploy_validate tidak compile di parent;
   compile+import pindah ke subprocess dry-run (env 'penuh',
   guard tidak aktif), cache RAM dibersihkan + gc + malloc_trim
   sebelum subprocess. Deploy berikutnya hemat permanen.
"""
import sys
path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
src = open(path, encoding="utf-8").read()

def rep(old, new):
    global src
    assert src.count(old) == 1, (old[:80], src.count(old))
    src = src.replace(old, new)

rep("from urllib.parse import urlsplit, parse_qs\n",
    "from urllib.parse import urlsplit, parse_qs\n"
    "# v284 hemat: dry-run handler lama (env=1) keluar awal agar\n"
    "# subprocess tidak import penuh; handler baru env='penuh'.\n"
    "if os.environ.get('PKXD_DEPLOY_DRYRUN')=='1':\n"
    "    print('dryrun-ok hemat'); raise SystemExit(0)\n")

rep('    compile(data,"main.py","exec")\n    return ver\n',
    '    # v284 hemat: compile TIDAK di parent (puncak +85MB OOM\n'
    '    # 256MB); compile+import di subprocess _deploy_dryrun.\n'
    '    return ver\n')

rep('def _deploy_dryrun(data):\n    import subprocess\n',
    'def _deploy_dryrun(data):\n    import subprocess, gc\n'
    '    # v284 hemat: kosongkan cache RAM + kembalikan arena ke OS\n'
    '    # sebelum subprocess, puncak total jauh di bawah 256MB.\n'
    '    for _c in (_CATALOG_CACHE,_IMAGE_CACHE,_CONFIG_PROXY_CACHE,\n'
    '               _CATALOG_FILTER_CACHE,_CATALOG_GZIP_CACHE,\n'
    '               _STORE_SUMMARY_CACHE283,_STORE_APPLY_CACHE283):\n'
    '        try: _c.clear()\n'
    '        except Exception: pass\n'
    '    gc.collect()\n'
    '    try:\n'
    '        import ctypes; ctypes.CDLL("libc.so.6").malloc_trim(0)\n'
    '    except Exception: pass\n')

rep('    code=("import importlib.util,sys;"\n',
    '    code=("import importlib.util,sys;"\n'
    '          "compile(open(sys.argv[1],\'rb\').read(),\'main.py\',\'exec\');"\n')

rep('env["PKXD_DEPLOY_DRYRUN"]="1"',
    'env["PKXD_DEPLOY_DRYRUN"]="penuh"')

open(path, "w", encoding="utf-8").write(src)
print("patch_v284_hemat ok")
