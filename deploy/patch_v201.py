#!/usr/bin/env python3
"""Patch v200 -> v201: masuk rumah pemain lain + pet depan rumah.

Bukti log VPS 2026-12-30 22:00 WIB: Wannabe kirim pet eid29
GetPet untuk pet slot0 depan rumah SkyDev, pets=0, resp37 tanpa
PetData karena find_pet hanya daftar peminta. Visit house eid0
dijawab rumah type2756, client error sesudahnya, tanpa error server.
Dump: GetPetRequest{f2 PetId, f3 OwnerId}; PetPen slot hanya petId,
BuildPetInfo butuh PetData jalur itu. Allocation destination+isPrivate
bisa bersamaan, isPrivate tidak boleh mengisolasi pengunjung.
"""
import sys
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:100],n,wajib)
    s=s.replace(old,new)

rep("SERVER_VERSION=200","SERVER_VERSION=201")
s=s.replace("pkxd-server-v200","pkxd-server-v201")
import re as _re
s=_re.sub(r"PK XD server v\d+ BESAR","PK XD server v201 BESAR",s,count=1)

# allocation: destination mengalahkan isPrivate
rep('''        if _act: _room="activity:"+_act
        elif req.get("isPrivate"): _room="private:"+str(_uid or "local")
        elif _dest:
            _ds=session_by_uid(_dest); _room=str((_ds or {}).get("room") or "world")''',
'''        if _act: _room="activity:"+_act
        elif _dest:
            # v201 teleport ke teman: destination+isPrivate bisa
            # bersamaan; room tujuan menang, jangan isolasi
            # pengunjung ke private:<uid sendiri>.
            _ds=session_by_uid(_dest)
            _room=str((_ds or {}).get("room") or ("private:"+_dest if req.get("isPrivate") else "world"))
        elif req.get("isPrivate"): _room="private:"+str(_uid or "local")''')

# remote cache: pet aktif + pet depan rumah, dedupe
rep('''    for o in others:
        acc=account_by_uid(o.get("uid")) or {}; pet=active_pet_of(acc)
        if pet is not None:
            out+=pb_msg(2,pet_data(pet,path="remote-cache",remote_owner=str(o.get("uid")))); n+=1
    return out,n''',
'''    for o in others:
        acc=account_by_uid(o.get("uid")) or {}; _seen=set()
        _cands=[]
        _ap=active_pet_of(acc)
        if _ap is not None: _cands.append(_ap)
        # v201 pet depan rumah (housePetSlots) wajib ikut cache
        # lawan; dulu hanya pet aktif -> PetPen tak ter-render.
        _bypid={str(x.get("petId") or ""):x for x in normalize_pets(acc)}
        for _sl in acc.get("housePetSlots") or []:
            _hp=_bypid.get(str((_sl or {}).get("pet") or ""))
            if _hp is not None and int(_hp.get("stage",0) or 0)>=2: _cands.append(_hp)
        for pet in _cands:
            _pid=str(pet.get("petId") or "")
            if not _pid or _pid in _seen: continue
            _seen.add(_pid)
            out+=pb_msg(2,pet_data(pet,path="remote-cache",remote_owner=str(o.get("uid")))); n+=1
    return out,n
def house_pet_frames(owner_uid,acc=None):
    # v201 frame PetData tiap slot depan rumah + ConfigChanged,
    # agar client lawan bisa BuildPetInfo tanpa menunggu eid29.
    acc=acc if acc is not None else (account_by_uid(owner_uid) or {})
    _bypid={str(x.get("petId") or ""):x for x in normalize_pets(acc)}
    _frames=[]
    for _sl in acc.get("housePetSlots") or []:
        _hp=_bypid.get(str((_sl or {}).get("pet") or ""))
        if _hp is not None and int(_hp.get("stage",0) or 0)>=2:
            _frames.append(event(8,"pet",pb_int(1,1)+pb_msg(2,pet_data(_hp,path="house-pet",remote_owner=str(owner_uid)))))
    if _frames:
        _frames.append(event(8,"house_pet",pb_int(1,3)+pb_str(2,str(owner_uid))))
    return _frames''')

