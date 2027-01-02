import sys
src=open(sys.argv[1],encoding='utf-8').read()
def rep(old,new,n=1):
    global src
    c=src.count(old)
    assert c==n,(c,old[:160])
    src=src.replace(old,new)

rep('SERVER_VERSION=335','SERVER_VERSION=336')

# --- v336: snapshot katalog single-flight + stale-while-refresh ---
# Log 23:12-23:13 WIB: HEAD katalog login kedua tertahan
# 14-35dtk lalu lepas serentak. Snapshot v335 tanpa lock:
# saat kedaluwarsa, semua thread katalog paralel memanggil
# load_state() sendiri-sendiri dan antre di _state_lock;
# timestamp dicatat SEBELUM load, jadi bila load >2dtk
# snapshot langsung kedaluwarsa lagi (thundering herd).
rep('''_CATALOG_STATE335=[0.0,None]
_CATALOG_SIG335={}
def _catalog_state335():
    now=time.time()
    if _CATALOG_STATE335[1] is not None and now-_CATALOG_STATE335[0]<2.0:
        return _CATALOG_STATE335[1]
    st=load_state(); _CATALOG_STATE335[0]=now; _CATALOG_STATE335[1]=st
    return st''','''_CATALOG_STATE335=[0.0,None]
_CATALOG_SIG335={}
_CATALOG_STATE_LOCK336=threading.Lock()
def _catalog_state335():
    # v336 single-flight: satu thread refresh, thread lain
    # memakai snapshot basi (maks ~5dtk) daripada antre
    # parse database.json paralel. Timestamp sesudah load.
    now=time.time()
    if _CATALOG_STATE335[1] is not None and now-_CATALOG_STATE335[0]<5.0:
        return _CATALOG_STATE335[1]
    if not _CATALOG_STATE_LOCK336.acquire(False):
        if _CATALOG_STATE335[1] is not None:
            return _CATALOG_STATE335[1]
        _CATALOG_STATE_LOCK336.acquire()
    try:
        now=time.time()
        if _CATALOG_STATE335[1] is not None and now-_CATALOG_STATE335[0]<5.0:
            return _CATALOG_STATE335[1]
        st=load_state(); _CATALOG_STATE335[1]=st; _CATALOG_STATE335[0]=time.time()
        return st
    finally:
        try: _CATALOG_STATE_LOCK336.release()
        except Exception: pass''')

# --- cache filter/gzip: single-flight per kunci + batas RAM turun ---
rep('''_CATALOG_FILTER_CACHE={}
_CATALOG_INDEXED=set()
_CATALOG_GZIP_CACHE={}''','''_CATALOG_FILTER_CACHE={}
_CATALOG_INDEXED=set()
_CATALOG_GZIP_CACHE={}
_CATALOG_FILTER_INFLIGHT336={}
_CATALOG_GZIP_INFLIGHT336={}''')

rep('''def _catalog_filtered252(payload,md5,acc,store="",rev=None):
    # (payload,md5,hidden,cache_hit); parse gagal -> raise,
    # pemanggil menyajikan payload utuh seperti sebelumnya.
    key=(md5,str((acc or {}).get("userId") or ""),_catalog_owned_sig252(acc,rev))
    with _CATALOG_LOCK:
        ent=_CATALOG_FILTER_CACHE.get(key)
        if ent is not None:
            _CATALOG_FILTER_CACHE.pop(key,None); _CATALOG_FILTER_CACHE[key]=ent
            return ent[0],ent[1],ent[2],True''','''def _catalog_filtered252(payload,md5,acc,store="",rev=None):
    # (payload,md5,hidden,cache_hit); parse gagal -> raise,
    # pemanggil menyajikan payload utuh seperti sebelumnya.
    # v336 single-flight per kunci: HEAD+GET+latest toko sama
    # tidak lagi parse/filter JSON besar bersamaan.
    key=(md5,str((acc or {}).get("userId") or ""),_catalog_owned_sig252(acc,rev))
    while True:
        with _CATALOG_LOCK:
            ent=_CATALOG_FILTER_CACHE.get(key)
            if ent is not None:
                _CATALOG_FILTER_CACHE.pop(key,None); _CATALOG_FILTER_CACHE[key]=ent
                return ent[0],ent[1],ent[2],True
            _ev336=_CATALOG_FILTER_INFLIGHT336.get(key)
            if _ev336 is None:
                _ev336=threading.Event(); _CATALOG_FILTER_INFLIGHT336[key]=_ev336
                break
        _ev336.wait(10)
    try:
        return _catalog_filter_compute336(payload,md5,acc,store,key)
    finally:
        with _CATALOG_LOCK: _CATALOG_FILTER_INFLIGHT336.pop(key,None)
        _ev336.set()
def _catalog_filter_compute336(payload,md5,acc,store,key):''')

