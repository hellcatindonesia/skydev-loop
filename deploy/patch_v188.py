#!/usr/bin/env python3
"""v188: diag sesi login lengkap untuk MustHaveUnknown.

Log bersih v186/v187 tetap tidak menangkap penyebab pasti karena
mode ringkas membuang kind feather/http/http-response dan memotong
blok 25 baris/300 char. v188 menambah kind diag188-* yang TIDAK
dibuang/dipotong:
- diag188-http: tiap request game (method/path/host/UA/header
  relevan, Authorization hanya panjang) + respons (status,
  durasi ms, header Content-Type/Length, x-amz-meta-* termasuk
  ada/tidaknya tanda tangan RSA, ETag, Last-Modified, Location).
  /admin/* dan /health dikecualikan agar log tes tetap bersih.
- diag188-tcp: koneksi buka/tutup (alasan EOF/error, durasi,
  jumlah frame, frame terakhir, uid/nick/joined), tiap frame
  masuk (seq, opcode, nama, eid, len, durasi handle, hex awal)
  dan tiap frame keluar (opcode, nama, len). Spam posisi
  C/tbulv/PL hanya dihitung, diringkas saat tutup.
- diag188-musthave: penanda eksplisit langkah yang relevan
  MustHave (katalog/config/atlas/soft-update/server-health/
  compatibility lewat HTTP; login/init_pos/profile_update/
  account_created_date lewat frame) dengan timing, supaya urutan
  persis sebelum client putus terbaca satu timeline.
Tidak mengubah perilaku game/katalog/auth sama sekali.
"""
import sys

path = sys.argv[1] if len(sys.argv) > 1 else "main.py"
src = open(path, encoding="utf-8").read()
orig = src

def rep(old, new, n=1):
    global src
    assert src.count(old) >= n, "tidak ketemu: %r" % old[:90]
    src = src.replace(old, new, n)

# --- versi ---
rep("SERVER_VERSION=187", "SERVER_VERSION=188")
src = src.replace("pkxd-server-v187", "pkxd-server-v188")
rep('print("=== PK XD server v187 BESAR', 'print("=== PK XD server v188 BESAR')
rep('"log-v186","log dibersihkan', '"log-v188","log dibersihkan')

# --- log_block: diag188 + frame/sesi tidak dipotong ringkas ---
rep('''    if LOG_MODE!="penuh" and kind in ("feather","http","http-response"):
        return ""  # v182 spam frame/http dibuang di mode ringkas''',
'''    if LOG_MODE!="penuh" and kind in ("feather","http","http-response"):
        return ""  # v182 spam frame/http dibuang di mode ringkas
    _d188 = kind.startswith("diag188") or kind in ("FRAME-IN","FRAME-OUT","ANOMALI","RINGKASAN-SESI","tcp-connect","tcp-close","tcp-badframe")''')
rep('''        if LOG_MODE!="penuh": text=_log_ringkas(text)''',
'''        if LOG_MODE!="penuh" and not _d188: text=_log_ringkas(text)''')

# --- helper diag188 sesudah log_block ---
rep("\ndef _clear_logs():", '''
# --- v188 DIAG SESI LOGIN LENGKAP (MustHaveUnknown) ---
_D188_SEQ=[0]; _D188_LOCK=threading.Lock()
def diag188(kind, text):
    with _D188_LOCK:
        _D188_SEQ[0]+=1; _n=_D188_SEQ[0]
    log_block("diag188-"+kind, "#%d %s"%(_n,text))
def _d188_frame_name(payload):
    # payload feather tanpa prefix panjang: opcode [len nama nama data]
    try:
        if not payload: return (-1,"",b"")
        op=payload[0]
        if op in (5,8) and len(payload)>=2:
            nl=payload[1]
            return (op,payload[2:2+nl].decode(errors="replace"),payload[2+nl:])
        return (op,"",payload[1:])
    except Exception:
        return (-1,"?",b"")
_D188_MUSTHAVE_HTTP=("product-store","compatibility_version","soft-update","server-health","recurrent_activities_config","ugc-teleporter-config","global-hotfix","world-panels","creators-panels","news.json","npc_world","synched-animation","SINGLE_IMAGE","atlas")
_D188_MUSTHAVE_FRAME=("login","init_pos","profile_update","account_created_date","tbugv","JoinedRoom","SendDeviceId","game_variable","socialQuest","hwn","gumball","fruit","slot_interaction","time","friends")

def _clear_logs():''')

