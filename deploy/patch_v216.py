#!/usr/bin/env python3
"""Patch v215 -> v216: tutup lubang pet hantu tersisa.

Analisis kode v214/v215:
- eid2 pet = equip aksesoris/warna, tapi handler gabungan
  eid2/4/5 mengaktifkan pet (activePetId=petId, broadcast
  eid1+ap) untuk eid2 juga. Unequip lalu buka customize =
  pet aktif lagi di server walau pemain merasa tidak equip.
- remote_pets_payload resp7/resp36 masih memuat pet pen
  housePetSlots sebagai PetData remote ber-OwnerId, padahal
  cache itu isinya pet AKTIF pemain room; jalur pen sah =
  GetConfig+GetPet eid29. Pet pen di cache + ap apa pun =
  ter-render mengikuti pemilik.
- tbulv ap dari client disimpan+di-relay mentah tanpa
  validasi DB; ap basi bisa menimpa ap kosong yang benar.
v216: eid2 hanya aksesoris (aktif hanya eid4, kosong eid5;
broadcast eid1 sesudah eid2 hanya bila pet memang aktif),
cache hanya pet aktif, ap client diganti nilai DB sebelum
simpan/relay.
"""
import sys, re as _re
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:120],n,wajib)
    s=s.replace(old,new)
rep("SERVER_VERSION=215","SERVER_VERSION=216")
s=s.replace("pkxd-server-v215","pkxd-server-v216")
s=_re.sub(r"PK XD server v\d+ BESAR","PK XD server v216 BESAR",s,count=1)

# 1) Cache resp7/resp36 hanya pet aktif.
rep('''        _cands=[]
        _ap=active_pet_of(acc)
        if _ap is not None: _cands.append(_ap)
        # v201 pet depan rumah (housePetSlots) wajib ikut cache
        # lawan; dulu hanya pet aktif -> PetPen tak ter-render.
        _bypid={str(x.get("petId") or ""):x for x in normalize_pets(acc)}
        for _sl in acc.get("housePetSlots") or []:
            _hp=_bypid.get(str((_sl or {}).get("pet") or ""))
            if _hp is not None and int(_hp.get("stage",0) or 0)>=2: _cands.append(_hp)''',
    '''        _cands=[]
        _ap=active_pet_of(acc)
        if _ap is not None: _cands.append(_ap)
        # v216 pet pen TIDAK ikut cache resp7/resp36 (isinya pet
        # aktif room); pen jalan via GetConfig+GetPet eid29.
        # v201 memasukkannya -> pet pen ter-render mengikuti
        # pemilik di layar lawan (pet hantu verdict Bartes).''')

# 2) eid2 tidak mengaktifkan pet.
rep('''            for x in pets: x["active"]=(x is pet and eid!=5)
            save_pets(pets); update_account(LAST_UID[0],activePetId=(pet.get("petId") if eid!=5 else ""))''',
    '''            # v216 eid2 aksesoris saja, JANGAN aktifkan pet;
            # aktif hanya eid4, kosong hanya eid5.
            if eid==4:
                for x in pets: x["active"]=(x is pet)
                save_pets(pets); update_account(LAST_UID[0],activePetId=pet.get("petId"))
            elif eid==5:
                for x in pets: x["active"]=False
                save_pets(pets); update_account(LAST_UID[0],activePetId="")
            else:
                save_pets(pets)''')
rep('''            else:
                broadcast_remote_pet(LAST_UID[0],account_by_uid(LAST_UID[0]) or acc)
            return [(name,pb_int(1,resp)+pb_bool(2,True)),var_broadcast("ap","" if eid==5 else str(pet.get("petId") or ""))]  # v64 ap broadcast equip/activate/unequip''',
    '''            elif eid==4 or str(acc.get("activePetId") or "")==str(pet.get("petId") or ""):
                # eid4 aktif, atau eid2 aksesoris pet yang memang
                # sedang aktif: lawan perlu PetData terbaru.
                broadcast_remote_pet(LAST_UID[0],account_by_uid(LAST_UID[0]) or acc)
            _ap_now="" if eid==5 else (str(pet.get("petId") or "") if eid==4 else str(acc.get("activePetId") or ""))
            return [(name,pb_int(1,resp)+pb_bool(2,True)),var_broadcast("ap",_ap_now)]  # v216 ap selalu nilai DB terkini''')

# 3) tbulv ap client diganti nilai DB sebelum simpan/relay.
rep('''                try:
                    _klen=struct.unpack(">i",data[:4])[0]; _key=data[4:4+_klen].decode(errors="replace")
                except Exception: _key=""''',
    '''                try:
                    _klen=struct.unpack(">i",data[:4])[0]; _key=data[4:4+_klen].decode(errors="replace")
                except Exception: _key=""
                if _key=="ap":
                    # v216 ap otoritatif DB, jangan simpan/relay
                    # ap mentah client (basi menimpa ap kosong).
                    _apdb=str((account_by_uid(LAST_UID[0]) or {}).get("activePetId") or "")
                    data=struct.pack(">i",2)+b"ap"+typed(_apdb)''')

open(path,"w",encoding="utf-8").write(s)
print("patch v216 OK")
