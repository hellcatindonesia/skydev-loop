#!/usr/bin/env python3
"""Patch v320 -> v321 Builder dua akun tidak bertemu/dekorasi beda.

Log 2027-01-02 14:24 WIB: tamu dan owner allocation ke room
activity yang sama, announce+resync presence dua arah terkirim,
tetapi activity/get owner memberi isi draft revisi (3 item)
sedangkan tamu snapshot publikasi (2 item). Client menaruh
keduanya di instance scene berbeda sehingga tidak bertemu dan
dekorasi berbeda.

v321: activity/get untuk activity published selalu snapshot
publikasi, termasuk owner (mode MAIN/play). Isi draft hanya
lewat activityDraft/get (mode edit). Draft belum publish tetap
hanya owner. Sesudah activity/get, presence di-resync dua arah
sekali scene termuat agar avatar lawan tidak hilang karena
announce tiba saat loading.
"""
import sys
src=open(sys.argv[1],encoding="utf-8").read(); out=src
def rep(old,new,n=1):
    global out
    assert out.count(old)==n,(old[:100],out.count(old))
    out=out.replace(old,new)
rep("SERVER_VERSION=320","SERVER_VERSION=321")
old='''def _ugc320_heal_duplicates(st):'''
new='''def _ugc321_schedule_presence(pid,room,aid):
    # Resync presence activity sesudah scene termuat:
    # announce login bisa tiba sebelum client selesai memuat
    # ActivityData lalu dibuang. Ulangi avatar+pet dua arah
    # sekali, hanya bila sesi masih di room activity yang sama.
    pid=int(pid or 0); room=str(room or "")
    if not pid or not room.startswith("activity:"): return False
    with _sess_lock:
        _s=SESSIONS.get(pid) or {}
        if not _s.get("joined") or str(_s.get("room") or "")!=room:
            return False
        _uid=str(_s.get("uid") or "")
    def run():
        time.sleep(3.0)
        with _sess_lock:
            _me=dict(SESSIONS.get(pid) or {})
            if (not _me.get("joined") or not _me.get("world_spawned")
                    or str(_me.get("uid") or "")!=_uid
                    or str(_me.get("room") or "")!=room):
                log_block("ugc-v321","presence resync batal pid=%d room=%s joined=%s ready=%s"%(
                    pid,room[:24],bool(_me.get("joined")),bool(_me.get("world_spawned"))))
                return
            _others=[dict(x) for x in SESSIONS.values()
                     if x.get("joined") and x.get("world_spawned")
                     and x.get("pid")!=pid
                     and str(x.get("room") or "")==room]
        _n=0
        for _o in _others:
            if _avatar_resync_to(_me,_o): _n+=1
            _pet_sync_to(_me,_o)
            if _avatar_resync_to(_o,_me): _n+=1
            _pet_sync_to(_o,_me)
        log_block("ugc-v321","presence resync activity=%s pid=%d lawan=%d arah=%d"%(
            str(aid)[:8],pid,len(_others),_n))
    threading.Thread(target=run,daemon=True).start()
    return True

def _ugc320_heal_duplicates(st):'''
rep(old,new)
old='''            _view320=_rec if _owner else _ugc320_pub_view(_rec)
            _data304=_ugc302_data_bytes(_view320,published=_published)
            log_block("ugc-v317","activity/get id=%s owner=%s status=%s wire=%s dirty=%s items=%d rooms=%d type=%s data_len=%d visits=%d counted=%s"%(
                str(_rec.get("id"))[:8],_owner,
                _pub317 or _rec.get("status"),_ugc317_wire_status(_rec),
                bool(_rec.get("draftDirty317")),
                len(_rec.get("items") or []),len(_rec.get("rooms") or []),
                _rec.get("type"),len(_data304),
                int(_rec.get("visits",0) or 0),_counted))
            return _resp,pb_msg(1,_data304)'''
new='''            # v321 mode MAIN/play selalu isi publikasi yang
            # sama untuk owner dan tamu. Revisi draft hanya
            # lewat activityDraft/get mode edit; memberi draft
            # ke owner di activity/get membuat instance scene
            # owner beda dari tamu (tidak bertemu, dekorasi
            # beda) walau room TCP sama.
            _view321=_ugc320_pub_view(_rec) if _published else _rec
            _data304=_ugc302_data_bytes(_view321,published=_published)
            log_block("ugc-v321","activity/get id=%s owner=%s status=%s wire=%s dirty=%s view=%s items=%d rooms=%d draft_items=%d type=%s data_len=%d visits=%d counted=%s room=%s"%(
                str(_rec.get("id"))[:8],_owner,
                _pub317 or _rec.get("status"),_ugc317_wire_status(_rec),
                bool(_rec.get("draftDirty317")),
                "published" if _published else "draft",
                len(_view321.get("items") or []),len(_view321.get("rooms") or []),
                len(_rec.get("items") or []),
                _rec.get("type"),len(_data304),
                int(_rec.get("visits",0) or 0),_counted,sess_room()[:24]))
            _ugc321_schedule_presence(ctx_pid(),sess_room(),_rec.get("id"))
            return _resp,pb_msg(1,_data304)'''
rep(old,new)
open(sys.argv[2],"w",encoding="utf-8").write(out)
print("patch v321 OK",len(out))
