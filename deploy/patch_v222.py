#!/usr/bin/env python3
"""Patch v221 -> v222: dua pemain interior rumah tidak bertemu.

Bukti log v221 sesi 31-12 11:56-11:57 WIB (analisis run
52905050120 + dekode 52905224529): Wannabe visit rumah SkyDev
type2756 sukses, SkyDev ikut masuk tanpa error, berdua tidak
pernah bertemu di interior. Frame PL kedua pemain:
  Wannabe C->S 0000007d 2f c404f50e433f3633c386472b42b2f69a
  SkyDev  C->S 0000007d 21 c404f50e433f3633c386472b428665b4
= layer int32 125 (100+slot pemilik 25), seq byte, xyz+rot
f32 BE (-531.83,191.21,-268.56) persis sama. Server v<=221
me-relay PL MENTAH format C->S ke pemain lain.

Capture server asli akun penuh (1784 frame) membuktikan PL
S->C bentuknya BEDA: [slot pengirim byte][seq][xyz+rot]
[layer int32], mis. 14 20 44707948...00000005 (slot20 layer5),
09 45 bf8be680...00000000 (slot9 layer0 eksterior). Relay
mentah membuat client penerima membaca slot0/seq0/koordinat
sampah/layer bit rotasi -> avatar lawan tidak pernah
ter-parent ke layer interior 125. Dump: var A =
UserVariablePlayerWorldLayer, SendLocalPlayerLayerUpdateMessage
(state, byte sequence), OnRemotePlayerLayerChanged.

V222: PL diterjemahkan ke format S->C asli per penonton
(slot view_slot pengirim), layer+posisi interior disimpan di
sesi (last_pos disintesis dari PL agar replay C-pertama tidak
mengirim posisi eksterior basi), dan 1,5 dtk sesudah PL,
PL pemain satu layer di-replay dua arah memakai last_pos
terkini (avatar yang spawn-nya dibuang saat scene interior
loading tetap menerima layer+posisi lawan). Var rumah
s/i/ht/h tidak disentuh (respawn v214).
"""
import sys, re as _re
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:120],n,wajib)
    s=s.replace(old,new)
rep("SERVER_VERSION=221","SERVER_VERSION=222")
s=s.replace("pkxd-server-v221","pkxd-server-v222")
s=_re.sub(r"PK XD server v\d+ BESAR","PK XD server v222 BESAR",s,count=1)

# Helper PL sesudah relay_c_to_others.
rep('''def relay_c_to_others(sender_pid,data):
    return relay_to_others(b"",exclude_pid=sender_pid,
        transform=lambda _vp,_pl: c_relay_payload(sender_pid,_vp,data) or b"")''',
'''def relay_c_to_others(sender_pid,data):
    return relay_to_others(b"",exclude_pid=sender_pid,
        transform=lambda _vp,_pl: c_relay_payload(sender_pid,_vp,data) or b"")
def pl_parse(data):
    # v222 PL C->S: layer int32BE + seq byte + xyz+rot f32BE (21B).
    if not data or len(data)<21: return None
    return (struct.unpack(">i",bytes(data[:4]))[0],bytes(data[4:5]),bytes(data[5:21]))
def pl_relay_payload(sender_pid,viewer_pid,data):
    # v222 PL S->C asli (capture akun penuh): slot pengirim byte
    # + seq + xyz+rot + layer int32BE. Relay mentah format C->S
    # (v<=221) dibaca client slot0/koordinat sampah/layer bit
    # rotasi -> avatar lawan tidak masuk layer interior.
    _p=pl_parse(data)
    if not _p: return None
    _layer,_seq,_xyzrot=_p
    return event(8,"PL",bytes([view_slot(viewer_pid,sender_pid)&255])+_seq+_xyzrot+struct.pack(">i",_layer))
def _pl_frame_for(subject,viewer_pid):
    # Frame PL S->C subject dari layer+last_pos sesi terkini.
    _layer=subject.get("layer"); _lp=subject.get("last_pos")
    if _layer is None or not _lp or len(_lp)<18: return None
    return event(8,"PL",bytes([view_slot(viewer_pid,subject["pid"])&255])+bytes(_lp[1:2])+bytes(_lp[2:18])+struct.pack(">i",int(_layer)))
def _pl_resync(pid,layer):
    # v222 1,5 dtk sesudah PL: replay PL dua arah pemain satu
    # layer memakai posisi terkini. Scene interior yang masih
    # loading saat PL pertama tiba tidak membuang kehadiran
    # lawan selamanya. Tanpa var rumah s/i/ht/h (v214).
    try:
        with _sess_lock:
            _me=dict(SESSIONS.get(pid) or {})
            if not _me.get("joined") or _me.get("layer")!=layer: return
            _others=[dict(x) for x in SESSIONS.values() if x.get("joined") and x["pid"]!=pid
                     and str(x.get("room") or "world")==str(_me.get("room") or "world")
                     and x.get("layer")==layer]
        _n=0
        for _o in _others:
            _f=_pl_frame_for(_o,pid)
            if _f and _me.get("send"):
                try: _me["send"](frame(_f)); _n+=1
                except Exception: pass
            _f=_pl_frame_for(_me,_o["pid"])
            if _f and _o.get("send"):
                try: _o["send"](frame(_f)); _n+=1
                except Exception: pass
        if _others: log_block("house-v222","PL resync pid=%d layer=%d ke %d pemain satu layer frame=%d"%(pid,layer,len(_others),_n))
    except Exception as _e:
        log_block("house-v222","PL resync GAGAL %r"%(_e,))''')

# Handler PL: simpan layer/posisi, relay format asli, resync.
rep('''            elif name=="PL":
                relay_to_others(event(8,"PL",data))''',
'''            elif name=="PL":
                _pl=pl_parse(data)
                if _pl:
                    _layer,_seq,_xyzrot=_pl
                    with _sess_lock:
                        if _pid in SESSIONS:
                            SESSIONS[_pid]["layer"]=_layer
                            # last_pos = posisi interior terkini,
                            # bukan eksterior basi sebelum masuk.
                            SESSIONS[_pid]["last_pos"]=bytes([1])+_seq+_xyzrot
                    _n=relay_to_others(b"",exclude_pid=_pid,
                        transform=lambda _vp,_x,_sp=_pid,_d=bytes(data): pl_relay_payload(_sp,_vp,_d) or b"")
                    _xyz=struct.unpack(">fff",_xyzrot[:12])
                    log_block("house-v222","PL pid=%d layer=%d xyz=(%.1f,%.1f,%.1f) relay_format_asli_ke=%d"%(_pid,_layer,_xyz[0],_xyz[1],_xyz[2],_n))
                    threading.Timer(1.5,_pl_resync,args=(_pid,_layer)).start()
                else:
                    relay_to_others(event(8,"PL",data))''')

open(path,"w",encoding="utf-8").write(s)
print("patch v222 OK")
