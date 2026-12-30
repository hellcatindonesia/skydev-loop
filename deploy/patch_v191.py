#!/usr/bin/env python3
"""Patch v190 -> v191: semua offer toko 1 gem + paket sekali-beli hilang.

Bartes 2026-12-30 19:38 WIB: beli berhasil; minta semua harga
toko 1 gems dan katalog yang sudah dibeli hilang untuk paket
tertentu. Dump OfferSettingsDelegate: tag OneTimePurchase /
OneTimeFullPurchase + OfferInvalidReason ...AlreadyOwned;
validator client menyembunyikan bila isi dimiliki, tetapi beli
IAP v180 tidak push daftar kendaraan sehingga paket berisi
kendaraan (mega_starter_pack_v2) tetap tampil sesudah beli.

v191:
- Transformasi katalog: semua price berbayar (IAP, SUBSCRIPTION,
  HARD, SOFT, EVENT) -> HARD_CURRENCY 1 gem. CLAIMABLE dan
  EMPTY/gratis tidak diubah. Handler beli offer/pet-pod/IAP/
  katalog dinamis menagih persis 1 gem user biasa, Admin gratis.
- Riwayat purchasedOffers persisten per akun pada beli sukses.
- Katalog disaring per akun: offer OneTime* yang tercatat
  dibeli ATAU seluruh isi non-mata-uangnya sudah dimiliki
  (inferensi pembelian sebelum v191) dihapus dari offerGroups.
  Identitas request katalog: Authorization, pemetaan IP auth/
  allocation/TCP terakhir, atau satu-satunya sesi joined.
  HEAD menerima md5 payload tersaring agar client unduh ulang.
- Beli ulang OneTime* yang sudah dimiliki ditolak tanpa tagihan.
- Beli offer berisi kendaraan push GetVehiclesResponse vhc.
- Offer katalog yang belum ada di OFFER_MAP/IAP_MAP dibeli dari
  indeks katalog ter-cache (isi persis itemsV2 + bonus mata uang).
"""
import sys
path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
s = open(path, encoding="utf-8").read()
def rep(old, new, wajib=1):
    global s
    n = s.count(old); assert n == wajib, "pola %r ketemu %d wajib %d" % (old[:100], n, wajib)
    s = s.replace(old, new)

rep("SERVER_VERSION=190", "SERVER_VERSION=191")
s = s.replace("pkxd-server-v190", "pkxd-server-v191")
rep("=== PK XD server v190 BESAR", "=== PK XD server v191 BESAR")

