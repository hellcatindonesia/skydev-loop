#!/usr/bin/env python3
"""Patch v179 -> v180: katalog tanpa IAP, admin gratis semua.

Bartes 2026-12-30: katalog toko masih IAP, ganti alur jangan
IAP, role admin beli semuanya gratis. Offer IAP (2217 offerId
dari katalog lokal semua_katalog_detail.json, isi item/pet/
pet-pod/kendaraan/bonus persis katalog) kini dibeli lewat
server: user biasa bayar gems (harga kebijakan server pribadi
dari nilai isi: harga pohon item dikenal dikonversi
200 koin=1 gem, item tak dikenal 15, pet 100, pet-pod 40,
kendaraan 100, rumah 200; total dibatasi 20..1000 gems).
Paket mata uang murni (gems/koin pack) ditolak jelas untuk
user biasa (beli gems pakai gems tidak masuk akal), admin
gratis menerima bonusnya. Role Admin (2) gratis di SEMUA
jalur beli katalog: offer biasa, offer IAP, pet-pod, item-ID
generik (avatar/outfit/holdable/furniture/kendaraan),
aksesori pet, hair style, dan klaim premium/superPass tanpa
item syarat. Tampilan harga Rp di client tetap dari katalog
host asli; alur servernya yang tanpa IAP.
"""
import sys
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
blob=open("/home/hatch/workspace/private-server-review/v180-work/iap_blob.txt").read().strip() if len(sys.argv)<=2 else open(sys.argv[2]).read().strip()
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:80],n,wajib)
    s=s.replace(old,new)
rep("SERVER_VERSION=179","SERVER_VERSION=180")
s=s.replace('"server":"pkxd-server-v179"','"server":"pkxd-server-v180"')
s=s.replace('"server=pkxd-server-v179"','"server=pkxd-server-v180"')
rep("=== PK XD server v179 BESAR","=== PK XD server v180 BESAR")

