#!/usr/bin/env python3
"""Analisis log VPS PK XD v186 TANPA mencetak data sensitif.

Jalan di GitHub Actions runner (repo publik): fetch log bertanda tangan
HMAC deployKey, cetak HANYA struktur aman:
timestamp, kategori blok, route/eid/panjang frame, path katalog +
status + latensi, urutan frame init, titik putus, ANOMALI/UNHANDLED,
request HTTP gagal/lambat.

TIDAK PERNAH mencetak: email, nick, uid, token, IP, password, PIN,
deployKey, hex payload, isi protobuf string, header, body.
Ekstraksi whitelist per kategori; kategori tak dikenal hanya
hitungan + k=v numerik/bool dari daftar kunci aman.

Mode lokal uji: --file <log.txt> (tidak fetch).
"""
import ast, hashlib, hmac, json, os, re, secrets, sys, time, urllib.request
from collections import Counter, defaultdict
from datetime import datetime

BASE = os.environ.get("PKXD_VPS_URL", "https://skydev.apps.bot-hosting.cloud").rstrip("/")
KEY = os.environ.get("PKXD_DEPLOY_KEY", "")

HDR = re.compile(r"^===== \[(\d{4}-\d{2}-\d{2} \d{2}:\d{2}:\d{2}\.\d{3}) \+(\d+)ms\] #(\d+) (\S+) =====$")
SAFE_NUM_KEYS = {
    "len", "eid", "opcode", "pid", "status", "slot", "count", "total",
    "jumlah", "pemain", "anggota", "items", "entries", "unique", "daun",
    "bytes", "byte_dihapus", "file", "stage", "progress", "level",
    "nickname_len", "data_len", "relay_ke", "total_c", "anomali",
    "pending", "price_iap_diubah", "slot_rumah", "pemain_lain",
    "loginCount", "nameChanges", "coins", "gems",
}
KEYWORDS = ["GAGAL", "DITOLAK", "ditolak", "MACET", "TIDAK TERJAWAB",
            "negative-cache", "prewarm", "upstream", "timeout",
            "error", "habis", "selesai", "berhasil", "BARU", "OK"]


def fetch_log():
    if len(KEY) < 32:
        sys.exit("PKXD_DEPLOY_KEY belum diset / kurang dari 32 karakter")
    path = "/admin/api/log?lines=5000"
    ts = str(int(time.time())); nonce = secrets.token_hex(16)
    sig = hmac.new(KEY.encode(), ("%s.%s." % (ts, nonce)).encode(),
                   hashlib.sha256).hexdigest()
    req = urllib.request.Request(BASE + path, method="GET", headers={
        "X-PKXD-Admin": "1", "X-Deploy-Timestamp": ts,
        "X-Deploy-Nonce": nonce, "X-Deploy-Signature": sig})
    with urllib.request.urlopen(req, timeout=60) as r:
        return json.loads(r.read().decode())


def parse_blocks(lines):
    blocks, cur = [], None
    for ln in lines:
        m = HDR.match(ln)
        if m:
            if cur:
                blocks.append(cur)
            cur = {"ts": m.group(1), "elapsed_ms": int(m.group(2)),
                   "n": int(m.group(3)), "kind": m.group(4), "body": []}
        elif cur is not None:
            cur["body"].append(ln)
    if cur:
        blocks.append(cur)
    for b in blocks:
        b["text"] = "\n".join(b["body"]).strip()
        try:
            b["dt"] = datetime.strptime(b["ts"], "%Y-%m-%d %H:%M:%S.%f")
        except Exception:
            b["dt"] = None
    return blocks


def _path(tok):
    tok = tok.split("?")[0]
    return tok if re.fullmatch(r"/[A-Za-z0-9._\-/]*", tok) else "<path-aneh>"


def _exc_class(text):
    m = re.search(r"\b([A-Z][A-Za-z0-9_]*(?:Error|Exception|Timeout|Interrupt))\b", text)
    return m.group(1) if m else None


