#!/usr/bin/env python3
# v287 performa AppHost + window hadiah pembelian.
# Bukti log 2027-01-01 22:51 WIB: buy xmas26_major_bundle_w3
# request 15:51:41.076 UTC, grant selesai 15:51:43.603
# (2,527 dtk) bersamaan HEAD atlas antre 6,463 dtk pada
# semaphore fetch gambar 4. Response d terlambat, window
# hadiah tidak muncul di HP walau grant masuk database.
# Perbaikan: fetch gambar 16 bersamaan (AppHost 2GB/200%),
# database compact tanpa fsync tiap tulis (atomic replace
# tetap, sinkron Supabase tetap), log diag HTTP sukses
# katalog/atlas dibuang, log gambar hanya lambat/gagal.
import sys
p=sys.argv[1] if len(sys.argv)>1 else 'main.py'
s=open(p,encoding='utf-8').read()
def rep(old,new,n=1):
    global s
    c=s.count(old); assert c==n,(old[:80],c,n); s=s.replace(old,new)
rep('SERVER_VERSION=286','SERVER_VERSION=287')
s=s.replace('pkxd-server-v286','pkxd-server-v287')
rep('with open(tmp,"w",encoding="utf-8") as f: json.dump(st,f,indent=2); f.flush(); os.fsync(f.fileno())',
    'with open(tmp,"w",encoding="utf-8") as f: json.dump(st,f,separators=(",",":")); f.flush()  # v287 compact+tanpa fsync: atomic replace tetap, fsync tiap update_account membuat buy 2,5dtk di disk AppHost')
rep('_IMAGE_FETCH_SEM=threading.Semaphore(4)','_IMAGE_FETCH_SEM=threading.Semaphore(16)  # v287 AppHost: HEAD atlas antre 6,463dtk pada sem=4 saat login+beli')
rep('if kind=="http" and not any(k in text for k in ("sprite-atlas","product-store","store-trees","uploadImage","/api/v1/","status=4","status=5","err=")):',
    'if kind=="http" and not any(k in text for k in ("uploadImage","/api/v1/","status=4","status=5","err=")):  # v287 diag sukses katalog/atlas dibuang, log lock/file tiap request memperlambat sesi')
rep('log_block("gambar-v244","req %s %s -> %d len=%d %.2fdtk if_none_match=%s"%(self.command,path_only,_status,len(payload),time.time()-_t0,bool(self.headers.get("If-None-Match"))))',
    '_dur287=time.time()-_t0\n            if _status!=200 or _dur287>0.5: log_block("gambar-v287","req %s %s -> %d len=%d %.2fdtk"%(self.command,path_only,_status,len(payload),_dur287))')
open(p,'w',encoding='utf-8').write(s)
print('PATCH_V287_OK')
