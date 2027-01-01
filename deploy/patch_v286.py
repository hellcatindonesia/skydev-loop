#!/usr/bin/env python3
"""v286: Freezing Fun macet loading sesudah match_found.

Log live 2027-01-01 21:25 WIB (server lama): join lobby=3,
match_found terkirim, client disconnect 0,25dtk kemudian untuk
reconnect ke match server (alur asli probe v284), tetapi
_shooter_disconnect langsung membersihkan PENDING_MATCH/
PENDING_ALLOC dan _shooter_close_if_done menutup game karena
belum ada pemain shooter-joined (state queue). Reconnect login
masuk room world, _mm_on_login tidak menemukan pending,
start_match tidak pernah terkirim, client diam di loading.

Perbaikan: disconnect saat state queue, pemain belum
shooter-joined, dan pending match masih ada = transit
reconnect, bukan quit. Pending dipertahankan, game tidak
ditutup, grace 30dtk: bila tidak reconnect juga, barulah
pending dibersihkan dan game ditutup bila selesai.
_shooter_close_if_done juga tidak menutup game queue yang
masih punya pemain pending (transit).
"""
import sys
path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
src = open(path, encoding="utf-8").read()

def rep(old, new, count=1):
    global src
    assert src.count(old) == count, (old[:100], src.count(old), count)
    src = src.replace(old, new)

rep("SERVER_VERSION=285\n", "SERVER_VERSION=286\n")
assert src.count("pkxd-server-v285") >= 5
src = src.replace("pkxd-server-v285", "pkxd-server-v286")

# Guard close: game queue dengan pemain pending (transit
# reconnect) tidak boleh ditutup hanya karena belum joined.
rep('''        empty=not joined and g["state"] in ("queue","finish")''',
    '''        # v286 pemain pending = transit reconnect sesudah
        # match_found; game queue-nya jangan ditutup.
        _pending=[u for u in list(g["players"])+list(g.get("expected") or []) if PENDING_MATCH.get(u)==g["matchId"]]
        empty=not joined and g["state"] in ("queue","finish") and not _pending''')

# Disconnect transit reconnect: pertahankan pending + grace.
rep('''    g=_shooter_game_for(uid,create=False)
    if not g: return
    with _mg_lock:
        p=g["players"].get(uid)
        if p and p.get("joined") and not p.get("collected"):
            p["left"]=True
            if g["state"]!="finish": p["quitBeforeFinish"]=True
    _shooter_clear_pending_only(uid,g["matchId"])''',
    '''    g=_shooter_game_for(uid,create=False)
    if not g: return
    _mid=str(g["matchId"])
    with _mg_lock:
        p=g["players"].get(uid)
        _joined=bool(p and p.get("joined"))
    if g["state"]=="queue" and not _joined and PENDING_MATCH.get(uid)==_mid:
        # v286 AKAR loading Freezing Fun (log 21:25 WIB):
        # disconnect ini transit reconnect sesudah match_found,
        # bukan quit. Pending dipertahankan agar login berikut
        # masuk room match dan start_match terkirim; grace
        # 30dtk membersihkan bila tidak reconnect juga.
        log_block("freezing-v286","disconnect transit reconnect match=%s pemain=%s pending dipertahankan grace=30dtk"%(
            _mid[:8],uid[:8]))
        def _grace286():
            if session_by_uid(uid): return
            if PENDING_MATCH.get(uid)!=_mid: return
            gg=MINIGAMES.get(_mid)
            if not gg or gg.get("closed"): return
            with _mg_lock:
                pp=gg["players"].get(uid)
                if pp and pp.get("joined"): return
                if pp: pp["left"]=True; pp["quitBeforeFinish"]=True
            _shooter_clear_pending_only(uid,_mid)
            log_block("freezing-v286","grace reconnect habis match=%s pemain=%s pending dibersihkan"%(
                _mid[:8],uid[:8]))
            _shooter_close_if_done(gg)
        _t286=threading.Timer(30.0,_grace286); _t286.daemon=True; _t286.start()
        return
    with _mg_lock:
        p=g["players"].get(uid)
        if p and p.get("joined") and not p.get("collected"):
            p["left"]=True
            if g["state"]!="finish": p["quitBeforeFinish"]=True
    _shooter_clear_pending_only(uid,g["matchId"])''')

open(path, "w", encoding="utf-8").write(src)
print("patch v286 OK")
