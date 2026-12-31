#!/usr/bin/env python3
"""Patch v217 -> v218: pengunjung tertendang keluar saat pemilik
mulai edit / ganti rumah (logika asli).

Bukti:
- Dump 1.95.0: EditHomeRequestResponse{HomeOwner string};
  HomeController.EditHomeRequestCallback + RemovePlayerFromCurrentHome
  (showKickAlert) + CurrentInternalHouseOwnerUserId. Client yang
  sedang di dalam rumah pemilik itu mengeluarkan dirinya sendiri
  saat menerima edit_home_response berisi userId pemilik.
- Probe asli 52898024880: edit_home_response payload UUID mentah
  36 byte diterima A dan B bersamaan (broadcast room pemain ketiga
  yang mulai edit). Frame: 08 12 'edit_home_response' <uuid ascii>.
- v217 tidak pernah mengirim push itu: eid2 hanya ack ke pemilik +
  var h; Wannabe tetap di dalam saat SkyDev edit/ganti rumah
  (verdict Bartes 31-12, masuk rumah sudah berhasil).

v218: broadcast edit_home_response(userId pemilik) ke pemain lain
satu room saat (a) eid2 editing=True, (b) eid7 select tipe berubah,
(c) eid1 update tipe berubah, (d) aktivasi template rumah.
Selesai edit (editing=False) tidak menendang. Ack pemilik dan
house_broadcasts tidak diubah; kick terkirim sebelum var s baru.
"""
import sys, re as _re
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:120],n,wajib)
    s=s.replace(old,new)
rep("SERVER_VERSION=217","SERVER_VERSION=218")
s=s.replace("pkxd-server-v217","pkxd-server-v218")
s=_re.sub(r"PK XD server v\d+ BESAR","PK XD server v218 BESAR",s,count=1)

# Helper kick: definisikan di dalam blok house sesudah _save_layout,
# sebelum house_diag pemrosesan eid.
rep('''        house_diag(acc,"house-mech eid=%d owner=%s req_len=%d"%(eid,f_str(f,2,""),len(data)))''',
    '''        def _kick_visitors(alasan):
            # v218 ASLI: edit_home_response payload userId pemilik
            # mentah (probe 52898024880, 36 byte) di-broadcast ke
            # pemain lain satu room; client pengunjung yang sedang
            # di dalam rumah pemilik ini menendang dirinya keluar
            # (EditHomeRequestCallback -> RemovePlayerFromCurrentHome
            # showKickAlert). Terkirim sebelum ack/var s baru.
            _n=relay_to_others(event(8,"edit_home_response",str(LAST_UID[0]).encode()))
            log_block("house-v218","kick pengunjung alasan=%s owner=%s terkirim_ke=%d"%(alasan,str(LAST_UID[0])[:8],_n))
            return _n
        house_diag(acc,"house-mech eid=%d owner=%s req_len=%d"%(eid,f_str(f,2,""),len(data)))''')

# (a) eid2 mulai edit -> kick. Selesai edit tidak.
rep('''        if eid==2:
            house["editing"]=bool(f_bool(f,2)); house["editingAt"]=now
            update_account(LAST_UID[0],house=house)
            log_block("house-v165","edit userIsEditing=%s tersimpan"%house["editing"])''',
    '''        if eid==2:
            house["editing"]=bool(f_bool(f,2)); house["editingAt"]=now
            update_account(LAST_UID[0],house=house)
            log_block("house-v165","edit userIsEditing=%s tersimpan"%house["editing"])
            if house["editing"]: _kick_visitors("mulai-edit")  # v218''')

# (c) eid1 update tipe berubah -> kick (dua jalur return: placeholder
# dan update penuh). Placeholder: tipe baru tersimpan di jalur itu.
rep('''                house["rawHex"]=house_data(_acc_ph).hex()
                house=_save_layout(house)
                update_account(LAST_UID[0],house=house)''',
    '''                house["rawHex"]=house_data(_acc_ph).hex()
                house=_save_layout(house)
                update_account(LAST_UID[0],house=house)
                if _type!=_prev_type: _kick_visitors("ganti-rumah-update-placeholder")  # v218''')
rep('''            house["rawHex"]=_hd.hex(); house=_save_layout(house)
            _placed=sum(_placed_counts.values())
            update_account(LAST_UID[0],house=house)''',
    '''            house["rawHex"]=_hd.hex(); house=_save_layout(house)
            _placed=sum(_placed_counts.values())
            update_account(LAST_UID[0],house=house)
            if _type!=_prev_type: _kick_visitors("ganti-rumah-update")  # v218''')

# (b) eid7 select tipe berubah -> kick sebelum respons/broadcast.
rep('''            house=_save_layout(house); house["type"]=_hid''',
    '''            _prev_select=int(house.get("type",HOUSE_TYPE) or HOUSE_TYPE)
            house=_save_layout(house); house["type"]=_hid''')
rep('''            update_account(LAST_UID[0],house=house); acc=current_account()
            log_block("house-v196","select type=%d layout_pulih=%s broadcast clone"%(_hid,bool(_lay)))''',
    '''            update_account(LAST_UID[0],house=house); acc=current_account()
            if _hid!=_prev_select: _kick_visitors("ganti-rumah-select")  # v218
            log_block("house-v196","select type=%d layout_pulih=%s broadcast clone"%(_hid,bool(_lay)))''')

# (d) aktivasi template (dekorasi interior diganti) -> kick.
# Helper _kick_visitors hanya ada di blok house; jalur template
# memakai relay langsung bentuk yang sama.
rep('''            if _tid==0:
                house["template"]=-1
                update_account(LAST_UID[0],house=house)''',
    '''            if _tid==0:
                house["template"]=-1
                update_account(LAST_UID[0],house=house)
                _kn=relay_to_others(event(8,"edit_home_response",str(LAST_UID[0]).encode()))
                log_block("house-v218","kick pengunjung alasan=template-nonaktif owner=%s terkirim_ke=%d"%(str(LAST_UID[0])[:8],_kn))''')
rep('''                house["template"]=_tid
                update_account(LAST_UID[0],house=house)
                log_block("house-v213","template bawaan aktif houseId=%d templateId=%d ht=%d"%(_hid,_tid,_tid))''',
    '''                house["template"]=_tid
                update_account(LAST_UID[0],house=house)
                _kn=relay_to_others(event(8,"edit_home_response",str(LAST_UID[0]).encode()))
                log_block("house-v218","kick pengunjung alasan=template-bawaan owner=%s terkirim_ke=%d"%(str(LAST_UID[0])[:8],_kn))
                log_block("house-v213","template bawaan aktif houseId=%d templateId=%d ht=%d"%(_hid,_tid,_tid))''')
rep('''            house["template"]=_tid; _tpl[str(_tid)]=_cur  # v205 swap, layout lama tidak hilang
            house=_save_layout(house)
            update_account(LAST_UID[0],house=house,houseTemplates=_tpl)''',
    '''            house["template"]=_tid; _tpl[str(_tid)]=_cur  # v205 swap, layout lama tidak hilang
            house=_save_layout(house)
            update_account(LAST_UID[0],house=house,houseTemplates=_tpl)
            _kn=relay_to_others(event(8,"edit_home_response",str(LAST_UID[0]).encode()))
            log_block("house-v218","kick pengunjung alasan=template-copy owner=%s terkirim_ke=%d"%(str(LAST_UID[0])[:8],_kn))''')

open(path,"w",encoding="utf-8").write(s)
print("patch v218 OK")
