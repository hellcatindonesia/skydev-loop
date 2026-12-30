#!/usr/bin/env python3
"""Patch v192 -> v193: rumah pemain lain (ganti + leave).

Log VPS 2026-12-30 20:02-20:06 WIB: akun pertama ganti rumah
termanifestasi house eid1 update rooms=13 (20:05:37), lalu
4 detik kemudian eid1 update req_len=20 rooms=1 kosong 16B
menimpanya (pola placeholder saat menu rumah dibuka lagi).
Akun kedua login 20:06:49 menerima state akhir rooms=1 type
10506 -> rumah normal. Tidak ada eid7 select, relay tidak
gagal (broadcast saat update terkirim ke 0 pemain karena akun
kedua belum login).

Sesudah itu akun pertama off, rumahnya masih ada di layar akun
kedua: socket recv timeout 600 detik tanpa keepalive, jadi
aplikasi ditutup paksa/jaringan putus tanpa FIN tidak terdeteksi
sampai 10 menit dan leave (opcode10/12) tidak pernah terkirim;
var s rumah juga tidak pernah dikosongkan eksplisit.

v193:
- Guard eid1: update placeholder rooms<=1 tidak menimpa layout
  rooms>=3 bertipe sama; ack + broadcast state lama.
- Select eid7: layout tersimpan hanya dipakai bila f1==tipe
  dipilih; house_data() memperbaiki f1 agar sama house.type.
- Log house-v193: relay var s (pid, terkirim ke berapa, len).
- Leave: kosongkan var s rumah ke pemain lain sebelum
  tbugvr/opcode10/opcode12 (jalur tcp-close + admin hapus akun).
- TCP keepalive idle20/intvl5/cnt3: koneksi mati terdeteksi
  ~35 detik, leave terkirim, rumah/slot dibersihkan.
"""
import sys
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:100],n,wajib)
    s=s.replace(old,new)

rep("SERVER_VERSION=192","SERVER_VERSION=193")
s=s.replace("pkxd-server-v192","pkxd-server-v193")
rep("=== PK XD server v192 BESAR","=== PK XD server v193 BESAR")
s=s.replace('-A","pkxd-server-v192"','-A","pkxd-server-v193"')

# --- house_data: f1 wajib sama house.type ---
rep('''def house_data(acc=None):
    acc=acc or {}; h=acc.get("house") or {}
    if h.get("rawHex"):
        try:
            raw=bytes.fromhex(str(h["rawHex"]))
            if _valid_house_data(raw): return raw
        except Exception: pass
    return STARTER_HOUSE_DATA''',
'''def house_data(acc=None):
    acc=acc or {}; h=acc.get("house") or {}
    if h.get("rawHex"):
        try:
            raw=bytes.fromhex(str(h["rawHex"]))
            if _valid_house_data(raw):
                # v193: f1 HouseData wajib sama house.type; layout
                # lama berlabel tipe lain membuat pemain lain
                # melihat rumah normal padahal pemilik sudah ganti.
                _ht=int(h.get("type",0) or 0); _hf=parse_pb(raw)
                if _ht in HOUSE_TYPES and f_int(_hf,1,0)!=_ht:
                    _out=pb_int(1,_ht)
                    for _dst in (2,3,4,5,6):
                        for _ent in _hf.get(_dst,[]):
                            if isinstance(_ent,int): _out+=pb_int(_dst,_ent)
                            elif isinstance(_ent,(bytes,bytearray)): _out+=pb_msg(_dst,bytes(_ent))
                    if _valid_house_data(_out): return _out
                return raw
        except Exception: pass
    return STARTER_HOUSE_DATA''')

# --- relay var s: log bukti kirim ---
rep('''        return relay_to_others(raw)
    except Exception: return 0
def c_relay_payload''',
'''        _sent=relay_to_others(raw)
        if key=="s":
            # v193 bukti kirim rumah ke pemain lain (dulu nilai
            # kembali relay dibuang, tidak ada log sampai/tidak).
            _spid=struct.unpack(">i",raw[7:11])[0]
            log_block("house-v193","relay var s pid=%d terkirim_ke=%d len=%d"%(_spid,_sent,len(raw)))
        return _sent
    except Exception: return 0
def c_relay_payload''')

