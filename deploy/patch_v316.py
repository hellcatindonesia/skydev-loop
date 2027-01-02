import sys
src = open(sys.argv[1]).read()
assert "SERVER_VERSION=315" in src
src = src.replace("SERVER_VERSION=315", "SERVER_VERSION=316", 1)

def rep(old, new, n=1):
    global src
    assert src.count(old) == n, (src.count(old), old[:120])
    src = src.replace(old, new, n)

# --- v316 VFX PENANDA PARTY DI RUMAH (laporan Bartes
# 2027-01-02 12:58 WIB + dump + probe server asli run
# 53257616710) ---
# Dump: PartyService.OnCurrentServerParties/OnStartParty ->
# SetPartyStatusAsync(party, homeController) ->
# HomeController.SetPartyStatusForUser(ownerId, mode);
# OnStopParty -> mode False. Jadi cahaya/VFX penanda rumah
# party murni digerakkan client dari frame party, bukan var
# rumah. Probe asli dua akun satu game server
# (destinationUserId): StartParty publik DAN private
# disiarkan ke penghuni server yang sama byte-identik dengan
# balasan owner (eid1 owner success partyId); StopParty
# disiarkan sama; CurrentServerParties pendatang baru memuat
# party aktif termasuk private; tanpa party = 1001 saja.
# v314 hanya membalas Start ke owner (tidak broadcast),
# sedangkan Stop sudah broadcast: pemain yang sudah di world
# saat party dimulai tidak pernah menerima Start, dan client
# hanya meminta Current saat init -> rumah owner tidak
# ber-VFX di layar mereka sampai relogin. Fix: broadcast
# Start ke sesi joined room yang sama (clone owner ikut,
# sesi pengirim dikecualikan karena menerima balasan handler)
# + tamu party, persis pola broadcast Stop v314.

rep('''def _party314_stop(owner,reason):''',
    '''def _party316_broadcast_start(p,exclude_pid=None):
    # v316 Start disiarkan ke room yang sama persis probe asli
    # (byte identik balasan owner) agar client penghuni lain
    # menyalakan VFX penanda party di rumah owner. Sesi pengirim
    # dikecualikan: ia menerima balasan handler StartParty.
    payload=event(8,"party",pb_int(1,1)+pb_str(2,p["owner"])
                  +pb_bool(3,True)+pb_str(5,p["partyId"]))
    targets={}
    with _sess_lock:
        for x in SESSIONS.values():
            if (x.get("joined") and x.get("send")
                    and int(x["pid"])!=int(exclude_pid or 0)
                    and str(x.get("room") or "world")==str(p.get("room") or "world")):
                targets[int(x["pid"])]=dict(x)
    for uid in list((p.get("guests") or {}).keys()):
        for x in sessions_by_uid(uid):
            if int(x["pid"])!=int(exclude_pid or 0):
                targets[int(x["pid"])]=x
    sent=0
    for x in targets.values():
        try: x["send"](frame(payload)); sent+=1
        except Exception: pass
    log_block("party-v316","start broadcast owner=%s party=%s private=%s terkirim=%d"%(
        p["owner"][:8],p["partyId"][-13:],bool(p.get("private")),sent))
    return sent
def _party314_stop(owner,reason):''')

rep('''        log_block("party-v314","start owner=%s private=%s room=%s party=%s idempotent=%s"%(
            me[:8],is_private,room,party_id[-13:],bool(old)))
        return pb_int(1,1)+pb_str(2,me)+pb_bool(3,True)+pb_str(5,party_id)''',
    '''        log_block("party-v314","start owner=%s private=%s room=%s party=%s idempotent=%s"%(
            me[:8],is_private,room,party_id[-13:],bool(old)))
        # v316 siarkan Start ke penghuni room lain (VFX rumah
        # party di layar mereka); owner menerima balasan ini.
        with _party314_lock:
            _p316=dict(PARTIES314.get(me) or {})
        if _p316: _party316_broadcast_start(_p316,exclude_pid=ctx_pid())
        return pb_int(1,1)+pb_str(2,me)+pb_bool(3,True)+pb_str(5,party_id)''')

open(sys.argv[2], "w").write(src)
print("patch v316 ok", len(src))
