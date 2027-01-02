#!/usr/bin/env python3
# v307 dekorasi map: entity result varint + policy bersarang + clone.
# Bukti log 2027-01-02 10:29 WIB: spawn item 6221 entity 65537
# sukses, lalu setComponent req2/req3 entity=0 UNKNOWN; spawn
# kedua entity 65538, setComponent req5/req6 entity=0 lagi.
# Akar: EcsCommandResultResponse.EntityId (f6) adalah uint
# protobuf (varint), tetapi server mengirim fixed32 (wire type 5)
# sehingga parser client membacanya sebagai unknown field dan
# EntityId tetap 0. Client lalu SendEdit entity 0, ditolak
# UnknownEntity, prop terasa ke-apply sendiri dan tidak bisa
# diambil lagi. Policy component juga message bersarang
# (FurniturePropPolicyComponent.f1), bukan varint langsung.
import io, sys
src, dst = sys.argv[1], sys.argv[2]
s = io.open(src, encoding='utf-8').read()

def rep(old, new, label, count=1):
    global s
    assert old in s, label
    s = s.replace(old, new, count)

rep('SERVER_VERSION=306', 'SERVER_VERSION=307', 'version')

# 1) EntityId result: varint, bukan fixed32.
rep('            out+=pb_varint((6<<3)|5)+struct.pack("<I",int(entity)&0xffffffff)',
    '            out+=pb_int(6,int(entity)&0xffffffff)  # v307 uint varint; fixed32 dibaca client entity=0',
    'entity varint')

# 2) Interact: pemilik akun sama (clone) boleh.
rep('            if int(ent.get("owner",0))==_pid: return True',
    '            if int(ent.get("owner",0))==_pid or str(ent.get("ownerUid") or "")==_uid: return True',
    'may interact clone')

# 3) Snapshot: prune hanya bila pid DAN uid pemilik sudah tidak
#    ada di room; hitungan milik per akun.
rep('''                with _sess_lock:
                    _alive={int(x.get("pid",0)) for x in SESSIONS.values() if x.get("joined") and str(x.get("room") or "world")==_room}
                for _eid in [k for k,e in _ents.items() if int(e.get("owner",0)) not in _alive]:
                    _ents.pop(_eid,None)''',
    '''                with _sess_lock:
                    _alive={int(x.get("pid",0)) for x in SESSIONS.values() if x.get("joined") and str(x.get("room") or "world")==_room}
                    _alive_uid={str(x.get("uid") or "") for x in SESSIONS.values() if x.get("joined") and str(x.get("room") or "world")==_room}
                for _eid in [k for k,e in _ents.items() if int(e.get("owner",0)) not in _alive and str(e.get("ownerUid") or "") not in _alive_uid]:
                    _ents.pop(_eid,None)''',
    'snapshot prune uid')
rep('sum(1 for e in _snapshot if int(e.get("owner",0))==_pid)',
    'sum(1 for e in _snapshot if str(e.get("ownerUid") or "")==_uid)',
    'snapshot milik uid')

# 4) Limit/placed per akun, bukan per sesi clone.
rep('_mine=[e for e in _ents.values() if int(e.get("owner",0))==_pid]',
    '_mine=[e for e in _ents.values() if str(e.get("ownerUid") or "")==_uid]',
    'mine uid', count=2)

# 5) Despawn: clone akun sama boleh mengambil prop.
rep('''                _ents=_ECS_PROPS.setdefault(_room,{}); ent=_ents.get(_despawn_id)
                if ent is not None and int(ent.get("owner",0))==_pid:
                    _ents.pop(_despawn_id,None)
            if ent is None:
                log_block("ecs-v251","despawn UNKNOWN entity=%d req=%d pid=%d"%(_despawn_id,req,_pid)); return _result(req,_despawn_id,3)
            if int(ent.get("owner",0))!=_pid:''',
    '''                _ents=_ECS_PROPS.setdefault(_room,{}); ent=_ents.get(_despawn_id)
                if ent is not None and (int(ent.get("owner",0))==_pid or str(ent.get("ownerUid") or "")==_uid):
                    _ents.pop(_despawn_id,None)
            if ent is None:
                log_block("ecs-v251","despawn UNKNOWN entity=%d req=%d pid=%d"%(_despawn_id,req,_pid)); return _result(req,_despawn_id,3)
            if int(ent.get("owner",0))!=_pid and str(ent.get("ownerUid") or "")!=_uid:''',
    'despawn clone')