# --- guard placeholder eid1 ---
rep('''            house["rawHex"]=_hd.hex(); house=_save_layout(house)
            _placed=sum(_placed_counts.values())''',
'''            # v193 GUARD placeholder (log 20:05:37 rooms=13 lalu
            # 20:05:41 eid1 req_len=20 rooms=1 kosong menimpa):
            # update rooms<=1 bertipe sama tidak boleh menghapus
            # layout rooms>=3. Ack + broadcast state lama agar
            # pemain lain tetap melihat rumah hasil ganti.
            _new_rooms=len(parse_pb(_hd).get(3,[])); _prev_rooms=len(_base.get(3,[]))
            if _type==_prev_type and _new_rooms<=1 and _prev_rooms>=3:
                log_block("house-v193","update placeholder DITOLAK rooms %d->%d type=%d req_len=%d layout lama dipertahankan"%(_prev_rooms,_new_rooms,_type,len(data)))
                return [(rn,pb_bool(1,True)+pb_str(2,""))]+house_broadcasts(current_account())
            house["rawHex"]=_hd.hex(); house=_save_layout(house)
            _placed=sum(_placed_counts.values())''')

# --- select: layout tersimpan wajib f1 == tipe dipilih ---
rep('''            house=_save_layout(house); house["type"]=_hid
            _lay=(house.get("layouts") or {}).get(str(_hid))
            if _lay:''',
'''            house=_save_layout(house); house["type"]=_hid
            _lay=(house.get("layouts") or {}).get(str(_hid))
            if _lay:
                # v193 layout di kunci tipe ini bisa teracuni hex
                # starter (template activate); hanya pakai bila
                # f1-nya benar tipe yang dipilih.
                try:
                    if f_int(parse_pb(bytes.fromhex(str(_lay))),1,0)!=_hid: _lay=None
                except Exception: _lay=None
            if _lay:''')

# --- leave admin hapus akun: kosongkan var s dulu ---
rep('''        for payload in (event(5,"tbugvr",struct.pack(">i",pid)),
                        bytes([10])+struct.pack(">i",room_id_of(room))+struct.pack(">i",pid),
                        bytes([12])+struct.pack(">i",pid)):''',
'''        for payload in (event(8,"tbulv",struct.pack(">i",pid)+struct.pack(">i",1)+b"s"+typed(b"")),
                        event(5,"tbugvr",struct.pack(">i",pid)),
                        bytes([10])+struct.pack(">i",room_id_of(room))+struct.pack(">i",pid),
                        bytes([12])+struct.pack(">i",pid)):''')

# --- leave tcp-close: kosongkan var s + log ---
rep('''            _luid=str(_left.get("uid") or "")
            relay_to_others(event(5,"tbugvr",struct.pack(">i",_sess["pid"])),exclude_pid=_sess["pid"])''',
'''            _luid=str(_left.get("uid") or "")
            # v193 rumah pemain keluar dihapus eksplisit di layar
            # pemain lain: var s dikosongkan sebelum leave frame.
            _house_sent=relay_to_others(event(8,"tbulv",struct.pack(">i",_sess["pid"])+struct.pack(">i",1)+b"s"+typed(b"")),exclude_pid=_sess["pid"])
            log_block("house-v193","leave pid=%d slot=%s var s dikosongkan ke=%d pemain"%(_sess["pid"],_left.get("slot"),_house_sent))
            relay_to_others(event(5,"tbugvr",struct.pack(">i",_sess["pid"])),exclude_pid=_sess["pid"])''')

# --- TCP keepalive: deteksi aplikasi mati tanpa FIN ---
rep('''    try: conn.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
    except Exception: pass''',
'''    try: conn.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
    except Exception: pass
    # v193 keepalive: aplikasi ditutup paksa/jaringan putus tanpa
    # FIN dulu tidak terdeteksi sampai recv timeout 600 detik,
    # rumah+avatar pemain off tetap ada di layar pemain lain.
    # Probe idle20/intvl5/cnt3 -> koneksi mati ~35 detik, recv
    # error, leave terkirim. Idle sah tidak terputus (kernel ACK).
    try:
        conn.setsockopt(socket.SOL_SOCKET,socket.SO_KEEPALIVE,1)
        conn.setsockopt(socket.IPPROTO_TCP,socket.TCP_KEEPIDLE,20)
        conn.setsockopt(socket.IPPROTO_TCP,socket.TCP_KEEPINTVL,5)
        conn.setsockopt(socket.IPPROTO_TCP,socket.TCP_KEEPCNT,3)
    except Exception: pass''')

open(path,"w",encoding="utf-8").write(s)
print("patch v193 ok")
