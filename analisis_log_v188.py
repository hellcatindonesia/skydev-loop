import hashlib, hmac, json, os, re, secrets, time, urllib.request
BASE = os.environ["PKXD_VPS_URL"].rstrip("/"); KEY = os.environ["PKXD_DEPLOY_KEY"]
ts = str(int(time.time())); nonce = secrets.token_hex(16)
sig = hmac.new(KEY.encode(), ("%s.%s." % (ts, nonce)).encode(), hashlib.sha256).hexdigest()
req = urllib.request.Request(BASE + "/admin/api/log?lines=5000", method="GET",
    headers={"X-PKXD-Admin": "1", "X-Deploy-Timestamp": ts,
             "X-Deploy-Nonce": nonce, "X-Deploy-Signature": sig})
j = json.loads(urllib.request.urlopen(req, timeout=30).read().decode())
lines = j.get("lines") or []
print("total_lines", len(lines), "server", j.get("server"), "logMode", j.get("logMode"))
def red(ln):
    ln = re.sub(r"([0-9a-f]{8})-[0-9a-f-]{27,}", r"\1-<uuid>", ln)
    ln = re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+", "<email>", ln)
    ln = re.sub(r"\b\d{1,3}(?:\.\d{1,3}){3}(?::\d+)?\b", "<ip>", ln)
    ln = re.sub(r"(?i)(password|token|jwt|authorization|signature)[=: ]+\S+", r"\1=<redacted>", ln)
    ln = re.sub(r"(hex|full_hex)=[0-9a-f]{32,}", r"\1=<redacted>", ln)
    ln = re.sub(r"\b[0-9a-f]{64,}\b", "<hex>", ln)
    return ln[:700]
hdr = re.compile(r"^===== \[(\S+) (\d\d:\d\d:\d\d\.\d+) \+(\d+)ms\] #(\d+) (\S+) =====$")
blocks = []; cur = None
for ln in lines:
    m = hdr.match(ln)
    if m:
        cur = [m.group(2), int(m.group(3)), int(m.group(4)), m.group(5), []]; blocks.append(cur)
    elif cur is not None and ln.strip():
        cur[4].append(ln)
print("blocks", len(blocks))
if blocks: print("first", blocks[0][:4], "last", blocks[-1][:4])
from collections import Counter
print("kinds", Counter(b[3] for b in blocks).most_common(40))
print("=== SEMUA BLOK (redacted) ===")
for t, ms, n, k, body in blocks:
    print(t, "+%dms" % ms, "#%d" % n, k, " | ".join(red(x) for x in body[:6]))
