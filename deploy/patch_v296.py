#!/usr/bin/env python3
# Patch v296: client BuyOffer mengirim StoreId katalog + variant
# ("furniture-v1"), sedangkan katalog/indeks/panel memakai storeId
# dasar ("furniture", variant="v1"). v295 membandingkan mentah
# sehingga care_bears_major_bundle ditolak sebelum charge/grant.
import sys

path = sys.argv[1]
src = open(path, encoding="utf-8").read()
if "SERVER_VERSION=296" in src and "_store_key296" in src:
    print("v296 sudah terpatch")
    raise SystemExit(0)

def rep(old, new, count=1):
    global src
    found = src.count(old)
    if found != count:
        raise SystemExit("anchor %r ditemukan %d, harapan %d" % (old[:100], found, count))
    src = src.replace(old, new, count)

rep("SERVER_VERSION=295", "SERVER_VERSION=296")

# Kanonikalisasi store + konteks tuple persis di indeks.
rep('''_CATALOG_IDENTITY={}
def _offer_tags(offer):''',
'''_CATALOG_IDENTITY={}
# v296: payload katalog storeId="furniture" variant="v1"; client
# BuyOffer mengirim StoreId="furniture-v1" (log Care Bears
# 2027-01-02 08:30 WIB). Indeks/panel/override memakai ID dasar,
# jadi semua perbandingan store wajib lewat kanonik ini. Hanya
# suffix variant katalog yang dikenal yang dilepas; ID asing tetap
# asing dan tetap ditolak validasi konteks.
_CATALOG_STORE_BASES296={"currencies","bundles","customizations",
 "daily-deals","featured","furniture","pets","vehicles","loot-boxes",
 "step-by-step","wandering-vendor","xd-plus-store","pet-shop",
 "pass-xmas-2026","daily-calendar-xmas-2026","house-packs","houses",
 "xmas_2026_progressive_store","quest-daily","quest-weekly",
 "quest-christmas","social-network","services"}
def _store_key296(store):
    _s=str(store or "").strip()
    if _s.endswith("-v1") and _s[:-3] in _CATALOG_STORE_BASES296:
        return _s[:-3]
    return _s
def _offer_tags(offer):''')

rep('''        _old=_OFFER_INDEX.get(oid) or {}
        _stores=set(_old.get("stores") or [])
        _groups=set(_old.get("groups") or [])
        _revs=set(_old.get("revisions") or [])
        if store: _stores.add(str(store))
        if group: _groups.add(str(group))
        _rev=int(offer.get("offerRevision",offer.get("revision",0)) or 0)
        if _rev: _revs.add(_rev)''',
'''        _old=_OFFER_INDEX.get(oid) or {}
        _stores={_store_key296(x) for x in (_old.get("stores") or [])}
        _groups=set(_old.get("groups") or [])
        _revs=set(_old.get("revisions") or [])
        _contexts=[list(x) for x in (_old.get("contexts") or [])
                   if isinstance(x,(list,tuple)) and len(x)==3]
        store=_store_key296(store); group=str(group or "")
        if store: _stores.add(store)
        if group: _groups.add(group)
        _rev=int(offer.get("offerRevision",offer.get("revision",0)) or 0)
        if _rev: _revs.add(_rev)
        if store or group or _rev:
            _ctx=[store,group,_rev]
            if _ctx not in _contexts: _contexts.append(_ctx)''')

rep('''            "stores":sorted(_stores),"groups":sorted(_groups),
            "revisions":sorted(_revs),''',
'''            "stores":sorted(_stores),"groups":sorted(_groups),
            "revisions":sorted(_revs),"contexts":_contexts[-64:],''')

rep('''    # v295 catat juga store/group/revision untuk validasi beli.
    def walk(x,group=""):''',
'''    # v295 catat juga store/group/revision untuk validasi beli.
    # v296 store dasar dari payload dipakai bila pemanggil tidak
    # memberi store (transform/prewarm), bukan dibiarkan kosong.
    if not store and isinstance(obj,dict):
        store=str(obj.get("storeId") or "")
    store=_store_key296(store)
    def walk(x,group=""):''')

# Validasi konteks: kanonik client + paket custom + indeks lama.
rep('''    _oid=str(offer or ""); _store=str(store or ""); _group=str(group or "")''',
'''    _oid=str(offer or ""); _store=_store_key296(store); _group=str(group or "")''')
rep('''        if _store and _store!=str(_pkg.get("storeId") or ""):''',
'''        if _store and _store!=_store_key296(_pkg.get("storeId")):''')
rep('''        _stores=_idx.get("stores") or []
        if _stores and _store and _store not in _stores:''',
'''        _stores={_store_key296(x) for x in (_idx.get("stores") or [])}
        if _stores and _store and _store not in _stores:''')

