#!/usr/bin/env python3
# v310 dekorasi map dari probe server asli run 53245731853.
# Byte frame asli membuktikan: posisi frame = (-ceil(x/2),
# -ceil(y/2), ceil(z/2)) dari mm client (v309 tanda terbalik
# semua sumbu), height editPose disimpan setengah, transform
# apply Spawning = delta trans+edit-None TANPA result, transform
# Moving = delta trans saja TANPA result dan edit tetap jalan,
# editPose = delta edit saja TANPA result, edit row non-pose
# dist/height/rot nol. Posisi cermin v309 membuat prop solid
# jauh dari ghost lokal: VFX apply/toggle collider tidak muncul
# dan collider terasa tembus di posisi ghost.
import io, sys
src,dst=sys.argv[1],sys.argv[2]
s=io.open(src,encoding='utf-8').read()
def rep(old,new,label,count=1):
    global s
    assert old in s,label
    s=s.replace(old,new,count)
rep('SERVER_VERSION=309','SERVER_VERSION=310','version')
# koordinat spawn + transform (dua kemunculan formula sama)
old='''_pos=[_pos_req[0]//2 if _pos_req[0]>=0 else -((-_pos_req[0]+1)//2),_pos_req[1]//2 if _pos_req[1]>=0 else -((-_pos_req[1]+1)//2),-((_pos_req[2]+1)//2) if _pos_req[2]>=0 else (-_pos_req[2])//2]'''
new='''_pos=[-((_pos_req[0]+1)//2) if _pos_req[0]>=0 else -(_pos_req[0]//2),-((_pos_req[1]+1)//2) if _pos_req[1]>=0 else -(_pos_req[1]//2),(_pos_req[2]+1)//2 if _pos_req[2]>=0 else _pos_req[2]//2]'''
rep(old,new,'koordinat spawn')
old='''_pos=[_pr[0]//2 if _pr[0]>=0 else -((-_pr[0]+1)//2),_pr[1]//2 if _pr[1]>=0 else -((-_pr[1]+1)//2),-((_pr[2]+1)//2) if _pr[2]>=0 else (-_pr[2])//2]'''
new='''_pos=[-((_pr[0]+1)//2) if _pr[0]>=0 else -(_pr[0]//2),-((_pr[1]+1)//2) if _pr[1]>=0 else -(_pr[1]//2),(_pr[2]+1)//2 if _pr[2]>=0 else _pr[2]//2]'''
rep(old,new,'koordinat transform')
s=s.replace('_pos[1]<-100000 or _pos[1]>500000','abs(_pos[1])>500000')
# frame builder: edit row pose vs non-pose
rep('def v251_ecs_frame(kind,spawn=(),despawn=(),state=(),policy=(),trans=(),edit=()):',
    'def v251_ecs_frame(kind,spawn=(),despawn=(),state=(),policy=(),trans=(),edit=(),edit_pose=False):','frame sig')
rep('''        col("<H",[e.get("dist",0)&65535 for e in edit]); col("<h",[e.get("height",0) for e in edit])
        col("<H",[e["rot"][0]&65535 for e in edit]); col("<H",[e["rot"][1]&65535 for e in edit]); col("<H",[e["rot"][2]&65535 for e in edit])''',
    '''        col("<H",[(e.get("dist",0) if edit_pose else 0)&65535 for e in edit]); col("<h",[(e.get("height",0) if edit_pose else 0) for e in edit])
        col("<H",[(e["rot"][0] if edit_pose else 0)&65535 for e in edit]); col("<H",[(e["rot"][1] if edit_pose else 0)&65535 for e in edit]); col("<H",[(e["rot"][2] if edit_pose else 0)&65535 for e in edit])''','edit row pose')
rep('fr=v251_ecs_frame(0,spawn=_snapshot,edit=[e for e in _snapshot if e.get("editflags")])',
    'fr=v251_ecs_frame(0,spawn=_snapshot,edit=[e for e in _snapshot if e.get("editflags")],edit_pose=True)','snapshot pose')
# setComponent: result hanya state/policy/edit; transform/editPose tanpa result
rep('''            _is_owner=int(ent.get("owner",0))==_pid or str(ent.get("ownerUid") or "")==_uid
            frames=[]''',
    '''            _is_owner=int(ent.get("owner",0))==_pid or str(ent.get("ownerUid") or "")==_uid
            frames=[]; _no_result=False''','no result flag')