# pet eid29 hormati OwnerId f3
rep('''        if eid==29:  # GetPetResponse resp37 f2 PetData
            pet=find_pet(); out=pb_int(1,37)
            if pet is not None: out+=pb_msg(2,pet_data(pet,clamp_egg=True))
            return name,out''',
'''        if eid==29:  # GetPetResponse resp37 f2 PetData
            # v201 GetPetRequest f3 OwnerId: pet depan rumah
            # milik pemain lain dicari di akun pemilik, bukan
            # hanya daftar peminta (log 22:00 resp37 kosong).
            _owner29=f_str(f,3,""); pet=find_pet(); out=pb_int(1,37)
            if pet is not None:
                out+=pb_msg(2,pet_data(pet,clamp_egg=True))
            elif _owner29 and _owner29!=str(LAST_UID[0]):
                _oacc29=account_by_uid(_owner29) or {}
                _opet=next((x for x in normalize_pets(_oacc29) if str(x.get("petId") or "")==f_str(f,2)),None)
                if _opet is not None:
                    out+=pb_msg(2,pet_data(_opet,path="house-pet-get",remote_owner=_owner29))
                log_block("house-pet-v201","GetPet owner=%s pet=%s ketemu=%s"%( _owner29[:8],f_str(f,2)[:8],_opet is not None))
            return name,out''')

# house owner lookup uid/nickname + slot fallback + unknown fail
rep('''        def _slot_of(uid):
            _s=session_by_uid(uid)
            if _s is not None and _s.get("slot") is not None: return int(_s["slot"])
            return int(house.get("slot",0) or 0) if str(uid)==str(LAST_UID[0]) else 24''',
'''        def _slot_of(uid):
            _s=session_by_uid(uid)
            if _s is not None and _s.get("slot") is not None: return int(_s["slot"])
            if str(uid)==str(LAST_UID[0]): return int(house.get("slot",0) or 0)
            # v201 fallback jangan 24 membabi buta (tabrakan slot
            # pengunjung kedua): slot bebas bukan slot peminta.
            _me=session_by_uid(LAST_UID[0]) or {}; _used={x.get("slot") for x in SESSIONS.values() if x.get("joined")}
            for _cand in range(25,-1,-1):
                if _cand not in _used and _cand!=_me.get("slot"): return _cand
            return 24
        def _owner_acc(owner):
            # v201 terima uid atau nickname/nickname#kode
            if not owner: return acc
            if owner==str(LAST_UID[0]): return acc
            _hit=account_by_uid(owner)
            if _hit: return _hit
            _st=load_state()
            for _a in (_st.get("accounts") or {}).values():
                if owner in (str(_a.get("nickname") or ""),str(_a.get("nicknameBase") or "")):
                    return _a
            return None''')

rep('''        if eid==3:
            _owner=f_str(f,2,""); _oacc=acc
            if _owner and _owner!=str(LAST_UID[0]):
                _found=account_by_uid(_owner)
                if _found: _oacc=_found''',
'''        if eid==3:
            _owner=f_str(f,2,""); _oacc=_owner_acc(_owner)
            if _oacc is None:
                log_block("house-v201","getall owner=%s TIDAK ketemu, gagal eksplisit"%_owner[:24])
                return rn,pb_bool(1,False)+pb_str(2,"Pemilik rumah tidak ditemukan")''')

