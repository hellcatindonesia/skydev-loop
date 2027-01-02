#!/usr/bin/env python3
# Patch v301: disk AppHost penuh -> beli paket loading.
# Bukti 2027-01-02 09:11-09:12 WIB: cache atlas
# OSError(28) No space left, database.json.tmp kosong,
# diskFreeBytes=0. Database Admin tidak berubah
# (gems/pets/purchasedOffers sama) = charge/grant pembelian
# yang loading TIDAK masuk, aman beli ulang sesudah fix.
# - Cleanup: rollback lama sisakan 2, zip upload lama dan
#   tmp database dibuang, cache katalog maks 24MB.
# - save_state ENOSPC: cleanup darurat cache->8MB lalu
#   retry sekali; tmp gagal selalu dibersihkan.
# - Simpan cache katalog/gambar ENOSPC memicu cleanup.
import sys
path=sys.argv[1]; src=open(path,encoding="utf-8").read()
if "SERVER_VERSION=301" in src and "_v301_emergency_cleanup" in src:
    print("v301 sudah terpatch"); raise SystemExit(0)
def rep(old,new,count=1):
    global src
    found=src.count(old)
    if found!=count: raise SystemExit("anchor %r ditemukan %d harapan %d"%(old[:120],found,count))
    src=src.replace(old,new,count)

rep("SERVER_VERSION=300","SERVER_VERSION=301")
rep("=== PK XD server v300 BESAR","=== PK XD server v301 BESAR")
rep("_CATALOG_DISK_MAX=96*1024*1024","_CATALOG_DISK_MAX=24*1024*1024  # v301 kuota AppHost penuh di 96MB")

# save_state retry ENOSPC.
rep('''        tmp=STATE_FILE+".tmp%d-%d-%s"%(os.getpid(),threading.get_ident(),os.urandom(4).hex())
        with open(tmp,"wb") as f:
            f.write(raw); f.flush()
            if _p295_fsync_enabled(): os.fsync(f.fileno())''',
'''        tmp=STATE_FILE+".tmp%d-%d-%s"%(os.getpid(),threading.get_ident(),os.urandom(4).hex())
        for _attempt301 in range(2):
            try:
                with open(tmp,"wb") as f:
                    f.write(raw); f.flush()
                    if _p295_fsync_enabled(): os.fsync(f.fileno())
                break
            except OSError as _e301:
                try: os.remove(tmp)
                except Exception: pass
                if getattr(_e301,"errno",None)!=28 or _attempt301:
                    raise
                # Disk penuh jangan membuat beli loading tanpa
                # respons: bebaskan cache/rollback/log lalu ulangi.
                try: _v301_emergency_cleanup()
                except Exception: pass''')
rep('''            except Exception:
                pass  # .bak lama yang valid jangan ditimpa file korup''',
'''            except Exception:
                try: os.remove(bak_tmp)
                except Exception: pass
                pass  # .bak lama yang valid jangan ditimpa file korup''')

# Cleanup diperluas + parameter batas cache darurat.
rep('''def _cleanup_resources(reason="start"):''',
'''def _v301_emergency_cleanup():
    return _cleanup_resources("enospc-v301",cache_max=8*1024*1024)
def _cleanup_resources(reason="start",cache_max=None):''')
rep('''    try:
        for name in os.listdir(BASE):
            p=os.path.join(BASE,name)
            if name.startswith("catalog-cache") and p!=_CATALOG_DIR and os.path.isdir(p): rm_tree(p)
            elif name=="__pycache__" and os.path.isdir(p): rm_tree(p)
            elif name=="deploy-candidate.py": rm_file(p)
    except Exception: pass''',
'''    try:
        _rollbacks301=[]
        for name in os.listdir(BASE):
            p=os.path.join(BASE,name)
            if name.startswith("catalog-cache") and p!=_CATALOG_DIR and os.path.isdir(p): rm_tree(p)
            elif name=="__pycache__" and os.path.isdir(p): rm_tree(p)
            elif name=="deploy-candidate.py": rm_file(p)
            elif name.startswith("server-v") and name.endswith("-rollback.py"): _rollbacks301.append(p)
            elif name.startswith("pkxd-apphost-upload-") and name.endswith(".zip"): rm_file(p)
            elif name.startswith("database.json.tmp") or name.startswith("database.json.bak.tmp"): rm_file(p)
        # Rollback deploy menumpuk 1,7MB per versi dan ikut
        # memenuhi kuota; simpan dua terbaru saja.
        for fp in sorted(_rollbacks301,key=lambda x:os.path.getmtime(x))[:-2]: rm_file(fp)
    except Exception: pass''')
rep('''    # cache disk aktif <=96MB, buang tertua (mtime) dulu.''',
'''    # v301 cache disk aktif <=24MB (darurat 8MB), tertua dulu.''')
rep('''        total=sum(x[1] for x in entries)
        for _mt,size,fp in sorted(entries):
            if total<=_CATALOG_DISK_MAX: break''',
'''        total=sum(x[1] for x in entries)
        _limit301=_CATALOG_DISK_MAX if cache_max is None else int(cache_max)
        for _mt,size,fp in sorted(entries):
            if total<=_limit301: break''')

# Cache save ENOSPC memicu cleanup darurat.
rep('''    except Exception as e:
        log_block("katalog-v187","simpan cache disk %s GAGAL %r"%(path_only,e))''',
'''    except Exception as e:
        log_block("katalog-v187","simpan cache disk %s GAGAL %r"%(path_only,e))
        if getattr(e,"errno",None)==28:
            try: _v301_emergency_cleanup()
            except Exception: pass''')
rep('''        except Exception as e:
            log_block("gambar-v190","simpan cache %s GAGAL %r"%(path_only,e))''',
'''        except Exception as e:
            log_block("gambar-v190","simpan cache %s GAGAL %r"%(path_only,e))
            if getattr(e,"errno",None)==28:
                try: _v301_emergency_cleanup()
                except Exception: pass''')

open(path,"w",encoding="utf-8").write(src)
print("patch v301 OK")
