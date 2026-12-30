#!/usr/bin/env python3
"""Patch v194 -> v195: watchdog AFK 5 menit, jaringan mati tetap detik.

Bartes 2026-12-30 20:22 WIB: akun baru customize TcpDisconnection
beberapa detik; idle disconnect game asli biasanya 5 menit AFK.
Log VPS membuktikan: onboarding-step customize 20:21:45, off-v194
memutus 20:21:54 (watchdog frame 8 detik) -- layar customize akun
baru tidak mengirim frame/ping, jadi idle sah terbaca off.

Perbaikan dua lapis dipisah tegas:
1. Watchdog frame aplikasi 8 -> 300 detik (5 menit AFK persis
   game asli): customize/menu/toko/idle sah tidak terputus.
2. Jaringan/perangkat mati tetap beberapa detik: TCP keepalive
   idle3/intvl1/cnt2 + TCP_USER_TIMEOUT 5 detik TIDAK diubah;
   aplikasi ditutup paksa -> FIN/RST OS -> leave seketika.
   Rumah pemain off jaringan mati hilang beberapa detik.
"""
import sys
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:100],n,wajib)
    s=s.replace(old,new)

rep("SERVER_VERSION=194","SERVER_VERSION=195")
s=s.replace("pkxd-server-v194","pkxd-server-v195")
rep("=== PK XD server v194 BESAR","=== PK XD server v195 BESAR")

rep("    conn.settimeout(1)  # v194: bangun tiap detik untuk watchdog off 8 detik\n",
    "    conn.settimeout(1)  # v195: bangun tiap detik untuk watchdog AFK 300 detik\n")
rep("""    # ping/posisi ditangkap watchdog 8 detik di loop recv.""",
    """    # ping/posisi ditangkap watchdog AFK 300 detik di loop recv
    # (v195: customize akun baru tidak kirim frame, 8 detik salah
    # memutus idle sah; game asli disconnect AFK 5 menit).""")
rep("""                # v194 watchdog: hanya pemain yang sudah masuk
                # world. Tanpa frame client (ping/posisi/event)
                # 8 detik = aplikasi off/background, tutup sesi
                # agar leave+hapus rumah terkirim ke pemain lain.""",
    """                # v195 watchdog AFK 5 menit: hanya pemain yang
                # sudah masuk world. Tanpa frame client 300 detik
                # = AFK seperti game asli, tutup sesi agar leave+
                # hapus rumah terkirim. Customize/menu/toko idle
                # sah tidak terputus; jaringan mati ditangkap
                # keepalive ~5 detik, bukan watchdog ini.""")
rep('if _ws.get("joined") and _ws.get("world_spawned") and _idle>=8:',
    'if _ws.get("joined") and _ws.get("world_spawned") and _idle>=300:')
rep('_d188_close_reason[0]="off-watchdog-8dtk"',
    '_d188_close_reason[0]="afk-watchdog-300dtk"')
rep('log_block("off-v194",','log_block("off-v195",')

open(path,"w",encoding="utf-8").write(s)
print("patch v195 ok")
