#!/usr/bin/env python3
"""Setup Supabase private server PK XD v197 (jalan di GitHub Actions).

Secret dari env saja, tidak pernah dicetak:
SUPABASE_MGMT_TOKEN, SUPABASE_SERVICE_ROLE_KEY, SUPABASE_URL,
PKXD_DEPLOY_KEY. Membuat tabel pkxd_accounts + pkxd_youni_photos,
bucket publik youni-photos, tes upload, lalu mengirim URL+service
key ke VPS lewat endpoint bertanda tangan deployKey.
"""
import hashlib, hmac, json, os, secrets, sys, time, urllib.error, urllib.request

URL="https://drdnsshxocepdqatqcmz.supabase.co"  # project baru Bartes, abaikan secret URL lama
REF=URL.split("//")[1].split(".")[0]
MGMT=os.environ.get("SUPABASE_MGMT_TOKEN") or ""
KEYS=[("SERVICE_ROLE",os.environ.get("SUPABASE_SERVICE_ROLE_KEY") or ""),
      ("SERVICE",os.environ.get("SUPABASE_SERVICE_KEY") or "")]
KEYS=[(n,k) for n,k in KEYS if k]
KEY=KEYS[0][1] if KEYS else ""
print("supabase ref:",REF,"kunci tersedia:",[(n,len(k)) for n,k in KEYS])
DEPLOY=os.environ.get("PKXD_DEPLOY_KEY") or ""
VPS=(os.environ.get("PKXD_VPS_URL") or "https://skydev.apps.bot-hosting.cloud").rstrip("/")
BUCKET="youni-photos"
assert MGMT, "SUPABASE_MGMT_TOKEN kosong"
assert KEY, "SUPABASE_SERVICE_ROLE_KEY kosong"
assert len(DEPLOY)>=32, "PKXD_DEPLOY_KEY kosong/pendek"

def call(method,url,body=None,headers=None,raw=False):
    data=body if isinstance(body,bytes) else (json.dumps(body).encode() if body is not None else None)
    req=urllib.request.Request(url,data=data,method=method,headers=headers or {})
    try:
        with urllib.request.urlopen(req,timeout=60) as r:
            b=r.read(); return r.status,(b if raw else json.loads(b or b"{}"))
    except urllib.error.HTTPError as e:
        b=e.read()
        try: j=json.loads(b or b"{}")
        except Exception: j={"raw":b[:300].decode(errors="replace")}
        return e.code,j

_KEY_OK=[None]
def svc(method,path,body=None,ctype="application/json",extra=None,raw=False):
    # Kunci lama JWT: apikey+Bearer. Kunci baru sb_secret_: apikey
    # saja. Storage membalas HTTP 400 berisi statusCode 403 untuk
    # signature gagal, jadi isi body ikut menentukan retry.
    global KEY
    cands=[(n,k) for n,k in KEYS if _KEY_OK[0] in (None,n)] or KEYS
    for name,key in cands:
        for auth in (True,False):
            h={"apikey":key,"Content-Type":ctype}
            if auth: h["Authorization"]="Bearer "+key
            if extra: h.update(extra)
            st,j=call(method,URL+path,body,h,raw=raw)
            _bad=st in (401,403) or (isinstance(j,dict) and str(j.get("statusCode")) in ("401","403"))
            if not _bad:
                if _KEY_OK[0]!=name:
                    _KEY_OK[0]=name; KEY=key
                    print("kunci service yang diterima:",name,"auth_bearer=",auth)
                return st,j
    return st,j

# 0) token ini milik akun/project mana (hanya ref+nama, tanpa secret)
st,j=call("GET","https://api.supabase.com/v1/projects",None,
          {"Authorization":"Bearer "+MGMT})
print("mgmt projects:",st,[(p.get("id"),p.get("name"),p.get("status")) for p in j] if isinstance(j,list) else json.dumps(j)[:200])
st,j=call("GET","https://api.supabase.com/v1/projects/"+REF,None,
          {"Authorization":"Bearer "+MGMT})
print("mgmt project ref:",st,(j.get("id"),j.get("name"),j.get("status")) if isinstance(j,dict) else j)