# Peta IAP + helper admin sesudah OFFER_MAP dimuat.
rep('''try: OFFER_MAP=json.loads(zlib.decompress(base64.b85decode(_OFFER_BLOB)))
except Exception: OFFER_MAP={}
''','''try: OFFER_MAP=json.loads(zlib.decompress(base64.b85decode(_OFFER_BLOB)))
except Exception: OFFER_MAP={}
# v180 katalog TANPA IAP (Bartes 2026-12-30): 2217 offer yang
# di katalog asli berharga IN_APP_PURCHASE, isi persis katalog
# lokal [items[[id,qty,tipe 0item 1pet 2pod 3kendaraan
# 4rumah 5present]],koinBonus,gemsBonus,eventBonus].
_IAP_BLOB='''+repr(blob)+'''
try: IAP_MAP=json.loads(zlib.decompress(base64.b85decode(_IAP_BLOB)))
except Exception: IAP_MAP={}
def is_admin(acc):
    # v180 role Admin (enum dump D=2) beli semuanya gratis.
    return int((acc or {}).get("role",0) or 0)==2
def v180_iap_price(items):
    # Harga gems user biasa, kebijakan server pribadi terlabel
    # dari nilai isi (bukan harga Rp asli): item dikenal harga
    # pohon 200 koin=1 gem, tak dikenal 15, pet 100, pod 40,
    # kendaraan 100, rumah 200; dibatasi 20..1000 gems.
    total=0
    for iid,qty,typ in items:
        pr=PRICE_MAP.get(int(iid))
        if typ==1: unit=100
        elif typ==2: unit=40
        elif pr: unit=max(1,int(pr[0])//200+int(pr[1]))
        elif typ==3: unit=100
        elif typ==4: unit=200
        elif int(iid) in (12125,12126,12127): unit=150
        elif typ==5: unit=0
        else: unit=15
        total+=unit*max(1,int(qty))
    return max(20,min(1000,total))
def v180_buy_iap(offer,acc):
    """(out,replies,marks) atau None bila offer bukan IAP."""
    ent=IAP_MAP.get(offer)
    if ent is None: return None
    items,cb,gb,evs=ent; admin=is_admin(acc)
    real=[x for x in items if x[2]!=5]
    if not real and not admin:
        log_block("buy-iap-v180","offer=%r DITOLAK paket mata uang hanya admin"%offer)
        return (pb_bool(1,False)+pb_str(2,"Paket mata uang hanya untuk admin")+pb_int(3,0)+pb_msg(4,wallet_money())+pb_msg(5,money())+pb_str(7,offer),[],[])
    price=0 if admin else v180_iap_price(items)
    gems_bal=int(acc.get("gems",0) or 0)
    if gems_bal<price:
        log_block("buy-iap-v180","offer=%r DITOLAK saldo gems=%d harga=%dgems admin=%s"%(offer,gems_bal,price,admin))
        return (pb_bool(1,False)+pb_str(2,"Saldo gems tidak cukup: butuh %d gems"%price)+pb_int(3,0)+pb_msg(4,wallet_money())+pb_msg(5,money())+pb_str(7,offer),[],[])
    owned=list(acc.get("owned") or []); counts=dict(acc.get("ownedCounts") or {})
    veh=list(acc.get("vehicles") or []); pairs=[]; pods=[]; new_pets=[]
    for iid,qty,typ in items:
        iid=int(iid); qty=max(1,int(qty))
        if typ in (0,3,4):
            if iid not in owned: owned.append(iid)
            counts[str(iid)]=int(counts.get(str(iid),0) or 0)+qty; pairs+=[qty,iid]
            for part in outfit_parts_for(iid):
                if part not in owned: owned.append(part); counts[str(part)]=int(counts.get(str(part),0) or 0)+1; pairs+=[1,part]
            if (typ==3 or iid in VEHICLE_IDS) and not any(int(v.get("itemId",0))==iid for v in veh if isinstance(v,dict)):
                veh.append({"id":str(uuid.uuid4()),"itemId":iid,"equipped":[]})
        elif typ==2: pods+=[iid]*qty
        elif typ==1:
            for _ in range(qty):
                _br=iid in BROTCHY_TYPES
                new_pets.append({"petId":str(uuid.uuid4()),"ownerId":str(acc.get("userId") or LAST_UID[0]),
                    "createdAt":int(time.time()),"displayName":"","personality":random.randrange(20),
                    "hatchedStage":7 if _br else 2,"color":0,"stage":7 if _br else 2,
                    "progress":0.0 if _br else 1.0,"type":iid,"eggId":0,"level":1,
                    "xp":BROTCHY_XP_START if _br else 0,"brotchyXpV150":_br,"active":False,"items":[0,0]})
    evbal=event_balances(acc)
    for nm,val in evs: evbal[nm]=int(evbal.get(nm,0) or 0)+int(val)
    update_account(LAST_UID[0],owned=sorted(owned),ownedCounts=counts,vehicles=veh,
        coins=int(acc.get("coins",0) or 0)+int(cb),gems=gems_bal-price+int(gb),eventCurrencies=evbal)
    replies=[var_broadcast("p",p_var(sorted(owned),counts))]; marks=[]; pod_frames=b""
    for egg in pods:
        pet,_pets=create_pet_pod(current_account(),egg)
        pod_frames+=pb_msg(11,pet_data(pet,path="buy-f11"))
        marks+=[("__mark__",("POD_SENT:"+str(pet.get("petId") or "")).encode()),("__mark__",("PAGE_SENT:"+str(pet.get("petId") or "")).encode())]
    if new_pets:
        _all=normalize_pets(current_account())+new_pets
        update_account(LAST_UID[0],pets=_all); replies.append(pet_page_push(new_pets))
        marks+=[("__mark__",("PAGE_SENT:"+str(p.get("petId") or "")).encode()) for p in new_pets]
    received=money(coins=int(cb),gems=int(gb))
    for nm,val in evs: received+=pb_msg(4,pb_str(1,nm)+pb_int(2,int(val)))
    out=(pb_bool(1,True)+pb_str(2,"")+pb_int(3,0)+pb_msg(4,wallet_money())+
        pb_msg(5,money(gems=price))+pb_packed_ints(6,pairs)+pb_str(7,offer)+pb_msg(8,received)+pod_frames)
    log_block("buy-iap-v180","offer=%r admin=%s bayar=%dgems items=%s pods=%s pets=%d bonus=%dkoin/%dgems owned=%d"%(offer,admin,price,items,pods,len(new_pets),cb,gb,len(owned)))
    return out,replies,marks
''')