rep('while len(_CATALOG_FILTER_CACHE)>160 or sum(len(v[0]) for v in _CATALOG_FILTER_CACHE.values())>64*1024*1024:',
    'while len(_CATALOG_FILTER_CACHE)>96 or sum(len(v[0]) for v in _CATALOG_FILTER_CACHE.values())>32*1024*1024:')

rep('''def _catalog_gzip252(payload,md5):
    with _CATALOG_LOCK:
        ent=_CATALOG_GZIP_CACHE.get(md5)
        if ent is not None:
            _CATALOG_GZIP_CACHE.pop(md5,None); _CATALOG_GZIP_CACHE[md5]=ent
            return ent
    import gzip as _gz
    ent=_gz.compress(payload,6,mtime=0)
    with _CATALOG_LOCK:
        _CATALOG_GZIP_CACHE[md5]=ent
        while len(_CATALOG_GZIP_CACHE)>160 or sum(len(v) for v in _CATALOG_GZIP_CACHE.values())>32*1024*1024:
            _CATALOG_GZIP_CACHE.pop(next(iter(_CATALOG_GZIP_CACHE)))
    return ent''','''def _catalog_gzip252(payload,md5):
    # v336 single-flight per md5: request kembar menunggu
    # hasil kompres yang sama, bukan kompres paralel.
    while True:
        with _CATALOG_LOCK:
            ent=_CATALOG_GZIP_CACHE.get(md5)
            if ent is not None:
                _CATALOG_GZIP_CACHE.pop(md5,None); _CATALOG_GZIP_CACHE[md5]=ent
                return ent
            _ev336=_CATALOG_GZIP_INFLIGHT336.get(md5)
            if _ev336 is None:
                _ev336=threading.Event(); _CATALOG_GZIP_INFLIGHT336[md5]=_ev336
                break
        _ev336.wait(10)
    try:
        import gzip as _gz
        ent=_gz.compress(payload,6,mtime=0)
        with _CATALOG_LOCK:
            _CATALOG_GZIP_CACHE[md5]=ent
            while len(_CATALOG_GZIP_CACHE)>96 or sum(len(v) for v in _CATALOG_GZIP_CACHE.values())>16*1024*1024:
                _CATALOG_GZIP_CACHE.pop(next(iter(_CATALOG_GZIP_CACHE)))
        return ent
    finally:
        with _CATALOG_LOCK: _CATALOG_GZIP_INFLIGHT336.pop(md5,None)
        _ev336.set()''')

# --- cache apply admin toko: LRU, jangan clear semua ---
# Sebelumnya tiap miss menghapus seluruh cache, sehingga
# 18 toko paralel saling mengusir dan parse/serialize ulang.
rep('''    hit=_STORE_APPLY_CACHE283.get(key)
    if hit: return hit''','''    hit=_STORE_APPLY_CACHE283.get(key)
    if hit:
        _STORE_APPLY_CACHE283.pop(key,None); _STORE_APPLY_CACHE283[key]=hit
        return hit''')
rep('''    result=(out,hashlib.md5(out).hexdigest(),changed)
    _STORE_APPLY_CACHE283.clear(); _STORE_APPLY_CACHE283[key]=result
    return result''','''    result=(out,hashlib.md5(out).hexdigest(),changed)
    _STORE_APPLY_CACHE283[key]=result
    while len(_STORE_APPLY_CACHE283)>64:
        _STORE_APPLY_CACHE283.pop(next(iter(_STORE_APPLY_CACHE283)))
    return result''')

# --- HEAD katalog tidak perlu gzip body ---
# Client membandingkan md5-hash header; mengompres body
# 0,1-1MB hanya untuk HEAD membuang CPU saat login.
rep('''                if _status==200 and len(payload)>4096 and "gzip" in (self.headers.get("Accept-Encoding") or "").lower():''',
    '''                if _status==200 and self.command!="HEAD" and len(payload)>4096 and "gzip" in (self.headers.get("Accept-Encoding") or "").lower():''')

open(sys.argv[2],'w',encoding='utf-8').write(src)
print('patch v336 OK')