def _trace_frames(text):
    out = []
    for m in re.finditer(r'File "[^"]*", line (\d+), in ([A-Za-z0-9_]+)', text):
        out.append("%s:%s" % (m.group(2), m.group(1)))
    return out


def _fkeys(text):
    head = text.split(" | ")[0]
    return sorted({int(x) for x in re.findall(r"\bf(\d+)=", head)})


def safe_fields(b):
    """Return string field aman untuk satu blok (whitelist ketat)."""
    kind, t = b["kind"], b["text"]
    first = t.splitlines()[0] if t else ""

    if kind == "FRAME-IN":
        m = re.match(r"#(\d+) name=(\S+) eid=(\S+) len=(\d+)", first)
        if m:
            return "seq=%s name=%s eid=%s len=%s f=%s" % (
                m.group(1), m.group(2), m.group(3), m.group(4), _fkeys(first))
    elif kind == "FRAME-OUT":
        m = re.match(r"(\S+) -> (\S+) eid=(\S+) len=(\d+)", first)
        if m:
            return "%s -> %s eid=%s len=%s f=%s" % (
                m.group(1), m.group(2), m.group(3), m.group(4), _fkeys(first))
    elif kind == "feather-event":
        m = re.match(r"opcode=(\d+) name=(\S+) data_len=(\d+)", first)
        if m:
            return "opcode=%s name=%s data_len=%s" % m.groups()
    elif kind == "feather":
        m = re.match(r"opcode=(\d+) len=(\d+)", first)
        if m:
            return "opcode=%s len=%s" % m.groups()
    elif kind == "feather-send":
        if first.startswith("Connected"):
            m = re.search(r"playerId=(\d+)", first)
            return "Connected pid=%s" % (m.group(1) if m else "?")
        if first.startswith("login ok"):
            isnew = re.search(r"isNew=(\S+)", first)
            isonb = re.search(r"isOnboarding=(\S+)", first)
            nicklen = re.search(r"nickname_len=(\d+)", first)
            steps = re.search(r"steps=\[(.*?)\]", first)
            nsteps = len([s for s in steps.group(1).split(",") if s.strip()]) if steps else "?"
            return "login-ok isNew=%s isOnboarding=%s steps_jumlah=%s nickname_len=%s" % (
                isnew.group(1) if isnew else "?", isonb.group(1) if isonb else "?",
                nsteps, nicklen.group(1) if nicklen else "?")
        m = re.match(r"opcode=(\d+) (\S+) -> (\S+) len=(\d+)", first)
        if m:
            return "opcode=%s %s -> %s len=%s" % m.groups()
    elif kind == "katalog-v185":
        parts = []
        pm = re.search(r"(/[A-Za-z0-9._\-/]+)", first)
        if pm:
            parts.append("path=" + _path(pm.group(1)))
        mm = re.match(r"req (\w+) ", first)
        if mm:
            parts.append("method=" + mm.group(1))
        sm = re.search(r"-> (\d{3})\b", first)
        if sm:
            parts.append("status=" + sm.group(1))
        um = re.search(r"upstream (\d{3})\b", first)
        if um:
            parts.append("upstream_status=" + um.group(1))
        lm = re.search(r"\blen=(\d+)", first)
        if lm:
            parts.append("len=" + lm.group(1))
        lat = re.search(r"([\d.]+)dtk", first)
        if lat:
            parts.append("latensi_dtk=" + lat.group(1))
        for kw in ("GAGAL", "negative-cache", "prewarm", "upstream", "cache disk", "selesai"):
            if kw in first:
                parts.append("[" + kw + "]")
        ec = _exc_class(t)
        if ec:
            parts.append("exc=" + ec)
        return " ".join(parts) or "(katalog tanpa field dikenal)"
    elif kind == "config-portal-v165":
        m = re.match(r"(\w+) (\S+) host=\S+ file_lokal=(\S+) header=(\S+)", first)
        if m:
            return "%s %s file_lokal=%s header=%s" % (
                m.group(1), _path(m.group(2)), m.group(3), m.group(4))
    elif kind == "ANOMALI-THUMB":
        m = re.match(r"(\w+) (\S+)", first)
        if m:
            return "%s %s" % (m.group(1), _path(m.group(2)))
    elif kind == "store-tree-v132":
        m = re.match(r"HTTP (\S+) -> (\d{3}) len=(\d+)", first)
        if m:
            return "%s status=%s len=%s" % (_path(m.group(1)), m.group(2), m.group(3))
    elif kind == "tcp-connect":
        return "connect"
    elif kind == "tcp-close":
        ec = _exc_class(t)
        return "close exc=%s" % (ec or "bersih/tanpa-error")
    elif kind in ("tcp-badframe",):
        m = re.search(r"len=(\d+)", first)
        return "badframe len=%s" % (m.group(1) if m else "?")
    elif kind.startswith("auth-"):
        parts = []
        for kw in ("OK", "BARU", "pending-link", "linked", "akun-baru-dari-register-standalone",
                   "token tak dikenal", "tanpa sesi lama", "tanpa token lama"):
            if kw in first:
                parts.append("[" + kw + "]")
        tm = re.search(r"types=\[([^\]]*)\]", first)
        if tm:
            types = re.findall(r"'([a-z_]+)'", tm.group(1))
            parts.append("types=%s" % types)
        gm = re.search(r"guest_buttons=(\S+)", first)
        if gm:
            parts.append("guest_buttons=" + gm.group(1))
        return " ".join(parts) or "(auth tanpa penanda dikenal)"
    elif kind == "allocation-v164":
        pm = re.search(r"path=(\S+)", first)
        rm = re.search(r"room=([A-Za-z0-9_\-]+)", first)
        pr = re.search(r"private=(\S+)", first)
        return "path=%s room=%s private=%s" % (
            _path(pm.group(1)) if pm else "?", rm.group(1) if rm else "?",
            pr.group(1) if pr else "?")
    elif kind == "youni-v129":
        m = re.match(r"(\w+) (/\S*)", first)
        if m:
            km = re.search(r"keys=([A-Za-z0-9_,]*)", first)
            return "%s %s keys=%s" % (m.group(1), _path(m.group(2)),
                                       km.group(1) if km else "-")
        w = first.split(" ")[0] if first else ""
        return "aksi=%s" % (w if re.fullmatch(r"[a-z][a-z0-9_\-]*", w) else "?")
    elif kind == "RINGKASAN-SESI":
        head = first.split(" | ")[0]
        parts = []
        rm = re.search(r"reason=(\S+)", head)
        if rm:
            parts.append("reason=" + rm.group(1))
        for label in ("frame_in", "frame_out", "spam_dihitung", "jalur_add_petdata"):
            dm = re.search(label + r"=(\{[^}]*\})", head)
            if dm:
                try:
                    d = ast.literal_eval(dm.group(1))
                    d = {k: v for k, v in d.items()
                         if re.fullmatch(r"[A-Za-z0-9_/\-]+", str(k))
                         and isinstance(v, int)}
                    parts.append("%s=%s" % (label, d))
                except Exception:
                    parts.append(label + "=<tak-terparse>")
        for k in ("anomali", "pending", "buy_pet_pod"):
            km = re.search(r"\b" + k + r"=(\S+)", head)
            if km:
                parts.append("%s=%s" % (k, km.group(1)))
        return " ".join(parts)
    elif kind == "ANOMALI":
        m = re.search(r"request TIDAK TERJAWAB >2dtk #(\d+) name=(\S+) eid=(\S+)", first)
        if m:
            return "TIDAK-TERJAWAB seq=%s name=%s eid=%s" % m.groups()
        m = re.search(r"MACET ([a-z0-9\-]+)", first)
        if m:
            return "MACET label=%s" % m.group(1)
        m = re.search(r"mechanic-error name=(\S+)", first)
        if m:
            return "mechanic-error name=%s exc=%s" % (m.group(1), _exc_class(t) or "?")
        w = first.split(" ")[0] if first else ""
        nums = {k: v for k, v in re.findall(r"\b([A-Za-z_]+)=(-?\d+)\b", first)
                if k in SAFE_NUM_KEYS}
        return "label=%s %s" % (
            w if re.fullmatch(r"[a-z][a-z0-9_\-]*", w) else "?",
            " ".join("%s=%s" % kv for kv in sorted(nums.items())))
    elif "UNHANDLED" in kind or kind == "npc-v129":
        m = re.search(r"name=(\S+) eid=(\d+)", first)
        if m:
            return "name=%s eid=%s" % m.groups()
        m = re.search(r"eid=(\d+) resp=(\d+)", first)
        if m:
            return "eid=%s resp=%s" % m.groups()
        return "(unhandled tanpa name/eid)"
    elif kind in ("mechanic-error", "route-error", "diag-error",
                  "udp-error", "mechanic-send-error"):
        nm = re.search(r"name=(\S+)", first)
        frames = _trace_frames(t)
        return "name=%s exc=%s traceback=%s" % (
            nm.group(1) if nm else "-", _exc_class(t) or "?",
            " <- ".join(frames[-4:]) if frames else "-")
    elif kind == "log-v186":
        m = re.search(r"byte_dihapus=(\d+) file=(\d+)", first)
        return "log-dibersihkan byte_dihapus=%s file=%s" % m.groups() if m else "log-dibersihkan"

    # Fallback generik: hanya k=v numerik/bool kunci aman + kata kunci +
    # token pertama bila kata kecil polos (bukan nick/uid/email).
    nums = {k: v for k, v in re.findall(r"\b([A-Za-z_]+)=(-?\d+|True|False)\b", first)
            if k in SAFE_NUM_KEYS}
    parts = []
    w = first.split(" ")[0] if first else ""
    if re.fullmatch(r"[a-z][a-z0-9_\-]{2,40}", w):
        parts.append("awal=" + w)
    parts += ["%s=%s" % kv for kv in sorted(nums.items())]
    kws = [kw for kw in KEYWORDS if kw in first]
    if kws:
        parts.append("kata=" + ",".join(kws))
    ec = _exc_class(t)
    if ec:
        parts.append("exc=" + ec)
    frames = _trace_frames(t)
    if frames:
        parts.append("traceback=" + " <- ".join(frames[-4:]))
    parts.append("body_chars=%d" % len(t))
    return " ".join(parts)


