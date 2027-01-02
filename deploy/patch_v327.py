#!/usr/bin/env python3
"""Patch v326 -> v327 gerakan Builder patah-patah.

Bartes 2027-01-02 16:15 WIB: sudah saling ketemu di
Builder tapi pergerakan berdua patah-patah.

Log 16:14-16:15 WIB: C activity lewat TCP (allocation
activity tanpa gameServerUdpPort sejak v304; world UDP),
PL hanya 2x layer300, frekuensi C normal (ratusan per
sesi puluhan detik, bukan throttle). Yang menyimpang
dari asli ada di bentuk relay kita:

- v323 me-relay SETIAP C activity sebagai dua frame
  ekor1 lalu ekor0 seq sama, termasuk gerak
  teleported=0. Probe timeline asli v325 (run
  53270585809+53270859266) membuktikan: ganda ekor1+0
  hanya untuk C spawn teleported=1; C gerak
  teleported=0 = SATU frame ekor0, seq pengirim persis.
  Frame ekor1 tiap update gerak = snap/teleport di
  client, interpolasi reset terus -> patah-patah.
- Seq relay kita ditulis ulang _fresh_seq315 dan peta
  seq yang sama dipakai PL, jadi seq C bisa mundur/
  berulang sesudah PL/resync lalu dibuang client.
  Asli: seq C dan PL = seq pengirim persis.

v327: activity tele=1 ganda ekor1+0, tele=0 tunggal
ekor0, seq pengirim utuh; PL relay seq pengirim utuh.
Replay posisi spawn/resync (_pos_frames_for) tetap
seq segar agar tidak dibuang sebagai duplikat.
World tidak diubah. UDP allocation tidak diubah
(satu variabel dulu; bentuk frame yang terbukti beda).
"""
import sys
src=open(sys.argv[1],encoding="utf-8").read(); out=src
def rep(old,new,n=1):
    global out
    assert out.count(old)==n,(old[:100],out.count(old))
    out=out.replace(old,new)
rep("SERVER_VERSION=326","SERVER_VERSION=327")

rep('''def _c_frames323(sender_pid,viewer_pid,data):
    # v323 relay C activity dua frame ekor 1 lalu 0 seq sama
    # persis probe asli; world satu frame ekor 0 seperti terbukti.
    with _sess_lock:
        _room323=str((SESSIONS.get(sender_pid) or {}).get("room") or "world")
    if not _room323.startswith("activity:"):
        _f=c_relay_payload(sender_pid,viewer_pid,data)
        return [_f] if _f else []
    _seq323=_fresh_seq315(viewer_pid,sender_pid,data[1])
    return [c_relay_payload(sender_pid,viewer_pid,data,tail=1,seq=_seq323),
            c_relay_payload(sender_pid,viewer_pid,data,tail=0,seq=_seq323)]''',
'''def _c_frames323(sender_pid,viewer_pid,data,fresh_seq327=False):
    # v327 bentuk relay C activity persis probe timeline
    # asli v325: spawn teleported=1 dua frame ekor1 lalu
    # ekor0; gerak teleported=0 SATU frame ekor0. v323
    # menggandakan semua C termasuk gerak -> frame ekor1
    # tiap update me-reset interpolasi client, gerakan
    # patah-patah (verdict Bartes 16:15 WIB). Seq relay
    # gerak = seq pengirim persis seperti asli; seq segar
    # hanya untuk replay spawn/resync posisi lama.
    with _sess_lock:
        _room323=str((SESSIONS.get(sender_pid) or {}).get("room") or "world")
    if not _room323.startswith("activity:"):
        _f=c_relay_payload(sender_pid,viewer_pid,data)
        return [_f] if _f else []
    _seq327=_fresh_seq315(viewer_pid,sender_pid,data[1]) if fresh_seq327 else int(data[1])&255
    if data[0]==1:
        return [c_relay_payload(sender_pid,viewer_pid,data,tail=1,seq=_seq327),
                c_relay_payload(sender_pid,viewer_pid,data,tail=0,seq=_seq327)]
    return [c_relay_payload(sender_pid,viewer_pid,data,tail=0,seq=_seq327)]''')

# replay posisi spawn/resync: seq segar (posisi lama)
rep('out.extend(_c_frames323(subject["pid"],viewer_pid,bytes(_lp)))',
    'out.extend(_c_frames323(subject["pid"],viewer_pid,bytes(_lp),fresh_seq327=True))')

# PL relay: seq pengirim persis (asli), jangan racuni peta seq C
rep('return event(8,"PL",bytes([view_slot(viewer_pid,sender_pid)&255,_fresh_seq315(viewer_pid,sender_pid,_seq[0])])+_xyzrot+struct.pack(">i",_layer))',
    '# v327 seq PL pengirim persis seperti asli; _fresh_seq315\n    # berbagi peta dengan C membuat seq C mundur sesudah PL.\n    return event(8,"PL",bytes([view_slot(viewer_pid,sender_pid)&255,_seq[0]])+_xyzrot+struct.pack(">i",_layer))')

open(sys.argv[2],"w",encoding="utf-8").write(out)
print("patch v327 OK")
