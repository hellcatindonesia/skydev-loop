#!/usr/bin/env python3
"""Patch v330 -> v331: offerId beli SBS berbentuk gabungan.

Log live 2027-01-02 16:50 WIB (09:50 UTC): CanPurchase
offer='color_step_by_step_01' can=True, lalu buy
offer='color26_og_step_by_step_w3:color_step_by_step_01'
store='step-by-step-v1' group='color26_og_step_by_step_w3'
revision=1 -> buy-offer-unknown DITOLAK, popup Error: None
(f3 ErrorResponseCode=0). Tidak ada charge/grant/progress.

Client membentuk SKU beli SBS sebagai "<grup>:<offerId>",
sedangkan katalog/indeks/progress memakai offerId polos.
Normalisasi sentral ke offerId polos bila prefix = grup
request atau suffix dikenal SBS/indeks/OFFER_MAP/IAP_MAP;
offer asing tetap asing dan tetap ditolak.
"""
import sys
src=open(sys.argv[1],encoding="utf-8").read(); out=src
def rep(old,new,n=1):
    global out
    assert out.count(old)==n,(old[:120],out.count(old))
    out=out.replace(old,new)
rep("SERVER_VERSION=330","SERVER_VERSION=331")

# helper normalisasi + pakai di known/purchased/can/record
rep('''def _sbs_known329(offer):
    _oid=str(offer or "")
    if _oid in _SBS_OFFER_GROUP329: return True
    _idx=_OFFER_INDEX.get(_oid) or {}
    return "step-by-step" in (_idx.get("stores") or [])''',
'''def _offer_plain331(offer,group=""):
    # v331 SKU beli SBS client = "<grup>:<offerId>" (log
    # 2027-01-02 16:50 WIB color26_og_step_by_step_w3:
    # color_step_by_step_01); katalog/progress polos.
    _oid=str(offer or "")
    if ":" not in _oid: return _oid
    _pre,_suf=_oid.split(":",1)
    if not _suf: return _oid
    if group and _pre==str(group): return _suf
    if (_suf in _SBS_OFFER_GROUP329 or _suf in _OFFER_INDEX
            or _suf in OFFER_MAP or _suf in IAP_MAP):
        return _suf
    return _oid
def _sbs_known329(offer):
    _oid=_offer_plain331(offer)
    if _oid in _SBS_OFFER_GROUP329: return True
    _idx=_OFFER_INDEX.get(_oid) or {}
    return "step-by-step" in (_idx.get("stores") or [])''')

rep('''def _sbs_purchased329(acc):
    _out={str(x) for x in ((acc or {}).get("sbsPurchased") or []) if x}
    for _oid in _purchased_offer_ids(acc):
        if _sbs_known329(_oid): _out.add(_oid)
    return _out''',
'''def _sbs_purchased329(acc):
    _out={_offer_plain331(x) for x in ((acc or {}).get("sbsPurchased") or []) if x}
    for _oid in _purchased_offer_ids(acc):
        if _sbs_known329(_oid): _out.add(_offer_plain331(_oid))
    return _out''')

rep('''def _sbs_can_purchase329(acc,offer):
    _oid=str(offer or "")''',
'''def _sbs_can_purchase329(acc,offer):
    _oid=_offer_plain331(offer)''')

rep('''        if _sbs_known329(offer):
            _sbs=[str(x) for x in (acc.get("sbsPurchased") or [])]
            if str(offer) not in _sbs: _sbs.append(str(offer))
            _upd["sbsPurchased"]=_sbs[-1000:]
            _at=dict(acc.get("sbsPurchasedAt") or {})
            _at.setdefault(str(offer),time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()))''',
'''        if _sbs_known329(offer):
            _plain331=_offer_plain331(offer)
            _sbs=[_offer_plain331(x) for x in (acc.get("sbsPurchased") or [])]
            if _plain331 not in _sbs: _sbs.append(_plain331)
            _upd["sbsPurchased"]=_sbs[-1000:]
            _at=dict(acc.get("sbsPurchasedAt") or {})
            _at.setdefault(_plain331,time.strftime("%Y-%m-%dT%H:%M:%SZ",time.gmtime()))''')

# handler SBS: normalisasi offer masuk (CanPurchase + progress)
rep('''        if eid==1:
            _offer329=f_str(f,2)''',
'''        if eid==1:
            _offer329=_offer_plain331(f_str(f,2))''')
rep('''            if isinstance(raw,(bytes,bytearray)):
                _offers329.append(raw.decode(errors="replace")[:128])''',
'''            if isinstance(raw,(bytes,bytearray)):
                _offers329.append(_offer_plain331(raw.decode(errors="replace")[:128]))''')

# handler buy: normalisasi sebelum validasi konteks/grant
rep('''            offer=f_str(f,2); store=f_str(f,4); group=f_str(f,5)
            log_block("buy-offer","offer=%r store=%r group=%r revision=%d"%(offer,store,group,f_int(f,3)))''',
'''            offer=f_str(f,2); store=f_str(f,4); group=f_str(f,5)
            log_block("buy-offer","offer=%r store=%r group=%r revision=%d"%(offer,store,group,f_int(f,3)))
            _plain331=_offer_plain331(offer,group)
            if _plain331!=offer:
                log_block("sbs-v331","offer gabungan %r dinormalisasi ke %r grup=%r store=%r"%(offer,_plain331,group,store))
                offer=_plain331''')

open(sys.argv[2],"w",encoding="utf-8").write(out)
print("patch v331 OK")