# --- Helper one-time / identitas katalog / indeks offer ---
rep("""def is_admin(acc):
    # v180 role Admin (enum dump D=2) beli semuanya gratis.
    return int((acc or {}).get("role",0) or 0)==2""",
"""def is_admin(acc):
    # v180 role Admin (enum dump D=2) beli semuanya gratis.
    return int((acc or {}).get("role",0) or 0)==2
# v191 PAKET SEKALI-BELI: tag dump OneTimePurchase/
# OneTimeFullPurchase. Indeks ringkas offer katalog ter-cache
# untuk filter per akun + beli dinamis + tolak beli ulang.
_ONE_TIME_TAGS={"OneTimePurchase","OneTimeFullPurchase"}
_OFFER_INDEX={}
_CATALOG_IDENTITY={}
def _offer_tags(offer):
    return set(((offer or {}).get("display") or {}).get("tags") or [])
def _offer_is_one_time(offer):
    return bool(_offer_tags(offer)&_ONE_TIME_TAGS)
def _index_catalog_offer(offer):
    try:
        oid=str((offer or {}).get("offerId") or "")
        if not oid: return
        content=((offer.get("product") or {}).get("content") or {})
        _OFFER_INDEX[oid]={
            "tags":sorted(_offer_tags(offer)),
            "priceKind":str(((offer.get("price") or {}).get("kind")) or ""),
            "itemsV2":[dict(x) for x in (content.get("itemsV2") or []) if isinstance(x,dict)],
            "softCurrency":int(content.get("softCurrency") or 0),
            "hardCurrency":int(content.get("hardCurrency") or 0),
            "eventCurrencies":[dict(x) for x in (content.get("eventCurrencies") or []) if isinstance(x,dict)],
        }
    except Exception:
        pass
def _purchased_offer_ids(acc):
    raw=(acc or {}).get("purchasedOffers") or {}
    if isinstance(raw,dict):
        return {str(k) for k,v in raw.items() if int(v or 0)>0}
    if isinstance(raw,list):
        return {str(x) for x in raw if x}
    return set()
def _record_purchased_offer(offer):
    # Catat sesudah update isi/saldo sukses; baca akun segar agar
    # tidak menimpa field yang baru ditulis handler beli.
    try:
        acc=current_account(); raw=acc.get("purchasedOffers") or {}
        if isinstance(raw,list): raw={str(x):1 for x in raw if x}
        if not isinstance(raw,dict): raw={}
        raw[str(offer)]=int(raw.get(str(offer),0) or 0)+1
        update_account(LAST_UID[0],purchasedOffers=raw)
        log_block("buy-v191","offer=%r tercatat purchasedOffers total=%d kali=%d"%(offer,len(raw),raw[str(offer)]))
    except Exception as e:
        log_block("buy-v191","catat offer=%r GAGAL %r"%(offer,e))
def _offer_content_owned(acc,offer):
    # Seluruh isi non-mata-uang dimiliki persis quantity. Pet pod/
    # lootbox/present tidak bisa diinferensi (sudah terkonsumsi),
    # hanya riwayat purchasedOffers yang membuktikannya.
    content=((offer or {}).get("product") or {}).get("content") or {}
    items=content.get("itemsV2") or []
    if not items:
        items=[{"itemId":x.get("itemId"),"itemType":"DEFAULT","quantity":x.get("quantity",1)}
               for x in (content.get("items") or []) if isinstance(x,dict)]
    if not items: return False
    owned=set(int(x) for x in ((acc or {}).get("owned") or []) if str(x).lstrip("-").isdigit())
    counts=dict((acc or {}).get("ownedCounts") or {})
    veh={}
    for v in ((acc or {}).get("vehicles") or []):
        if isinstance(v,dict): veh[int(v.get("itemId",0) or 0)]=veh.get(int(v.get("itemId",0) or 0),0)+1
    pets={}
    for p in ((acc or {}).get("pets") or []):
        if isinstance(p,dict): pets[int(p.get("type",0) or 0)]=pets.get(int(p.get("type",0) or 0),0)+1
    for it in items:
        typ=str(it.get("itemType") or "DEFAULT").upper(); qty=max(1,int(it.get("quantity") or 1))
        raw=str(it.get("itemId") or "")
        if typ in ("PET_POD","LOOT_BOX","PRESENT"): return False
        if typ=="PET":
            if pets.get(int(raw or 0),0)<qty: return False
            continue
        iid=int(raw.split(":")[0] or 0)
        if typ=="VEHICLE":
            if max(veh.get(iid,0),int(counts.get(str(iid),0) or 0))<qty: return False
        elif iid not in owned or int(counts.get(str(iid),1) or 1)<qty:
            return False
    return True
def _one_time_offer_owned(acc,offer_id,offer=None):
    if str(offer_id) in _purchased_offer_ids(acc):
        # Riwayat hanya menyembunyikan paket sekali-beli; offer
        # biasa tetap boleh dibeli ulang.
        idx=_OFFER_INDEX.get(str(offer_id)) or {}
        if offer is not None: return _offer_is_one_time(offer)
        return bool(set(idx.get("tags") or [])&_ONE_TIME_TAGS)
    return bool(offer is not None and _offer_is_one_time(offer) and _offer_content_owned(acc,offer))
def _catalog_filter_owned(obj,acc):
    hidden=[0]
    def filt_list(lst):
        out=[]
        for x in lst:
            if isinstance(x,dict) and x.get("offerId") and _one_time_offer_owned(acc,x.get("offerId"),x):
                hidden[0]+=1; continue
            walk(x); out.append(x)
        return out
    def walk(x):
        if isinstance(x,dict):
            if isinstance(x.get("offers"),list): x["offers"]=filt_list(x["offers"])
            disp=x.get("display")
            if isinstance(disp,dict) and isinstance(disp.get("childrenOffers"),list):
                disp["childrenOffers"]=filt_list(disp["childrenOffers"])
            for k,v in list(x.items()):
                if k not in ("offers",): walk(v)
        elif isinstance(x,list):
            for v in x: walk(v)
    walk(obj)
    if isinstance(obj,dict) and isinstance(obj.get("offerGroups"),list):
        obj["offerGroups"]=[g for g in obj["offerGroups"]
            if not (isinstance(g,dict) and isinstance(g.get("offers"),list) and not g["offers"])]
    return hidden[0]
def _catalog_identity_remember(ip,uid):
    if ip and uid:
        _CATALOG_IDENTITY[str(ip)]=(str(uid),time.time())
def _catalog_account(handler):
    # (acc,sumber): Authorization > IP auth terakhir > sesi tunggal.
    try:
        auth=handler.headers.get("Authorization") or ""
        if auth.lower().startswith("bearer "):
            tok=auth[7:].strip(); uid=_jwt_uid(tok)
            acc=account_by_uid(uid) if uid else account_by_token(tok)
            if acc: return acc,"authorization"
        ips=[]
        xff=handler.headers.get("X-Forwarded-For") or ""
        if xff: ips.append(xff.split(",")[0].strip())
        try: ips.append(str(handler.client_address[0]))
        except Exception: pass
        for ip in ips:
            uid,ts=_CATALOG_IDENTITY.get(ip,(None,0))
            if uid and time.time()-ts<6*3600:
                acc=account_by_uid(uid)
                if acc: return acc,"ip-auth"
        with _sess_lock:
            uids={str(x.get("uid")) for x in SESSIONS.values() if x.get("joined") and x.get("uid")}
        if len(uids)==1:
            acc=account_by_uid(next(iter(uids)))
            if acc: return acc,"sesi-tunggal"
    except Exception as e:
        log_block("katalog-v191","identitas akun GAGAL %r"%e)
    return None,"tanpa-identitas"
def _vehicle_list_reply(acc):
    veh=[v for v in ((acc or {}).get("vehicles") or []) if isinstance(v,dict)]
    return ("vhc",pb_bool(2,True)+b"".join(
        pb_msg(3,pb_str(1,str(v.get("id") or ""))+pb_str(2,str((acc or {}).get("userId") or LAST_UID[0]))+pb_int(3,int(v.get("itemId",0) or 0)))
        for v in veh))""")

