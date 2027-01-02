#!/usr/bin/env python3
"""Patch v327 -> v328 kedip HUD/karakter saat pemain join.

Bartes 2027-01-02 16:20 WIB: pemain pertama login, pemain
kedua ikut login, HUD+karakter pemain pertama kedip reset;
terjadi tiap ada pemain join dan semua pemain terkena.

Log 16:14-16:15 WIB (run apphost-log-join-v328):
world pid274001 lama + pid274002 pendatang:
- pendatang menerima tbulvb pemain lama;
- pemain lama menerima ensure_spawn opcode9 pendatang
  sekali saat login (announce);
- C-pertama pendatang menerima ensure_spawn opcode9
  pemain lama LAGI (bulk tbulvb tidak ditandai
  spawn_known);
- resync tertunda 2,5dtk mengirim _avatar_resync_to
  dua arah: opcode9+spawn-vars yang sama LAGI ke
  kedua pemain.
Activity pid274003+274004 sama, ditambah presence
resync UGC 3dtk dua arah lagi sebelum resync tertunda.

Probe timeline server asli v325 (run 53270585809 +
53270859266, dua fase urutan masuk): tepat SATU opcode9
ke pemain lama per join; pendatang hanya menerima
tbulvb pemain lama, tidak pernah opcode9 pemain lama;
tidak ada resync opcode9 ulang sesudah C/activity/get.
Opcode11 asli = counter koneksi global yang disiarkan
berkala (arg naik terus, ke kedua sesi), BUKAN pasangan
announce: di sekitar join tidak ada op11 arg=pid
pendatang. Pasangan op11 activity v323 karangan dari
decoder probe lama.

Opcode9 berulang = client membangun ulang avatar/room
yang sudah dikenal -> kedip reset HUD+karakter semua
pemain tiap join. Var sendiri tidak dikirim ke pemain
lama (spawn-vars hanya pid pendatang), jadi bukan
self-vars.

v328:
- tbulvb pemain lama saat login menandai spawn_known
  pendatang (persis model asli: bulk = spawn pemain
  lama di layar pendatang), C-pertama tidak lagi
  mengirim opcode9 pemain lama yang sama.
- _avatar_resync_to idempoten: subjek yang sudah
  spawn_known di viewer tidak di-opcode9 ulang
  (resync tertunda + presence UGC jadi no-op avatar;
  pet sync terpisah tetap jalan). Subjek belum dikenal
  tetap di-resync sekali lalu ditandai.
- Pasangan op11 activity di announce/ensure/resync
  dihapus (bukan wire asli). Op11 koneksi TCP world
  tidak diubah (asli memang menyiarkan counter).
"""
import sys
src=open(sys.argv[1],encoding="utf-8").read(); out=src
def rep(old,new,n=1):
    global out
    assert out.count(old)==n,(old[:100],out.count(old))
    out=out.replace(old,new)
rep("SERVER_VERSION=327","SERVER_VERSION=328")

# announce_join: hapus pasangan op11 activity
rep('''            _act323=str(_me.get("room") or "").startswith("activity:")
            if _act323: _t["send"](frame(bytes([11])+struct.pack(">i",_pid)))  # v323 op11 asli
            _t["send"](frame(bytes([9])+struct.pack(">i",room_id_of(str(_me.get("room") or "world")))+struct.pack(">i",_pid)))
            for _fr in _frames: _t["send"](frame(_fr))
            for _pf in _pos_frames_for(_me,_t["pid"]): _t["send"](frame(_pf))  # v223
            if _act323: _t["send"](frame(bytes([11])+struct.pack(">i",_pid)))''',
'''            # v328 tanpa pasangan op11 activity: op11 asli
            # counter koneksi global, bukan announce join
            # (probe timeline v325). Satu opcode9 saja.
            _t["send"](frame(bytes([9])+struct.pack(">i",room_id_of(str(_me.get("room") or "world")))+struct.pack(">i",_pid)))
            for _fr in _frames: _t["send"](frame(_fr))
            for _pf in _pos_frames_for(_me,_t["pid"]): _t["send"](frame(_pf))  # v223''')