# 1) tabel akun + metadata foto via Management API SQL
sql="""
create table if not exists public.pkxd_accounts (
  user_id text primary key,
  email text,
  nickname text,
  data jsonb not null default '{}'::jsonb,
  updated_at timestamptz not null default now()
);
create index if not exists pkxd_accounts_email_idx on public.pkxd_accounts (lower(email));
create table if not exists public.pkxd_youni_photos (
  file_id text primary key,
  user_id text,
  storage_path text,
  public_url text,
  bytes bigint,
  created_at timestamptz not null default now()
);
grant all on public.pkxd_accounts to service_role;
grant all on public.pkxd_youni_photos to service_role;
alter table public.pkxd_accounts enable row level security;
alter table public.pkxd_youni_photos enable row level security;
create or replace function public.pkxd_touch_updated_at() returns trigger as $$
begin new.updated_at=now(); return new; end; $$ language plpgsql;
drop trigger if exists pkxd_accounts_touch on public.pkxd_accounts;
create trigger pkxd_accounts_touch before update on public.pkxd_accounts
  for each row execute function public.pkxd_touch_updated_at();
"""
st,j=call("POST","https://api.supabase.com/v1/projects/%s/database/query"%REF,
          {"query":sql},{"Authorization":"Bearer "+MGMT,"Content-Type":"application/json"})
print("sql tabel:",st,json.dumps(j)[:300])
SQL_OK=st in (200,201)
print("sql ok:",SQL_OK)

# 2) bucket foto publik
st,j=svc("POST","/storage/v1/bucket",
         {"id":BUCKET,"name":BUCKET,"public":True,
          "file_size_limit":10485760,
          "allowed_mime_types":["image/jpeg","image/png","image/webp"]})
print("bucket buat:",st,json.dumps(j)[:200])
if st not in (200,201):
    st,j=svc("PUT","/storage/v1/bucket/"+BUCKET,
             {"public":True,"file_size_limit":10485760,
              "allowed_mime_types":["image/jpeg","image/png","image/webp"]})
    print("bucket update:",st,json.dumps(j)[:200])
    assert st in (200,201), "bucket gagal"
st,j=svc("GET","/storage/v1/bucket/"+BUCKET)
print("bucket cek:",st,"public=",j.get("public") if isinstance(j,dict) else j)
assert st==200 and j.get("public") is True

# 3) tes upload + baca publik
png=bytes.fromhex("89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c4890000000a49444154789c6360000000020001e221bc330000000049454e44ae426082")
st,j=svc("POST","/storage/v1/object/%s/_health/test.png"%BUCKET,png,
         ctype="image/png",extra={"x-upsert":"true"})
print("tes upload:",st,json.dumps(j)[:200]); assert st in (200,201)
st,b=call("GET","%s/storage/v1/object/public/%s/_health/test.png"%(URL,BUCKET),raw=True)
print("tes baca publik:",st,"bytes=",len(b) if isinstance(b,bytes) else b)
assert st==200 and b==png

# 4) kirim konfigurasi ke VPS bertanda tangan deployKey
body=json.dumps({"supabaseUrl":URL,"supabaseServiceKey":KEY,"supabaseBucket":BUCKET}).encode()
ts=str(int(time.time())); nonce=secrets.token_hex(16)
sig=hmac.new(DEPLOY.encode(),(ts+"."+nonce+".").encode()+body,hashlib.sha256).hexdigest()
st,j=call("POST",VPS+"/admin/api/supabase-config",body,{
    "X-PKXD-Admin":"1","X-Deploy-Timestamp":ts,"X-Deploy-Nonce":nonce,
    "X-Deploy-Signature":sig,"Content-Type":"application/json"})
print("kirim config VPS:",st,json.dumps(j)[:300]); assert st==200 and j.get("ok")

# 5) verifikasi tabel terisi sinkron akun dari VPS
time.sleep(3)
st,j=svc("GET","/rest/v1/pkxd_accounts?select=user_id",extra={"Prefer":"count=exact"})
print("tabel pkxd_accounts rows:",len(j) if isinstance(j,list) else j)
st,j=call("GET",VPS+"/health")
print("health VPS:",st,json.dumps(j))
print("SETUP SUPABASE v197 ref=%s bucket=%s sql_ok=%s"%(REF,BUCKET,SQL_OK))
assert SQL_OK, "tabel belum dibuat: token mgmt tidak punya privileges SQL"
