#!/usr/bin/env python3
# Patch v292 -> v293: arcade (Falcon XD/Turbo Race microgame,
# gumball asli, toko tiket perabotan) + anomali quest level.
# Bukti log AppHost 2027-01-02 07:34 WIB: beli furniture 3650
# -> KPI recompute house_likes 2->100 (nilai panel lama) ->
# milestone push + acknowledge semua eligible. Pending tidak
# muncul saat login karena nilai KPI basi (recompute hanya
# saat beli). activity_visits naik dari trigger minigame
# FINISHED (07:33 value=20) padahal KPI itu tamu Builder UGC.
# mechanic-error _kid berulang di route quests trigger.
# Probe server asli read-only run 53224518427: gumball mesin
# id "gumball", harga Money f3=200 tiket, cap max5, pool 45
# hadiah total 1.0; microgame UserData energi4 max4
# interval900 recharge2. Dump MicrogameType FalconXD0
# XDTurboRace1; request eid 0 reward 1 userData 2 join
# 3 recharge; route microgame dulu relay+ack bentuk salah.
import sys
path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
s = open(path, encoding="utf-8").read()
assert "SERVER_VERSION=292" in s, "bukan v292"
assert "arcade-v293" not in s, "sudah v293"
s = s.replace("SERVER_VERSION=292", "SERVER_VERSION=293", 1)

def rep(old, new, count=1):
    global s
    assert s.count(old) == count, "anchor count %d != %d: %r" % (
        s.count(old), count, old[:160])
    s = s.replace(old, new, count)

rep('    if (name in ("ad_boost","rb","tc","fw","hwn","pizza","fruit",',
    '    if (name in ("ad_boost","rb","tc","fw","hwn","pizza","fruit","gumball","microgame",')

