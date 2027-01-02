#!/usr/bin/env python3
# v309 dekorasi map: transform final adalah commit/apply.
# Log Bartes 2027-01-02 10:43-10:44 WIB: spawn item 6339,
# editPose + edit Spawning flags=7, policy=2, lalu transform
# final. Client TIDAK mengirim edit mode None sesudah apply.
# Server v308 hanya membalas frame transform dan membiarkan
# editflags=7/editor pemilik, sehingga client tetap melihat
# spawning ghost: VFX apply tidak jalan, toggle collider tidak
# muncul saat dekat, dan collider tembus. Dump: PropEditMode
# None=0/Menu=1/Moving=2/Spawning=3; presentation mempromosikan
# spawning ghost saat edit berakhir. Transform commit sekarang
# membersihkan editflags/editor/pose dan mengirim transform +
# edit-None dalam SATU frame delta.
import io, sys
src, dst = sys.argv[1], sys.argv[2]
s = io.open(src, encoding='utf-8').read()
def rep(old, new, label, count=1):
    global s
    assert old in s, label
    s = s.replace(old, new, count)
rep('SERVER_VERSION=308', 'SERVER_VERSION=309', 'version')
rep('''                with _ECS_LOCK:
                    ent["pos"]=_pos; ent["rot"]=[f_int(tf,4)&65535,f_int(tf,5)&65535,f_int(tf,6)&65535]
                frames.append(v251_ecs_frame(1,trans=[ent]))
                log_block("ecs-v251","transform entity=%d pos=%s rot=%s pid=%d"%(entity,ent["pos"],ent["rot"],_pid))''',
    '''                with _ECS_LOCK:
                    _was_flags=int(ent.get("editflags",0) or 0); _was_editor=int(ent.get("editor",0) or 0)
                    ent["pos"]=_pos; ent["rot"]=[f_int(tf,4)&65535,f_int(tf,5)&65535,f_int(tf,6)&65535]
                    # v309: transform final = apply/commit. Client
                    # tidak mengirim edit None; akhiri edit di
                    # server agar ghost dipromosikan jadi prop
                    # solid (VFX + collider + toggle HUD).
                    ent["editflags"]=0; ent["editor"]=0; ent["dist"]=0; ent["height"]=0
                frames.append(v251_ecs_frame(1,trans=[ent],edit=[ent]))
                log_block("ecs-v309","apply transform entity=%d pos=%s rot=%s flags=%d->0 editor=%d->0 pid=%d"%(entity,ent["pos"],ent["rot"],_was_flags,_was_editor,_pid))''',
    'transform commit apply')
rep('log_block("ecs-v308","spawn req=%d entity=%d',
    'log_block("ecs-v309","spawn req=%d entity=%d', 'log spawn v309')
rep('log_block("ecs-v308","setComponent UNKNOWN',
    'log_block("ecs-v309","setComponent UNKNOWN', 'log unknown v309')
io.open(dst, 'w', encoding='utf-8').write(s)
print('patch v309 ok')