# --- penanda MustHave di frame in/out ---
rep('''    log_block("FRAME-IN","#%d name=%s eid=%s len=%d %s%s"%(seq,name,eid,len(data),v57_pb_summary(data),extra))''',
'''    log_block("FRAME-IN","#%d name=%s eid=%s len=%d %s%s"%(seq,name,eid,len(data),v57_pb_summary(data),extra))
    if name in _D188_MUSTHAVE_FRAME:
        diag188("musthave","frame-in name=%s eid=%s len=%d ringkas=%s"%(name,eid,len(data),v57_pb_summary(data)))''')
rep('''    V57_OUT[rn]+=1
    log_block("FRAME-OUT","%s -> %s eid=%s len=%d %s"%(req_name,rn,v57_eid(rd),len(rd),v57_pb_summary(rd)))''',
'''    V57_OUT[rn]+=1
    log_block("FRAME-OUT","%s -> %s eid=%s len=%d %s"%(req_name,rn,v57_eid(rd),len(rd),v57_pb_summary(rd)))
    if rn in _D188_MUSTHAVE_FRAME or req_name in _D188_MUSTHAVE_FRAME:
        diag188("musthave","frame-out %s -> %s eid=%s len=%d ringkas=%s"%(req_name,rn,v57_eid(rd),len(rd),v57_pb_summary(rd)))''')

# --- Handler: tangkap status + header respons, log req/resp lengkap ---
rep('''    def log_message(self, fmt, *args):
        pass  # we do our own logging
''',
'''    def log_message(self, fmt, *args):
        pass  # we do our own logging

    # v188: rekam status + header respons untuk diag188-http
    def send_response(self, code, message=None):
        self._d188_status=code
        return BaseHTTPRequestHandler.send_response(self, code, message)
    def send_header(self, keyword, value):
        try: self._d188_resp_headers.append((keyword,str(value)))
        except Exception: self._d188_resp_headers=[(keyword,str(value))]
        return BaseHTTPRequestHandler.send_header(self, keyword, value)
    def _handle(self):
        _t0=time.time(); self._d188_status=None; self._d188_resp_headers=[]
        _raw=self.path or ""
        _skip=_raw.startswith("/admin") or _raw.startswith("/health") or _raw.startswith("/ping")
        if not _skip:
            _h=self.headers
            _auth=_h.get("Authorization") or ""
            diag188("http","req %s %s dari=%s:%s host=%r ua=%r content_length=%r content_type=%r authorization=%s if_none_match=%r if_modified_since=%r header_names=%s"%(
                self.command,_raw,self.client_address[0],self.client_address[1],
                _h.get("Host"),_h.get("User-Agent"),_h.get("Content-Length"),
                _h.get("Content-Type"),("len=%d"%len(_auth)) if _auth else "-",
                _h.get("If-None-Match"),_h.get("If-Modified-Since"),
                ",".join(sorted(k for k,_v in _h.items()))))
        _err=None
        try:
            return self._handle_inner()
        except Exception as e:
            _err=repr(e); raise
        finally:
            if not _skip:
                _rh={}
                for _k,_v in (self._d188_resp_headers or []):
                    _lk=_k.lower()
                    if _lk.startswith("x-amz-meta-") or _lk in ("content-type","content-length","etag","last-modified","cache-control","location"):
                        _rh[_lk]=_v if len(_v)<=120 else _v[:120]+"...[len=%d]"%len(_v)
                _sig="x-amz-meta-av-signature-rsa-sha256" in _rh
                diag188("http","resp %s %s -> status=%s durasi_ms=%d sig_rsa=%s resp_headers=%s err=%s"%(
                    self.command,_raw,self._d188_status,int((time.time()-_t0)*1000),_sig,_rh,_err))
                if any(k in _raw for k in _D188_MUSTHAVE_HTTP):
                    diag188("musthave","http %s %s -> status=%s durasi_ms=%d sig_rsa=%s content_length=%s"%(
                        self.command,_raw,self._d188_status,int((time.time()-_t0)*1000),_sig,_rh.get("content-length")))
''')
rep("    def _handle(self):\n        raw_path = self.path",
    "    def _handle_inner(self):\n        raw_path = self.path")

