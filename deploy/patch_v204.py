#!/usr/bin/env python3
"""Patch v203 -> v204: koreksi slot terbukti + editing h + dest.

Log pagi 31-12 + bedah capture: pasangan petak terbukti
berdekatan hanya 25/24 (v117-v201); 24/23 jauh (verdict
Bartes), 0/1 v203 belum terbukti. Kembalikan slot menurun
25/24, clamp 25. Visit log 05:29:09 layout type2756
len56 walls1 rooms3 ext0 int0 = template starter dilabeli
ulang, tersangka interior; log peringatan layout kosong
non-starter agar tes berikutnya terukur. Var h editing
dari house.editing + broadcast eid2. Allocation dest hanya
destinationUserId, bukan userId sendiri.
"""
import sys, re as _re
path=sys.argv[1] if len(sys.argv)>1 else "main.py"
s=open(path,encoding="utf-8").read()
def rep(old,new,wajib=1):
    global s
    n=s.count(old); assert n==wajib,"pola %r ketemu %d wajib %d"%(old[:100],n,wajib)
    s=s.replace(old,new)
rep("SERVER_VERSION=203","SERVER_VERSION=204")
s=s.replace("pkxd-server-v203","pkxd-server-v204")
s=_re.sub(r"PK XD server v\d+ BESAR","PK XD server v204 BESAR",s,count=1)
# slot kembali 25/24 terbukti berdekatan
rep('        if sess is None: return 0  # v203 fallback slot awal',
    '        if sess is None: return 25  # v204 fallback slot terbukti')
rep('''            slot=0
            while slot in used and slot<24: slot+=1''',
    '''            slot=25
            while slot in used and slot>0: slot-=1''')
rep('''            return max(0,min(24,int(sess["slot"])))  # v202 clamp
    return 0  # v203 fallback slot awal, bukan 24''',
    '''            return max(0,min(25,int(sess["slot"])))  # v204 clamp 25
    return 25  # v204 fallback''')
s=s.replace('max(0,min(24,int(slot if slot is not None else house.get("slot",0) or 0)))',
            'max(0,min(25,int(slot if slot is not None else house.get("slot",0) or 0)))')
rep('            for _cand in range(0,25):  # v203 slot bebas terendah',
    '            for _cand in range(25,-1,-1):  # v204 slot bebas dari 25')
rep('            return 0\n        def _owner_acc(owner):',
    '            return 25\n        def _owner_acc(owner):')
s=s.replace('return max(0,min(24,int(_s["slot"])))  # v202',
            'return max(0,min(25,int(_s["slot"])))  # v204')
s=s.replace('return max(0,min(24,int(house.get("slot",0) or 0)))',
            'return max(0,min(25,int(house.get("slot",0) or 0)))')
# var h editing asli
rep('"e":False,"g":False,"h":False,',
    '"e":False,"g":False,"h":bool(house.get("editing",False)),  # v204 h editing asli')
rep('''    return [var_broadcast("s",_hd),var_broadcast("i",("byte",session_slot())),  # v117 own i=slot global sesi ini; relay i ke pemain lain = slot global pengirim
            var_broadcast("ht",max(0,int(house.get("template",0) or 0)))]  # v165 ht sama bulk/spawn (template -1 -> 0)''',
    '''    return [var_broadcast("s",_hd),var_broadcast("i",("byte",session_slot())),  # v117 own i=slot global sesi ini; relay i ke pemain lain = slot global pengirim
            var_broadcast("h",bool(house.get("editing",False))),  # v204 pengunjung tahu pemilik edit
            var_broadcast("ht",max(0,int(house.get("template",0) or 0)))]  # v165 ht sama bulk/spawn (template -1 -> 0)''')
# allocation dest hanya destinationUserId
rep('_dest=str(req.get("destinationUserId") or req.get("userId") or "")',
    '_dest=str(req.get("destinationUserId") or "")  # v204 userId sendiri bukan teleport')
# log peringatan layout kosong non-starter saat visit
rep('log_block("house-v203","visit owner=%s',
    'log_block("house-v204","visit layout_kosong_nonstarter=%s owner=%s')
rep('bool(_oh2.get("editing")),len(_hd),len(_hdf.get(2,[])),len(_hdf.get(3,[])),len(_hdf.get(4,[])),len(_hdf.get(5,[])),_resync))',
    'bool(_oh2.get("editing")),len(_hd),len(_hdf.get(2,[])),len(_hdf.get(3,[])),len(_hdf.get(4,[])),len(_hdf.get(5,[])),_resync))')
# sisipkan argumen layout_kosong di awal format visit
rep('''                log_block("house-v204","visit layout_kosong_nonstarter=%s owner=%s type=%s slot=%s slot_pengunjung=%s editing=%s layout_len=%d walls=%d rooms=%d ext=%d int=%d resync_spawn=%s rumah dikembalikan"%(str(_oacc.get("userId"))[:8],''',
    '''                log_block("house-v204","visit layout_kosong_nonstarter=%s owner=%s type=%s slot=%s slot_pengunjung=%s editing=%s layout_len=%d walls=%d rooms=%d ext=%d int=%d resync_spawn=%s rumah dikembalikan"%(bool(int(_oh2.get("type",0) or 0)!=HOUSE_TYPE and len(_hdf.get(4,[]))+len(_hdf.get(5,[]))==0),str(_oacc.get("userId"))[:8],''')
open(path,"w",encoding="utf-8").write(s)
print("patch v204 ok")