rep('''        if eid==0:
            _owner=f_str(f,2,"")
            if _owner and _owner!=str(LAST_UID[0]):
                _oacc=account_by_uid(_owner)
                if _oacc:
                    if _locked_for(_oacc,LAST_UID[0]):
                        log_block("house-v165","visit owner=%s DITOLAK terkunci"%_owner[:8])
                        return rn,pb_bool(1,False)+pb_str(2,"Rumah terkunci")+pb_bool(12,True)
                    log_block("house-v165","visit owner=%s rumah dikembalikan"%_owner[:8])
                    return rn,_house_response(_oacc)
            return rn,_house_response(acc)''',
'''        if eid==0:
            _owner=f_str(f,2,"")
            if _owner and _owner!=str(LAST_UID[0]):
                _oacc=_owner_acc(_owner)
                if _oacc is None:
                    # v201 jangan diam-diam rumah sendiri
                    log_block("house-v201","visit owner=%s TIDAK ketemu, gagal eksplisit"%_owner[:24])
                    return rn,pb_bool(1,False)+pb_str(2,"Pemilik rumah tidak ditemukan")+pb_bool(12,False)
                if _locked_for(_oacc,LAST_UID[0]):
                    log_block("house-v165","visit owner=%s DITOLAK terkunci"%_owner[:8])
                    return rn,pb_bool(1,False)+pb_str(2,"Rumah terkunci")+pb_bool(12,True)
                _oh2=dict(_oacc.get("house") or {})
                log_block("house-v201","visit owner=%s type=%s slot=%s editing=%s rumah dikembalikan"%(str(_oacc.get("userId"))[:8],_oh2.get("type"),_slot_of(_oacc.get("userId")),bool(_oh2.get("editing"))))
                return rn,_house_response(_oacc)
            return rn,_house_response(acc)''')

# house_pet handler lengkap
rep('''        acc=current_account(); _owner=f_str(f,2,"")
        if eid==0:
            _oacc=account_by_uid(_owner) if _owner and _owner!=str(LAST_UID[0]) else acc
            if _oacc is None: _oacc=acc
            out=pb_int(1,0)
            for sl in _oacc.get("housePetSlots") or []:
                out+=pb_msg(2,pb_int(1,int(sl.get("slot",0)))+pb_str(2,str(sl.get("pet") or "")))
            return name,out+pb_int(3,3)+pb_str(4,_owner or LAST_UID[0])  # MaxSlots=3 tebakan terlabel
        if eid==1:
            slots=[]
            for raw in f.get(2,[]):
                if isinstance(raw,(bytes,bytearray)):
                    sf=parse_pb(bytes(raw)); slots.append({"slot":f_int(sf,1),"pet":f_str(sf,2,"")})
            update_account(LAST_UID[0],housePetSlots=slots)
            for _p in [s.get("uid") for s in SESSIONS.values() if s.get("joined") and str(s.get("uid"))!=str(LAST_UID[0])]:
                send_to_uid(_p,event(8,"house_pet",pb_int(1,3)+pb_str(2,str(LAST_UID[0]))))
            log_block("house-v165","house_pet set slots=%s broadcast ConfigChanged"%slots)
            return name,pb_int(1,1)+pb_bool(2,True)+pb_str(3,"")
        if eid==2:
            for _p in [s.get("uid") for s in SESSIONS.values() if s.get("joined") and str(s.get("uid"))!=str(LAST_UID[0])]:
                send_to_uid(_p,event(8,"house_pet",data))
            return False''',
'''        acc=current_account(); _owner=f_str(f,2,"")
        if eid==0:
            _oacc=account_by_uid(_owner) if _owner and _owner!=str(LAST_UID[0]) else acc
            out=pb_int(1,0)
            # v201 owner tak dikenal = slot kosong, bukan slot sendiri
            for sl in ((_oacc or {}).get("housePetSlots") or []):
                out+=pb_msg(2,pb_int(1,int(sl.get("slot",0)))+pb_str(2,str(sl.get("pet") or "")))
            log_block("house-pet-v201","GetConfig owner=%s ketemu=%s slots=%d"%((_owner or str(LAST_UID[0]))[:8],_oacc is not None,len((_oacc or {}).get("housePetSlots") or [])))
            return name,out+pb_int(3,3)+pb_str(4,_owner or LAST_UID[0])
        if eid==1:
            slots=[]
            for raw in f.get(2,[]):
                if isinstance(raw,(bytes,bytearray)):
                    sf=parse_pb(bytes(raw)); slots.append({"slot":f_int(sf,1),"pet":f_str(sf,2,"")})
            update_account(LAST_UID[0],housePetSlots=slots)
            # v201 push PetData slot dulu, baru ConfigChanged,
            # hanya pemain satu room (relay_to_others per-room)
            _sent=0
            for _fr in house_pet_frames(LAST_UID[0],current_account()):
                _sent=relay_to_others(_fr)
            log_block("house-pet-v201","set slots=%s PetData+ConfigChanged ke=%d pemain satu room"%(slots,_sent))
            return name,pb_int(1,1)+pb_bool(2,True)+pb_str(3,"")
        if eid==2:
            # v201 Interact request {f2 petId,f3 type,f4 owner}
            # -> broadcast {f1=2,f2 petId,f3 state,f4 actor}
            _itype=f_int(f,3,0); _state={0:1,1:2,2:0}.get(_itype,0)
            _sent=relay_to_others(event(8,"house_pet",pb_int(1,2)+pb_str(2,f_str(f,2))+pb_int(3,_state)+pb_str(4,str(LAST_UID[0]))))
            log_block("house-pet-v201","interact pet=%s type=%d state=%d ke=%d"%(f_str(f,2)[:8],_itype,_state,_sent))
            return False''')

