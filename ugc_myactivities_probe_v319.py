# Probe read-only server asli: draft/list vs searchByUser pemilik.
# Apakah activity published ikut draft/list? Bentuk metadata asli?
import asyncio, json, os, struct, time
import lookup_uuid as L
import gift_diag as G

META = "https://gam-metadata-api.ptf.aftvrsys.com/v1"

def fields(buf):
    out = {}
    i = 0
    while i < len(buf):
        tag, m = L.read_varint(buf, i)
        if tag is None: break
        i += m; f = tag >> 3; w = tag & 7
        if w == 0:
            v, m = L.read_varint(buf, i); i += m
            out.setdefault(f, []).append(v)
        elif w == 2:
            ln, m = L.read_varint(buf, i); i += m
            out.setdefault(f, []).append(bytes(buf[i:i+ln])); i += ln
        elif w == 5:
            out.setdefault(f, []).append(struct.unpack("<f", buf[i:i+4])[0]); i += 4
        elif w == 1:
            i += 8
        else:
            break
    return out

def s(v):
    return v.decode("utf-8", "replace") if isinstance(v, bytes) else v

async def probe_one(email, password, idx):
    print("=== AKUN", idx)
    async with L.AsyncSession(impersonate="chrome110", verify=False) as sess:
        jwt, alloc = await L.login_and_allocate(email, password, "9f31c2d4-probe-v319-%d" % idx, sess)
        assert jwt, "login gagal"
        host, port = L.find_host_port(alloc)
        sock, pid = L.tcp_connect(host, port)
        sock.sendall(L.build_login_frame(jwt))
        fr = G.FrameReader(sock)
        nick = None; drafts = None; t0 = time.time(); sent = False
        while time.time() - t0 < 16:
            for f in fr.drain(0.5):
                if not f: continue
                name, data = G.decode_room_event(f)
                if name == "list-activity-drafts":
                    d = fields(data or b"")
                    drafts = []
                    for raw in d.get(1) or []:
                        mf = fields(raw)
                        drafts.append({"id": s((mf.get(1) or [b""])[0]),
                                       "name": s((mf.get(2) or [b""])[0]),
                                       "thumb": s((mf.get(3) or [b""])[0])[:80],
                                       "type": (mf.get(4) or [0])[0],
                                       "fields": sorted(mf.keys())})
                    print("DRAFTLIST", json.dumps(drafts))
                elif G._is_tbugv(f):
                    ln, m = L.read_varint(f, 1)
                    d = fields(f[1+m+ln:])
                    for raw in d.get(2) or []:
                        vf = fields(raw)
                        k = s((vf.get(1) or [b""])[0])
                        if k == "m":
                            # nilai var: message f2 berisi string?
                            print("VAR_M raw", repr(raw[:120]))
            if not sent and time.time() - t0 > 3:
                for nm in ("init_pos", "activityDraft/list"):
                    sock.sendall(L.build_room_event_varint(nm, b""))
                sent = True
            if drafts is not None and time.time() - t0 > 6:
                break
        sock.close()
        # metadata: listing main + searchByUser nick dari draft owner tidak
        # diketahui; pakai nick yang muncul di listing bila id cocok draft
        h = {"Authorization": "Bearer " + jwt, "Content-Type": "application/json"}
        r = await sess.get(META + "/activity-listing/main", headers=h, timeout=20)
        print("LISTING http", r.status_code)
        rows = []
        if r.status_code == 200:
            rows = r.json().get("activities") or []
            print("LISTING rows", len(rows))
            if rows:
                print("LISTING0", json.dumps(rows[0], sort_keys=True)[:600])
        # searchByUser untuk nick pemilik baris listing pertama, incl T/F
        nicks = []
        for row in rows[:3]:
            if row.get("userNickname") and row["userNickname"] not in nicks:
                nicks.append(row["userNickname"])
        for nick in nicks[:2]:
            for incl in (False, True):
                r = await sess.post(META + "/activities/searchByUser", headers=h,
                                    data=json.dumps({"userNickname": nick,
                                                     "includeUnlistable": incl}).encode(),
                                    timeout=20)
                out = []
                if r.status_code == 200:
                    out = [{"id": a.get("id"), "name": a.get("name"),
                            "status": a.get("status"),
                            "thumb": str(a.get("thumbnail"))[:60],
                            "keys": sorted(a.keys())}
                           for a in (r.json().get("activities") or [])]
                print("SEARCH", nick, "incl", incl, "http", r.status_code,
                      json.dumps(out)[:800])

async def main():
    L.apply_panel_versions()
    lines = [l for l in os.environ["PROBE_CREDS_V319"].splitlines() if ":" in l]
    for i, line in enumerate(lines):
        email, password = line.split(":", 1)
        try:
            await probe_one(email, password, i)
        except Exception as e:
            print("AKUN", i, "ERROR", repr(e)[:200])
    print("PROBE_V319_OK")

asyncio.run(main())
