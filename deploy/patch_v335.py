import sys
src=open(sys.argv[1],encoding='utf-8').read()
def rep(old,new,n=1):
    global src
    c=src.count(old)
    assert c==n,(c,old[:120])
    src=src.replace(old,new)
rep('SERVER_VERSION=334','SERVER_VERSION=335')
# --- snapshot state katalog + cache tanda kepemilikan (v335) ---
rep('''_CATALOG_FILTER_CACHE={}
_CATALOG_INDEXED=set()
_CATALOG_GZIP_CACHE={}
def _catalog_owned_sig252(acc):''','''_CATALOG_FILTER_CACHE={}
_CATALOG_INDEXED=set()
_CATALOG_GZIP_CACHE={}
# v335 LOGIN LAMBAT (Bartes 2027-01-02 23:05): log live 22:35
# 1.325 blok log semenit; HEAD katalog 18 toko paralel terukur
# 1,4-2,6dtk per toko dari luar. Tiap request katalog memanggil
# load_state() 3-4x (parse database.json ~409KB di bawah
# _state_lock, antre antar-thread) + 2-3 log_block file.
# Snapshot state 2dtk untuk jalur katalog baca-saja; mutasi
# akun/panel tetap load_state+save_state seperti semula,
# snapshot paling basi 2dtk untuk filter katalog.
_CATALOG_STATE335=[0.0,None]
_CATALOG_SIG335={}
def _catalog_state335():
    now=time.time()
    if _CATALOG_STATE335[1] is not None and now-_CATALOG_STATE335[0]<2.0:
        return _CATALOG_STATE335[1]
    st=load_state(); _CATALOG_STATE335[0]=now; _CATALOG_STATE335[1]=st
    return st
def _catalog_owned_sig252(acc,rev=None):
    _uid335=str((acc or {}).get("userId") or "")
    if rev is not None and _uid335:
        _hit335=_CATALOG_SIG335.get(_uid335)
        if _hit335 is not None and _hit335[0]==rev: return _hit335[1]''')
rep('''        return hashlib.sha256(raw.encode()).hexdigest()[:16]
    except Exception:
        return "?"''','''        _sig335=hashlib.sha256(raw.encode()).hexdigest()[:16]
        if rev is not None and _uid335:
            _CATALOG_SIG335[_uid335]=(rev,_sig335)
            while len(_CATALOG_SIG335)>64: _CATALOG_SIG335.pop(next(iter(_CATALOG_SIG335)))
        return _sig335
    except Exception:
        return "?"''')
rep('def _catalog_filtered252(payload,md5,acc,store=""):',
    'def _catalog_filtered252(payload,md5,acc,store="",rev=None):')
rep('key=(md5,str((acc or {}).get("userId") or ""),_catalog_owned_sig252(acc))',
    'key=(md5,str((acc or {}).get("userId") or ""),_catalog_owned_sig252(acc,rev))')
rep('while len(_CATALOG_FILTER_CACHE)>48 or sum(len(v[0]) for v in _CATALOG_FILTER_CACHE.values())>24*1024*1024:',
    'while len(_CATALOG_FILTER_CACHE)>160 or sum(len(v[0]) for v in _CATALOG_FILTER_CACHE.values())>64*1024*1024:')
rep('while len(_CATALOG_GZIP_CACHE)>48 or sum(len(v) for v in _CATALOG_GZIP_CACHE.values())>12*1024*1024:',
    'while len(_CATALOG_GZIP_CACHE)>160 or sum(len(v) for v in _CATALOG_GZIP_CACHE.values())>32*1024*1024:')
# --- _catalog_account dari snapshot, tanpa parse berulang ---
rep('''        if auth.lower().startswith("bearer "):
            tok=auth[7:].strip(); uid=_jwt_uid(tok)
            acc=account_by_uid(uid) if uid else account_by_token(tok)
            if acc: return acc,"authorization"''','''        _st335=_catalog_state335(); _accs335=_st335.get("accounts") or {}
        if auth.lower().startswith("bearer "):
            tok=auth[7:].strip(); uid=_jwt_uid(tok)
            if not uid: uid=((_st335.get("indexes") or {}).get("byToken") or {}).get(tok)
            acc=_accs335.get(uid) if uid else None
            if acc: return acc,"authorization"''')
rep('''                _ci=(load_state().get("catalogIdentity") or {}).get(ip)''',
    '''                _ci=(_catalog_state335().get("catalogIdentity") or {}).get(ip)''')
