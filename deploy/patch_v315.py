import sys
src = open(sys.argv[1]).read()
assert "SERVER_VERSION=314" in src
src = src.replace("SERVER_VERSION=314", "SERVER_VERSION=315", 1)

def rep(old, new, n=1):
    global src
    assert src.count(old) == n, (src.count(old), old[:120])
    src = src.replace(old, new, n)

# --- v315 SYNC POSISI + CARRY (log Bartes 2027-01-02 12:43-12:44
# WIB + probe server asli run 53256487720) ---
# Sync: Admin di jalan, akun kedua login 12:43:14, Admin pindah
# samping rumah lalu diam; akun kedua tetap melihat Admin di jalan
# sampai Admin gerak lagi. Relay C selama pendatang loading
# dibuang client (avatar belum spawn) dan replay/resync memakai
# seq yang sama dengan yang sudah terkirim -> ikut dibuang.
# Probe asli: B yang belum masuk world menerima NOL frame C dari
# A yang bergerak; server asli tidak me-relay posisi ke sesi yang
# belum in-world. Fix: relay C/PL hanya ke viewer world_spawned,
# replay posisi dari sesi terkini (bukan snapshot basi), seq
# replay/resync selalu segar per viewer, dan jump posisi cepat
# yang terkonfirmasi frame berikutnya/timer diterima (validasi
# kecepatan v295 tidak lagi membekukan last_pos selamanya).
# Carry: consent accept jalan, lalu OccupySlot client membawa
# slotId hash int32 NEGATIF (-1307824273); validasi sid>9999
# v295 menolaknya, Occupation isFree=False, penumpang tidak
# pernah melekat. Probe asli: occupy sid negatif diterima
# (Occupation eid3 isFree=True ke penggendong, Update eid1
# sid+occupant ke penumpang), free dibalas Update eid1 sid
# tanpa occupant ke pemain lain (pengirim tanpa balasan),
# GetCache tanpa f1 eid0, consent result tanpa f5 type0.

# 1) relay_to_others: opsi ready_only (viewer world_spawned)
rep('def relay_to_others(payload,exclude_pid=None,transform=None,room=None):',
    'def relay_to_others(payload,exclude_pid=None,transform=None,room=None,ready_only=False):')
rep('''        targets=[dict(x) for x in SESSIONS.values() if x.get("joined") and x.get("pid")!=me and x.get("send") and str(x.get("room") or "world")==_room
                 and str(x.get("uid") or "") not in _sblocked295
                 and _suid295 not in set(x.get("blocked295") or [])]''',
    '''        targets=[dict(x) for x in SESSIONS.values() if x.get("joined") and x.get("pid")!=me and x.get("send") and str(x.get("room") or "world")==_room
                 and str(x.get("uid") or "") not in _sblocked295
                 and _suid295 not in set(x.get("blocked295") or [])
                 and (not ready_only or x.get("world_spawned"))]  # v315''')

# 2) seq segar per viewer + posisi dari sesi terkini
rep('''    if not data or len(data)<18: return None
    rec=bytes([view_slot(viewer_pid,sender_pid)&255])+bytes(data[1:18])''',
    '''    if not data or len(data)<18: return None
    _seq315=_fresh_seq315(viewer_pid,sender_pid,data[1])
    rec=bytes([view_slot(viewer_pid,sender_pid)&255,_seq315])+bytes(data[2:18])''')

rep('''def _pos_frames_for(subject,viewer_pid):''',
    '''def _fresh_seq315(viewer_pid,sender_pid,seq):
    # v315 seq posisi per viewer selalu naik: replay/resync seq
    # yang sama dengan frame sebelumnya dibuang client sebagai
    # duplikat, avatar diam tertinggal di posisi lama.
    try:
        seq=int(seq)&255
        with _sess_lock:
            _v=SESSIONS.get(viewer_pid)
            if _v is None: return seq
            _m=_v.setdefault("c_seq315",{})
            if _m.get(sender_pid)==seq: seq=(seq+1)&255
            _m[sender_pid]=seq
        return seq
    except Exception:
        return int(seq)&255
def _pos_frames_for(subject,viewer_pid):''')

rep('''    out=[]
    try:
        _lp=(subject or {}).get("last_pos")''',
    '''    out=[]
    try:
        # v315 baca sesi terkini, bukan snapshot subject basi
        # (snapshot login-time = posisi jalan sebelum pindah).
        with _sess_lock:
            _cur=dict(SESSIONS.get((subject or {}).get("pid")) or {})
        if _cur: subject=dict(subject,**{k:_cur.get(k) for k in ("last_pos","layer")})
        _lp=(subject or {}).get("last_pos")''')

rep('''def relay_c_to_others(sender_pid,data):
    return relay_to_others(b"",exclude_pid=sender_pid,
        transform=lambda _vp,_pl: c_relay_payload(sender_pid,_vp,data) or b"")''',
    '''def relay_c_to_others(sender_pid,data):
    # v315 hanya viewer world-ready (probe asli: sesi belum
    # in-world menerima nol C; replay C-pertama menutupnya).
    return relay_to_others(b"",exclude_pid=sender_pid,ready_only=True,
        transform=lambda _vp,_pl: c_relay_payload(sender_pid,_vp,data) or b"")''')