i = s.index('    if name=="gumball":')
j = s.index('    if name=="hwn":')
new_gb = '''    if name=="gumball":
        # v293 data ASLI probe read-only run 53224518427:
        # mesin id "gumball", harga 200 TIKET (Money f3), cap
        # 5/hari reset 07:00 WIB, pool 45 hadiah probabilitas
        # total 1.0. v<=292 id karangan gumball-1 + koin.
        acc=current_account(); _gb=dict(acc.get("gumball") or {})
        _period=time.strftime("%Y-%m-%d",time.gmtime(now-25200))
        if _gb.get("date")!=_period: _gb={"date":_period,"count":0}
        _remain=max(0,5-int(_gb.get("count",0) or 0))
        _cap=pb_int(1,now+v129_secs_to_reset(acc))+pb_int(2,5)+pb_int(3,_remain)
        _mid=f_str(f,2,"")
        if eid==2:
            log_block("arcade-v293","gumball GetInfo mesin=gumball harga=200tiket cap_sisa=%d"%_remain)
            return name,pb_int(1,2)+pb_bool(2,True)+pb_str(3,"")+pb_msg(4,pb_str(1,"gumball")+pb_msg(2,money(tickets=200))+pb_msg(3,_cap))
        if _mid and _mid!="gumball":
            log_block("arcade-v293","gumball mesin tak dikenal %r eid=%d"%(_mid,eid))
            return name,pb_int(1,eid)+pb_bool(2,False)+pb_str(3,"Mesin tidak dikenal")+pb_msg(4,_cap)+pb_msg(6,wallet_money())
        if eid==1:
            return name,pb_int(1,1)+pb_bool(2,True)+b"".join(
                pb_msg(4,pb_msg(1,bytes.fromhex(_h))+pb_float(2,_p))
                for _h,_p in V293_GUMBALL_POOL)
        if eid==0:
            _tb=int(acc.get("tickets",0) or 0)
            if _remain<=0 or _tb<200:
                log_block("arcade-v293","gumball buy DITOLAK cap_sisa=%d tiket=%d"%(_remain,_tb))
                return name,pb_int(1,0)+pb_bool(2,False)+pb_str(3,"Cap habis" if _remain<=0 else "Tiket tidak cukup")+pb_msg(4,_cap)+pb_msg(6,wallet_money())
            _roll=random.random(); _acc_p=0.0; _loot_hex=V293_GUMBALL_POOL[-1][0]
            for _h,_p in V293_GUMBALL_POOL:
                _acc_p+=_p
                if _roll<_acc_p: _loot_hex=_h; break
            _loot=bytes.fromhex(_loot_hex); _lf=parse_pb(_loot)
            _gb["count"]=int(_gb.get("count",0) or 0)+1
            _fields={"gumball":_gb,"tickets":_tb-200}; _desc="?"
            _typ=f_int(_lf,1,0)
            if _typ==1 and _lf.get(4):
                _mf=parse_pb(bytes(_lf[4][0]))
                _fields["coins"]=int(acc.get("coins",0) or 0)+f_int(_mf,1,0)
                _fields["gems"]=int(acc.get("gems",0) or 0)+f_int(_mf,2,0)
                _fields["tickets"]=_tb-200+f_int(_mf,3,0)
                _desc="uang koin+%d gems+%d tiket+%d"%(f_int(_mf,1,0),f_int(_mf,2,0),f_int(_mf,3,0))
            elif _typ==2 and f_int(_lf,2,0):
                _gf,_,_,_gd=_grant248(acc,[{"itemId":str(f_int(_lf,2,0)),"itemType":"DEFAULT","quantity":max(1,f_int(_lf,3,1))}])
                _fields.update(_gf); _desc=",".join(_gd)
            elif _typ==3 and _lf.get(7):
                _pf=parse_pb(bytes(_lf[7][0])); _ptid=f_int(_pf,12,0)
                _gf,_,_np,_gd=_grant248(acc,[{"itemId":str(_ptid),"itemType":"PET","quantity":1}])
                _fields.update(_gf); _desc=",".join(_gd)
            update_account(LAST_UID[0],**_fields)
            _cap2=pb_int(1,now+v129_secs_to_reset(acc))+pb_int(2,5)+pb_int(3,max(0,5-_gb["count"]))
            log_block("arcade-v293","gumball buy ok bayar=200tiket hadiah=%s cap_sisa=%d"%(_desc,max(0,5-_gb["count"])))
            _rep=[(name,pb_int(1,0)+pb_bool(2,True)+pb_str(3,"")+pb_msg(4,_cap2)+pb_msg(5,pb_msg(1,_loot))+pb_msg(6,wallet_money())),var_broadcast("wa",wallet_money())]
            if _typ==3 and _fields.get("pets"):
                _rep.append(pet_page_push([_fields["pets"][-1]]))
            return _rep
        return name,pb_int(1,eid)+pb_bool(2,False)+pb_str(3,"Event tidak dikenal")
'''
s = s[:i] + new_gb + s[j:]