# --- Harga IAP 1 gem, paket mata uang boleh user, catat + push vhc ---
rep("""    items,cb,gb,evs=ent; admin=is_admin(acc)
    real=[x for x in items if x[2]!=5]
    if not real and not admin:
        log_block("buy-iap-v180","offer=%r DITOLAK paket mata uang hanya admin"%offer)
        return (pb_bool(1,False)+pb_str(2,"Paket mata uang hanya untuk admin")+pb_int(3,0)+pb_msg(4,wallet_money())+pb_msg(5,money())+pb_str(7,offer),[],[])
    price=0 if admin else v180_iap_price(items)""",
"""    items,cb,gb,evs=ent; admin=is_admin(acc)
    # v191 semua offer toko 1 gem (Admin gratis), termasuk paket
    # mata uang yang di v180 ditolak untuk user biasa.
    price=0 if admin else 1""")
rep("""    update_account(LAST_UID[0],owned=sorted(owned),ownedCounts=counts,vehicles=veh,
        coins=int(acc.get("coins",0) or 0)+int(cb),gems=gems_bal-price+int(gb),eventCurrencies=evbal)
    replies=[var_broadcast("p",p_var(sorted(owned),counts))]; marks=[];""",
"""    update_account(LAST_UID[0],owned=sorted(owned),ownedCounts=counts,vehicles=veh,
        coins=int(acc.get("coins",0) or 0)+int(cb),gems=gems_bal-price+int(gb),eventCurrencies=evbal)
    _record_purchased_offer(offer)
    replies=[var_broadcast("p",p_var(sorted(owned),counts))]; marks=[]; pod_frames=b""
    if any(int(x[2])==3 or int(x[0]) in VEHICLE_IDS for x in items):
        # v191 push daftar kendaraan: validator OneTimeFullPurchase
        # client membaca HasVehicle dari vhc, bukan var p saja.
        replies.append(_vehicle_list_reply(current_account()));""")

# --- Transformasi semua harga berbayar -> 1 gem + indeks ---
rep('_CATALOG_DIR=os.path.join(BASE,"catalog-cache-v190-gems")',
    '_CATALOG_DIR=os.path.join(BASE,"catalog-cache-v191-1gem")')
