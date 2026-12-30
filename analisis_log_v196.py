#!/usr/bin/env python3
import hashlib,hmac,os,re,secrets,time,urllib.request,json
BASE="https://skydev.apps.bot-hosting.cloud"; KEY=os.environ["PKXD_DEPLOY_KEY"]
ts=str(int(time.time())); nonce=secrets.token_hex(16)
sig=hmac.new(KEY.encode(),(ts+"."+nonce+".").encode(),hashlib.sha256).hexdigest()
req=urllib.request.Request(BASE+"/admin/api/log?lines=5000",headers={"X-PKXD-Admin":"1","X-Deploy-Timestamp":ts,"X-Deploy-Nonce":nonce,"X-Deploy-Signature":sig})
j=json.loads(urllib.request.urlopen(req,timeout=60).read())
lines=j.get("lines") or []
print("total baris",len(lines))
pat=re.compile(r"house-v193|house-v165|house-diag|multi-sesi|diag188-sesi|login ok|tcp-close|tcp-connect|posisi-v171|ANOMALI|UNHANDLED|mechanic-error|off-v19")
def san(x):
    x=re.sub(r"[0-9a-f]{8}-[0-9a-f-]{27,}","<uid>",x)
    x=re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+","<email>",x)
    x=re.sub(r"\b\d{1,3}(?:\.\d{1,3}){3}:\d+\b","<ip:port>",x)
    x=re.sub(r"eyJ[\w.-]+","<jwt>",x)
    return x[:600]
hits=[]
for i,x in enumerate(lines):
    if pat.search(x):
        hits.append(san(x))
        for y in lines[i+1:i+4]:
            if y.startswith("====="): break
            hits.append("  "+san(y))
for x in hits[-330:]: print(x)
print("hits",len(hits))
