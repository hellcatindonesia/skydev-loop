#!/usr/bin/env python3
# Probe Freezing Fun server ASLI v284 akun tes Bartes.
# Matchmaking lobby3 -> reconnect -> shooter PossibleRewards/GameState/
# JoinLobby(team Default) -> amati GameStarted/Boss/Finish.
# Tanpa tembak/hit/powerup/collect reward. Quit hanya di akhir bila
# belum finish, agar tidak mengambil reward.
import asyncio, json, os, time
import house_template_probe as H
import lookup_uuid as L
RESULT={"events":[]}
def s(v): return v.decode('utf-8','replace') if isinstance(v,(bytes,bytearray)) else v
def dec(d):
 f=H.parse_pb(d or b''); out={"fields":sorted(f)}
 for k in sorted(f):
  vals=[]
  for x in f[k][:40]:
   if isinstance(x,(bytes,bytearray)):
    try: vals.append(x.decode('utf-8'))
    except Exception: vals.append({"hex":x.hex(),"fields":sorted(H.parse_pb(x))})
   else: vals.append(x)
  out[str(k)]=vals
 return out
def collect(viewer,t0):
 rows=[]
 for t,sf in H.subframes_since(t0,viewer):
  ev,d=H.ev_name(sf)
  if ev and ('matchmaking' in ev or ev in ('shooter','login')):
   rows.append({"t":round(t,3),"event":ev,"len":len(d or b''),"decoded":dec(d),"hex":(d or b'').hex()})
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
  sock.sendall(L.build_login_frame(jwt)); await asyncio.sleep(6)
  sock.sendall(L.build_room_event_varint('Analytics/deviceId',b'')); await asyncio.sleep(2)
  seen=set()
  def drain(viewer,t0,label):
   found=[]
   for r in collect(viewer,t0):
    key=(viewer,r['t'],r['event'],r['hex'])
    if key not in seen:
     seen.add(key); RESULT['events'].append({**r,'viewer':viewer}); found.append(r)
     print(label,json.dumps(r),flush=True)
   return found
  tpre=H.now()
  # PossibleRewards eid7 + GameState eid0 sebelum matchmaking.
  sock.sendall(L.build_room_event_varint('shooter',H.pb_int(1,7)))
  await asyncio.sleep(2); drain('T',tpre,'EV_PRE')
  sock.sendall(L.build_room_event_varint('shooter',b''))
  await asyncio.sleep(2); drain('T',tpre,'EV_PRE')
  t0=H.now(); RESULT['join_t']=t0
  # Matchmaking JoinLobby eid0 f3 LobbyType=3 FreezingFun.
  sock.sendall(L.build_room_event_varint('matchmaking',H.pb_int(3,3)))
  print('JOIN_LOBBY_FREEZING terkirim t=',t0,flush=True)
  match=None
  for i in range(30):
   await asyncio.sleep(2)
   for r in drain('T',t0,'EV'):
    if r['event']=='matchmaking_match_found': match=r
   if match: break
   sock.sendall(L.build_room_event_varint('matchmaking',H.pb_int(1,2)+H.pb_int(2,3)))
  if not match:
   sock.sendall(L.build_room_event_varint('matchmaking',H.pb_int(1,1)+H.pb_int(3,3)))
   await asyncio.sleep(3); drain('T',t0,'EV')
   print('MATCH_FOUND TIDAK ADA 60dtk, LeaveLobby terkirim',flush=True)
  else:
   f=H.parse_pb(bytes.fromhex(match['hex']))
   mhost=s(f[6][0]) if 6 in f else (s(f[2][0]) if 2 in f else host)
   mport=int(f[3][0]) if 3 in f else port
   print('RECONNECT_MATCH host=',mhost,'port=',mport,flush=True)
   sock2,pid2=L.tcp_connect(mhost,mport); reader2=H.Reader('M',sock2); reader2.start()
   t1=H.now(); sock2.sendall(L.build_login_frame(jwt)); await asyncio.sleep(6)
   sock2.sendall(L.build_room_event_varint('Analytics/deviceId',b''))
   drain('M',t1,'EV_MATCH')
   # Urutan client: PossibleRewards di popup, GameState saat scene,
   # JoinLobby team Default=2 sesudah start_match/scene siap.
   sock2.sendall(L.build_room_event_varint('shooter',H.pb_int(1,7)))
   await asyncio.sleep(2); drain('M',t1,'EV_MATCH')
   sock2.sendall(L.build_room_event_varint('shooter',b''))
   await asyncio.sleep(2); drain('M',t1,'EV_MATCH')
   sock2.sendall(L.build_room_event_varint('shooter',H.pb_int(1,1)+H.pb_int(2,2)))
   print('SHOOTER_JOIN_LOBBY team=Default terkirim',flush=True)
   finish=False; started=False
   # Amati sampai Finish, maks 240dtk sesudah JoinLobby shooter.
   for i in range(120):
    await asyncio.sleep(2)
    for r in drain('M',t1,'EV_MATCH'):
     d=H.parse_pb(bytes.fromhex(r['hex']))
     eid=int(d.get(1,[0])[0]) if r['event']=='shooter' and d.get(1) and isinstance(d[1][0],int) else 0
     if r['event']=='shooter' and eid==2: started=True
     if r['event']=='shooter' and eid==5: finish=True
    if finish: break
    if i in (15,30,60,90):
     sock2.sendall(L.build_room_event_varint('shooter',b''))
     print('SHOOTER_GAMESTATE ulang i=',i,flush=True)
   print('HASIL started=',started,'finish=',finish,flush=True)
   if not finish:
    sock2.sendall(L.build_room_event_varint('shooter',H.pb_int(1,6)))
    print('SHOOTER_QUIT terkirim tanpa collect reward',flush=True)
    await asyncio.sleep(3); drain('M',t1,'EV_MATCH')
   reader2.stop_flag.set(); sock2.close()
  reader.stop_flag.set(); sock.close()
 blob=json.dumps(RESULT,ensure_ascii=False)
 for sec in H.SECRETS:
  if sec and sec in blob: blob=blob.replace(sec,'<redacted>')
 print('RESULT_JSON:'+blob); return 0
if __name__=='__main__': raise SystemExit(asyncio.run(main()))