rep("""    def walk(x):
        if isinstance(x,dict):
            p=x.get("price")
            if isinstance(p,dict) and p.get("kind") in ("IN_APP_PURCHASE","SUBSCRIPTION"):
                oid=str(x.get("offerId") or "")
                ent=IAP_MAP.get(oid)
                if ent is not None and any(i[2]!=5 for i in ent[0]):
                    amt=v180_iap_price(ent[0])
                elif ent is not None:
                    amt=1000  # paket mata uang: user ditolak server, admin gratis
                elif p.get("kind")=="SUBSCRIPTION":
                    amt=150
                else:
                    amt=100
                x["price"]={"kind":"HARD_CURRENCY","hardCurrency":int(amt)}
                n[0]+=1
            for v in x.values(): walk(v)""",
"""    def walk(x):
        if isinstance(x,dict):
            if x.get("offerId"): _index_catalog_offer(x)
            p=x.get("price")
            # v191 SEMUA harga berbayar toko 1 gem; CLAIMABLE
            # (pass/kalender) dan EMPTY/gratis tidak diubah.
            if isinstance(p,dict) and p.get("kind") in ("IN_APP_PURCHASE","SUBSCRIPTION","HARD_CURRENCY","SOFT_CURRENCY","EVENT_CURRENCY"):
                if p!={"kind":"HARD_CURRENCY","hardCurrency":1}:
                    x["price"]={"kind":"HARD_CURRENCY","hardCurrency":1}
                    n[0]+=1
            for v in x.values(): walk(v)""")
rep('log_block("katalog-v190","%s -> 200 len=%d price_iap_diubah=%d md5=%s sig=%s ambil=%.1fdtk"%(path_only,len(payload),diubah,md5[:12],"x-amz-meta-av-signature-rsa-sha256" in uheaders,time.time()-t0))',
    'log_block("katalog-v191","%s -> 200 len=%d price_1gem_diubah=%d md5=%s sig=%s ambil=%.1fdtk"%(path_only,len(payload),diubah,md5[:12],"x-amz-meta-av-signature-rsa-sha256" in uheaders,time.time()-t0))')
s = s.replace('"pkxd-server-v190"', '"pkxd-server-v191"')
s = s.replace('-A","pkxd-server-v190"', '-A","pkxd-server-v191"')

# --- Identitas IP dari auth/allocation/TCP ---
rep('def route(path, body, headers=None, method="GET"):',
    'def route(path, body, headers=None, method="GET", client_ip=""):')
rep("""        return {"userId":acc["userId"],"sessionId":str(uuid.uuid4()),"identity":acc.get("identity") or acc.get("email") or "anonymous","identityType":acc.get("identityType") or "ANONYMOUS","authToken":make_jwt(acc["userId"])}""",
"""        _catalog_identity_remember(client_ip,acc["userId"])  # v191 katalog per akun
        return {"userId":acc["userId"],"sessionId":str(uuid.uuid4()),"identity":acc.get("identity") or acc.get("email") or "anonymous","identityType":acc.get("identityType") or "ANONYMOUS","authToken":make_jwt(acc["userId"])}""")
rep("""        return {"userId":acc["userId"],"sessionId":str(uuid.uuid4()),"authSessionId":str(uuid.uuid4()),"userToken":make_jwt(acc["userId"]),"countryByIp":(device.get("country") or "ID")}""",
"""        _catalog_identity_remember(client_ip,acc["userId"])  # v191 katalog per akun
        return {"userId":acc["userId"],"sessionId":str(uuid.uuid4()),"authSessionId":str(uuid.uuid4()),"userToken":make_jwt(acc["userId"]),"countryByIp":(device.get("country") or "ID")}""")
rep("""        if _uid: PENDING_ALLOC[str(_uid)]=_room""",
"""        if _uid: PENDING_ALLOC[str(_uid)]=_room; _catalog_identity_remember(client_ip,_uid)""")
rep("obj = route(path_only, body, dict(self.headers.items()), self.command)",
    "obj = route(path_only, body, dict(self.headers.items()), self.command, (self.headers.get(\"X-Forwarded-For\") or str(self.client_address[0])).split(\",\")[0].strip())")
rep('def session_register(send,transport="tcp",pid_hint=None):',
    'def session_register(send,transport="tcp",pid_hint=None,ip=""):')