# transform perilaku asli
rep('''                with _ECS_LOCK:
                    _was_flags=int(ent.get("editflags",0) or 0); _was_editor=int(ent.get("editor",0) or 0)
                    ent["pos"]=_pos; ent["rot"]=[f_int(tf,4)&65535,f_int(tf,5)&65535,f_int(tf,6)&65535]
                    # v309: transform final = apply/commit. Client
                    # tidak mengirim edit None; akhiri edit di
                    # server agar ghost dipromosikan jadi prop
                    # solid (VFX + collider + toggle HUD).
                    ent["editflags"]=0; ent["editor"]=0; ent["dist"]=0; ent["height"]=0
                frames.append(v251_ecs_frame(1,trans=[ent],edit=[ent]))
                log_block("ecs-v309","apply transform entity=%d pos=%s rot=%s flags=%d->0 editor=%d->0 pid=%d"%(entity,ent["pos"],ent["rot"],_was_flags,_was_editor,_pid))''',
    '''                with _ECS_LOCK:
                    _was_flags=int(ent.get("editflags",0) or 0); _was_editor=int(ent.get("editor",0) or 0)
                    ent["pos"]=_pos; ent["rot"]=[f_int(tf,4)&65535,f_int(tf,5)&65535,f_int(tf,6)&65535]
                    # v310 probe asli: apply Spawning mengakhiri
                    # edit (delta trans+edit-None); apply Moving
                    # hanya delta trans, edit tetap jalan sampai
                    # client mengirim edit None sendiri.
                    if (_was_flags&3)==3:
                        ent["editflags"]=0; ent["editor"]=0; ent["dist"]=0; ent["height"]=0
                _no_result=True
                if (_was_flags&3)==3:
                    frames.append(v251_ecs_frame(1,trans=[ent],edit=[ent]))
                else:
                    frames.append(v251_ecs_frame(1,trans=[ent]))
                log_block("ecs-v310","apply transform entity=%d pos=%s rot=%s flags=%d->%d editor=%d->%d pid=%d"%(entity,ent["pos"],ent["rot"],_was_flags,int(ent.get("editflags",0) or 0),_was_editor,int(ent.get("editor",0) or 0),_pid))''','transform asli')
# edit Spawning duplikat: server asli diam, flags tetap 3
rep('''                ef=parse_pb(bytes(cf[5][0])); mode=f_int(ef,1); placeable=f_bool(ef,2)
                if mode not in (0,1,2,3): return _result(req,entity,1)''',
    '''                ef=parse_pb(bytes(cf[5][0])); mode=f_int(ef,1); placeable=f_bool(ef,2)
                if mode not in (0,1,2,3): return _result(req,entity,1)
                if mode==3 and (int(ent.get("editflags",0) or 0)&3)==3 and int(ent.get("editor",0) or 0)==_pid:
                    log_block("ecs-v310","edit Spawning duplikat diam entity=%d pid=%d"%(entity,_pid)); return []''','spawning duplikat')
# editPose height setengah, delta pose, tanpa result
rep('''                with _ECS_LOCK:
                    ent["dist"]=f_int(pf,1); ent["height"]=f_int(pf,2)
                    ent["rot"]=[f_int(pf,3)&65535,f_int(pf,4)&65535,f_int(pf,5)&65535]
                frames.append(v251_ecs_frame(1,edit=[ent]))''',
    '''                with _ECS_LOCK:
                    _h=f_int(pf,2)
                    ent["dist"]=f_int(pf,1); ent["height"]=(_h+1)//2 if _h>=0 else _h//2
                    ent["rot"]=[f_int(pf,3)&65535,f_int(pf,4)&65535,f_int(pf,5)&65535]
                _no_result=True
                frames.append(v251_ecs_frame(1,edit=[ent],edit_pose=True))''','editPose asli')
rep('''            return [_result(req,entity)]+[_send_frame(fr) for fr in frames]''',
    '''            if _no_result: return [_send_frame(fr) for fr in frames]
            return [_result(req,entity)]+[_send_frame(fr) for fr in frames]''','return no result')
rep('ent["editflags"]=(mode&3)|(4 if placeable else 0)','ent["editflags"]=((mode&3)|(4 if placeable else 0)) if mode else 0','edit none flags nol')
rep('log_block("ecs-v309","spawn req=%d entity=%d','log_block("ecs-v310","spawn req=%d entity=%d','log spawn')
rep('log_block("ecs-v309","setComponent UNKNOWN','log_block("ecs-v310","setComponent UNKNOWN','log unknown')
io.open(dst,'w',encoding='utf-8').write(s)
print('patch v310 ok')