def main():
    if len(sys.argv) > 2 and sys.argv[1] == "--file":
        lines = open(sys.argv[2], encoding="utf-8", errors="replace").read().splitlines()
        meta = {"server": "(file lokal)", "logMode": "?", "ok": True}
    else:
        j = fetch_log()
        lines = j.get("lines") or []
        meta = {"server": j.get("server"), "logMode": j.get("logMode"), "ok": j.get("ok")}
    blocks = parse_blocks(lines)

    print("=== META ===")
    print("server=%s logMode=%s ok=%s lines=%d blocks=%d" % (
        meta["server"], meta["logMode"], meta["ok"], len(lines), len(blocks)))
    if blocks:
        print("rentang_waktu_server=%s .. %s" % (blocks[0]["ts"], blocks[-1]["ts"]))
        print("catatan: timestamp = jam server VPS (bukan WIB klien).")
    kinds = Counter(b["kind"] for b in blocks)
    print("kategori=%s" % dict(sorted(kinds.items())))

    print("\n=== TIMELINE AMAN (semua blok) ===")
    prev_dt = None
    for b in blocks:
        gap = ""
        if prev_dt and b["dt"]:
            d = (b["dt"] - prev_dt).total_seconds()
            if d >= 2.0:
                gap = "  <-- jeda %.1fdtk dari blok sebelumnya" % d
        prev_dt = b["dt"] or prev_dt
        print("%s #%d %s | %s%s" % (b["ts"][11:], b["n"], b["kind"],
                                    safe_fields(b), gap))

    # --- Katalog ---
    print("\n=== KATALOG (per path) ===")
    kat = defaultdict(list)
    for b in blocks:
        if b["kind"] != "katalog-v185":
            continue
        pm = re.search(r"(/[A-Za-z0-9._\-/]+)", b["text"])
        sm = re.search(r"-> (\d{3})\b", b["text"])
        lat = re.search(r"([\d.]+)dtk", b["text"])
        kat[_path(pm.group(1)) if pm else "?"].append(
            (b["ts"][11:], sm.group(1) if sm else "-",
             float(lat.group(1)) if lat else None,
             "GAGAL" in b["text"], "negative-cache" in b["text"]))
    if not kat:
        print("(tidak ada request katalog tercatat)")
    for path in sorted(kat):
        rows = kat[path]
        lats = [r[2] for r in rows if r[2] is not None]
        print("%s n=%d status=%s latensi_maks=%s gagal=%d negcache=%d pertama=%s terakhir=%s" % (
            path, len(rows), dict(Counter(r[1] for r in rows)),
            ("%.2fdtk" % max(lats)) if lats else "-",
            sum(1 for r in rows if r[3]), sum(1 for r in rows if r[4]),
            rows[0][0], rows[-1][0]))

    print("\n=== HTTP GAGAL / LAMBAT (yang tercatat di mode ringkas) ===")
    print("catatan: blok http/http-response/feather dibuang mode ringkas;")
    print("route HTTP lain hanya terlihat lewat log auth/config/katalog/dll.")
    n_bad = 0
    for b in blocks:
        sf = safe_fields(b)
        bad = False
        if b["kind"] == "katalog-v185":
            sm = re.search(r"status=(\d{3})", sf)
            lat = re.search(r"latensi_dtk=([\d.]+)", sf)
            bad = (sm and sm.group(1) != "200") or (lat and float(lat.group(1)) > 1.0) \
                or "GAGAL" in sf
        elif b["kind"] == "config-portal-v165":
            bad = "file_lokal=False" in sf
        elif b["kind"] == "store-tree-v132":
            sm = re.search(r"status=(\d{3})", sf)
            bad = bool(sm and sm.group(1) != "200")
        elif b["kind"] in ("route-error", "ANOMALI-THUMB"):
            bad = True
        if bad:
            n_bad += 1
            print("%s #%d %s | %s" % (b["ts"][11:], b["n"], b["kind"], sf))
    if not n_bad:
        print("(tidak ada)")

    # --- Urutan frame + titik putus ---
    print("\n=== URUTAN FRAME INIT & TITIK PUTUS ===")
    fin = []
    for b in blocks:
        if b["kind"] == "FRAME-IN":
            m = re.match(r"#(\d+) name=(\S+) eid=(\S+) len=(\d+)", b["text"])
            if m:
                fin.append((b, int(m.group(1)), m.group(2), m.group(3), int(m.group(4))))
    fout = []
    for b in blocks:
        if b["kind"] == "FRAME-OUT":
            m = re.match(r"(\S+) -> (\S+) eid=(\S+) len=(\d+)", b["text"])
            if m:
                fout.append((b, m.group(1), m.group(2), m.group(3), int(m.group(4))))
    print("frame_in_total=%d frame_out_total=%d" % (len(fin), len(fout)))
    print("rantai FRAME-IN (seq:name/eid):")
    print("  " + " ".join("%d:%s/%s" % (s, nm, e) for _, s, nm, e, _ in fin))
    print("rantai FRAME-OUT (req->resp/eid):")
    print("  " + " ".join("%s->%s/%s" % (r, rp, e) for _, r, rp, e, _ in fout))

    names_in = [nm for _, _, nm, _, _ in fin]
    print("login_feather=%s init_pos_in=%s C_pertama=%s tcp_connect=%d tcp_close=%d" % (
        any(b["kind"] == "feather-event" and "name=login" in b["text"] for b in blocks),
        "init_pos" in names_in,
        any("C-pertama" in b["text"] for b in blocks),
        kinds.get("tcp-connect", 0), kinds.get("tcp-close", 0)))

    pu = [(i, x) for i, x in enumerate(fin)
          if x[2] == "profile_update" and x[3] == "10"]
    if pu:
        i, (b, seq, nm, e, ln) = pu[-1]
        print("profile_update eid10 TERAKHIR: indeks_frame_in=%d/%d seq=%d ts=%s len=%d" % (
            i + 1, len(fin), seq, b["ts"], ln))
        after = fin[i + 1:i + 21]
        print("frame_in_sesudah_eid10 (maks 20): %s" % (
            " ".join("%d:%s/%s" % (s, n2, e2) for _, s, n2, e2, _ in after)
            or "(TIDAK ADA - putus persis sesudah profile_update eid10)"))
        out_after = [x for x in fout if x[0]["n"] > b["n"]]
        print("frame_out_sesudah_eid10: %s" % (
            " ".join("%s->%s/%s" % (r, rp, e2) for _, r, rp, e2, _ in out_after[:20])
            or "(tidak ada)"))
        kat_after = [x for x in blocks if x["n"] > b["n"] and x["kind"] == "katalog-v185"]
        print("katalog_sesudah_eid10=%d %s" % (len(kat_after), [
            (x["ts"][11:], safe_fields(x)) for x in kat_after[:10]]))
        closes = [x for x in blocks if x["kind"] == "tcp-close" and x["n"] > b["n"]]
        for c in closes:
            d = (c["dt"] - b["dt"]).total_seconds() if c["dt"] and b["dt"] else None
            print("tcp-close sesudah eid10: ts=%s jeda=%s %s" % (
                c["ts"], ("%.1fdtk" % d) if d is not None else "?", safe_fields(c)))
    else:
        print("profile_update eid10: TIDAK ADA di log ini")

    if fin:
        b, seq, nm, e, ln = fin[-1]
        print("frame_in_terakhir: seq=%d %s/eid%s ts=%s len=%d" % (seq, nm, e, b["ts"], ln))
    if fout:
        b, r, rp, e, ln = fout[-1]
        print("frame_out_terakhir: %s->%s/eid%s ts=%s len=%d" % (r, rp, e, b["ts"], ln))
    if blocks:
        b = blocks[-1]
        print("blok_terakhir: %s #%d %s | %s" % (b["ts"], b["n"], b["kind"], safe_fields(b)))

    gaps = []
    for a, b in zip(blocks, blocks[1:]):
        if a["dt"] and b["dt"]:
            gaps.append(((b["dt"] - a["dt"]).total_seconds(), a, b))
    gaps.sort(key=lambda x: -x[0])
    print("jeda_terbesar_antar_blok:")
    for d, a, b in gaps[:5]:
        print("  %.1fdtk sesudah #%d %s (%s) -> #%d %s (%s)" % (
            d, a["n"], a["kind"], a["ts"][11:], b["n"], b["kind"], b["ts"][11:]))

    print("\n=== ANOMALI / UNHANDLED / ERROR ===")
    n_err = 0
    for b in blocks:
        if ("ANOMALI" in b["kind"] or "UNHANDLED" in b["kind"]
                or b["kind"].endswith("-error") or b["kind"] == "tcp-badframe"):
            n_err += 1
            print("%s #%d %s | %s" % (b["ts"][11:], b["n"], b["kind"], safe_fields(b)))
    if not n_err:
        print("(tidak ada)")
    print("\nSELESAI_ANALISIS blocks=%d" % len(blocks))


if __name__ == "__main__":
    main()