rep('sess={"pid":pid,"uid":None,"send":send,"gen":0,"joined":False,"transport":transport,"last_pos":None,"slot":None,"aaa":None}',
    'sess={"pid":pid,"uid":None,"send":send,"gen":0,"joined":False,"transport":transport,"last_pos":None,"slot":None,"aaa":None,"ip":str(ip or "")}')
rep('sess["uid"]=str(uid); sess["joined"]=True; sess["gen"]=int(getattr(CTX,"gen",0) or 0)',
    'sess["uid"]=str(uid); sess["joined"]=True; sess["gen"]=int(getattr(CTX,"gen",0) or 0); _catalog_identity_remember(sess.get("ip"),uid)')
rep('_sess=session_register(send,"tcp")  # v108 playerId + konteks sesi ini',
    '_sess=session_register(send,"tcp",ip=addr[0])  # v108 playerId + konteks sesi ini')

# --- Filter katalog per akun di handler HTTP ---
rep("""            _t0=time.time(); _status,payload,_md5,_uhdr=catalog_local(path_only)
            log_block("katalog-v187","req %s %s -> %d len=%d sig=%s %.2fdtk"%(self.command,path_only,_status,len(payload),"x-amz-meta-av-signature-rsa-sha256" in _uhdr,time.time()-_t0))""",
"""            _t0=time.time(); _status,payload,_md5,_uhdr=catalog_local(path_only)
            # v191 saring paket OneTime* yang sudah dimiliki akun
            # ini; HEAD md5 payload tersaring memicu unduh ulang.
            if (_status==200 and path_only.startswith("/product-store/")
                    and path_only.endswith(".json") and "SINGLE_IMAGE" not in path_only
                    and not path_only.endswith("compatibility_version.json")):
                _acc191,_src191=_catalog_account(self)
                if _acc191:
                    try:
                        _obj191=json.loads(payload.decode("utf-8"))
                        _hidden191=_catalog_filter_owned(_obj191,_acc191)
                        if _hidden191:
                            payload=json.dumps(_obj191,ensure_ascii=False,separators=(",",":")).encode()
                            _uhdr=dict(_uhdr or {}); _uhdr.pop("x-amz-meta-av-signature-rsa-sha256",None)
                            _md5=hashlib.md5(payload).hexdigest()
                            _uhdr["x-amz-meta-md5-hash"]=_md5
                            _uhdr["x-amz-meta-av-checksum-sha256"]=hashlib.sha256(payload).hexdigest()
                            _uhdr["etag"]='"%s"'%_md5
                        log_block("katalog-v191","req %s %s akun=%s sumber=%s one_time_disembunyikan=%d"%(self.command,path_only,str(_acc191.get("userId") or "")[:8],_src191,_hidden191))
                    except Exception as e:
                        log_block("katalog-v191","filter %s GAGAL %r sajikan utuh"%(path_only,e))
                else:
                    log_block("katalog-v191","req %s %s tanpa identitas akun, katalog tidak disaring"%(self.command,path_only))
            log_block("katalog-v187","req %s %s -> %d len=%d sig=%s %.2fdtk"%(self.command,path_only,_status,len(payload),"x-amz-meta-av-signature-rsa-sha256" in _uhdr,time.time()-_t0))""")

# --- Beli offer: tolak one-time dimiliki, harga 1, catat, dinamis ---
rep("""            offer=f_str(f,2); store=f_str(f,4); group=f_str(f,5)
            log_block("buy-offer","offer=%r store=%r group=%r revision=%d"%(offer,store,group,f_int(f,3)))""",
"""            offer=f_str(f,2); store=f_str(f,4); group=f_str(f,5)
            log_block("buy-offer","offer=%r store=%r group=%r revision=%d"%(offer,store,group,f_int(f,3)))
            _idx191=_OFFER_INDEX.get(offer) or {}
            _offer191={"offerId":offer,"display":{"tags":_idx191.get("tags") or []},
                       "product":{"content":{"itemsV2":_idx191.get("itemsV2") or []}}}
            if offer.strip().lower()!="pet-pod-starter" and _one_time_offer_owned(acc,offer,_offer191):
                log_block("buy-v191","offer=%r DITOLAK paket sekali-beli sudah dimiliki"%offer)
                _out191=pb_bool(1,False)+pb_str(2,"Paket sekali beli sudah dimiliki")+pb_int(3,0)+pb_msg(4,wallet_money())+pb_msg(5,money())+pb_str(7,offer)
                return [("d",_out191),var_broadcast("wa",wallet_money())]""")

