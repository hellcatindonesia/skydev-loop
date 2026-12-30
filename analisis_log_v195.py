#!/usr/bin/env python3
import hashlib,hmac,os,re,secrets,time,urllib.request,json
BASE="https://skydev.apps.bot-hosting.cloud"; KEY=os.environ["PKXD_DEPLOY_KEY"]
ts=str(int(time.time())); nonce=secrets.token_hex(16)
sig=hmac.new(KEY.encode(),(ts+"."+nonce+".").encode(),hashlib.sha256).hexdigest()
req=urllib.request.Request(BASE+"/admin/api/log?lines=5000",headers={"X-PKXD-Admin":"1","X-Deploy-Timestamp":ts,"X-Deploy-Nonce":nonce,"X-Deploy-Signature":sig})
j=json.loads(urllib.request.urlopen(req,timeout=60).read())
lines=j.get("lines") or []
print("total baris",len(lines))
pat=re.compile(r"off-v194|diag188-sesi|login ok|tcp-close|house-v193|posisi-v171|multi-sesi|feather-send|ANOMALI|UNHANDLED|custom|onboard|diag188-musthave.*(login|init_pos|profile_update|account_created)")
def san(x):
    x=re.sub(r"[0-9a-f]{8}-[0-9a-f-]{27,}","<uid>",x)
    x=re.sub(r"[\w.+-]+@[\w-]+\.[\w.]+","<email>",x)
    x=re.sub(r"\b\d{1,3}(?:\.\d{1,3}){3}:\d+\b","<ip:port>",x)
    x=re.sub(r"eyJ[\w.-]+","<jwt>",x)
    return x[:500]
hits=[san(x) for x in lines if pat.search(x)]
for x in hits[-160:]: print(x)
print("hits",len(hits))