# State/override panel: kunci kanonik, fallback kunci -v1 lama.
rep('''def _store_state283(store_id,st=None):
    return dict(_store_admin283(st)["stores"].get(str(store_id)) or {})''',
'''def _store_state283(store_id,st=None):
    _stores=_store_admin283(st)["stores"]
    return dict(_stores.get(_store_key296(store_id)) or
                _stores.get(str(store_id or "")) or {})''')
rep('''def _offer_key283(store_id,offer_id):
    return str(store_id)+"|"+str(offer_id)''',
'''def _offer_key283(store_id,offer_id):
    return _store_key296(store_id)+"|"+str(offer_id)''')
rep('''    admin=_store_admin283(st)
    return dict(admin["offers"].get(_offer_key283(store_id,offer_id)) or {})''',
'''    admin=_store_admin283(st)
    return dict(admin["offers"].get(_offer_key283(store_id,offer_id)) or
                admin["offers"].get(str(store_id or "")+"|"+str(offer_id)) or {})''')
rep('''def _group_override283(store_id,group_id,st=None):
    return dict(_store_admin283(st)["groups"].get(_offer_key283(store_id,group_id)) or {})''',
'''def _group_override283(store_id,group_id,st=None):
    _groups=_store_admin283(st)["groups"]
    return dict(_groups.get(_offer_key283(store_id,group_id)) or
                _groups.get(str(store_id or "")+"|"+str(group_id)) or {})''')
rep('''    store_id=str(store_id or ""); offer=str(offer or "")
    ov=_offer_override283(store_id,offer)''',
'''    store_id=_store_key296(store_id); offer=str(offer or "")
    ov=_offer_override283(store_id,offer)''')

# Indeks katalog sekali per (md5, store): payload sama di dua toko
# tidak lagi membuat toko kedua tidak terindeks konteksnya.
rep('''def _catalog_index_once252(payload,md5,store=""):
    with _CATALOG_LOCK:
        if md5 in _CATALOG_INDEXED: return True
    try:
        _index_catalog_obj(json.loads(payload.decode("utf-8")),store)
    except Exception:
        return False
    with _CATALOG_LOCK:
        _CATALOG_INDEXED.add(md5)
        while len(_CATALOG_INDEXED)>64: _CATALOG_INDEXED.pop()
    return True''',
'''def _catalog_index_once252(payload,md5,store=""):
    _key296=(md5,_store_key296(store))
    with _CATALOG_LOCK:
        if _key296 in _CATALOG_INDEXED: return True
    try:
        _index_catalog_obj(json.loads(payload.decode("utf-8")),store)
    except Exception:
        return False
    with _CATALOG_LOCK:
        _CATALOG_INDEXED.add(_key296)
        while len(_CATALOG_INDEXED)>128: _CATALOG_INDEXED.pop()
    return True''')
rep('''    obj=json.loads(payload.decode("utf-8"))
    with _CATALOG_LOCK:
        _sudah_indeks=md5 in _CATALOG_INDEXED
    if not _sudah_indeks:
        _index_catalog_obj(obj,store)
        with _CATALOG_LOCK:
            _CATALOG_INDEXED.add(md5)
            while len(_CATALOG_INDEXED)>64: _CATALOG_INDEXED.pop()''',
'''    obj=json.loads(payload.decode("utf-8"))
    _key296=(md5,_store_key296(store or (obj.get("storeId") if isinstance(obj,dict) else "")))
    with _CATALOG_LOCK:
        _sudah_indeks=_key296 in _CATALOG_INDEXED
    if not _sudah_indeks:
        _index_catalog_obj(obj,store)
        with _CATALOG_LOCK:
            _CATALOG_INDEXED.add(_key296)
            while len(_CATALOG_INDEXED)>128: _CATALOG_INDEXED.pop()''')

# Log penolakan menyebut store mentah -> kanonik agar audit jelas.
rep('''            _ctx_err295=_v295_offer_context_error(acc,offer,store,group,f_int(f,3))
            if _ctx_err295:
                log_block("buy-v295","offer=%r store=%r group=%r rev=%d DITOLAK %s"%(offer,store,group,f_int(f,3),_ctx_err295))''',
'''            _ctx_err295=_v295_offer_context_error(acc,offer,store,group,f_int(f,3))
            if _ctx_err295:
                log_block("buy-v296","offer=%r store=%r->%r group=%r rev=%d DITOLAK %s"%(offer,store,_store_key296(store),group,f_int(f,3),_ctx_err295))''')

open(path, "w", encoding="utf-8").write(src)
print("patch v296 OK")
