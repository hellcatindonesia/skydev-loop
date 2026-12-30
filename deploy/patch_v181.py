#!/usr/bin/env python3
"""Patch v180 -> v181: katalog lokal tanpa Play Store.

Akar klik Rp8.500 lari ke Play Store: client memilih jalur beli
dari price.kind di JSON katalog host asli. IN_APP_PURCHASE +
skuData = lembar bayar Play; HARD_CURRENCY = RoomEvent buy ke
server. v180 hanya mengubah handler server, katalog yang dibaca
client masih asli, jadi klik tidak pernah sampai server.

v181: metadata mengarahkan game-store-data(-v2) ke VPS; server
mengambil JSON asli, mengubah semua price IN_APP_PURCHASE dan
SUBSCRIPTION (termasuk previousOffer) menjadi HARD_CURRENCY
sebesar harga gems v180 (admin tetap gratis di server), lalu
menyajikannya dengan x-amz-meta-md5-hash baru supaya cache .sf
client segar tanpa hapus data. publicationId dinaikkan agar
client menganggap publikasi baru.
"""
import sys
path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
s = open(path, encoding="utf-8").read()
def rep(old, new, wajib=1):
    global s
    n = s.count(old); assert n == wajib, "pola %r ketemu %d wajib %d" % (old[:80], n, wajib)
    s = s.replace(old, new)
rep("SERVER_VERSION=180", "SERVER_VERSION=181")
s = s.replace('"server":"pkxd-server-v180"', '"server":"pkxd-server-v181"')
s = s.replace('"server=pkxd-server-v180"', '"server=pkxd-server-v181"')
rep("=== PK XD server v180 BESAR", "=== PK XD server v181 BESAR")
rep("import os, re, sys, random, socket, struct, threading, time, json, uuid, hashlib, base64, hmac, secrets, traceback, collections, zlib",
    "import os, re, sys, random, socket, struct, threading, time, json, uuid, hashlib, base64, hmac, secrets, traceback, collections, zlib, urllib.request, urllib.error")

# Helper katalog lokal sesudah v180_buy_iap (sebelum komentar v103).
rep("\n# v103 AKSESORIS PET:", '''
# v181 KATALOG LOKAL TANPA PLAY STORE (Bartes 2026-12-30):
# client memilih jalur beli dari price.kind JSON katalog.
# IN_APP_PURCHASE+skuData -> lembar bayar Play Store, klik tidak
# pernah sampai server (mega_starter_pack_v2 Rp8.500). Metadata
# v181 mengarahkan game-store-data(-v2).aftvrsys.com ke VPS ini;
# server mengambil JSON asli, mengubah price IAP/SUBSCRIPTION
# menjadi HARD_CURRENCY gems persis harga v180 (admin gratis di
# handler beli), menyajikan dengan md5-hash baru + publicationId
# naik supaya cache .sf client segar TANPA hapus data.
_CATALOG_CACHE={}  # path -> (epoch,payload_bytes,md5hex,status)
_CATALOG_LOCK=threading.Lock()
_CATALOG_TTL=300
def _catalog_transform(obj):
    n=[0]
    def walk(x):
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
            for v in x.values(): walk(v)
        elif isinstance(x,list):
            for v in x: walk(v)
    walk(obj)
    if isinstance(obj,dict) and isinstance(obj.get("publicationId"),int):
        obj["publicationId"]=obj["publicationId"]+1000000
    return n[0]
def catalog_local(path_only):
    """(status,payload,md5) katalog transformasi, cache 5 menit."""
    now=time.time()
    with _CATALOG_LOCK:
        hit=_CATALOG_CACHE.get(path_only)
        if hit and now-hit[0]<_CATALOG_TTL:
            return hit[3],hit[1],hit[2]
    payload=None; status=502
    for host in ("https://game-store-data.aftvrsys.com","https://game-store-data-v2.aftvrsys.com"):
        # curl dulu (urllib chunked kadang IncompleteRead), fallback urllib.
        try:
            import subprocess as _sp
            _r=_sp.run(["curl","-sS","--max-time","20","-w","\\n%{http_code}",host+path_only],
                       capture_output=True,timeout=25)
            _body,_,_code=_r.stdout.rpartition(b"\\n")
            status=int(_code or 0)
            if status==200 and _body: payload=_body; break
            payload=None
            if status in (403,404): continue
        except Exception as e:
            log_block("katalog-v181","curl %s%s GAGAL %r"%(host,path_only,e)); payload=None
        for _try in range(3):
            try:
                req=urllib.request.Request(host+path_only,headers={"User-Agent":"pkxd-server-v181","Accept-Encoding":"identity"})
                with urllib.request.urlopen(req,timeout=15) as r:
                    payload=r.read(); status=int(r.status)
                if status==200 and payload: break
            except urllib.error.HTTPError as e:
                status=int(e.code); payload=None; break
            except Exception as e:
                log_block("katalog-v181","ambil %s%s GAGAL %r"%(host,path_only,e)); payload=None
        if payload: break
    if not payload:
        with _CATALOG_LOCK:
            hit=_CATALOG_CACHE.get(path_only)
        if hit: return hit[3],hit[1],hit[2]  # cache basi lebih baik dari kosong
        return (status if status in (403,404) else 502),b'{"ok":false,"error":"katalog asli tidak terjangkau"}',""
    diubah=0
    try:
        obj=json.loads(payload.decode("utf-8"))
        diubah=_catalog_transform(obj)
        payload=json.dumps(obj,ensure_ascii=False,separators=(",",":")).encode()
    except Exception as e:
        log_block("katalog-v181","transform %s GAGAL %r sajikan asli"%(path_only,e))
    md5=hashlib.md5(payload).hexdigest()
    with _CATALOG_LOCK:
        _CATALOG_CACHE[path_only]=(now,payload,md5,200)
    log_block("katalog-v181","%s -> 200 len=%d price_iap_diubah=%d md5=%s"%(path_only,len(payload),diubah,md5[:12]))
    return 200,payload,md5

# v103 AKSESORIS PET:''')

# Cabang HTTP sebelum ANOMALI-THUMB (kata catalog di path).
rep('''        _lp=path_only.lower()
        if any(k in _lp for k in ("thumb","catalog",".bundle",".png",".jpg",".jpeg")):''',
'''        if path_only.startswith("/product-store/") or path_only.endswith("compatibility_version.json"):
            # v181 katalog toko lokal: price IAP sudah jadi gems,
            # klik beli masuk RoomEvent buy server, bukan Play Store.
            _status,payload,_md5=catalog_local(path_only)
            try:
                self.send_response(_status); self.send_header("Content-Type","application/json")
                if _md5:
                    self.send_header("x-amz-meta-md5-hash",_md5)
                    self.send_header("ETag",'"%s"'%_md5)
                self.send_header("Cache-Control","no-cache")
                self.send_header("Content-Length",str(len(payload))); self.end_headers()
                if self.command!="HEAD": self.wfile.write(payload)
            except Exception as e: print("katalog v181 error:",e,flush=True)
            return
        _lp=path_only.lower()
        if any(k in _lp for k in ("thumb","catalog",".bundle",".png",".jpg",".jpeg")):''')

open(path, "w", encoding="utf-8").write(s)
print("patch v181 ok", len(s.encode()))