# --- tcp_conn: frame in/out + tutup beralasan ---
rep('''def tcp_conn(conn, addr):
    log_block("tcp-connect", "from: %s:%s" % addr)''',
'''def tcp_conn(conn, addr):
    log_block("tcp-connect", "from: %s:%s" % addr)
    _d188_t0=time.time(); _d188_in=[0]; _d188_out=[0]; _d188_spam=[0]
    _d188_last_in=["-"]; _d188_last_out=["-"]; _d188_close_reason=["eof"]
    diag188("tcp","buka dari=%s:%s"%(addr[0],addr[1]))''')
rep('''    buf=b""; _send_lock=threading.Lock()
    def send(data):
        with _send_lock: conn.sendall(data)''',
'''    buf=b""; _send_lock=threading.Lock()
    def send(data):
        with _send_lock: conn.sendall(data)
        # v188: catat frame keluar (data = frame berprefix panjang)
        try:
            _pl=data[4:] if len(data)>=4 else data
            _op,_nm,_dt=_d188_frame_name(_pl)
            if _nm in ("C","tbulv","PL"):
                _d188_spam[0]+=1
            else:
                _d188_out[0]+=1; _d188_last_out[0]="%s/op%d"%( _nm or "-",_op)
                diag188("tcp","out #%d opcode=%d name=%s len=%d hex_awal=%s"%(
                    _d188_out[0],_op,_nm or "-",len(_pl),
                    "<redacted>" if b"eyJ" in _pl else _pl[:64].hex()))
        except Exception:
            pass''')
rep('''            data = conn.recv(65536)
            if not data:
                break''',
'''            data = conn.recv(65536)
            if not data:
                _d188_close_reason[0]="eof-client-tutup"
                break''')
rep('''                payload=buf[4:4+ln]; buf=buf[4+ln:]
                handle_feather(payload, send)''',
'''                payload=buf[4:4+ln]; buf=buf[4+ln:]
                _op,_nm,_dt=_d188_frame_name(payload)
                if _nm in ("C","tbulv","PL"):
                    _d188_spam[0]+=1
                else:
                    _d188_in[0]+=1; _d188_last_in[0]="%s/op%d"%(_nm or "-",_op)
                    diag188("tcp","in #%d opcode=%d name=%s len=%d hex_awal=%s"%(
                        _d188_in[0],_op,_nm or "-",len(payload),
                        "<redacted-login>" if _nm=="login" or b"eyJ" in payload else payload[:64].hex()))
                _ft0=time.time()
                try:
                    handle_feather(payload, send)
                except Exception as _fe:
                    diag188("tcp","handle GAGAL name=%s err=%r"%(_nm,_fe)); raise
                if _nm not in ("C","tbulv","PL"):
                    diag188("tcp","in #%d name=%s selesai durasi_ms=%d"%(
                        _d188_in[0],_nm or "-",int((time.time()-_ft0)*1000)))''')
rep('''    except Exception as e:
        log_block("tcp-close", "from: %s:%s\\nerror: %r" % (addr[0], addr[1], e))''',
'''    except Exception as e:
        _d188_close_reason[0]="error:%r"%e
        log_block("tcp-close", "from: %s:%s\\nerror: %r" % (addr[0], addr[1], e))''')
rep('''        if not SESSIONS: v57_summary("tcp-tutup")''',
'''        try:
            _acc188=account_by_uid(str((_left or {}).get("uid") or "")) or {}
        except Exception:
            _acc188={}
        diag188("sesi","tutup dari=%s:%s alasan=%s durasi_ms=%d frame_in=%d frame_out=%d spam_dihitung=%d frame_terakhir_in=%s frame_terakhir_out=%s pid=%s uid=%s nick=%r joined=%s room=%s sisa_sesi=%d"%(
            addr[0],addr[1],_d188_close_reason[0],int((time.time()-_d188_t0)*1000),
            _d188_in[0],_d188_out[0],_d188_spam[0],_d188_last_in[0],_d188_last_out[0],
            _sess.get("pid"),str((_left or {}).get("uid") or "-")[:8],
            _acc188.get("nickname"),bool((_left or {}).get("joined")),
            (_left or {}).get("room"),len(SESSIONS)))
        if not SESSIONS: v57_summary("tcp-tutup")''')

assert src != orig
open(path, "w", encoding="utf-8").write(src)
print("patch v188 ok, byte", len(src.encode()))