# Item-ID generik: admin gratis + item home tak dikenal boleh.
rep('''            elif _store_home:
                # v165 item home tak dikenal ditolak (v<=164 gratis);''','''            elif _store_home and is_admin(acc):
                pr=(0,0,""); free_unknown.append(it)  # v180 admin gratis semua
            elif _store_home:
                # v165 item home tak dikenal ditolak (v<=164 gratis);''')
rep('''    cb=int(acc.get("coins",0) or 0); gb=int(acc.get("gems",0) or 0); tb=int(acc.get("tickets",0) or 0); evbal=event_balances(acc)  # v133 saldo event tidak lagi kosong''','''    if is_admin(acc): coins=gems=tickets=0; ev={}  # v180 admin gratis semua
    cb=int(acc.get("coins",0) or 0); gb=int(acc.get("gems",0) or 0); tb=int(acc.get("tickets",0) or 0); evbal=event_balances(acc)  # v133 saldo event tidak lagi kosong''')

# Klaim premium/superPass: admin tanpa item syarat.
rep('''    if req_items and not any(i in (acc.get("owned") or []) for i in req_items):''','''    if req_items and not is_admin(acc) and not any(i in (acc.get("owned") or []) for i in req_items):  # v180 admin gratis premium/superPass''')

# Hair style admin gratis.
rep('''        _c,_g=(0,0) if hair in hairs else HAIR_PRICES.get(hair,(0,0))''','''        _c,_g=(0,0) if hair in hairs or is_admin(acc) else HAIR_PRICES.get(hair,(0,0))  # v180 admin gratis''')
rep('''        if hair not in hairs and hair not in HAIR_PRICES or _cb<_c or _gb<_g:''','''        if (hair not in hairs and hair not in HAIR_PRICES and not is_admin(acc)) or _cb<_c or _gb<_g:''')

# Pet-pod offer admin gratis.
rep('''                _offer,_egg,_grp,_nm,_coins,_gems,_ev=_pod''','''                _offer,_egg,_grp,_nm,_coins,_gems,_ev=_pod
                if is_admin(acc): _coins=_gems=0; _ev=None  # v180 admin gratis''')

# Offer biasa admin gratis (bonus tetap masuk).
rep('''                _items,_coins,_gems,_cb,_gb=OFFER_MAP[offer]''','''                _items,_coins,_gems,_cb,_gb=OFFER_MAP[offer]
                if is_admin(acc): _coins=_gems=0  # v180 admin gratis''')

# Offer IAP: cabang baru sebelum offer tak dikenal.
rep('''            elif offer.strip().lower()!="pet-pod-starter":
                # v164 offer tak dikenal (IAP/event/rotasi baru)''','''            elif offer.strip().lower()!="pet-pod-starter" and offer in IAP_MAP:
                # v180 katalog tanpa IAP: offer IAP dibeli gems
                # (user biasa) / gratis (admin), isi persis katalog.
                out,replies,_marks=v180_buy_iap(offer,acc); _f11=False
                return [("d",out)]+_marks+[var_broadcast("wa",wallet_money())]+replies
            elif offer.strip().lower()!="pet-pod-starter":
                # v164 offer tak dikenal (event/rotasi baru)''')

# Aksesori pet admin gratis.
rep('''                _c,_g=PET_ACC_PRICES.get(it,PET_ACC_DEFAULT); _coins+=_c; _gems+=_g; _new.append(it)''','''                _c,_g=(0,0) if is_admin(acc) else PET_ACC_PRICES.get(it,PET_ACC_DEFAULT); _coins+=_c; _gems+=_g; _new.append(it)  # v180 admin gratis''')

open(path,"w",encoding="utf-8").write(s)
print("patch v180 ok",len(s.encode()))
