#!/usr/bin/env python3
# Probe kalender server ASLI v276 akun tes, READ-ONLY:
# time + offerCap GetCapStatus + progressiveStore GetProgress
# untuk daily-calendar-xmas-2026 dan pass-xmas-2026 + STRKS.
# Tanpa claim/buy/collect apa pun.
import asyncio, json, os, time
import house_template_probe as H
import lookup_uuid as L
RESULT={"events":[],"requests":[]}
WANT=('offerCap','progressiveStore','time','STRKS','login')
def s(v): return v.decode('utf-8','replace') if isinstance(v,(bytes,bytearray)) else v
def dec(d,depth=0):
 f=H.parse_pb(d or b''); out={}
 for k in sorted(f):
  vals=[]
  for x in f[k][:8]:
   if isinstance(x,(bytes,bytearray)):
    txt=s(x)
    if depth<3 and x and all(32<=ord(c)<127 for c in txt) and len(txt)>=3:
     vals.append(txt)
    elif depth<3 and x:
     vals.append(dec(bytes(x),depth+1))
    else:
     vals.append(txt)
   else:
    vals.append(x)
  out[str(k)]=vals
 return out
def collect(t0,seen):
 rows=[]
 for t,sf in H.subframes_since(t0,'T'):
  ev,d=H.ev_name(sf)
  if ev in WANT:
   key=(t,ev,(d or b'').hex())
   if key in seen: continue
   seen.add(key)
   rows.append({"t":t,"event":ev,"len":len(d or b''),"decoded":dec(d),"hex":(d or b'').hex()})
 return rows
async def main():
 email=os.getenv('PROBE_EMAIL','').strip(); password=os.getenv('PROBE_PASSWORD','')
 if not email or not password: print('[!] env kredensial wajib'); return 1
 H.SECRETS.extend([email,password]); L.VERSION,L.GAME_PROTOCOL='1.95.4','1.95.0'
 L.HEADERS_BASE={**L.HEADERS_BASE,'X-Protocol-Version':'1.95.0'}
 async with L.AsyncSession(impersonate='chrome110',verify=False) as session:
  jwt=await L.login_only(email,password,'',session)
  if not jwt: print('LOGIN GAGAL'); return 1
  H.SECRETS.append(jwt); alloc=await L.allocate(jwt,session)
  host,port=L.find_host_port(alloc)
  RESULT['alloc']={k:alloc.get(k) for k in ('successful','gameServerId','gameServerEngine','gameServerProtocolVersion','gameServerAddress','gameServerHosts','gameServerPort','gameServerUdpPort','gameServerType','gameServerDatacenterId') if k in alloc}
  print('ALLOC',json.dumps(RESULT['alloc']),flush=True)
  sock,pid=L.tcp_connect(host,port); reader=H.Reader('T',sock); reader.start()
  t_login=H.now(); sock.sendall(L.build_login_frame(jwt)); await asyncio.sleep(6)
  sock.sendall(L.build_room_event_varint('Analytics/deviceId',b'')); await asyncio.sleep(2)
  seen=set()
  for r in collect(t_login,seen):
   RESULT['events'].append(r); print('EV_LOGIN',json.dumps(r),flush=True)
  reqs=[
   ('time',b''),
   ('offerCap',H.pb_str(2,'daily-calendar-xmas-2026')),
   ('progressiveStore',H.pb_str(2,'daily-calendar-xmas-2026')),
   ('offerCap',H.pb_str(2,'pass-xmas-2026')),
   ('progressiveStore',H.pb_str(2,'pass-xmas-2026')),
   ('STRKS',b''),
  ]
  for name,payload in reqs:
   t0=H.now(); RESULT['requests'].append({"t":t0,"event":name,"hex":payload.hex(),"epoch":time.time()})
   sock.sendall(L.build_room_event_varint(name,payload))
   print('REQ',name,payload.hex(),'epoch',time.time(),flush=True)
   await asyncio.sleep(3)
   for r in collect(t_login,seen):
    RESULT['events'].append(r); print('EV',json.dumps(r),flush=True)
  await asyncio.sleep(3)
  for r in collect(t_login,seen):
   RESULT['events'].append(r); print('EV_AKHIR',json.dumps(r),flush=True)
  reader.stop_flag.set(); sock.close()
 blob=json.dumps(RESULT,ensure_ascii=False)
 for sec in H.SECRETS:
  if sec and sec in blob: blob=blob.replace(sec,'<redacted>')
 print('RESULT_JSON:'+blob); return 0
if __name__=='__main__': raise SystemExit(asyncio.run(main()))