# Pet pod 1 gem.
rep("""                _offer,_egg,_grp,_nm,_coins,_gems,_ev=_pod
                if is_admin(acc): _coins=_gems=0; _ev=None  # v180 admin gratis""",
"""                _offer,_egg,_grp,_nm,_coins,_gems,_ev=_pod
                _coins=0; _gems=0 if is_admin(acc) else 1; _ev=None  # v191 semua offer 1 gem, admin gratis""")
rep("""                    update_account(LAST_UID[0],coins=_cb-_coins,gems=_gb-_gems,eventCurrencies=_evbal)
                    pet,pets=create_pet_pod(current_account(),_egg)""",
"""                    update_account(LAST_UID[0],coins=_cb-_coins,gems=_gb-_gems,eventCurrencies=_evbal)
                    _record_purchased_offer(offer)
                    pet,pets=create_pet_pod(current_account(),_egg)""")

# Offer reguler 1 gem + catat + push kendaraan.
rep("""                _items,_coins,_gems,_cb,_gb=OFFER_MAP[offer]
                if is_admin(acc): _coins=_gems=0  # v180 admin gratis""",
"""                _items,_coins,_gems,_cb,_gb=OFFER_MAP[offer]
                _coins=0; _gems=0 if is_admin(acc) else 1  # v191 semua offer 1 gem, admin gratis""")
rep("""                    update_account(LAST_UID[0],owned=sorted(_owned),ownedCounts=_counts,coins=_coins_bal-_coins+_cb,gems=_gems_bal-_gems+_gb)
                    out=pb_bool(1,True)+pb_str(2,"")+pb_int(3,0)+pb_msg(4,wallet_money())+pb_msg(5,money(coins=_coins,gems=_gems))+pb_str(7,offer)+pb_packed_ints(6,[i for i,q in _items])
                    replies=[var_broadcast("p",p_var(sorted(_owned),_counts))]+replies""",
"""                    update_account(LAST_UID[0],owned=sorted(_owned),ownedCounts=_counts,coins=_coins_bal-_coins+_cb,gems=_gems_bal-_gems+_gb)
                    _record_purchased_offer(offer)
                    out=pb_bool(1,True)+pb_str(2,"")+pb_int(3,0)+pb_msg(4,wallet_money())+pb_msg(5,money(coins=_coins,gems=_gems))+pb_str(7,offer)+pb_packed_ints(6,[i for i,q in _items])
                    replies=[var_broadcast("p",p_var(sorted(_owned),_counts))]+replies
                    if any(int(i) in VEHICLE_IDS for i,q in _items):
                        replies.append(_vehicle_list_reply(current_account()))""")