micro = '''V293_GUMBALL_POOL=[('080210cd47180130014003', 0.005), ('080210d847180130014003', 0.005), ('080330013a4b1a2462616563323462622d333138362d346666622d616136362d623863633333663937326139220744454641554c54300248145a02000060960270ffffffffffffffffff01a00102b001014005', 0.005), ('0801220210194001', 0.005), ('080210d647180130014003', 0.01), ('080210d747180130014003', 0.01), ('080210e647180130014003', 0.01), ('080330013a4b1a2436383461626333632d306661372d343763662d613239382d663933356330383364343261220744454641554c54300248145a02000060a30270ffffffffffffffffff01a00102b001014004', 0.01), ('080210e54718014001', 0.01), ('08012202100a4001', 0.01), ('0801220408b0ea014001', 0.01), ('0801220318f4034001', 0.01), ('0801220318e8074001', 0.01), ('080210be1b180130014003', 0.02), ('080210b21b180130014003', 0.02), ('080210b01b180130014003', 0.02), ('080210af1b180130014003', 0.02), ('080210ae1b180130014003', 0.02), ('080330013a4b1a2463643365336462352d613665612d343731312d386363642d333762363262383438643830220744454641554c54300248145a02000060820170ffffffffffffffffff01a00102b001014005', 0.02), ('080330013a4b1a2462396437643738622d373962632d346364372d383365302d373132393439663539343263220744454641554c54300248145a02000060960170ffffffffffffffffff01a00102b001014003', 0.02), ('080210ba1b18014001', 0.02), ('080210c70a18014001', 0.02), ('080210c90a18014001', 0.02), ('080210b40e18014001', 0.02), ('080210e14718014001', 0.02), ('080210e24718014001', 0.02), ('080210e44718014001', 0.02), ('080210e84718014001', 0.02), ('0801220210054001', 0.02), ('080330013a4a1a2466333531623039352d376162332d343631322d623264612d663262666335356436616165220744454641554c54300248145a020000606c70ffffffffffffffffff01a00102b001014003', 0.03), ('080330013a4a1a2432646135316136642d653761372d346261372d383735652d363631326462666563663130220744454641554c54300248145a020000607470ffffffffffffffffff01a00102b001014003', 0.03), ('08033a4b1a2436633936643865332d373238322d343936322d616532632d643236346162346232373361220744454641554c54300248145a02000060970170ffffffffffffffffff01a00102b001014002', 0.03), ('080210d40a18014001', 0.03), ('080210b61418014001', 0.03), ('080210e34718014001', 0.03), ('080210e74718014001', 0.03), ('080210ea4718014001', 0.03), ('0801220210024001', 0.03), ('0801220308904e4001', 0.03), ('080210c21c18014001', 0.04), ('080210d90a18014001', 0.04), ('080210b70e18014001', 0.04), ('080210d20a18014001', 0.04), ('0801220308c4134001', 0.05), ('0801220308e8074001', 0.06)]
def v293_microgame(name,data,f,eid):
    # Falcon XD type0 + XD Turbo Race type1, microgame mesin
    # arcade lokal. Reward koin mini terlabel 300+skor maks
    # 900 (tabel asli per skor belum tertangkap); join
    # menghabiskan 1 energi (mini terlabel).
    acc=current_account(); _mg=dict(acc.get("microgame") or {})
    _now_ms=int(time.time()*1000)
    _energy=int(_mg.get("energy",4) if _mg.get("energy") is not None else 4)
    _last=int(_mg.get("lastMs",_now_ms) or _now_ms)
    _gain=max(0,(_now_ms-_last)//900000)*2
    if _gain and _energy<4:
        _energy=min(4,_energy+_gain); _last=_now_ms
    def _save():
        update_account(LAST_UID[0],microgame={"energy":_energy,"lastMs":_last,
            "joined":_mg.get("joined"),"joinedAt":_mg.get("joinedAt")})
    if eid==1:
        _save()
        log_block("arcade-v293","microgame userData energi=%d/4"%_energy)
        return name,pb_int(1,1)+pb_int(2,_energy)+pb_int(3,4)+pb_int(4,900)+pb_int(5,2)+pb_int(6,_last)
    if eid==2:
        if _energy<=0:
            _save(); log_block("arcade-v293","microgame join DITOLAK energi habis")
            return name,pb_int(1,2)+pb_bool(2,False)
        _energy-=1; _mg["joined"]=True; _mg["joinedAt"]=_now_ms; _save()
        log_block("arcade-v293","microgame join ok energi_sisa=%d"%_energy)
        return name,pb_int(1,2)+pb_bool(2,True)
    if eid==3:
        _energy=min(4,_energy+2); _last=_now_ms; _save()
        log_block("arcade-v293","microgame recharge energi=%d/4"%_energy)
        return name,pb_int(1,3)+pb_int(2,_energy)+pb_bool(3,True)
    if eid==0:
        _type=f_int(f,2,0); _score=max(0,f_int(f,3,0))
        if not _mg.get("joined"):
            log_block("arcade-v293","microgame reward DITOLAK tanpa join type=%d skor=%d"%(_type,_score))
            return name,pb_int(1,0)+pb_msg(2,wallet_money())+pb_msg(3,money())+pb_msg(4,money())
        _mg["joined"]=False; _save()
        _coins=300+min(900,_score)
        update_account(LAST_UID[0],coins=int(current_account().get("coins",0) or 0)+_coins)
        _trig="FALCON_XD_FINISHED" if _type==0 else "TURBO_RACER_FINISHED"
        _rep=[(name,pb_int(1,0)+pb_msg(2,wallet_money())+pb_msg(3,money(coins=_coins))+pb_msg(4,money(coins=_coins))),var_broadcast("wa",wallet_money())]
        for _qid,_cur in advance_quest(current_account(),_trig,1,loc="ArcadeHub"):
            _rep.append(quest_update_frame(_qid,_cur,_cur))
        log_block("arcade-v293","microgame reward type=%d skor=%d koin+%d trigger=%s"%(_type,_score,_coins,_trig))
        return _rep
    return name,pb_int(1,eid)
def mechanic_response(name,data):'''
rep("def mechanic_response(name,data):", micro)

