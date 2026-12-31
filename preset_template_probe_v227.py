#!/usr/bin/env python3
# Probe preset template rumah server ASLI v227 (koreksi Bartes 2026-12-31:
# tidak ada beli template terpisah; template otomatis ada saat rumah tipe
# template dibeli; preset = HouseData layout server-side).
# Akun: tes Bartes (env secret sementara, tidak dicetak). Tanpa beli,
# tanpa habiskan mata uang, tanpa ubah akun utama BuNnY.
# Fase 1 read-only: template get 7 tipe, getall, get_home sendiri,
#   wallet/owned ringkas dari var.
# Fase 2 hanya bila template dimiliki: capture reversibel per tipe
#   (select bila perlu -> activate tid1 -> getall/get_home/var s ->
#   select tipe awal = nonaktifkan template -> verifikasi type/ht/
#   layout custom pulih). Restore gagal = berhenti, tidak lanjut tipe lain.
# Fase 3 hanya bila tidak punya template: visit BuNnY read-only bila
#   alokasi destinationUserId berhasil (online/satu room); kosong = berhenti.
import asyncio, hashlib, json, os, struct, time
import house_template_probe as H
import lookup_uuid as L

TYPES = [228, 2595, 2756, 4512, 6294, 7181, 10358]
BUNNY = "8afece33-22f6-4277-982a-e6e12d198c75"
RESULT = {"fase": [], "templates": {}, "cycles": [], "visit_bunny": None}

def sha(b): return hashlib.sha256(b).hexdigest()[:16] if b else None

def latest_vars(viewer, pid=None):
    """Var terakhir per (pid,key) dari RAW viewer."""
    out = {}
    with H.LOCK: snap = list(H.RAW)
    for t, v, f in snap:
        if v != viewer: continue
        for sf in H.split_batch(f):
            for p, key, tval, sumber in H.var_entries(sf):
                if pid is not None and p != pid: continue
                out[(p, key)] = (t, tval, sumber)
    return out

def var_typed(viewer, pid, key):
    e = latest_vars(viewer, pid).get((pid, key))
    return H.typed_val(e[1]) if e else None

def var_s_bytes(viewer, pid):
    e = latest_vars(viewer, pid).get((pid, "s"))
    if e and e[1] and e[1][0] == 5: return e[1][1:]
    return None

def var_ht(viewer, pid):
    v = var_typed(viewer, pid, "ht")
    return v.get("val") if v and v.get("type") == "int" else None

def wallet_owned(viewer, pid):
    out = {}
    e = latest_vars(viewer, pid).get((pid, "wa"))
    if e and e[1] and e[1][0] == 5:
        f = H.parse_pb(e[1][1:])
        out["wallet"] = {"coins_f1": f.get(1, [None])[0],
                         "gems_f2": f.get(2, [None])[0],
                         "tickets_f3": f.get(3, [None])[0]}
    e = latest_vars(viewer, pid).get((pid, "p"))
    if e and e[1] and e[1][0] == 6:
        raw = e[1][1:]
        ints = [struct.unpack(">i", raw[i:i+4])[0]
                for i in range(0, len(raw) - 3, 4)]
        ids = ints[0::2]
        out["owned_count"] = len(ids)
        out["owned_template_types"] = sorted(set(ids) & set(TYPES))
    m = var_typed(viewer, pid, "m")
    if m: out["nickname"] = m.get("val")
    return out

async def kirim_tunggu(acc, label, event, data, expect, timeout=8):
    frame = L.build_room_event_varint(event, data)
    t_req = H.now()
    H.REQ.append({"t": t_req, "viewer": acc["label"], "label": label,
                  "data_hex": data.hex()})
    H.log("REQ", label, "dari", acc["label"], "event", event,
          "data_hex", data.hex())
    acc["sock"].sendall(frame)
    got = None; end = time.time() + timeout
    while time.time() < end and got is None:
        for t, sf in H.subframes_since(t_req - 0.05, acc["label"]):
            name, d = H.ev_name(sf)
            if name == expect:
                got = (t, name, d or b""); break
        if got is None: await asyncio.sleep(0.1)
    H.log("RESP", label, got[1] if got else "TIDAK ADA",
          "len", len(got[2]) if got else None,
          "dt", round(got[0] - t_req, 3) if got else None)
    await asyncio.sleep(1.2)
    return got

def layouts_of(getall_data):
    f = H.parse_pb(getall_data or b"")
    out = {}
    for x in f.get(3, []):
        if isinstance(x, (bytes, bytearray)):
            hd = H.house_data_summary(bytes(x))
            out[hd["f1_type"]] = bytes(x)
    return out