# PL: seq segar + relay ready_only + frame dari sesi terkini
rep('''    _layer,_seq,_xyzrot=_p
    return event(8,"PL",bytes([view_slot(viewer_pid,sender_pid)&255])+_seq+_xyzrot+struct.pack(">i",_layer))''',
    '''    _layer,_seq,_xyzrot=_p
    return event(8,"PL",bytes([view_slot(viewer_pid,sender_pid)&255,_fresh_seq315(viewer_pid,sender_pid,_seq[0])])+_xyzrot+struct.pack(">i",_layer))''')
rep('''def _pl_frame_for(subject,viewer_pid):
    # Frame PL S->C subject dari layer+last_pos sesi terkini.
    _layer=subject.get("layer"); _lp=subject.get("last_pos")
    if _layer is None or not _lp or len(_lp)<18: return None
    return event(8,"PL",bytes([view_slot(viewer_pid,subject["pid"])&255])+bytes(_lp[1:2])+bytes(_lp[2:18])+struct.pack(">i",int(_layer)))''',
    '''def _pl_frame_for(subject,viewer_pid):
    # Frame PL S->C subject dari layer+last_pos sesi terkini.
    with _sess_lock:
        _cur=dict(SESSIONS.get((subject or {}).get("pid")) or {})
    if _cur: subject=dict(subject,**{k:_cur.get(k) for k in ("last_pos","layer")})
    _layer=subject.get("layer"); _lp=subject.get("last_pos")
    if _layer is None or not _lp or len(_lp)<18: return None
    return event(8,"PL",bytes([view_slot(viewer_pid,subject["pid"])&255,_fresh_seq315(viewer_pid,subject["pid"],_lp[1])])+bytes(_lp[2:18])+struct.pack(">i",int(_layer)))''')
rep('''                    _n=relay_to_others(b"",exclude_pid=_pid,
                        transform=lambda _vp,_x,_sp=_pid,_d=bytes(data): pl_relay_payload(_sp,_vp,_d) or b"")''',
    '''                    _n=relay_to_others(b"",exclude_pid=_pid,ready_only=True,
                        transform=lambda _vp,_x,_sp=_pid,_d=bytes(data): pl_relay_payload(_sp,_vp,_d) or b"")''')

# 3) Jump posisi cepat: konfirmasi frame berikut / timer 1,5 dtk
rep('''                        if _dist295>80*_dt295+20:
                            _c_ok295=False
                if not _c_ok295:
                    v57_answered(_v57_seq); return''',
    '''                        if _dist295>80*_dt295+20:
                            # v315 jump cepat (teleport/vehicle/
                            # portal tanpa flag) jangan bekukan
                            # last_pos: frame berikut yang dekat
                            # titik jump = pindah sungguhan,
                            # terima. Satu frame spoof tetap
                            # ditolak; bila pemain diam sesudah
                            # jump, timer menerima titik jump
                            # agar penonton tidak stale selamanya.
                            _pend315=_cs295.get("jump315")
                            _now315=time.monotonic()
                            if (_pend315 and _now315-_pend315[1]<3.0
                                    and sum((_new295[i]-_pend315[0][i])**2
                                            for i in range(3))**0.5<10.0):
                                _c_ok295=True
                                with _sess_lock:
                                    if _pid in SESSIONS:
                                        SESSIONS[_pid].pop("jump315",None)
                                log_block("sync-carry-v315","jump posisi terkonfirmasi pid=%d dist=%.1f xyz=(%.1f,%.1f,%.1f)"%(_pid,_dist295,_new295[0],_new295[1],_new295[2]))
                            else:
                                _c_ok295=False
                                _jump_data315=bytes(data); _jump_pid315=_pid
                                with _sess_lock:
                                    if _pid in SESSIONS:
                                        SESSIONS[_pid]["jump315"]=(_new295,_now315,_jump_data315)
                                def _accept_jump315(_p=_jump_pid315,_d=_jump_data315):
                                    try:
                                        with _sess_lock:
                                            _s=SESSIONS.get(_p) or {}
                                            _pd=_s.get("jump315")
                                            if not _pd or _pd[2]!=_d: return
                                            SESSIONS[_p].pop("jump315",None)
                                            SESSIONS[_p]["last_pos"]=_d
                                            SESSIONS[_p]["last_pos_at295"]=time.monotonic()
                                        _n315=relay_c_to_others(_p,_d)
                                        log_block("sync-carry-v315","jump posisi diterima timer pid=%d relay_ke=%d"%(_p,_n315))
                                    except Exception: pass
                                threading.Timer(1.5,_accept_jump315).start()
                                log_block("sync-carry-v315","jump posisi ditahan pid=%d dist=%.1f dt=%.2f menunggu konfirmasi"%(_pid,_dist295,_dt295))
                if not _c_ok295:
                    v57_answered(_v57_seq); return''')

