#!/usr/bin/env python3
# v288 Freezing Fun paksa keluar loading di AppHost.
# Bukti log AppHost 2027-01-02 05:35-05:39 WIB:
# match_found lobby3, client TIDAK reconnect (tiba via
# init_pos sesi sama), gameplay jalan, shooter quit eid6
# 05:39:12, pending dibersihkan room=world, client EOF
# 114ms kemudian, sesudah itu NOL allocation/login return.
# Akar: PUBLIC_HOST AppHost berupa IP 45.13.237.169.
# Varian huruf v264/v284 tidak mengubah IP, jadi host
# match_found persis host world; IntersectsAny client benar,
# client tidak reconnect dan ServerType tidak beralih ke
# FREEZING_FUN. Saat quit client disconnect untuk return,
# tetapi konteks koneksinya masih original sehingga tidak
# meminta allocation/login ulang dan diam di loading.
# Perbaikan: match_found lobby0/3 memakai MATCH_HOST
# (config matchHost; AppHost apps1.vynzzhost.com, DNS publik
# resolve ke IP yang sama) di f2+f6, berbeda string dari
# allocation world IP. Client reconnect sungguhan ke match,
# ServerType beralih, quit return allocation world IP.
import sys
p=sys.argv[1] if len(sys.argv)>1 else 'main.py'
s=open(p,encoding='utf-8').read()
def rep(old,new,n=1):
    global s
    c=s.count(old); assert c==n,(old[:100],c,n); s=s.replace(old,new)
rep('SERVER_VERSION=287','SERVER_VERSION=288')
assert 'pkxd-server-v287' in s
s=s.replace('pkxd-server-v287','pkxd-server-v288')
rep('PUBLIC_HOST=_cfg("PKXD_PUBLIC_HOST","publicHost","127.0.0.1")',
    'PUBLIC_HOST=_cfg("PKXD_PUBLIC_HOST","publicHost","127.0.0.1")\nMATCH_HOST=_cfg("PKXD_MATCH_HOST","matchHost","")  # v288 host match beda string dari world agar client reconnect+ServerType beralih')
rep('''def _mm_state(lt,time_left_ms,timer):
    return pb_int(1,int(time_left_ms))+pb_int(2,int(timer))+(pb_int(3,int(lt)) if lt else b"")''',
    '''def _mm_state(lt,time_left_ms,timer):
    return pb_int(1,int(time_left_ms))+pb_int(2,int(timer))+(pb_int(3,int(lt)) if lt else b"")
def _mm_match_host():
    # v288: host match WAJIB beda string dari host world.
    # Domain: varian huruf (v264). IP: huruf tidak berubah,
    # jadi pakai MATCH_HOST config; fallback AppHost yang
    # terbukti resolve ke IP publik yang sama. f6 tidak boleh
    # memuat IP world, kalau tidak IntersectsAny kembali benar.
    if MATCH_HOST: return MATCH_HOST
    if any(c.isalpha() for c in PUBLIC_HOST):
        return PUBLIC_HOST.upper() if PUBLIC_HOST!=PUBLIC_HOST.upper() else PUBLIC_HOST.lower()
    if PUBLIC_HOST=="45.13.237.169": return "apps1.vynzzhost.com"
    return PUBLIC_HOST''')
rep('''    _host264=PUBLIC_HOST
    if lt in (0,3):
        _host264=PUBLIC_HOST.upper() if PUBLIC_HOST!=PUBLIC_HOST.upper() else PUBLIC_HOST.lower()''',
    '''    _host264=_mm_match_host() if lt in (0,3) else PUBLIC_HOST  # v288 IP AppHost: domain alias, bukan IP yang sama''')
rep('''    log_block("matchmaking-v259","match_found lobby=%d type=%d match=%s gsid=%s anggota=%d timeLeft=%d"%(lt,_MM_TYPE.get(lt,1),match_id[:8],gsid,len(members),left))''',
    '''    log_block("matchmaking-v288","match_found lobby=%d type=%d match=%s gsid=%s anggota=%d timeLeft=%d host_match=%s host_world=%s reconnect_paksa=%s"%(lt,_MM_TYPE.get(lt,1),match_id[:8],gsid,len(members),left,_host264,PUBLIC_HOST,_host264!=PUBLIC_HOST))''')
open(p,'w',encoding='utf-8').write(s)
print('PATCH_V288_OK')
