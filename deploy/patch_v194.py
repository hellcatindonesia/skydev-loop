#!/usr/bin/env python3
"""Patch v193 -> v194: deteksi pemain off beberapa detik.

Bartes 2026-12-30 20:16 WIB: di game asli rumah hilang hanya
beberapa detik ketika user off; v193 keepalive idle20/intvl5/
cnt3 (~35 detik) terlalu lama.

Dua lapis, target 5-8 detik:
1. TCP keepalive idle3/intvl1/cnt2 + TCP_USER_TIMEOUT 5 detik:
   jaringan/perangkat mati tanpa FIN terdeteksi ~5 detik sesudah
   ACK terakhir. Idle sah tetap aman: kernel client menjawab
   probe walau pemain diam di menu/toko.
2. Watchdog aplikasi 8 detik, HANYA sesudah joined + masuk
   world (C pertama): tiap frame client (ping opcode1, posisi
   C TCP/UDP, event apa pun) memperbarui last_seen. Aplikasi
   ditutup/background sehingga ping+posisi berhenti -> sesi
   ditutup, leave v193 (var s kosong + opcode10/12) terkirim,
   rumah hilang dari layar pemain lain. Sebelum masuk world
   watchdog mati agar login/loading lama tidak terputus.
"""
import sys
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:100],n,wajib)
    s=s.replace(old,new)

rep("SERVER_VERSION=193","SERVER_VERSION=194")
s=s.replace("pkxd-server-v193","pkxd-server-v194")
rep("=== PK XD server v193 BESAR","=== PK XD server v194 BESAR")

# --- sesi: last_seen untuk watchdog ---
rep('sess={"pid":pid,"uid":None,"send":send,"gen":0,"joined":False,"transport":transport,"last_pos":None,"slot":None,"aaa":None,"ip":str(ip or "")}',
    'sess={"pid":pid,"uid":None,"send":send,"gen":0,"joined":False,"transport":transport,"last_pos":None,"slot":None,"aaa":None,"ip":str(ip or ""),"last_seen":time.monotonic(),"last_frame":"connect"}')
rep('sess["uid"]=str(uid); sess["joined"]=True;',
    'sess["uid"]=str(uid); sess["joined"]=True; sess["last_seen"]=time.monotonic(); sess["last_frame"]="login";')

# --- tiap frame client memperbarui last_seen ---
rep('''def handle_feather(payload, send, transport="tcp"):
    if not payload: return
    op=payload[0]''',
'''def handle_feather(payload, send, transport="tcp"):
    if not payload: return
    op=payload[0]
    # v194 watchdog off: ping/posisi/event client apa pun = hidup.
    try:
        with _sess_lock:
            _ls=SESSIONS.get(ctx_pid())
            if _ls is not None:
                _ls["last_seen"]=time.monotonic()
                _ls["last_frame"]="op%d/%s"%(op,transport)
    except Exception: pass''')

# --- tcp_conn: recv timeout 1 detik + keepalive cepat ---
rep("    conn.settimeout(600)\n",
    "    conn.settimeout(1)  # v194: bangun tiap detik untuk watchdog off 8 detik\n")
rep('''    # v193 keepalive: aplikasi ditutup paksa/jaringan putus tanpa
    # FIN dulu tidak terdeteksi sampai recv timeout 600 detik,
    # rumah+avatar pemain off tetap ada di layar pemain lain.
    # Probe idle20/intvl5/cnt3 -> koneksi mati ~35 detik, recv
    # error, leave terkirim. Idle sah tidak terputus (kernel ACK).
    try:
        conn.setsockopt(socket.SOL_SOCKET,socket.SO_KEEPALIVE,1)
        conn.setsockopt(socket.IPPROTO_TCP,socket.TCP_KEEPIDLE,20)
        conn.setsockopt(socket.IPPROTO_TCP,socket.TCP_KEEPINTVL,5)
        conn.setsockopt(socket.IPPROTO_TCP,socket.TCP_KEEPCNT,3)
    except Exception: pass''',
'''    # v194 keepalive cepat (Bartes: game asli rumah hilang
    # beberapa detik user off; v193 ~35 detik terlalu lama).
    # Probe idle3/intvl1/cnt2 + USER_TIMEOUT 5dtk -> jaringan/
    # perangkat mati tanpa FIN terdeteksi ~5 detik. Idle sah
    # tidak terputus: kernel client menjawab probe walau pemain
    # diam di menu/toko. Aplikasi background yang berhenti
    # ping/posisi ditangkap watchdog 8 detik di loop recv.
    try:
        conn.setsockopt(socket.SOL_SOCKET,socket.SO_KEEPALIVE,1)
        conn.setsockopt(socket.IPPROTO_TCP,socket.TCP_KEEPIDLE,3)
        conn.setsockopt(socket.IPPROTO_TCP,socket.TCP_KEEPINTVL,1)
        conn.setsockopt(socket.IPPROTO_TCP,socket.TCP_KEEPCNT,2)
        if hasattr(socket,"TCP_USER_TIMEOUT"):
            conn.setsockopt(socket.IPPROTO_TCP,socket.TCP_USER_TIMEOUT,5000)
    except Exception: pass''')

# --- loop recv: watchdog 8 detik sesudah masuk world ---
rep('''        while True:
            data = conn.recv(65536)''',
'''        while True:
            try:
                data = conn.recv(65536)
            except socket.timeout:
                # v194 watchdog: hanya pemain yang sudah masuk
                # world. Tanpa frame client (ping/posisi/event)
                # 8 detik = aplikasi off/background, tutup sesi
                # agar leave+hapus rumah terkirim ke pemain lain.
                with _sess_lock: _ws=dict(SESSIONS.get(_sess["pid"]) or {})
                _idle=time.monotonic()-float(_ws.get("last_seen") or time.monotonic())
                if _ws.get("joined") and _ws.get("world_spawned") and _idle>=8:
                    _d188_close_reason[0]="off-watchdog-8dtk"
                    log_block("off-v194","pid=%d slot=%s tanpa frame client %.1f detik frame_terakhir=%s sesi ditutup, leave+hapus rumah dikirim"%(
                        _sess["pid"],_ws.get("slot"),_idle,_ws.get("last_frame")))
                    break
                continue''')

# --- sesudah handle frame: last_seen segar (handler lama) ---
rep('''                _ft0=time.time()
                try:
                    handle_feather(payload, send)''',
'''                _ft0=time.time()
                try:
                    handle_feather(payload, send)
                    with _sess_lock:
                        if _sess["pid"] in SESSIONS:
                            SESSIONS[_sess["pid"]]["last_seen"]=time.monotonic()
                            SESSIONS[_sess["pid"]]["last_frame"]="%s/tcp"%(_nm or ("op%d"%_op))''')

open(path,"w",encoding="utf-8").write(s)
print("patch v194 ok")