# ensure_spawn: hapus pasangan op11 activity
rep('''        _act323=str(subject.get("room") or "").startswith("activity:")
        if _act323: _send(frame(bytes([11])+struct.pack(">i",subject["pid"])))  # v323 op11 asli
        _send(frame(bytes([9])+struct.pack(">i",room_id_of(str(subject.get("room") or "world")))+struct.pack(">i",subject["pid"])))
        for _fr in spawn_var_frames(subject["pid"],subject.get("uid"),_acc,slot=_slot,aaa=subject.get("aaa"),activity=_act323):
            _send(frame(_fr))
        for _pf in _pos_frames_for(subject,viewer_pid): _send(frame(_pf))  # v223 posisi menyusul spawn
        if _act323: _send(frame(bytes([11])+struct.pack(">i",subject["pid"])))''',
'''        _act323=str(subject.get("room") or "").startswith("activity:")
        # v328 satu opcode9, tanpa pasangan op11 (lihat atas)
        _send(frame(bytes([9])+struct.pack(">i",room_id_of(str(subject.get("room") or "world")))+struct.pack(">i",subject["pid"])))
        for _fr in spawn_var_frames(subject["pid"],subject.get("uid"),_acc,slot=_slot,aaa=subject.get("aaa"),activity=_act323):
            _send(frame(_fr))
        for _pf in _pos_frames_for(subject,viewer_pid): _send(frame(_pf))  # v223 posisi menyusul spawn''')

# _avatar_resync_to: idempoten + tanpa op11
rep('''    try:
        _send=viewer.get("send")
        if not _send: return False
        _acc=account_by_uid(subject.get("uid")) or {}
        _slot=view_slot(viewer["pid"],subject["pid"])
        _act323=str(subject.get("room") or "").startswith("activity:")
        if _act323: _send(frame(bytes([11])+struct.pack(">i",subject["pid"])))
        _send(frame(bytes([9])+struct.pack(">i",room_id_of(str(subject.get("room") or "world")))+struct.pack(">i",subject["pid"])))''',
'''    try:
        _send=viewer.get("send")
        if not _send: return False
        # v328 idempoten: opcode9 ulang untuk subjek yang
        # sudah dikenal viewer membangun ulang avatar/room
        # client = kedip reset HUD+karakter tiap join
        # (verdict Bartes 16:20). Asli tepat satu opcode9
        # per join, tanpa resync ulang (probe v325).
        with _sess_lock:
            _vv=SESSIONS.get(viewer["pid"]) or {}
            if subject.get("pid") in (_vv.get("spawn_known") or set()):
                log_block("spawn-v328","avatar resync dilewati pid=%d -> viewer=%d sudah spawn_known (tanpa opcode9 ulang)"%(subject.get("pid"),viewer["pid"]))
                return False
        _acc=account_by_uid(subject.get("uid")) or {}
        _slot=view_slot(viewer["pid"],subject["pid"])
        _act323=str(subject.get("room") or "").startswith("activity:")
        _send(frame(bytes([9])+struct.pack(">i",room_id_of(str(subject.get("room") or "world")))+struct.pack(">i",subject["pid"])))''')
rep('''        for _pf in _pos_frames_for(subject,viewer["pid"]): _send(frame(_pf)); _n+=1  # v223
        if _act323: _send(frame(bytes([11])+struct.pack(">i",subject["pid"]))); _n+=1''',
'''        for _pf in _pos_frames_for(subject,viewer["pid"]): _send(frame(_pf)); _n+=1  # v223''')

# login: tbulvb pemain lama = spawn dikenal pendatang
rep('''                send(frame(bulk_vars_b(_o["pid"],_o.get("uid"),_oacc,slot=_vslot,aaa=_o.get("aaa"),activity=_myroom.startswith("activity:"))))''',
'''                send(frame(bulk_vars_b(_o["pid"],_o.get("uid"),_oacc,slot=_vslot,aaa=_o.get("aaa"),activity=_myroom.startswith("activity:"))))
                # v328 bulk tbulvb = spawn pemain lama di layar
                # pendatang persis asli; tandai dikenal agar
                # C-pertama/resync tidak opcode9 ulang pemain
                # yang sama (kedip reset HUD+karakter).
                with _sess_lock:
                    if _pid in SESSIONS: SESSIONS[_pid].setdefault("spawn_known",set()).add(_o["pid"])''')

open(sys.argv[2],"w",encoding="utf-8").write(out)
print("patch v328 OK")