# Offer katalog dinamis (belum di peta) sebelum unknown.
rep("""            elif offer.strip().lower()!="pet-pod-starter":
                # v164 offer tak dikenal (event/rotasi baru)""",
"""            elif offer.strip().lower()!="pet-pod-starter" and offer in _OFFER_INDEX and _idx191.get("priceKind")!="CLAIMABLE":
                # v191 offer katalog rotasi/baru yang belum masuk
                # OFFER_MAP/IAP_MAP: beri isi persis itemsV2 katalog
                # ter-cache, harga 1 gem / Admin gratis.
                _price191=0 if is_admin(acc) or _idx191.get("priceKind")=="EMPTY" else 1
                _gb191=int(acc.get("gems",0) or 0)
                if _gb191<_price191:
                    out=pb_bool(1,False)+pb_str(2,"Saldo gems tidak cukup: butuh 1 gems")+pb_int(3,0)+pb_msg(4,wallet_money())+pb_msg(5,money())+pb_str(7,offer)
                    log_block("buy-v191","offer dinamis=%r DITOLAK saldo gems=%d"%(offer,_gb191))
                else:
                    _owned=list(acc.get("owned") or []); _counts=dict(acc.get("ownedCounts") or {})
                    _veh=list(acc.get("vehicles") or []); _pairs=[]; _pods191=[]; _pets191=[]
                    for _it in (_idx191.get("itemsV2") or []):
                        _typ=str(_it.get("itemType") or "DEFAULT").upper(); _qty=max(1,int(_it.get("quantity") or 1))
                        _raw=str(_it.get("itemId") or "")
                        if _typ=="PET_POD":
                            _pods191+=[int(_raw or 0)]*_qty; continue
                        if _typ=="PET":
                            for _ in range(_qty):
                                _tid=int(_raw or 0); _br=_tid in BROTCHY_TYPES
                                _pets191.append({"petId":str(uuid.uuid4()),"ownerId":str(acc.get("userId") or LAST_UID[0]),
                                    "createdAt":int(time.time()),"displayName":"","personality":random.randrange(20),
                                    "hatchedStage":7 if _br else 2,"color":0,"stage":7 if _br else 2,
                                    "progress":0.0 if _br else 1.0,"type":_tid,"eggId":0,"level":1,
                                    "xp":BROTCHY_XP_START if _br else 0,"brotchyXpV150":_br,"active":False,"items":[0,0]})
                            continue
                        if _typ in ("PRESENT","LOOT_BOX"): continue
                        _iid=int(_raw.split(":")[0] or 0)
                        if not _iid: continue
                        if _iid not in _owned: _owned.append(_iid)
                        _counts[str(_iid)]=int(_counts.get(str(_iid),0) or 0)+_qty; _pairs+=[_qty,_iid]
                        for _part in outfit_parts_for(_iid):
                            if _part not in _owned: _owned.append(_part)
                            _counts[str(_part)]=int(_counts.get(str(_part),0) or 0)+1; _pairs+=[1,_part]
                        if (_typ=="VEHICLE" or _iid in VEHICLE_IDS) and not any(int(v.get("itemId",0) or 0)==_iid for v in _veh if isinstance(v,dict)):
                            _veh.append({"id":str(uuid.uuid4()),"itemId":_iid,"equipped":[]})
                    _evbal=event_balances(acc)
                    for _ev in (_idx191.get("eventCurrencies") or []):
                        _nm=str(_ev.get("name") or _ev.get("currency") or _ev.get("id") or "")
                        if _nm: _evbal[_nm]=int(_evbal.get(_nm,0) or 0)+int(_ev.get("amount") or _ev.get("quantity") or 0)
                    update_account(LAST_UID[0],owned=sorted(_owned),ownedCounts=_counts,vehicles=_veh,
                        coins=int(acc.get("coins",0) or 0)+int(_idx191.get("softCurrency") or 0),
                        gems=_gb191-_price191+int(_idx191.get("hardCurrency") or 0),eventCurrencies=_evbal)
                    _record_purchased_offer(offer)
                    _pod_frames=b""; _marks191=[]
                    for _egg in _pods191:
                        _pet,_pets=create_pet_pod(current_account(),_egg)
                        _pod_frames+=pb_msg(11,pet_data(_pet,path="buy-f11"))
                        _marks191+=[("__mark__",("POD_SENT:"+str(_pet.get("petId") or "")).encode()),("__mark__",("PAGE_SENT:"+str(_pet.get("petId") or "")).encode())]
                    replies=[var_broadcast("p",p_var(sorted(_owned),_counts))]
                    if _veh: replies.append(_vehicle_list_reply(current_account()))
                    if _pets191:
                        update_account(LAST_UID[0],pets=normalize_pets(current_account())+_pets191)
                        replies.append(pet_page_push(_pets191))
                        _marks191+=[("__mark__",("PAGE_SENT:"+str(p.get("petId") or "")).encode()) for p in _pets191]
                    _recv191=money(coins=int(_idx191.get("softCurrency") or 0),gems=int(_idx191.get("hardCurrency") or 0))
                    out=(pb_bool(1,True)+pb_str(2,"")+pb_int(3,0)+pb_msg(4,wallet_money())+
                        pb_msg(5,money(gems=_price191))+pb_packed_ints(6,_pairs)+pb_str(7,offer)+pb_msg(8,_recv191)+_pod_frames)
                    log_block("buy-v191","offer dinamis=%r bayar=%dgems admin=%s pairs=%s pods=%s pets=%d"%(offer,_price191,is_admin(acc),_pairs,_pods191,len(_pets191)))
                    return [("d",out)]+_marks191+[var_broadcast("wa",wallet_money())]+replies
            elif offer.strip().lower()!="pet-pod-starter":
                # v164 offer tak dikenal (event/rotasi baru)""")

open(path, "w", encoding="utf-8").write(s)
print("patch v191 ok", len(s.encode()))