def layout_ringkas(b):
    if not b: return None
    s = H.house_data_summary(b)
    return {"len": s["len"], "sha16": sha(b), "f1_type": s["f1_type"],
            "walls": s["walls_f2"], "rooms": s["rooms_f3"],
            "ext": s["ext_f4"], "int": s["int_f5"], "sky_f6": s["sky_f6"]}

async def getall(acc, label):
    got = await H.house_req(acc, label, 3, acc["user_id"],
                            "get_all_houses_response")
    return layouts_of(got[2]) if got else {}

async def get_home(acc, label, owner=None):
    got = await H.house_req(acc, label, 0, owner or acc["user_id"],
                            "get_home_response")
    if not got: return None, None
    f = H.parse_pb(got[2] or b"")
    # rekonstruksi HouseData dari HouseResponse f6/f8-f11/f13
    hd = b""
    if 6 in f: hd += H.pb_int(1, f[6][0])
    for src, dst in ((8, 2), (9, 3), (10, 4), (11, 5)):
        for ent in f.get(src, []):
            hd += (H.pb_int(dst, ent) if isinstance(ent, int)
                   else bytes([(dst << 3) | 2]) + L.varint(len(ent)) + bytes(ent))
    if 13 in f and isinstance(f[13][0], (bytes, bytearray)):
        hd += bytes([(6 << 3) | 2]) + L.varint(len(f[13][0])) + bytes(f[13][0])
    ring = {"f1_success": f.get(1, [None])[0], "f6_type": f.get(6, [None])[0],
            "f7_slot": f.get(7, [None])[0], "f12_locked": f.get(12, [None])[0],
            "house_data": layout_ringkas(hd)}
    H.log("GET_HOME", label, json.dumps(ring, ensure_ascii=False))
    return ring, hd

async def template_get(acc, hid):
    got = await kirim_tunggu(acc, f"template-get-{hid}", "house_template",
                             H.pb_int(2, hid), "user_templates", timeout=6)
    if not got: return None
    f = H.parse_pb(got[2])
    ids = []
    for v in f.get(1, []):
        if isinstance(v, int): ids.append(v)
        else:
            i = 0
            while i < len(v):
                x, i = H.rv(bytes(v), i)
                if x is None: break
                ids.append(x)
    H.log("TEMPLATE_IDS", hid, ids, "raw_hex", got[2].hex())
    return ids

async def select_house(acc, hid, label):
    got = await kirim_tunggu(acc, label, "house",
                             H.pb_int(1, 7) + H.pb_int(2, hid),
                             "get_home_response")
    ring = None
    if got:
        f = H.parse_pb(got[2])
        ring = {"f1_success": f.get(1, [None])[0],
                "f6_type": f.get(6, [None])[0]}
    await asyncio.sleep(1.5)
    H.log("SELECT", label, hid, ring, "ht_var", var_ht(acc["label"], acc["pid"]),
          "s", layout_ringkas(var_s_bytes(acc["label"], acc["pid"])))
    return ring

async def activate(acc, hid, tid, label):
    data = H.pb_int(1, 1) + H.pb_int(2, hid)
    if tid: data += H.pb_int(3, tid)
    got = await kirim_tunggu(acc, label, "house_template", data,
                             "activate_house_template_response")
    await asyncio.sleep(1.5)
    H.log("ACTIVATE", label, "houseId", hid, "templateId", tid,
          "resp_ada", bool(got), "ht_var", var_ht(acc["label"], acc["pid"]),
          "s", layout_ringkas(var_s_bytes(acc["label"], acc["pid"])))
    return bool(got)

async def restore(acc, t0, ht0, hid, label):
    """Kembalikan tipe awal + keadaan template awal. Return (ok, detail)."""
    await select_house(acc, t0, label + "-select-awal")
    ht = var_ht(acc["label"], acc["pid"])
    if ht0 and ht0 > 0:
        # awalnya template aktif di t0: aktifkan lagi
        if ht != ht0:
            await activate(acc, t0, ht0, label + "-reaktivate-awal")
    elif ht and ht > 0:
        # template masih aktif sesudah select: fallback deactivate tid0
        H.log("RESTORE ht masih", ht, "fallback deactivate tid0 houseId", hid)
        await activate(acc, hid, 0, label + "-deactivate-tid0")
        await select_house(acc, t0, label + "-select-awal-2")
    ring, _ = await get_home(acc, label + "-gethome-akhir")
    ht_akhir = var_ht(acc["label"], acc["pid"])
    type_akhir = ring["f6_type"] if ring else None
    ht_ok = (ht_akhir == ht0) or ((ht0 or 0) <= 0 and (ht_akhir or 0) <= 0)
    ok = bool(type_akhir == t0 and ht_ok)
    H.log("RESTORE", label, "type_awal", t0, "type_akhir", type_akhir,
          "ht_awal", ht0, "ht_akhir", ht_akhir, "OK" if ok else "GAGAL")
    return ok, {"type_akhir": type_akhir, "ht_akhir": ht_akhir}