# 6) setComponent: owner akun sama; log komponen saat unknown.
rep('''            if not ent:
                log_block("ecs-v251","setComponent UNKNOWN entity=%d req=%d pid=%d"%(entity,req,_pid)); return _result(req,entity,3)
            _is_owner=int(ent.get("owner",0))==_pid''',
    '''            if not ent:
                log_block("ecs-v307","setComponent UNKNOWN entity=%d req=%d pid=%d komponen=%s hex=%s"%(entity,req,_pid,sorted(cf.keys()),data[:96].hex())); return _result(req,entity,3)
            _is_owner=int(ent.get("owner",0))==_pid or str(ent.get("ownerUid") or "")==_uid''',
    'setcomponent owner clone')

# 7) Policy: message bersarang f3>f1, bukan varint f3.
rep('''            if 3 in cf:
                _pol=f_int(cf,3)''',
    '''            if isinstance(cf.get(3,[None])[0],(bytes,bytearray)):
                _pol=f_int(parse_pb(bytes(cf[3][0])),1)''',
    'policy nested')
rep('''            if 3 in cf or isinstance(cf.get(4,[None])[0],(bytes,bytearray))''',
    '''            if isinstance(cf.get(3,[None])[0],(bytes,bytearray)) or isinstance(cf.get(4,[None])[0],(bytes,bytearray))''',
    'policy owner gate')

# 8) Edit takeover oleh clone akun sama; editor lain tetap ditolak.
rep('''                    _editor=int(ent.get("editor",0) or 0)
                    if mode and _editor and _editor!=_pid:''',
    '''                    _editor=int(ent.get("editor",0) or 0)
                    if mode and _editor and _editor!=_pid:
                        with _sess_lock:
                            _ed_sess=SESSIONS.get(_editor) or {}
                        if str(_ed_sess.get("uid") or "")==_uid:
                            _editor=_pid  # v307 clone akun sama ambil alih edit
                    if mode and _editor and _editor!=_pid:''',
    'edit takeover clone')

# 9) Log spawn result entity untuk verifikasi wire berikutnya.
rep('log_block("ecs-v253","spawn req=%d entity=%d',
    'log_block("ecs-v307","spawn req=%d entity=%d',
    'spawn log v307')

# 10) Cleanup leave: prop pindah ke clone akun sama di room yang
#     sama, bukan despawn.
rep('''def v251_ecs_cleanup(pid,room):
    with _ECS_LOCK:
        ents=_ECS_PROPS.get(str(room or "world")) or {}
        ids=[eid for eid,e in ents.items() if int(e.get("owner",0))==int(pid)]
        for eid in ids: ents.pop(eid,None)''',
    '''def v251_ecs_cleanup(pid,room,uid=None):
    if uid:
        with _sess_lock:
            _clone=[int(x.get("pid",0)) for x in SESSIONS.values() if x.get("joined") and int(x.get("pid",0))!=int(pid) and str(x.get("uid") or "")==str(uid) and str(x.get("room") or "world")==str(room or "world")]
        if _clone:
            with _ECS_LOCK:
                ents=_ECS_PROPS.get(str(room or "world")) or {}
                _moved=0
                for e in ents.values():
                    if int(e.get("owner",0))==int(pid):
                        e["owner"]=_clone[0]; _moved+=1
                    if int(e.get("editor",0) or 0)==int(pid):
                        e["editor"]=_clone[0]
            if _moved:
                log_block("ecs-v307","leave transfer pid=%d ke clone pid=%d room=%s props=%d"%(pid,_clone[0],room,_moved))
            return 0
    with _ECS_LOCK:
        ents=_ECS_PROPS.get(str(room or "world")) or {}
        ids=[eid for eid,e in ents.items() if int(e.get("owner",0))==int(pid)]
        for eid in ids: ents.pop(eid,None)''',
    'cleanup transfer clone')
rep('v251_ecs_cleanup(_sess["pid"],str(_left.get("room") or "world"))',
    'v251_ecs_cleanup(_sess["pid"],str(_left.get("room") or "world"),_luid)',
    'cleanup call uid')

io.open(dst, 'w', encoding='utf-8').write(s)
print('patch v307 ok')
