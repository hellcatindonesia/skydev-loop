#!/usr/bin/env python3
"""Patch v214 -> v215: rollback frame pendamping visit +
sinkron login berbarengan + pet hantu.

Bukti log v214 sesi 10:28-10:30 WIB (log server 05:28-05:30):
- house-v214 pendamping i/s/ht/k/m/h terkirim=6 tepat sebelum
  get_home_response; Bartes: rumah spawn ulang saat Wannabe
  mau masuk. Var s = registrasi/build view rumah client
  (leave cukup kirim s kosong untuk menghapus rumah lawan),
  nilai identik tidak di-dedup -> i->s = respawn eksterior
  di tengah transisi interior. Rollback blok itu persis.
- Login 2 detik berurutan: announce + ensure_spawn C-pertama
  dua arah tercatat, spawn_known mutual, tapi karakter bisa
  tidak terlihat bila spawn tiba sebelum scene client siap
  lalu ditandai known dan tidak pernah dikirim ulang.
  v215: resync avatar tertunda 2,5 dtk sesudah C-pertama,
  opcode9 + spawn-vars TANPA i/s/ht/h (rumah tidak respawn),
  dua arah, + koreksi pet ap/eid1/eid2.
- Pet samping SkyDev: activePetId SkyDev memang terisi saat
  login (replay pet=1 ke Wannabe), Bartes unequip eid5
  05:29:36 -> eid2+ap kosong terkirim, tapi pet tetap tampil.
  v215: unequip diulang 1 dtk kemudian (eid2+ap kosong ke
  pemain lain), replay var tersimpan C-pertama tidak lagi
  memutar ap/s/i/ht basi (ap ditangani koreksi pet, rumah
  sudah dari spawn-vars), resync tertunda ikut mengoreksi.
- announce_join: penonton world-ready yang sudah spawn_known
  dulu jatuh ke kirim manual opcode9+spawn-vars (respawn);
  sekarang dilewati.
"""
import sys, re as _re
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:120],n,wajib)
    s=s.replace(old,new)
rep("SERVER_VERSION=214","SERVER_VERSION=215")
s=s.replace("pkxd-server-v214","pkxd-server-v215")
s=_re.sub(r"PK XD server v\d+ BESAR","PK XD server v215 BESAR",s,count=1)

# 1) Rollback blok pendamping v214 persis.
pat=_re.compile(r"                # v214 FRAME PENDAMPING visit.*?slot=%s\"%\(.*?\)\)\n",_re.S)
m=pat.findall(s); assert len(m)==1,"blok pendamping ketemu %d"%len(m)
s=pat.sub("                # v215 pendamping v214 di-rollback: i->s = respawn rumah pengunjung (verdict Bartes 31-12).\n",s,count=1)
assert "_pendamping" not in s and "house-v214" not in s

# 2) Helper resync tertunda + koreksi pet, sesudah ensure_spawn.
anchor='''    log_block("spawn-v205","ensure_spawn pid=%d slot=%d -> viewer=%d (resync world-ready)"%(subject["pid"],_slot,viewer_pid))
    return True
'''
assert s.count(anchor)==1
helper=anchor+'''
def _pet_sync_to(viewer,owner):
    # v215 koreksi pet aktif owner di layar viewer: ap terkini
    # + eid1 bila aktif, eid2 deactivated bila tidak. Menghapus
    # pet hantu yang eid2/ap unequip-nya terlewat client.
    try:
        _send=viewer.get("send"); _opid=int(owner.get("pid") or 0); _ouid=str(owner.get("uid") or "")
        if not _send or not _opid or not _ouid: return False
        _acc=account_by_uid(_ouid) or {}
        _apid=str(_acc.get("activePetId") or "")
        _kb=b"ap"
        _send(frame(event(8,"tbulv",struct.pack(">i",_opid)+struct.pack(">i",len(_kb))+_kb+typed(_apid))))
        _rpf=remote_pet_frame(_ouid,_acc)
        if _rpf: _send(frame(_rpf))
        else: _send(frame(event(8,"pet",pb_int(1,2)+pb_str(2,_ouid))))
        return True
    except Exception as _e:
        log_block("spawn-v215","pet sync GAGAL %r"%(_e,)); return False
def _avatar_resync_to(viewer,subject):
    # v215 spawn avatar ulang TANPA var rumah i/s/ht/h agar
    # rumah tidak respawn; untuk spawn yang dibuang client
    # saat scene belum siap tapi sudah ditandai spawn_known.
    try:
        _send=viewer.get("send")
        if not _send: return False
        _acc=account_by_uid(subject.get("uid")) or {}
        _slot=view_slot(viewer["pid"],subject["pid"])
        _send(frame(bytes([9])+struct.pack(">i",room_id_of(str(subject.get("room") or "world")))+struct.pack(">i",subject["pid"])))
        _n=0
        for _fr in spawn_var_frames(subject["pid"],subject.get("uid"),_acc,slot=_slot,aaa=subject.get("aaa")):
            try:
                _klen=struct.unpack(">i",_fr[11:15])[0]; _key=_fr[15:15+_klen].decode(errors="replace")
            except Exception: continue
            if _key in ("i","s","ht","h"): continue
            _send(frame(_fr)); _n+=1
        with _sess_lock:
            _v=SESSIONS.get(viewer["pid"])
            if _v is not None: _v.setdefault("spawn_known",set()).add(subject["pid"])
        log_block("spawn-v215","avatar resync pid=%d -> viewer=%d frame=%d tanpa var rumah"%(subject["pid"],viewer["pid"],_n))
        return True
    except Exception as _e:
        log_block("spawn-v215","avatar resync GAGAL %r"%(_e,)); return False
def _delayed_resync(pid):
    # v215 2,5 dtk sesudah C-pertama: dua arah avatar+pet.
    try:
        with _sess_lock:
            _me=dict(SESSIONS.get(pid) or {})
            if not _me.get("joined") or not _me.get("world_spawned"): return
            _others=[dict(x) for x in SESSIONS.values() if x.get("joined") and x.get("world_spawned") and x["pid"]!=pid and str(x.get("room") or "world")==str(_me.get("room") or "world")]
        for _o in _others:
            _avatar_resync_to(_me,_o); _pet_sync_to(_me,_o)
            _avatar_resync_to(_o,_me); _pet_sync_to(_o,_me)
        if _others: log_block("spawn-v215","resync tertunda pid=%d dua arah ke %d pemain"%(pid,len(_others)))
    except Exception as _e:
        log_block("spawn-v215","resync tertunda GAGAL %r"%(_e,))
'''
s=s.replace(anchor,helper)

