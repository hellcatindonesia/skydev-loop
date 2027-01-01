#!/usr/bin/env python3
# Probe Pet Parade server ASLI v289 akun tes Bartes.
# pp PossibleRewards(eid2) + GameState(eid0), ll Join
# PetParadeQueueLobby, amati LobbyStarted/GameStarted/RoundFinished/
# GameFinished. Tap jawaban benar (correctPetsCount dari RoundData)
# menjelang akhir tiap ronde agar result/reward asli tercapture.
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
  if ev and ev in ('pp','ll','login'):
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
  def drain(t0,label):
   found=[]
   for r in collect('T',t0):
    key=(r['t'],r['event'],r['hex'])
    if key not in seen:
     seen.add(key); RESULT['events'].append(r); found.append(r)
     print(label,json.dumps(r),flush=True)
   return found
  tpre=H.now()
  sock.sendall(L.build_room_event_varint('pp',H.pb_int(1,2)))  # PossibleRewards
  await asyncio.sleep(2); drain(tpre,'EV_PRE')
  sock.sendall(L.build_room_event_varint('pp',b''))  # GameState eid0
  await asyncio.sleep(2); drain(tpre,'EV_PRE')
  sock.sendall(L.build_room_event_varint('ll',H.pb_str(2,'WatchGameLobby')))
  await asyncio.sleep(2); drain(tpre,'EV_PRE')
  t0=H.now(); RESULT['join_t']=t0
  # ll JoinLocalLobby eid0 f2 nama lobby.
  sock.sendall(L.build_room_event_varint('ll',H.pb_str(2,'PetParadeQueueLobby')))
  print('LL_JOIN PetParadeQueueLobby terkirim',flush=True)
  game_id=None; tapped_for=set(); finished=False; started_rounds=0
  deadline=time.monotonic()+480
  while time.monotonic()<deadline and not finished:
   await asyncio.sleep(1)
   for r in drain(t0,'EV'):
    if r['event']!='pp': continue
    d=H.parse_pb(bytes.fromhex(r['hex']))
    eid=int(d[1][0]) if d.get(1) and isinstance(d[1][0],int) else 0
    if eid==1:  # LobbyStarted f2 gameId f3 duration
     game_id=s(d[2][0]) if d.get(2) else game_id
     print('LOBBY_STARTED game=',game_id,'duration=',d.get(3),flush=True)
    elif eid==2:  # GameStarted f2 gameId f3 users f4 RoundData
     game_id=s(d[2][0]) if d.get(2) else game_id
     rd=H.parse_pb(d[4][0]) if d.get(4) else {}
     started_rounds+=1
     print('GAME_STARTED ronde=',started_rounds,'game=',game_id,
           'level=',s(rd[1][0]) if rd.get(1) else None,
           'seed=',rd.get(2),'duration=',rd.get(3),'total=',rd.get(4),
           'correct=',rd.get(5),'taps=',rd.get(6),flush=True)
     # Tap jawaban benar sesudah durasi ronde hampir habis.
     dur=int(rd[3][0]) if rd.get(3) and isinstance(rd[3][0],int) else 10
     correct=int(rd[5][0]) if rd.get(5) and isinstance(rd[5][0],int) else 0
     key=(game_id,started_rounds)
     async def tap_later(key=key,dur=dur,correct=correct,gid=game_id):
      await asyncio.sleep(max(1,dur-1))
      if key not in tapped_for and gid:
       tapped_for.add(key)
       sock.sendall(L.build_room_event_varint('pp',H.pb_int(1,1)+H.pb_str(2,gid)+H.pb_int(3,correct)))
       print('PP_TAP game=',gid,'totalCount=',correct,flush=True)
     asyncio.create_task(tap_later())
    elif eid==3:
     print('ROUND_FINISHED',flush=True)
    elif eid==4:
     finished=True; print('GAME_FINISHED',flush=True)
    elif eid==0:
     print('PP_INACTIVE',flush=True)
   # state berkala bila belum ada game
   if not game_id and int(time.monotonic())%20==0:
    sock.sendall(L.build_room_event_varint('pp',b''))
  print('HASIL finished=',finished,'started_rounds=',started_rounds,flush=True)
  sock.sendall(L.build_room_event_varint('ll',H.pb_int(1,1)))  # Leave
  await asyncio.sleep(3); drain(t0,'EV_AKHIR')
  reader.stop_flag.set(); sock.close()
 blob=json.dumps(RESULT,ensure_ascii=False)
 for sec in H.SECRETS:
  if sec and sec in blob: blob=blob.replace(sec,'<redacted>')
 print('RESULT_JSON:'+blob); return 0
if __name__=='__main__': raise SystemExit(asyncio.run(main()))