rep('    if name=="ll": return v289_local_lobby(name,data,f,eid)',
    '    if name=="microgame": return v293_microgame(name,data,f,eid)\n'
    '    if name=="ll": return v289_local_lobby(name,data,f,eid)')
rep('"gsmr","microgame","shooter"', '"gsmr","shooter"')

rep('''    if name in ("quests","quest") or "quest" in name.lower():
        acc=current_account()''',
    '''    if name in ("quests","quest") or "quest" in name.lower():
        acc=current_account(); _kid=None  # v293 mechanic-error _kid trigger''')
rep('''            if "FINISHED" in trigger or "MINIGAME" in trigger:
                _p=v129_kpi_add(current_account(),"activity_visits_count",1)  # v129 KPI kunjungan activity
                if _p: _extra.append(_p)''',
    '''            # v293 activity_visits = tamu Builder UGC, bukan
            # selesai minigame (log 07:33 naik 20 dari Parade).
            if trigger in ("ACTIVITY_VISITED","ON_ACTIVITY_VISIT","UGC_ACTIVITY_VISITED","ON_VISIT_ACTIVITY"):
                _p=v129_kpi_add(current_account(),"activity_visits_count",1)
                if _p: _extra.append(_p)''')

rep('''    if name=="progression":
        acc=prog_migrate(current_account()); lvl=max(1,min(50,int(acc.get("level",1) or 1))); eli=prog_eligible(acc)''',
    '''    if name=="progression":
        acc=prog_migrate(current_account())
        # v293 heal sekali activity_visits bug minigame -> 0
        # bila belum di-acknowledge (Builder belum ada).
        if not acc.get("progV293"):
            _vals=dict(acc.get("kpiValues") or {})
            _cur293=int(((acc.get("kpiLevels") or {}).get("activity_visits_count") or {}).get("current",0) or 0)
            if _cur293==0 and int(_vals.get("activity_visits_count",0) or 0)>0:
                log_block("progression-v293","heal activity_visits %d->0 bug trigger minigame"%int(_vals.get("activity_visits_count",0) or 0))
                _vals["activity_visits_count"]=0
            update_account(LAST_UID[0],kpiValues=_vals,progV293=True)
            acc=current_account()
        # v293 recompute KPI state nyata sebelum init/fetch
        # tanpa push: pending klaim muncul saat login, bukan
        # meledak saat beli furniture.
        try: v129_kpi_recompute(current_account())
        except Exception as _e293: log_block("progression-v293","recompute init gagal %r"%_e293)
        acc=current_account(); lvl=max(1,min(50,int(acc.get("level",1) or 1))); eli=prog_eligible(acc)''')

rep('        out+=pb_msg(4,pb_int(1,1)+pb_str(9,g)+subs)',
    '        out+=pb_msg(4,pb_int(1,1)+pb_str(4,g)+pb_str(9,g)+subs)  # v293 Name grup f4')
rep('''        items=[it for it in f_ints(f,2) if it>0]; owned=list(acc.get("owned") or [])
        _store=f_str(f,3); _counts=dict(acc.get("ownedCounts") or {})''',
    '''        items=[it for it in f_ints(f,2) if it>0]; owned=list(acc.get("owned") or [])
        # v293 StoreIds repeated: pilih home-store (toko
        # tiket arcade) bila ada, bukan selalu pertama.
        _stores=[x.decode(errors="replace") for x in f.get(3,[]) if isinstance(x,(bytes,bytearray))]
        _store=next((x for x in _stores if x.startswith("home-store")),_stores[0] if _stores else "")
        if len(_stores)>1: log_block("arcade-v293","buy StoreIds=%s dipilih=%s items=%s"%(_stores,_store,items))
        _counts=dict(acc.get("ownedCounts") or {})''')

open(path, "w", encoding="utf-8").write(s)
print("patch v293 ok")