# 3) Jadwalkan resync tertunda di akhir blok C-pertama.
anchor2='''                    log_block("multi-sesi-v117","C-pertama pid=%d masuk world, replay %d var + %d posisi C pemain lain"%(_pid,_replayed,_c_replayed))'''
assert s.count(anchor2)==1
s=s.replace(anchor2,anchor2+'''
                    threading.Timer(2.5,_delayed_resync,args=(_pid,)).start()  # v215 sinkron login berbarengan''')

# 4) Replay var tersimpan: jangan putar ap/s/i/ht basi.
rep('''                        for _vk in sorted((_o.get("vars") or {}).keys()):  # v164 semua var publik tersimpan''',
    '''                        for _vk in sorted((_o.get("vars") or {}).keys()):  # v164 var publik; v215 ap/s/i/ht dilewati (basi/respawn, ditangani spawn+pet sync)
                            if _vk in ("ap","s","i","ht"): continue''')

# 5) announce_join: penonton ready+known jangan respawn manual.
rep('''        if _t.get("world_spawned") and ensure_spawn(_t["pid"],_me):
            _nframes=19; continue  # v203 sudah ditandai spawn_known''',
    '''        if _t.get("world_spawned"):
            if _pid in (_t.get("spawn_known") or set()):
                continue  # v215 sudah dikenal, jangan respawn manual
            if ensure_spawn(_t["pid"],_me):
                _nframes=19; continue  # v203 resync world-ready''')

# 6) Unequip: ulang eid2+ap kosong 1 dtk kemudian ke pemain lain.
rep('''                _n=relay_to_others(event(8,"pet",pb_int(1,2)+pb_str(2,str(LAST_UID[0]))))
                log_block("pet-remote-v127","unequip push pet eid2 deactivated owner=%s petId=%s ke %d pemain lain"%(str(LAST_UID[0])[:8],str(pet.get("petId") or "")[:8],_n))''',
    '''                _n=relay_to_others(event(8,"pet",pb_int(1,2)+pb_str(2,str(LAST_UID[0]))))
                log_block("pet-remote-v127","unequip push pet eid2 deactivated owner=%s petId=%s ke %d pemain lain"%(str(LAST_UID[0])[:8],str(pet.get("petId") or "")[:8],_n))
                # v215 pet hantu sesudah unequip (verdict Bartes
                # 31-12): ulang koreksi 1 dtk kemudian, client
                # yang melewatkan eid2/ap pertama tetap bersih.
                _ouid215=str(LAST_UID[0]); _opid215=ctx_pid(); _oroom215=sess_room(_opid215)
                def _ulang_deactivate():
                    with _sess_lock: _tg=[dict(x) for x in SESSIONS.values() if x.get("joined") and x.get("pid")!=_opid215 and str(x.get("room") or "world")==_oroom215]
                    with _sess_lock: _ow=dict(SESSIONS.get(_opid215) or {})
                    if not _ow: _ow={"pid":_opid215,"uid":_ouid215}
                    for _t215 in _tg: _pet_sync_to(_t215,_ow)
                    log_block("spawn-v215","unequip ulang koreksi pet owner=%s ke %d pemain"%(_ouid215[:8],len(_tg)))
                threading.Timer(1.0,_ulang_deactivate).start()''')

open(path,"w",encoding="utf-8").write(s)
print("patch v215 OK")
