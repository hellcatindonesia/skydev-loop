#!/usr/bin/env python3
"""Patch v210 -> v211: pet hantu di sebelah SkyDev + variabel house f4.

Bukti log v210 sesi 31-12 08:54-08:56 WIB (log server 03:54-03:56):
SkyDev pets=45, Wannabe C-pertama "replay pet pemain lain=3" dan
resp7 PetCache=2, padahal SkyDev tidak equip pet. Tiga frame eid1
itu = 1 remote_pet_frame (active_pet_of fallback flag pet.active
basi walau activePetId kosong) + 2 house_pet_frames (pet depan
rumah dikirim pakai pet eid1 = notifikasi pet AKTIF, client lawan
menampilkannya mengikuti pemilik). GetConfig slots=2 + GetPet
eid29 x2 membuktikan jalur pen asli jalan tanpa eid1.

Perbaikan pet:
- active_pet_of otoritatif activePetId saja; kosong = tidak ada
  pet aktif, flag pet.active basi tidak menghidupkan lagi.
- normalize_pets menyinkronkan flag active dari activePetId.
- house_pet_frames hanya ConfigChanged (house_pet eid3), tanpa
  pet eid1; client mengambil GetConfig/GetPet sendiri.
- ap kosong dikirim eksplisit di tbulvb + spawn-vars pemain lain
  agar ap basi di client penonton terhapus, bukan dibiarkan.

House variabel berikutnya (satu variabel): f4 HouseOwnerName
kembali nickname#kode dengan f13 Sky terpasang (v208 f4 nickname
tanpa f13 gagal, v209/v210 f4 userId gagal; kombinasi nickname+
f13 belum pernah diuji). Layout type-only + slot 25/24 tetap.
Log v210 juga membuktikan tidak ada house eid0 sama sekali sesi
itu (hanya eid3 getall sendiri x2), jadi error bisa terjadi
sebelum request; tes berikutnya dicatat jam + screenshot.
"""
import sys, re as _re
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:120],n,wajib)
    s=s.replace(old,new)
rep("SERVER_VERSION=210","SERVER_VERSION=211")
s=s.replace("pkxd-server-v210","pkxd-server-v211")
s=_re.sub(r"PK XD server v\d+ BESAR","PK XD server v211 BESAR",s,count=1)

# 1) active_pet_of otoritatif
rep("""def active_pet_of(acc):
    if not acc: return None
    pets=normalize_pets(acc)
    pet=next((x for x in pets if x.get("petId")==acc.get("activePetId")),None) or next((x for x in pets if x.get("active")),None)""",
    """def active_pet_of(acc):
    if not acc: return None
    # v211 activePetId otoritatif: kosong = TIDAK ada pet aktif.
    # Fallback flag pet.active lama menghidupkan pet hantu di
    # layar pemain lain (log v210 replay pet=3 padahal pemilik
    # tidak equip; ap bulk kosong tapi eid1 tetap terkirim).
    _apid=str(acc.get("activePetId") or "")
    if not _apid: return None
    pets=normalize_pets(acc)
    pet=next((x for x in pets if x.get("petId")==_apid),None)""")

# 2) normalize_pets sinkron flag active (di akhir sebelum return out)
rep("""        seen[key]=len(out); out.append(pet)
    return out""",
    """        seen[key]=len(out); out.append(pet)
    _apid=str(acc.get("activePetId") or "")
    for pet in out: pet["active"]=bool(_apid) and str(pet.get("petId") or "")==_apid  # v211 flag active ikut activePetId, basi dibersihkan
    return out""")

# 3) house_pet_frames tanpa eid1
rep("""def house_pet_frames(owner_uid,acc=None):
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
    return _frames""",
    """def house_pet_frames(owner_uid,acc=None):
    # v211 HANYA ConfigChanged. v201 mengirim PetData pet depan
    # rumah pakai pet eid1 (notifikasi pet AKTIF) -> client lawan
    # menampilkan pet pen mengikuti pemilik walau tidak equip
    # (verdict Bartes 31-12, log replay pet=3). Jalur pen asli =
    # GetConfig + GetPet eid29 yang diminta client sendiri
    # (terbukti log v210 slots=2, GetPet x2 sukses).
    acc=acc if acc is not None else (account_by_uid(owner_uid) or {})
    if acc.get("housePetSlots"):
        return [event(8,"house_pet",pb_int(1,3)+pb_str(2,str(owner_uid)))]
    return []""")

# 4) ap kosong eksplisit tbulvb
rep("""    if acc.get("activePetId"):
        _v=dict(vars_); vars_={}
        for _k,_val in _v.items():
            if _k=="o": vars_["ap"]=str(acc.get("activePetId"))
            vars_[_k]=_val""",
    """    # v211 ap SELALU dikirim (kosong bila tidak equip) agar ap
    # basi di client penonton terhapus; dulu ap absen = pet lama
    # tetap tampil di sebelah karakter lawan.
    _v=dict(vars_); vars_={}
    for _k,_val in _v.items():
        if _k=="o": vars_["ap"]=str(acc.get("activePetId") or "")
        vars_[_k]=_val""")

# 5) ap kosong eksplisit spawn-vars
rep("""        if key=="ap" and not (acc or {}).get("activePetId"): continue
        if key in keep: frames.append(fr)""",
    """        # v211 ap kosong tetap dikirim (hapus pet hantu penonton)
        if key in keep: frames.append(fr)""")

# 6) house f4 kembali nickname (variabel berikutnya, f13 tetap)
rep("""            # v209 f4 HouseOwnerName = userId pemilik (dump:
            # HouseOwnerId/CurrentInternalHouseOwnerUserId, id !=
            # nickname; request eid0 owner_field=userId). f4 lama
            # nickname#kode -> callback pengunjung error.
            _out=pb_bool(1,True)+pb_str(2,"")+pb_bool(3,bool(_oh.get("editing")) and session_by_uid(oacc.get("userId")) is not None)+pb_str(4,str(oacc.get("userId") or ""))+pb_str(5,_nick)""",
    """            # v211 variabel house berikutnya: f4 HouseOwnerName
            # kembali nickname#kode DENGAN f13 Sky terpasang.
            # v208 f4 nickname tanpa f13 gagal; v209/v210 f4
            # userId gagal; kombinasi nickname+f13 belum diuji.
            # Nama field dump memang HouseOwnerName + ctor
            # GetHomeRequestResponse(ownerName). Layout/slot tetap.
            _out=pb_bool(1,True)+pb_str(2,"")+pb_bool(3,bool(_oh.get("editing")) and session_by_uid(oacc.get("userId")) is not None)+pb_str(4,_nick)+pb_str(5,_nick)""")

open(path,"w",encoding="utf-8").write(s)
print("patch v211 OK")