# login: house pet pemain lama ke pendatang + pendatang ke lama
rep('''                _rpf=remote_pet_frame(_o.get("uid"),_oacc)  # v126 PetData pet pemain lama ke pendatang
                if _rpf: send(frame(_rpf))''',
'''                _rpf=remote_pet_frame(_o.get("uid"),_oacc)  # v126 PetData pet pemain lama ke pendatang
                if _rpf: send(frame(_rpf))
                for _hpf in house_pet_frames(_o.get("uid"),_oacc): send(frame(_hpf))  # v201 pet depan rumah pemain lama''')
rep('''            if _others: announce_join(); broadcast_remote_pet(uid,acc)  # v126 pet pendatang ke pemain lama''',
'''            if _others:
                announce_join(); broadcast_remote_pet(uid,acc)  # v126 pet pendatang ke pemain lama
                for _hpf in house_pet_frames(uid,acc): relay_to_others(_hpf)  # v201 pet depan rumah pendatang''')

# C pertama replay house pet
rep('''                    _pet_replayed=0
                    for _o in _others:
                        _rpf=remote_pet_frame(_o.get("uid"),account_by_uid(_o.get("uid")) or {})
                        if _rpf: send(frame(_rpf)); _pet_replayed+=1''',
'''                    _pet_replayed=0
                    for _o in _others:
                        _rpf=remote_pet_frame(_o.get("uid"),account_by_uid(_o.get("uid")) or {})
                        if _rpf: send(frame(_rpf)); _pet_replayed+=1
                        for _hpf in house_pet_frames(_o.get("uid"),account_by_uid(_o.get("uid")) or {}):
                            send(frame(_hpf)); _pet_replayed+=1  # v201''')

# editing reset saat leave
rep('''            _lacc=account_by_uid(_luid) or {}
            if _lacc.get("activePetId"):''',
'''            _lacc=account_by_uid(_luid) or {}
            if (_lacc.get("house") or {}).get("editing"):
                _lh=dict(_lacc.get("house") or {}); _lh["editing"]=False
                update_account(_luid,house=_lh)  # v201 editing basi dibersihkan
            if _lacc.get("activePetId"):''')

open(path,"w",encoding="utf-8").write(s)
print("patch v201 ok")
