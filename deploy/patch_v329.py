#!/usr/bin/env python3
"""Patch v328 -> v329 toko step-by-step bisa dibeli.

Bartes 2027-01-02 16:36 WIB: toko step by step belum bisa
dibeli.

Bukti dump client (dump_1_vw4o.cs):
- ToxicBirdStepByStepMechanic command "SBS";
  StepByStepEventType GetOfferProgress=0, CanPurchase=1.
- GetOfferProgressRequest f1 eventId f2 offers[];
  Response f1 eventId f2 status[] f3 offerId;
  OfferStatus f1 offerId f2 purchased f3 date.
- CanPurchaseRequest f1 eventId f2 offerId;
  Response f1 eventId f2 canPurchase.
- Klik beli PurchaseRequested -> CanPurchaseOffer (SBS
  eid1) dulu, baru transaksi store. Sukses ->
  OfferPurchased + UnlockNextIfPossible. Cell terkunci
  IsFirstBlocked dari urutan grup + status Purchased.
- DATE_FORMAT client "yyyy-MM-ddTHH:mm:ssZ".

Akar v328:
- SBS eid1 CanPurchase SELALU False -> klik beli ditolak
  client sebelum transaksi. Log 16:22: SBS 40 frame/sesi.
- sbsPurchased tidak pernah ditulis (hanya init [] +
  dibaca eid0); beli mencatat purchasedOffers saja ->
  progress selalu false, langkah berikut terkunci.
- eid0 tanpa f3 offerId, cap 50, date %Y-%m-%d.
- Katalog SBS ikut filter one-time owned: langkah yang
  isinya sudah dimiliki (bundle lain/Admin) disembunyikan
  dan gerbang beli one-time berbasis isi menolak langkah
  yang belum dibeli -> rantai progression putus. Asli:
  status langkah dari OfferStatus server, bukan isi.

Katalog asli step-by-step 1_95_0 pub15201: 17 grup,
127 offer, SOFT_CURRENCY 0 (gratis) bergantian
IN_APP_PURCHASE + 1 HARD 75; transform katalog mengubah
semua berbayar jadi HARD 1 gem (termasuk soft0 -> 1 gem
kebijakan toko saat ini), handler beli grant itemsV2/
mata uang bertipe + catat purchasedOffers.

v329:
- Indeks grup SBS dari katalog tersaji (urutan offer grup
  = urutan cell client = prerequisite langkah sebelumnya).
- CanPurchase: True hanya bila belum dibeli dan semua
  langkah sebelumnya grup sudah dibeli; offer tak dikenal
  True (handler beli tetap validasi konteks/saldo/once).
- Beli SBS: tolak lompat langkah; isi sudah dimiliki
  tidak lagi menolak langkah belum dibeli; harga tetap
  jalur lama 1 gem, grant bertipe lama.
- _record_purchased_offer mencatat sbsPurchased +
  sbsPurchasedAt ISO-Z untuk offer SBS; eid0 membaca
  gabungan sbsPurchased + purchasedOffers lama yang
  dikenal SBS, cap 500, f3 offer pertama request.
- Katalog step-by-step tidak disaring one-time owned
  agar semua langkah + status tampil; toko lain tetap.
"""
import sys
src=open(sys.argv[1],encoding="utf-8").read(); out=src
def rep(old,new,n=1):
    global out
    assert out.count(old)==n,(old[:120],out.count(old))
    out=out.replace(old,new)
rep("SERVER_VERSION=328","SERVER_VERSION=329")

# --- indeks grup SBS + helper progression ---
rep('''_ONE_TIME_TAGS={"OneTimePurchase","OneTimeFullPurchase"}
_OFFER_INDEX={}''',
'''_ONE_TIME_TAGS={"OneTimePurchase","OneTimeFullPurchase"}
_OFFER_INDEX={}
# v329 grup step-by-step dari katalog tersaji: urutan offer
# dalam grup = urutan cell client = prerequisite.
_SBS_GROUPS329={}
_SBS_OFFER_GROUP329={}''')

rep('''    store=_store_key296(store)
    def walk(x,group=""):''',
'''    store=_store_key296(store)
    if store=="step-by-step" and isinstance(obj,dict):
        for _g329 in obj.get("offerGroups") or []:
            if not isinstance(_g329,dict): continue
            _gid329=str(_g329.get("offerGroupId") or "")
            _ids329=[str(x.get("offerId")) for x in (_g329.get("offers") or [])
                     if isinstance(x,dict) and x.get("offerId")]
            if _gid329 and _ids329:
                _SBS_GROUPS329[_gid329]=_ids329
                for _oid329 in _ids329:
                    _SBS_OFFER_GROUP329[_oid329]=_gid329
    def walk(x,group=""):''')

