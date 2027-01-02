# Probe read-only join activity server asli: allocation fields,
# urutan frame login, var keys tbugv, bentuk get-activity.
import asyncio, json, os, struct, time
import lookup_uuid as L
import gift_diag as G

ACT = "0d2522bd-b29a-4809-af63-5f72263d2deb"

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

async def main():
    L.apply_panel_versions()
    email, password = os.environ["PROBE_CREDS"].split(":", 1)
    async with L.AsyncSession(impersonate="chrome110", verify=False) as s:
        jwt, _ = await L.login_and_allocate(email, password, "9f31c2d4-probe-device", s)
        assert jwt, "login gagal"
        body = {"userToken": jwt, "activityId": ACT,
                "gameServerProtocolVersion": L.GAME_PROTOCOL, "datacenterId": "blr1"}
        r = await s.post(L.LOBBY_URL + "/lobby/activity/allocation",
                         data=json.dumps(body).encode(), headers=L.HEADERS_BASE.copy(), timeout=20)
        resp = r.json()
    print("ALLOC_KEYS", sorted(resp.keys()))
    for k in sorted(resp.keys()):
        v = resp[k]
        if k in ("gameServerAddress", "gameServerHosts"):
            v = "<host>"
        print("ALLOC", k, repr(v)[:160])
    host, port = L.find_host_port(resp)
    sock, pid = L.tcp_connect(host, port)
    print("TCP pid", pid)
    sock.sendall(L.build_login_frame(jwt))
    fr = G.FrameReader(sock)
    t0 = time.time(); seq = []
    sent_get = False
    while time.time() - t0 < 14:
        for f in fr.drain(0.5):
            if not f: continue
            op = f[0]
            name, data = G.decode_room_event(f)
            if name:
                seq.append((round(time.time()-t0,2), name, len(data or b"")))
                if name == "get-activity":
                    d = fields(data); inner = fields(d[1][0])
                    print("GETACT fields", sorted(inner.keys()))
                    for kk in (1,2,3,4):
                        print("GETACT f%d" % kk, repr(inner.get(kk))[:120])
                    items = inner.get(5) or []; rooms = inner.get(6) or []
                    print("GETACT items", len(items), "rooms", len(rooms))
                    if items:
                        it = fields(items[0])
                        print("ITEM0 fields", sorted(it.keys()),
                              {k: (len(v[0]) if isinstance(v[0], bytes) else v[0]) for k, v in it.items()})
                        if 2 in it: print("ITEM0 pos", fields(it[2][0]))
                        if 3 in it: print("ITEM0 rot", fields(it[3][0]))
                    if rooms:
                        rm = fields(rooms[0])
                        print("ROOM0", {k: (len(v[0]) if isinstance(v[0], bytes) else v) for k, v in rm.items()})
            elif op == 6:
                seq.append((round(time.time()-t0,2), "JoinedRoom room=%d pids=%s" % (
                    struct.unpack(">i", f[2:6])[0],
                    [struct.unpack(">i", f[i:i+4])[0] for i in range(6, len(f)-3, 4)]), len(f)))
            elif G._is_tbugv(f):
                ln, m = L.read_varint(f, 1)
                payload = f[1+m+ln:]
                d = fields(payload)
                keys = []
                for raw in d.get(2) or []:
                    vf = fields(raw)
                    k = (vf.get(1) or [b""])[0]
                    keys.append(k.decode("utf-8", "replace") if isinstance(k, bytes) else str(k))
                seq.append((round(time.time()-t0,2), "tbugv vars=%s" % keys, len(f)))
            else:
                seq.append((round(time.time()-t0,2), "op%d" % op, len(f)))
        if not sent_get and time.time() - t0 > 3:
            for nm in ("init_pos", "init_day_night", "preset", "fetch_events", "activity/get"):
                sock.sendall(L.build_room_event_varint(nm, b""))
            sent_get = True
            seq.append((round(time.time()-t0,2), ">>init+activity/get terkirim", 0))
    for row in seq:
        print("SEQ", row)
    sock.close()
    print("PROBE_V304_OK")

asyncio.run(main())