rep('''            if uid and time.time()-ts<6*3600:
                acc=account_by_uid(uid)
                if acc: return acc,"ip-auth"''','''            if uid and time.time()-ts<6*3600:
                acc=(_catalog_state335().get("accounts") or {}).get(uid)
                if acc: return acc,"ip-auth"''')
rep('''        if len(uids)==1:
            acc=account_by_uid(next(iter(uids)))
            if acc: return acc,"sesi-tunggal"''','''        if len(uids)==1:
            acc=(_catalog_state335().get("accounts") or {}).get(next(iter(uids)))
            if acc: return acc,"sesi-tunggal"''')
# --- suntik paket + admin toko dari snapshot yang sama ---
rep('def _inject_custom_packages282(payload,path_only):',
    'def _inject_custom_packages282(payload,path_only,st=None):')
rep('pkgs=[x for x in _custom_packages282() if x.get("active") and x.get("storeId")==store]',
    'pkgs=[x for x in _custom_packages282(st) if x.get("active") and x.get("storeId")==store]')
rep('def _apply_store_admin283(payload,path_only):',
    'def _apply_store_admin283(payload,path_only,st=None):')
rep('store_id=m.group(1); st=load_state(); admin=_store_admin283(st)',
    'store_id=m.group(1); st=st if isinstance(st,dict) else _catalog_state335(); admin=_store_admin283(st)')
rep('''                    _md5_sblm282=_md5
                    payload,_md5,_npkg282=_inject_custom_packages282(payload,path_only)
                    payload,_md5,_nstore283=_apply_store_admin283(payload,path_only)''','''                    _md5_sblm282=_md5; _st335=_catalog_state335()
                    payload,_md5,_npkg282=_inject_custom_packages282(payload,path_only,_st335)
                    payload,_md5,_nstore283=_apply_store_admin283(payload,path_only,_st335)''')
rep('payload,_md5,_hidden191,_hit252=_catalog_filtered252(payload,_md5,_acc191,_store295)',
    'payload,_md5,_hidden191,_hit252=_catalog_filtered252(payload,_md5,_acc191,_store295,_catalog_state335().get("_rev295"))')
# --- log spam login dikurangi (mode ringkas) ---
rep('''                        log_block("katalog-v252","req %s %s akun=%s sumber=%s one_time_disembunyikan=%d filter_cache=%s"%(self.command,path_only,str(_acc191.get("userId") or "")[:8],_src191,_hidden191,"hit" if _hit252 else "miss"))''',
    '''                        if not _hit252: log_block("katalog-v252","req %s %s akun=%s sumber=%s one_time_disembunyikan=%d filter_cache=miss"%(self.command,path_only,str(_acc191.get("userId") or "")[:8],_src191,_hidden191))''')
rep('''            log_block("katalog-v187","req %s %s -> %d len=%d sig=%s %.2fdtk"%(self.command,path_only,_status,len(payload),"x-amz-meta-av-signature-rsa-sha256" in _uhdr,time.time()-_t0))''',
    '''            if _status!=200 or time.time()-_t0>0.5: log_block("katalog-v187","req %s %s -> %d len=%d sig=%s %.2fdtk"%(self.command,path_only,_status,len(payload),"x-amz-meta-av-signature-rsa-sha256" in _uhdr,time.time()-_t0))''')
rep('''                    log_block("katalog-v252","gzip %s %s %d->%d byte"%(self.command,path_only,_len_asli252,len(payload)))''',
    '''                    if LOG_MODE=="penuh": log_block("katalog-v252","gzip %s %s %d->%d byte"%(self.command,path_only,_len_asli252,len(payload)))''')
rep('''                if any(k in _raw for k in _D188_MUSTHAVE_HTTP):''',
    '''                if any(k in _raw for k in _D188_MUSTHAVE_HTTP) and not (self._d188_status==200 and ("/product-store/" in _raw or "/sprite-atlas/" in _raw)):''')
rep('''        log_block("pet-data-v51",''',
    '''        if LOG_MODE=="penuh": log_block("pet-data-v51",''')
# --- prewarm gambar jangan berebut CPU dengan login pertama ---
rep('''        # yang sudah di cache disk kembali seketika, jadi
        # prewarm sesudah deploy pertama murah.
        time.sleep(3)''','''        # yang sudah di cache disk kembali seketika, jadi
        # prewarm sesudah deploy pertama murah. v335 tunda 45dtk:
        # login pertama sesudah restart tidak berebut CPU/atlas.
        time.sleep(45)''')
open(sys.argv[2],'w',encoding='utf-8').write(src)
print('patch v335 OK')
