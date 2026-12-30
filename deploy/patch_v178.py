#!/usr/bin/env python3
"""Patch v177 -> v178: timer cooldown kalender event.

Akar: offerCap mengirim ServerTime dan NextAvailableAt dalam
DETIK, client membacanya sebagai epoch MILIDETIK (pola timestamp
proto lain: quest EndAt, pet CreatedAt). Cooldown 24 jam jadi
waktu 1970 di mata client -> dianggap sudah lewat -> kartu hari
berikutnya tampil "?" tanpa timer. v178 mengirim milidetik,
mendorong CapStatusUpdated (offerCap eid1) sesudah klaim
kalender, dan menyembuhkan state lama yang kartunya sudah
terklaim tapi lastClaimAt kosong.
"""
import sys

path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
s = open(path, encoding="utf-8").read()

def rep(old, new, wajib=1):
    global s
    n = s.count(old)
    assert n == wajib, "pola %r ketemu %d, wajib %d" % (old[:80], n, wajib)
    s = s.replace(old, new)

rep("SERVER_VERSION=177", "SERVER_VERSION=178")
rep('"version":"v177"', '"version":"v178"')
s = s.replace('"server":"pkxd-server-v177"', '"server":"pkxd-server-v178"')
s = s.replace('"server=pkxd-server-v177"', '"server=pkxd-server-v178"')
rep("=== PK XD server v177 BESAR", "=== PK XD server v178 BESAR")

# Helper cooldown kalender + CapStatusUpdated, sesudah v138_progress_updated
rep('''def v138_progress_updated(store,acc):
    return ("progressiveStore",pb_int(1,1)+pb_msg(2,v138_progress_bytes(store,acc)))''',
'''def v138_progress_updated(store,acc):
    return ("progressiveStore",pb_int(1,1)+pb_msg(2,v138_progress_bytes(store,acc)))
def v178_calendar_next(acc,now=None,heal=False):
    # v178 timer kalender: NextAvailableAt/ServerTime proto adalah
    # epoch MILIDETIK. v<=177 mengirim detik -> client membaca
    # cooldown selesai 1970 -> kartu berikutnya "?" tanpa timer.
    now=int(time.time()) if now is None else int(now)
    allp,st=v138_prog(acc,V138_CAL_STORE)
    last=int(st.get("lastClaimAt",0) or 0)
    if last>100000000000: last//=1000  # state lama terlanjur ms
    claimed=sum(1 for v in st["purchases"].values() if int(v or 0)>0)
    if heal and claimed and claimed<7 and not last:
        # kartu sudah terklaim tapi waktu klaim tidak tercatat:
        # mulai cooldown dari sekarang agar timer tampil dan kartu
        # berikutnya tidak bisa diklaim dobel hari yang sama.
        last=now; st["lastClaimAt"]=now; allp[V138_CAL_STORE]=st
        update_account(LAST_UID[0],progressiveStores=allp)
        log_block("offercap-v178","heal lastClaimAt kosong claimed=%d cooldown_mulai=%d"%(claimed,now))
    nxt=last+86400 if last else 0
    return nxt if nxt>now else 0
def v178_cap_updated(acc):
    now=int(time.time()); nxt=v178_calendar_next(acc,now)
    out=pb_int(1,1)+pb_str(2,V138_CAL_STORE)+pb_int(3,now*1000)
    if nxt: out+=pb_msg(4,pb_msg(1,pb_int(1,nxt*1000)))
    log_block("offercap-v178","CapStatusUpdated cooldown_sampai=%s serverTime_ms=%d"%(nxt or "-",now*1000))
    return ("offerCap",out)''')

# offerCap handler: milidetik + heal
rep('''        _store=f_str(f,2,""); acc=current_account(); _all,_st=v138_prog(acc,_store)
        _next=0
        if _store==V138_CAL_STORE and _st["lastClaimAt"]:
            _next=_st["lastClaimAt"]+86400
            if _next<=now: _next=0
        out=pb_int(1,0)+pb_bool(2,True)+pb_str(3,"")+pb_str(4,_store)+pb_int(5,now)
        if _next: out+=pb_msg(6,pb_msg(1,pb_int(1,_next)))
        log_block("offercap-v138","store=%s cooldown_sampai=%s serverTime=%d"%(_store,_next or "-",now))''',
'''        _store=f_str(f,2,""); acc=current_account()
        _next=v178_calendar_next(acc,now,heal=True) if _store==V138_CAL_STORE else 0
        out=pb_int(1,0)+pb_bool(2,True)+pb_str(3,"")+pb_str(4,_store)+pb_int(5,now*1000)
        if _next: out+=pb_msg(6,pb_msg(1,pb_int(1,_next*1000)))
        log_block("offercap-v178","store=%s cooldown_sampai=%s sisa_detik=%d serverTime_ms=%d"%(_store,_next or "-",max(0,_next-now),now*1000))''')

# Sesudah klaim kalender dorong CapStatusUpdated agar timer
# hari berikutnya langsung tampil tanpa buka ulang.
rep('''        return [(name,out)]+_marks+[var_broadcast("p",p_var(sorted(_acc2.get("owned") or []),_acc2.get("ownedCounts"))),
                var_broadcast("wa",wallet_money()),v138_progress_updated(_store,_acc2)]''',
'''        _extra=[v178_cap_updated(_acc2)] if _store==V138_CAL_STORE and _claimed else []
        return [(name,out)]+_marks+[var_broadcast("p",p_var(sorted(_acc2.get("owned") or []),_acc2.get("ownedCounts"))),
                var_broadcast("wa",wallet_money()),v138_progress_updated(_store,_acc2)]+_extra''')

open(path, "w", encoding="utf-8").write(s)
print("patch v178 ok", len(s.encode()))