# 4) Carry slot int32 + bentuk free/getcache asli
rep('''        acc=current_account(); slots=dict(acc.get("slots") or {})
        if eid==0:
            sid=f_int(f,2); occ=f_str(f,3) or LAST_UID[0]
            if (sid<0 or sid>9999 or len(slots)>=64
                    or (occ!=str(LAST_UID[0])
                        and CARRY_PAIRS.get(str(LAST_UID[0]))
                            not in ((str(LAST_UID[0]),occ),(occ,str(LAST_UID[0]))))):
                return "n",pb_int(1,3)+pb_bool(2,False)+pb_str(3,occ)
            slots[str(sid)]=occ; update_account(LAST_UID[0],slots=slots)
            _n=relay_to_others(event(8,"n",pb_int(1,1)+pb_int(2,sid)+pb_str(3,occ)))
            log_block("interaksi-v120","slot occupy sid=%d occupant=%s update_broadcast=%d"%(sid,occ[:8],_n))
            return "n",pb_int(1,3)+pb_bool(2,True)+pb_str(3,occ)
        if eid==1:
            ids=f_ints(f,2) or [f_int(f,2)]
            for sid in ids: slots.pop(str(sid),None)
            update_account(LAST_UID[0],slots=slots)
            _n=relay_to_others(event(8,"n",pb_int(1,2)+pb_packed_ints(2,ids)))''',
    '''        acc=current_account(); slots=dict(acc.get("slots") or {})
        def _sid315(v):
            # v315 slotId client = hash int32, bisa negatif
            # (log Bartes -1307824273; probe asli diterima).
            v=int(v)&0xffffffff
            return v-(1<<32) if v>=(1<<31) else v
        if eid==0:
            sid=_sid315(f_int(f,2)); occ=f_str(f,3) or LAST_UID[0]
            if (sid==0 or (str(sid) not in slots and len(slots)>=64)
                    or (occ!=str(LAST_UID[0])
                        and CARRY_PAIRS.get(str(LAST_UID[0]))
                            not in ((str(LAST_UID[0]),occ),(occ,str(LAST_UID[0]))))):
                log_block("sync-carry-v315","slot occupy DITOLAK sid=%d occupant=%s pair=%s"%(sid,occ[:8],bool(CARRY_PAIRS.get(str(LAST_UID[0])))))
                return "n",pb_int(1,3)+pb_bool(2,False)+pb_str(3,occ)
            slots[str(sid)]=occ; update_account(LAST_UID[0],slots=slots)
            _n=relay_to_others(event(8,"n",pb_int(1,1)+pb_int(2,sid)+pb_str(3,occ)))
            log_block("sync-carry-v315","slot occupy sid=%d occupant=%s update_broadcast=%d"%(sid,occ[:8],_n))
            return "n",pb_int(1,3)+pb_bool(2,True)+pb_str(3,occ)
        if eid==1:
            ids=[_sid315(v) for v in (f_ints(f,2) or [f_int(f,2)])]
            for sid in ids: slots.pop(str(sid),None)
            update_account(LAST_UID[0],slots=slots)
            # v315 probe asli: free = Update eid1 sid tanpa
            # occupant ke pemain lain, pengirim tanpa balasan.
            _n=0
            for sid in ids:
                _n+=relay_to_others(event(8,"n",pb_int(1,1)+pb_int(2,sid)))''')
rep('''                log_block("interaksi-v120","carry exit broadcast dari slot vacate")
            return "n",pb_int(1,2)+pb_packed_ints(2,ids)''',
    '''                log_block("interaksi-v120","carry exit broadcast dari slot vacate")
            log_block("sync-carry-v315","slot vacate ids=%s update_broadcast=%d"%(ids,_n))
            return False''')
rep('''        _ids=[int(k) for k in _oslots]
        return "n",pb_int(1,0)+pb_packed_ints(2,_ids)+b"".join(pb_str(3,str(_oslots[str(i)])) for i in _ids)''',
    '''        _ids=[int(k) for k in _oslots]
        # v315 probe asli: GetCache tanpa f1 eid0 (default absen)
        return "n",pb_packed_ints(2,_ids)+b"".join(pb_str(3,str(_oslots[str(i)])) for i in _ids)''')

# 5) Consent wire asli: type0 default absen
rep('''            ok=send_to_uid(recip,event(8,"consent",pb_str(2,me)+pb_str(3,recip)+pb_int(4,ctype)))''',
    '''            ok=send_to_uid(recip,event(8,"consent",pb_str(2,me)+pb_str(3,recip)+(pb_int(4,ctype) if ctype else b"")))  # v315 type0 absen persis probe''')
rep('''            _pl=event(8,"consent",pb_int(1,1)+pb_str(2,sender)+pb_str(3,me)+pb_bool(4,accepted)+pb_int(5,ctype))''',
    '''            _pl=event(8,"consent",pb_int(1,1)+pb_str(2,sender)+pb_str(3,me)+pb_bool(4,accepted)+(pb_int(5,ctype) if ctype else b""))  # v315''')

open(sys.argv[2], "w").write(src)
print("patch v315 OK", len(src))