async def capture_cycle(acc, hid, t0, ht0, layouts_awal):
    cyc = {"houseId": hid, "type_awal": t0, "ht_awal": ht0}
    ring, _ = await get_home(acc, f"cycle{hid}-gethome-awal")
    type_now = ring["f6_type"] if ring else None
    ht_now = var_ht(acc["label"], acc["pid"])
    cyc["type_sebelum"] = type_now; cyc["ht_sebelum"] = ht_now
    if type_now == hid and ht_now == 1:
        # sudah aktif dari awal: capture read-only, tanpa mutasi
        lays = await getall(acc, f"cycle{hid}-getall-aktif-awalnya")
        preset = lays.get(hid) or var_s_bytes(acc["label"], acc["pid"])
        cyc.update({"mutasi": False, "preset": layout_ringkas(preset),
                    "restore_ok": True})
        print(f"PRESET_HEX houseId={hid} sumber=sudah-aktif "
              f"hex={preset.hex() if preset else ''}", flush=True)
        return cyc
    # mutasi reversibel mulai di sini
    if type_now != hid:
        await select_house(acc, hid, f"cycle{hid}-select")
    lays_pre = await getall(acc, f"cycle{hid}-getall-pra-activate")
    pre = lays_pre.get(hid)
    cyc["layout_pra_activate"] = layout_ringkas(pre)
    if pre: print(f"LAYOUT_PRA_HEX houseId={hid} hex={pre.hex()}", flush=True)
    await activate(acc, hid, 1, f"cycle{hid}-activate")
    ht_aktif = var_ht(acc["label"], acc["pid"])
    lays = await getall(acc, f"cycle{hid}-getall-aktif")
    ring2, hd_home = await get_home(acc, f"cycle{hid}-gethome-aktif")
    s_bytes = var_s_bytes(acc["label"], acc["pid"])
    preset = lays.get(hid)
    cyc.update({"mutasi": True, "ht_saat_aktif": ht_aktif,
                "preset_getall": layout_ringkas(preset),
                "preset_var_s": layout_ringkas(s_bytes),
                "preset_gethome": layout_ringkas(hd_home),
                "getall_sama_var_s": bool(preset and preset == s_bytes)})
    if preset:
        print(f"PRESET_HEX houseId={hid} sumber=getall-aktif "
              f"hex={preset.hex()}", flush=True)
    if s_bytes and s_bytes != preset:
        print(f"PRESET_VAR_S_HEX houseId={hid} hex={s_bytes.hex()}", flush=True)
    ok, det = await restore(acc, t0, ht0, hid, f"cycle{hid}-restore")
    lays_akhir = await getall(acc, f"cycle{hid}-getall-akhir")
    # layout custom tipe hid harus pulih persis seperti pra-activate
    akhir_hid = lays_akhir.get(hid)
    custom_pulih = (sha(akhir_hid) == sha(pre)) if (pre or akhir_hid) else None
    awal_t0 = layouts_awal.get(t0); akhir_t0 = lays_akhir.get(t0)
    t0_pulih = (sha(akhir_t0) == sha(awal_t0)) if (awal_t0 or akhir_t0) else None
    cyc.update({"restore_ok": ok, "restore_detail": det,
                "layout_akhir_hid": layout_ringkas(akhir_hid),
                "custom_hid_pulih": custom_pulih,
                "layout_t0_pulih": t0_pulih})
    H.log("CYCLE", hid, json.dumps(cyc, ensure_ascii=False))
    return cyc

