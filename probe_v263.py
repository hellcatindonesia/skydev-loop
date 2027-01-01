#!/usr/bin/env python3
# Probe matchmaking Crazy Run server ASLI v263 akun tes.
# JoinLobby lobby0, amati lobby_state/match_found/allocation_failed,
# bila match_found reconnect ke server match + login, amati start_match.
# Tanpa crazy-run join/finish, tanpa reward. LeaveLobby bila belum match.
import asyncio, json, os, time
import house_template_probe as H
import lookup_uuid as L
RESULT={"events":[]}
def s(v): return v.decode('utf-8','replace') if isinstance(v,(bytes,bytearray)) else v
def dec(name,d):
 f=H.parse_pb(d or b''); out={"fields":sorted(f)}
 for k in sorted(f): out[str(k)]=[s(x) if isinstance(x,(bytes,bytearray)) else x for x in f[k][:4]]
 return out
def collect(viewer,t0):
 rows=[]
 for t,sf in H.subframes_since(t0,viewer):
  ev,d=H.ev_name(sf)
  if ev and ('matchmaking' in ev or ev.startswith('crazy-run') or ev in ('login','STRKS','time','tbulv','tbulvb')):
   rows.append({"t":t,"event":ev,"len":len(d or b''),"decoded":dec(ev,d),"hex":(d or b'').hex()})
 return rows
async def main():
 email=os.getenv('PROBE_EMAIL','').strip(); password=os.getenv('PROBE_PASSWORD','')
 if not email or not password: print('[!] env kredensial wajib'); return 1
 H.SECRETS.extend([email,password]); L.VERSION,L.GAME_PROTOCOL='1.95.4','1.95.0'
 L.HEADERS_BASE={**L.HEADERS_BASE,'X-Protocol-Version':'1.95.0'}
 async with L.AsyncSession(impersonate='chrome110',verify=False) as session:
  jwt=await L.login_only(email,password,'',session)
  if not jwt: print('LOGIN GAGAL'); return 1
  H.SECRETS.append(jwt); uid=H.jwt_user_id(jwt); alloc=await L.allocate(jwt,session)
  host,port=L.find_host_port(alloc)
  RESULT['alloc']={k:alloc.get(k) for k in ('successful','gameServerId','gameServerEngine','gameServerProtocolVersion','gameServerAddress','gameServerHosts','gameServerPort','gameServerUdpPort','gameServerType','gameServerDatacenterId') if k in alloc}
  print('ALLOC',json.dumps(RESULT['alloc']),flush=True)
  sock,pid=L.tcp_connect(host,port); reader=H.Reader('T',sock); reader.start()
  sock.sendall(L.build_login_frame(jwt)); tlogin=H.now(); await asyncio.sleep(6)
  sock.sendall(L.build_room_event_varint('Analytics/deviceId',b'')); await asyncio.sleep(6)
  print('OBSERVE_LOGIN_TANPA_STRKS 12dtk',flush=True)
  for r in collect('T',tlogin):
   if r['event'] in ('STRKS','time','login'): RESULT['events'].append(r); print('EV_LOGIN',json.dumps(r),flush=True)
  sock.sendall(L.build_room_event_varint('time',b'')); print('TIME terkirim',flush=True); await asyncio.sleep(2)
  ts=H.now(); sock.sendall(L.build_room_event_varint('STRKS',b'')); print('STRKS terkirim',flush=True); await asyncio.sleep(3)
  for r in collect('T',ts): RESULT['events'].append(r); print('EV_STREAK',json.dumps(r),flush=True)
  t0=H.now(); RESULT['join_t']=t0
  # JoinLobbyRequest eid0 + LobbyType0: keduanya proto3 default -> kosong
  sock.sendall(L.build_room_event_varint('matchmaking',b''))
  print('JOIN_LOBBY_CRAZYRUN terkirim t=',t0,flush=True)
  match=None; seen=set()
  for i in range(23):
   await asyncio.sleep(2)
   rows=collect('T',t0)
   for r in rows:
    key=(r['t'],r['event'],r['hex'])
    if key not in seen:
     seen.add(key); RESULT['events'].append(r); print('EV',json.dumps(r),flush=True)
     if r['event']=='matchmaking_match_found': match=r
   if match: break
   # GetLobbyState eid2, LobbyType f2=0 absen
   sock.sendall(L.build_room_event_varint('matchmaking',H.pb_int(1,2)))
  if not match:
   # LeaveLobby eid1, LobbyType f3=0 absen
   sock.sendall(L.build_room_event_varint('matchmaking',H.pb_int(1,1)))
   await asyncio.sleep(3); RESULT['events'].extend([r for r in collect('T',t0) if (r['t'],r['event'],r['hex']) not in seen])
   print('MATCH_FOUND TIDAK ADA 46dtk, LeaveLobby terkirim',flush=True)
  else:
   f=H.parse_pb(bytes.fromhex(match['hex']))
   mhost=s(f[6][0]) if 6 in f else (s(f[2][0]) if 2 in f else host)
   mport=int(f[3][0]) if 3 in f else port
   print('RECONNECT_MATCH host=',mhost,'port=',mport,flush=True)
   sock2,pid2=L.tcp_connect(mhost,mport); reader2=H.Reader('M',sock2); reader2.start()
   t1=H.now(); sock2.sendall(L.build_login_frame(jwt)); await asyncio.sleep(0.3)
   sock2.sendall(L.build_room_event_varint('crazy-run',H.pb_int(1,2))); print('CR_STATE_SEGERA terkirim',flush=True); await asyncio.sleep(1)
   sock2.sendall(L.build_room_event_varint('Analytics/deviceId',b''))
   for i in range(12):
    await asyncio.sleep(2)
    if i==0: sock2.sendall(L.build_room_event_varint('crazy-run',H.pb_int(1,2))); print('CR_STATE1 terkirim',flush=True)
    if i==3: sock2.sendall(L.build_room_event_varint('crazy-run',b'')); print('CR_JOIN terkirim',flush=True)
    if i==5: sock2.sendall(L.build_room_event_varint('crazy-run',H.pb_int(1,2))); print('CR_STATE2 terkirim',flush=True)
    if i==9: sock2.sendall(L.build_room_event_varint('crazy-run',H.pb_int(1,6))); print('CR_LEAVE terkirim',flush=True)
    rows=collect('M',t1)
    for r in rows:
     key=('M',r['t'],r['event'],r['hex'])
     if key not in seen:
      seen.add(key); RESULT['events'].append({**r,'viewer':'M'}); print('EV_MATCH',json.dumps(r),flush=True)
   reader2.stop_flag.set(); sock2.close()
  reader.stop_flag.set(); sock.close()
 blob=json.dumps(RESULT,ensure_ascii=False)
 for sec in H.SECRETS:
  if sec and sec in blob: blob=blob.replace(sec,'<redacted>')
 print('RESULT_JSON:'+blob); return 0
if __name__=='__main__': raise SystemExit(asyncio.run(main()))