# helper sesudah _purchased_offer_ids
rep('''def _record_purchased_offer(offer,once=False):''',
'''def _sbs_known329(offer):
    _oid=str(offer or "")
    if _oid in _SBS_OFFER_GROUP329: return True
    _idx=_OFFER_INDEX.get(_oid) or {}
    return "step-by-step" in (_idx.get("stores") or [])
def _sbs_purchased329(acc):
    _out={str(x) for x in ((acc or {}).get("sbsPurchased") or []) if x}
    for _oid in _purchased_offer_ids(acc):
        if _sbs_known329(_oid): _out.add(_oid)
    return _out
def _sbs_can_purchase329(acc,offer):
    _oid=str(offer or "")
    if not _oid: return False
    _bought=_sbs_purchased329(acc)
    if _oid in _bought: return False
    _gid=_SBS_OFFER_GROUP329.get(_oid)
    if not _gid: return True
    for _prev in _SBS_GROUPS329.get(_gid) or []:
        if _prev==_oid: return True
        if _prev not in _bought: return False
    return True
def _record_purchased_offer(offer,once=False):''')

# catat progress SBS di record sentral semua jalur beli
rep('''        _upd={"purchasedOffers":raw}''',
'''        _upd={"purchasedOffers":raw}
        if _sbs_known329(offer):
            _sbs=[str(x) for x in (acc.get("sbsPurchased") or [])]
            if str(offer) not in _sbs: _sbs.append(str(offer))
            _upd["sbsPurchased"]=_sbs[-1000:]
            _at=dict(acc.get("sbsPurchasedAt") or {})
            _at.setdefault(str(offer),time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()))
            _upd["sbsPurchasedAt"]=_at''')

# --- katalog SBS tidak disaring one-time owned ---
rep('''def _catalog_filter_owned(obj,acc):''',
'''def _catalog_filter_owned(obj,acc,store=""):
    # v329 langkah SBS tampil semua; status Purchased dari
    # SBS eid0, bukan disembunyikan karena isi dimiliki.
    if _store_key296(store)=="step-by-step": return 0''')
rep('''    hidden=_catalog_filter_owned(obj,acc)''',
'''    hidden=_catalog_filter_owned(obj,acc,store)''')

# --- gerbang beli: prerequisite + isi dimiliki bukan penolak SBS ---
rep('''                return [("d",_out295),var_broadcast("wa",wallet_money())]
            _is_custom295=False''',
'''                return [("d",_out295),var_broadcast("wa",wallet_money())]
            _sbs329=(_store_key296(store)=="step-by-step" or _sbs_known329(offer))
            if _sbs329 and offer not in _sbs_purchased329(acc) and not _sbs_can_purchase329(acc,offer):
                log_block("sbs-v329","buy offer=%r store=%r group=%r DITOLAK langkah sebelumnya belum dibeli"%(offer,store,group))
                _out329=pb_bool(1,False)+pb_str(2,"Selesaikan langkah sebelumnya dulu")+pb_int(3,0)+pb_msg(4,wallet_money())+pb_msg(5,money())+pb_str(7,offer)
                return [("d",_out329),var_broadcast("wa",wallet_money())]
            _is_custom295=False''')
rep('''            if offer.strip().lower()!="pet-pod-starter" and (_one_time_offer_owned(acc,offer,_offer191) or _v295_once_blocked(acc,offer)):''',
'''            if offer.strip().lower()!="pet-pod-starter" and ((not _sbs329 and _one_time_offer_owned(acc,offer,_offer191)) or _v295_once_blocked(acc,offer)):''')

# --- handler SBS persis proto dump ---
rep('''    if name=="SBS":
        if eid==1: return name,pb_int(1,1)+pb_bool(2,False)
        out=pb_int(1,0)
        for raw in f.get(2,[])[:50]:
            if isinstance(raw,(bytes,bytearray)):
                offer=raw.decode(errors="replace")[:128]
                _bought295=offer in [str(x) for x in (current_account().get("sbsPurchased") or [])]
                out+=pb_msg(2,pb_str(1,offer)+pb_bool(2,_bought295)+pb_str(3,time.strftime("%Y-%m-%d") if _bought295 else ""))
        return name,out''',
'''    if name=="SBS":
        _acc329=current_account()
        if eid==1:
            _offer329=f_str(f,2)
            _can329=_sbs_can_purchase329(_acc329,_offer329)
            log_block("sbs-v329","CanPurchase offer=%r grup=%r can=%s dibeli=%d"%(
                _offer329,_SBS_OFFER_GROUP329.get(_offer329),_can329,len(_sbs_purchased329(_acc329))))
            return name,pb_int(1,1)+pb_bool(2,_can329)
        _offers329=[]
        for raw in f.get(2,[])[:500]:
            if isinstance(raw,(bytes,bytearray)):
                _offers329.append(raw.decode(errors="replace")[:128])
        _bought329=_sbs_purchased329(_acc329)
        _at329=dict(_acc329.get("sbsPurchasedAt") or {})
        out=pb_int(1,0)
        for _offer329 in _offers329:
            _is329=_offer329 in _bought329
            out+=pb_msg(2,pb_str(1,_offer329)+pb_bool(2,_is329)+
                        pb_str(3,str(_at329.get(_offer329) or "") if _is329 else ""))
        if _offers329: out+=pb_str(3,_offers329[0])
        log_block("sbs-v329","GetOfferProgress offers=%d dibeli=%d pertama=%r"%(
            len(_offers329),sum(1 for x in _offers329 if x in _bought329),
            _offers329[0] if _offers329 else ""))
        return name,out''')

open(sys.argv[2],"w",encoding="utf-8").write(out)
print("patch v329 OK")
