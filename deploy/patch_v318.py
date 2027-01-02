import sys
src = open(sys.argv[1]).read()
assert "SERVER_VERSION=317" in src
src = src.replace("SERVER_VERSION=317", "SERVER_VERSION=318", 1)

def rep(old, new, n=1):
    global src
    assert src.count(old) == n, (src.count(old), old[:160])
    src = src.replace(old, new, n)

# --- v318 Builder My Activities offline + thumbnail kosong ---
# Akar terbukti log live 2027-01-02 13:29-13:31 WIB:
# paket client domain v5 basis metadata/thumbnail adalah
# "http://game.indoplay.my.id:15525/v1" TANPA slash akhir
# (paket UGC v4 ".../v1/" dengan slash), sehingga client
# meminta /v1activities/searchByUser, /v1activity-listing/main
# dan POST /v1thumbnails/<id> (tanpa slash sesudah v1).
# Route v302-v317 hanya mengenal /v1/activities dst, jadi
# semua request itu jatuh ke handler generik {} (content-
# length 2) / placeholder PNG 67 byte: metadata published
# tidak pernah sampai (My Activities hanya menampilkan cell
# draft offline, toggle tidak bisa diklik), listing unggulan
# kosong, dan upload thumbnail draft baru gagal diam-diam.
# Draft baru Bartes id 36680857 nama TESTING juga ditolak
# publish karena nama sama dengan published 65f8a35b yang
# Active (error 12), tanpa log.
# Fix server-side (tanpa update APK): normalisasi path
# /v1<resource> -> /v1/<resource> untuk activities,
# activity-listing, thumbnails, drafts, publications di
# route metadata dan handler thumbnail; log ugc-v318 saat
# normalisasi terjadi dan saat publish ditolak.

rep('''def _ugc302_route(path,req,method,bearer,body):
    _p=path''',
    '''def _ugc318_norm_path(path):
    # v318 client domain v5 basis ".../v1" tanpa slash akhir:
    # /v1activities/... -> /v1/activities/... (juga /api/v1x).
    _p=str(path or "")
    _m=re.match(r"^(/api)?/v1(activities|activity-listing|thumbnails|drafts|publications)(/.*)?$",_p)
    if _m:
        _new=(_m.group(1) or "")+"/v1/"+_m.group(2)+(_m.group(3) or "")
        log_block("ugc-v318","path dinormalisasi %s -> %s"%(_p,_new))
        return _new
    return _p

def _ugc302_route(path,req,method,bearer,body):
    _p=_ugc318_norm_path(path)''')

rep('''def _ugc302_thumb_handle(handler,path_only,body):''',
    '''def _ugc302_thumb_handle(handler,path_only,body):
    path_only=_ugc318_norm_path(path_only)''')

# Publish ditolak jangan diam: log alasan (nama duplikat dll).
rep('''                    return _ugc302_err(_resp,12)''',
    '''                    log_block("ugc-v318","publish DITOLAK nama duplikat id=%s nama=%r milik=%s"%(
                        _aid[:8],_rec.get("name"),str(_other.get("id"))[:8]))
                    return _ugc302_err(_resp,12)''')

open(sys.argv[2], "w").write(src)
print("patch v318 OK")
