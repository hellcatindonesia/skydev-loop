#!/usr/bin/env python3
"""Patch v178 -> v179: cabut auto-grant premium/superPass.

Akar (Bartes 2026-12-30 16:21, screenshot SUPER PREMIUM
DIAKTIFKAN padahal belum membeli): kebijakan v138
v138_ensure_pass_items() memberi item syarat premium 12125 +
superPass 12127 OTOMATIS tiap client meminta progressiveStore
pass / klaim pass, alasan lama IAP tidak bisa di localhost.
Client membaca kepemilikan item itu sebagai pass aktif.

v179: auto-grant dicabut total. Premium/superPass hanya aktif
bila itemnya sungguhan dibeli (offer) / diberi panel
(grant_item 12125/12127). Akun lama di-heal sekali di
ensure_account_fields (sebelum var owned terkirim saat login /
sebelum aksi panel): 12125/12127 hasil auto-grant dibuang dari
owned+ownedCounts, flag passV179. Heal hanya sekali, jadi beri
panel / beli sesudahnya tidak ikut tercabut. Hadiah premium
yang sudah terlanjur diklaim tidak ditarik.
"""
import sys

path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
s = open(path, encoding="utf-8").read()

def rep(old, new, wajib=1):
    global s
    n = s.count(old)
    assert n == wajib, "pola %r ketemu %d, wajib %d" % (old[:80], n, wajib)
    s = s.replace(old, new)

rep("SERVER_VERSION=178", "SERVER_VERSION=179")
s = s.replace('"server":"pkxd-server-v178"', '"server":"pkxd-server-v179"')
s = s.replace('"server=pkxd-server-v178"', '"server=pkxd-server-v179"')
rep("=== PK XD server v178 BESAR", "=== PK XD server v179 BESAR")

# Heal sekali akun lama, sesudah heal subscription v170 di
# ensure_account_fields (jalan sebelum var owned login terkirim
# dan sebelum aksi panel grant_item).
rep('''    if not acc.get("subV170"):
        if acc.get("subscription"): acc["subscription"]={}
        acc["subV170"]=True; changed=True''',
'''    if not acc.get("subV170"):
        if acc.get("subscription"): acc["subscription"]={}
        acc["subV170"]=True; changed=True
    # v179 KOREKSI Bartes 2026-12-30: SUPER PREMIUM DIAKTIFKAN
    # padahal belum membeli. Akar: v138_ensure_pass_items memberi
    # item syarat premium 12125 + superPass 12127 otomatis tiap
    # progressiveStore/claim pass diminta (kebijakan lama IAP
    # localhost). Auto-grant dicabut; akun lama dibersihkan
    # SEKALI di sini. Sesudah flag ini, item yang sama hanya
    # masuk owned bila dibeli / diberi panel, dan tidak dicabut
    # lagi. Hadiah premium terlanjur klaim tidak ditarik.
    if not acc.get("passV179"):
        _strip=[i for i in (12125,12127) if i in (acc.get("owned") or [])]
        if _strip:
            acc["owned"]=sorted(i for i in (acc.get("owned") or []) if i not in (12125,12127))
            _oc=dict(acc.get("ownedCounts") or {})
            for i in (12125,12127): _oc.pop(str(i),None)
            acc["ownedCounts"]=_oc
            print("!! v179 item premium/superPass auto-grant dicabut: %s"%_strip,flush=True)
        acc["passV179"]=True; changed=True''')

# Fungsi auto-grant dihapus total.
rep('''def v138_ensure_pass_items(acc):
    # Kebijakan server pribadi terlabel: premium/superPass asli
    # syarat item IAP 12125/12127, IAP tidak bisa di localhost.
    # Diberi sekali agar kolom premium+superPass bisa diklaim.
    owned=list(acc.get("owned") or []); counts=dict(acc.get("ownedCounts") or {}); new=[]
    for iid in (12125,12127):
        if iid not in owned: owned.append(iid); counts[str(iid)]=1; new.append(iid)
    if new: update_account(LAST_UID[0],owned=sorted(owned),ownedCounts=counts)
    return new
''',
'''# v179: v138_ensure_pass_items (auto-grant 12125/12127) DIHAPUS.
# Premium/superPass hanya aktif bila item syaratnya dibeli /
# diberi panel; klaim tanpa item ditolak requirement_not_met
# oleh v138_claim_one seperti aslinya.
''')

# Call-site 1: progressiveStore pass.
rep('''        if _store==V138_PASS_STORE:
            _new=v138_ensure_pass_items(acc)
            if _new: log_block("pass-v138","item premium/superPass %s diberi sekali (IAP localhost)"%_new); acc=current_account()
''',
'''        if _store==V138_PASS_STORE:
            log_block("pass-v179","progressive premium=%s super=%s (tanpa auto-grant)"%(12125 in (acc.get("owned") or []),12127 in (acc.get("owned") or [])))
''')

# Call-site 2: claim pass.
rep('''        if _store==V138_PASS_STORE: v138_ensure_pass_items(acc); acc=current_account()
''', '')

# Like rumah sendiri sekali seperti game asli (Bartes sekalian):
# v<=178 target!=me memblokir semua like diri. Type rumah (0)
# ke diri sendiri kini diterima; dedupe likesGiven["0"] berisi
# uid sendiri membuat klik berikutnya tidak menambah count.
# Like profil diri tetap diblokir.
rep('''        if target and target!=me and target not in mine:''',
'''        if target and (target!=me or ltype==0) and target not in mine:''')
rep('''                log_block("interaksi-v118","like type=%d target_count=%d"%(ltype,cnt))''',
'''                log_block("interaksi-v179","like type=%d target_count=%d diri_sendiri=%s"%(ltype,cnt,target==me))''')

assert "v138_ensure_pass_items(" not in s
open(path, "w", encoding="utf-8").write(s)
print("patch v179 ok", len(s.encode()))
