#!/usr/bin/env python3
"""Patch v323 -> v324 Builder hanya pet terlihat, avatar tidak.

Laporan Bartes 2027-01-02 14:58 WIB: dekorasi sama, kursi
terisi terbukti, Terdekat menampilkan lawan, pet lawan
terlihat, wujud avatar tidak terlihat dua arah.
Log 14:56-14:57: JollyFalcon slot0 masuk dulu, Admin slot1;
announce 19 frame, ensure_spawn dua arah, avatar resync
frame 23/24 dua arah, presence resync, C relay, pet sync
semua terkirim. Presence sampai, avatar tidak tampil.

Banding frame probe server asli dua akun satu activity
(run 53267144539) vs kita, sesudah koreksi decoder typed
(1=str,2=int,3=byte,4=bool,5=bytes,6=list):
- Bulk tbulvb pemain lama asli 19 kunci; kita sudah sama
  sejak v323.
- Announce pendatang asli: op11 + op9 + tbulv HANYA
  i,l,sr,hw,ct,o (6 var, urutan itu) + op11. Tanpa
  s/ht/k/m/j/D/rt/y/pl/hs/sdd/brp/bp, tanpa aaa.
- Kita announce/ensure/resync activity mengirim 19 var
  spawn termasuk s (data rumah) + ht + k + m. Di scene
  activity var rumah itu jalur CreateRemotePlayerHouse;
  avatar remote tertahan/tidak ditampilkan, sedangkan pet
  (ap + frame pet, tanpa rumah) tampil. Itu cocok dengan
  gejala pet terlihat avatar tidak, dan dengan bulk yang
  tiba sebelum scene termuat tidak menahan apa pun.

v324 samakan spawn activity ke announce asli persis:
spawn_var_frames activity hanya i,l,sr,hw,ct,o tanpa aaa;
bulk tbulvb activity tetap 19 kunci; world tidak diubah.
Var client I/h/A (invisible/editing rumah/layer world)
tidak di-relay dan tidak di-replay di room activity agar
tidak menimpa spawn activity; pet ap tetap jalan.
"""
import sys
src=open(sys.argv[1],encoding="utf-8").read(); out=src
def rep(old,new,n=1):
    global out
    assert out.count(old)==n,(old[:100],out.count(old))
    out=out.replace(old,new)
rep("SERVER_VERSION=323","SERVER_VERSION=324")

# spawn activity: 6 var announce asli saja, tanpa aaa
old='''    if activity:
        # v323 spawn activity 19 kunci asli, tanpa I/ds/po/ap
        keep={"i","l","sr","s","ht","k","m","j","D","rt","y","pl","hs","hw","ct","sdd","brp","bp","o"}
    frames=[]
    if aaa:  # v205 aaa ekor spawn capture, dulu parameter dibuang'''
new='''    if activity:
        # v324 spawn activity HANYA 6 var announce asli
        # i,l,sr,hw,ct,o. s/ht/k/m di announce activity
        # memicu jalur rumah remote di scene Builder dan
        # avatar tertahan tidak tampil (pet tetap tampil).
        keep={"i","l","sr","hw","ct","o"}
    frames=[]
    if aaa and not activity:  # v205 aaa ekor spawn capture; v324 activity tanpa aaa persis announce asli'''
rep(old,new)

# resync activity: i tetap ada di 6 var; komentar lama s/ht
old='''            # v323 activity resync memuat i/s/ht lengkap;
            # membuangnya membuat spawn ulang tanpa slot.'''
new='''            # v324 activity resync 6 var asli termasuk i;
            # tanpa s/ht/k/m agar avatar tidak tertahan rumah.'''
rep(old,new)

# relay var client: I/h/A tidak masuk room activity
old='''                if _key in RELAY_VAR_KEYS:
                    # v115 lewat relay_var_frame agar var i ditulis'''
new='''                if _key in RELAY_VAR_KEYS and not (
                        _key in ("I","h","A")
                        and sess_room(_pid).startswith("activity:")):
                    # v324 var invisible/editing/layer world
                    # tidak di-relay di activity (log ugc-v324
                    # di bawah); pet ap tetap di-relay.
                    # v115 lewat relay_var_frame agar var i ditulis'''
rep(old,new)

# replay var C-pertama: activity lewati I/h/A juga
old='''                        for _vk in sorted((_o.get("vars") or {}).keys()):  # v164 var publik; v215 ap/s/i/ht dilewati (basi/respawn, ditangani spawn+pet sync)
                            if _vk in ("ap","s","i","ht"): continue'''
new='''                        for _vk in sorted((_o.get("vars") or {}).keys()):  # v164 var publik; v215 ap/s/i/ht dilewati (basi/respawn, ditangani spawn+pet sync)
                            if _vk in ("ap","s","i","ht"): continue
                            # v324 activity: I/h/A basi tidak
                            # di-replay menimpa spawn 6 var asli.
                            if _myroom.startswith("activity:") and _vk in ("I","h","A"): continue'''
rep(old,new)

# log penanda v324 di announce activity
old='''    log_block("multi-sesi-v117","announce pid=%d opcode11=%s opcode9+spawn-vars %d frame aaa=%s slot_global=%s ke %d pemain"%(_pid,with_connected,_nframes,bool(_me.get("aaa")),(_me.get("slot")),len(_targets)))'''
new='''    log_block("multi-sesi-v117","announce pid=%d opcode11=%s opcode9+spawn-vars %d frame aaa=%s slot_global=%s ke %d pemain"%(_pid,with_connected,_nframes,bool(_me.get("aaa")),(_me.get("slot")),len(_targets)))
    if str(_me.get("room") or "").startswith("activity:"):
        log_block("ugc-v324","announce activity pid=%d spawn_vars=i,l,sr,hw,ct,o frame=%d"%(_pid,_nframes))'''
rep(old,new)

open(sys.argv[2],"w",encoding="utf-8").write(out)
print("patch v324 OK",len(out))
