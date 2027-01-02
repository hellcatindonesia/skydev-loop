#!/usr/bin/env python3
"""Patch v325 -> v326 Builder terlihat satu arah.

Log 2027-01-02 16:05-16:06 WIB: Admin pid274003 masuk
activity dulu slot0, JollyFalcon pid274004 menyusul slot1.
Pendatang melihat pemain lama, pemain lama tidak melihat
pendatang, walau ensure_spawn+announce login, presence
resync dua arah, PL relay layer300 + PL resync frame=2
semua terkirim.

Asimetri jalur data:
- Pendatang menerima tbulvb bulk pemain lama 19 kunci
  lengkap (rt,D,hs,ht,bp,hw,sr,brp,i,j,k,l,m,o,ct,sdd,
  s,y,pl) -> model tampil (layer PL300 v325).
- Pemain lama hanya menerima announce spawn 6 var
  i,l,sr,hw,ct,o (v324, berdasar decoder probe v322
  yang salah). Probe timeline asli v325 (run
  53270585809+53270859266) mengoreksi: announce asli
  var publik lengkap i,l,s,ht,k,m,j,[ap],D,rt,y,pl,hs,
  hw,ct,sdd,brp,bp,o,sr sekali saat login pendatang;
  bulk asli 19 kunci + ap bila pet aktif.

v326 samakan announce/resync activity ke var publik
lengkap asli; bulk activity +ap hanya bila pet aktif.
World tidak diubah.
"""
import sys
src=open(sys.argv[1],encoding="utf-8").read(); out=src
def rep(old,new,n=1):
    global out
    assert out.count(old)==n,(old[:100],out.count(old))
    out=out.replace(old,new)
rep("SERVER_VERSION=325","SERVER_VERSION=326")

# bulk tbulvb activity: 19 kunci + ap bila pet aktif (asli)
rep("""    if activity:
        _keep323=["rt","D","hs","ht","bp","hw","sr","brp","i","j","k","l","m","o","ct","sdd","s","y","pl"]
        vars_={_k:vars_[_k] for _k in _keep323 if _k in vars_}""",
"""    if activity:
        # v326 bulk asli 19 kunci + ap hanya bila pet aktif
        # (probe timeline v325: B bulk 20 kunci ap di antara
        # m dan o; A tanpa pet aktif 19 tanpa ap).
        _keep323=["rt","D","hs","ht","bp","hw","sr","brp","i","j","k","l","m"]
        if str(acc.get("activePetId") or ""): _keep323.append("ap")
        _keep323+=["o","ct","sdd","s","y","pl"]
        vars_={_k:vars_[_k] for _k in _keep323 if _k in vars_}""")

# spawn/announce/resync activity: var publik lengkap asli
rep("""    if activity:
        # v324 spawn activity HANYA 6 var announce asli
        # i,l,sr,hw,ct,o. s/ht/k/m di announce activity
        # memicu jalur rumah remote di scene Builder dan
        # avatar tertahan tidak tampil (pet tetap tampil).
        keep={"i","l","sr","hw","ct","o"}""",
"""    if activity:
        # v326 announce activity var publik LENGKAP persis
        # probe timeline asli v325. 6 var v324 artefak
        # decoder probe v322: pemain lama hanya menerima
        # announce ini (bulk lengkap hanya ke pendatang),
        # jadi model pendatang tidak tampil di layar
        # pemain lama walau PL layer300 benar (log
        # 16:05-16:06: pendatang melihat pemain lama,
        # sebaliknya tidak). ap hanya bila pet aktif,
        # seperti asli; ap kosong tetap dikirim agar pet
        # hantu penonton terhapus (v211).
        keep={"i","l","sr","s","ht","k","m","j","ap","D","rt",
              "y","pl","hs","hw","ct","sdd","brp","bp","o"}""")

# komentar resync activity + log announce
rep("""            # v324 activity resync 6 var asli termasuk i;
            # tanpa s/ht/k/m agar avatar tidak tertahan rumah.""",
"""            # v326 activity resync var publik lengkap asli
            # termasuk i/s/ht/k/m (lihat spawn_var_frames).""")
rep("""        log_block("ugc-v324","announce activity pid=%d spawn_vars=i,l,sr,hw,ct,o frame=%d"%(_pid,_nframes))""",
"""        log_block("ugc-v326","announce activity pid=%d spawn_vars=publik-lengkap frame=%d"%(_pid,_nframes))""")

open(sys.argv[2],"w",encoding="utf-8").write(out)
print("patch v326 OK")
