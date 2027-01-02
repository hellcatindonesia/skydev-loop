#!/usr/bin/env python3
# v308 dekorasi map: EntityId ECS adalah fixed32 di wire.
# Bukti raw client 2027-01-02 10:38:43 WIB req2:
# 1002180132120d01000100320b08987510b0ea0118ecce01
# f6 setComponent > f1 tag 0x0d (wire type 5) 01000100 =
# entity 65537 fixed32 little-endian. parse_pb menyimpan
# fixed32 sebagai bytes dan f_int mengembalikan default 0,
# jadi server menolak UNKNOWN entity=0. v307 keliru mengubah
# result f6 menjadi varint; uint C# di dump adalah proto
# fixed32, dibuktikan raw client ini. Kembalikan result f6
# fixed32 dan baca entity fixed32 di setComponent + despawn.
import io, sys
src, dst = sys.argv[1], sys.argv[2]
s = io.open(src, encoding='utf-8').read()
def rep(old, new, label, count=1):
    global s
    assert old in s, label
    s = s.replace(old, new, count)
rep('SERVER_VERSION=307', 'SERVER_VERSION=308', 'version')
# Result EntityId f6 fixed32 persis wire client.
rep('            out+=pb_int(6,int(entity)&0xffffffff)  # v307 uint varint; fixed32 dibaca client entity=0',
    '            out+=pb_varint((6<<3)|5)+struct.pack("<I",int(entity)&0xffffffff)  # v308 EntityId fixed32 persis raw client',
    'entity result fixed32')
# Helper baca entity: fixed32 bytes atau varint (toleran).
rep('''        def _send_frame(fr):''',
    '''        def _entity_id(fields):
            _v=fields.get(1,[None])[0]
            if isinstance(_v,(bytes,bytearray)) and len(_v)==4:
                return struct.unpack("<I",bytes(_v))[0]
            return f_int(fields,1)
        def _send_frame(fr):''',
    'entity helper')
rep('_df=parse_pb(bytes(despawn_wrap)); _despawn_id=f_int(_df,1)',
    '_df=parse_pb(bytes(despawn_wrap)); _despawn_id=_entity_id(_df)',
    'despawn fixed32')
rep('cf=parse_pb(bytes(set_raw)); entity=f_int(cf,1)',
    'cf=parse_pb(bytes(set_raw)); entity=_entity_id(cf)',
    'setcomponent fixed32')
rep('log_block("ecs-v307","setComponent UNKNOWN',
    'log_block("ecs-v308","setComponent UNKNOWN', 'log unknown v308')
rep('log_block("ecs-v307","spawn req=%d entity=%d',
    'log_block("ecs-v308","spawn req=%d entity=%d', 'log spawn v308')
io.open(dst, 'w', encoding='utf-8').write(s)
print('patch v308 ok')