async def main():
    email = os.getenv("PROBE_EMAIL", "").strip()
    password = os.getenv("PROBE_PASSWORD", "")
    if not email or not password:
        print("[!] env kredensial wajib"); return 1
    H.SECRETS.extend([email, password])
    L.VERSION, L.GAME_PROTOCOL = "1.95.4", "1.95.0"
    L.HEADERS_BASE = {**L.HEADERS_BASE, "X-Protocol-Version": "1.95.0"}
    H.log("versi game/protokol:", L.VERSION, L.GAME_PROTOCOL)
    accounts = []
    async with L.AsyncSession(impersonate="chrome110", verify=False) as session:
        a = await H.login_account(session, "T", email, password, "")
        if not a:
            print("LOGIN akun tes GAGAL"); return 1
        accounts.append(a)
        await asyncio.sleep(3)
        wo = wallet_owned("T", a["pid"])
        lays0 = await getall(a, "fase1-getall")
        ring0, _ = await get_home(a, "fase1-gethome")
        t0 = ring0["f6_type"] if ring0 else None
        ht0 = var_ht("T", a["pid"])
        templates = {}
        for hid in TYPES:
            templates[hid] = await template_get(a, hid)
        RESULT["templates"] = {str(k): v for k, v in templates.items()}
        fase1 = {"user_id": a["user_id"], "alloc": a["alloc"], **wo,
                 "type_awal": t0, "ht_awal": ht0,
                 "layouts_awal": {str(k): layout_ringkas(v)
                                  for k, v in lays0.items()},
                 "templates": RESULT["templates"]}
        RESULT["fase"].append({"fase1": fase1})
        print("FASE1_JSON:" + json.dumps(fase1, ensure_ascii=False), flush=True)
        owned = [hid for hid in TYPES if templates.get(hid)]
        if owned:
            H.log("template dimiliki tipe:", owned)
            for hid in owned:
                cyc = await capture_cycle(a, hid, t0, ht0, lays0)
                RESULT["cycles"].append(cyc)
                if not cyc.get("restore_ok"):
                    H.log("RESTORE GAGAL, berhenti tidak lanjut tipe lain")
                    break
        else:
            H.log("tidak ada template dimiliki; coba visit BuNnY read-only")
            a["reader"].stop_flag.set()
            try: a["sock"].close()
            except Exception: pass
            await asyncio.sleep(2)
            v = await H.login_account(session, "V", email, password, "",
                                      dest=BUNNY)
            if not v:
                RESULT["visit_bunny"] = {
                    "hasil": "alokasi destinationUserId kosong/gagal "
                             "(BuNnY offline atau beda room), tidak dipaksa"}
                print("VISIT_BUNNY_JSON:" + json.dumps(
                    RESULT["visit_bunny"], ensure_ascii=False), flush=True)
            else:
                accounts.append(v)
                await asyncio.sleep(4)
                # cari pid BuNnY dari var k di room
                bunny_pid = None; orang = {}
                for (p, key), (t, tval, sumber) in latest_vars("V").items():
                    if key == "k":
                        tv = H.typed_val(tval)
                        if tv.get("val") == BUNNY: bunny_pid = p
                    if key in ("m", "ht"):
                        orang.setdefault(p, {})[key] = H.typed_val(tval).get("val")
                ring, hd = await get_home(v, "visit-bunny-eid0", owner=BUNNY)
                s_bunny = var_s_bytes("V", bunny_pid) if bunny_pid else None
                ht_bunny = var_ht("V", bunny_pid) if bunny_pid else None
                RESULT["visit_bunny"] = {
                    "alloc": v["alloc"], "bunny_pid": bunny_pid,
                    "ht_bunny": ht_bunny, "orang_di_room": {
                        str(k): val for k, val in orang.items()},
                    "get_home": ring,
                    "var_s_bunny": layout_ringkas(s_bunny)}
                print("VISIT_BUNNY_JSON:" + json.dumps(
                    RESULT["visit_bunny"], ensure_ascii=False), flush=True)
                if hd: print(f"VISIT_BUNNY_HOME_HEX hex={hd.hex()}", flush=True)
                if s_bunny:
                    print(f"VISIT_BUNNY_VAR_S_HEX hex={s_bunny.hex()}",
                          flush=True)
    for acc in accounts:
        acc["reader"].stop_flag.set()
        try: acc["sock"].close()
        except Exception: pass
    hasil = H.analyze(accounts)
    print("HASIL vars_ringkas:", json.dumps(hasil["vars_ringkas"],
                                            ensure_ascii=False)[:6000])
    for hf in hasil["house_frames"]:
        print("HOUSE_FRAME", hf["t"], hf["viewer"], hf["event"],
              json.dumps(hf["summary"], ensure_ascii=False)[:2500])
    blob = json.dumps(RESULT, ensure_ascii=False)
    for s in H.SECRETS:
        if s and s in blob: blob = blob.replace(s, "<redacted>")
    print("RESULT_JSON:" + blob)
    return 0

if __name__ == "__main__":
    raise SystemExit(asyncio.run(main()))
