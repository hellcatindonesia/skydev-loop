#!/usr/bin/env python3
"""Patch v332 -> v333: sensor chat custom server-side + panel.

Chat custom v10 tetap. Server menyensor body closed_chat sebelum
relay ke observer dan echo pengirim: asterisk per huruf,
normalisasi aksen/huruf besar/leetspeak/huruf berulang/pemisah.
Daftar kata + pengecualian + aktif/mati disimpan database.json
kunci chatCensor333 dan diubah dari panel Pengaturan tanpa
restart. Payload template emoji=/sticker= dan kunci template
snake_case dilewati agar template/emoji asli tidak rusak.
"""
import sys
src=open(sys.argv[1],encoding="utf-8").read(); out=src
def rep(old,new,n=1):
    global out
    assert out.count(old)==n,(old[:160],out.count(old))
    out=out.replace(old,new)

rep("SERVER_VERSION=332","SERVER_VERSION=333")
rep("import os, re, sys, random, socket, struct, threading, time, json, uuid, hashlib, base64, hmac, secrets, traceback, collections, zlib, urllib.request, urllib.error, io, zipfile",
    "import os, re, sys, random, socket, struct, threading, time, json, uuid, hashlib, base64, hmac, secrets, traceback, collections, zlib, urllib.request, urllib.error, io, zipfile, unicodedata")

# _v295_clean_text tetap menyensor caption/clan seperti lama;
# jalur chat memakai sensor333 yang bisa diatur panel.
rep("def _v295_clean_text(txt, limit=200):",
    "def _v295_clean_text(txt, limit=200, censor=True):")
rep("""    low = txt.lower()
    for w in _V295_BAD_WORDS:""",
"""    low = txt.lower()
    for w in (_V295_BAD_WORDS if censor else ()):""")

# --- sensor chat v333 sesudah admin_setting ---
rep("""def admin_setting(key):
    return int(admin_settings().get(key,ADMIN_SETTINGS_DEFAULTS.get(key,0)) or 0)
""",
'''def admin_setting(key):
    return int(admin_settings().get(key,ADMIN_SETTINGS_DEFAULTS.get(key,0)) or 0)

# --- v333 sensor chat custom server-side ---
# Config persisten database.json["chatCensor333"], panel
# Pengaturan > Sensor chat. Default aktif. Kata dicocokkan
# sesudah normalisasi: NFKD+buang aksen, huruf kecil,
# leetspeak (0=o 1=i 3=e 4=a 5=s 7=t 8=b @=a $=s !=i +=t),
# huruf berulang diringkas, pemisah antarhuruf diabaikan
# (a.n.j.i.n.g / a n j i n g tetap kena). Batas kata dijaga:
# huruf yang menempel langsung di kiri/kanan (kesialan)
# tidak kena; akhiran -lah/-kah/-nya/-ku/-mu tetap kena
# akarnya. Pengganti asterisk per huruf/angka asli, spasi
# dan tanda baca di dalam rentang dipertahankan.
_CHAT_CENSOR_DEFAULT333=["anjing","bangsat","bajingan","brengsek",
 "kampret","keparat","jancok","ngentot","kontol","memek",
 "tolol","goblok","sialan","fuck","shit","bitch","asshole",
 "bastard","dick","pussy"]
_CHAT_CENSOR_CACHE333=[None]
_CHAT_CENSOR_LOCK333=threading.RLock()
_LEET333={"0":"o","1":"i","3":"e","4":"a","5":"s","7":"t","8":"b",
          "@":"a","$":"s","!":"i","+":"t"}
def _chat_norm_char333(ch):
    # satu karakter asli -> 0..n karakter ternormalisasi
    if ch in _LEET333: return _LEET333[ch]
    dec=unicodedata.normalize("NFKD",ch)
    out333=""
    for c in dec:
        if unicodedata.combining(c): continue
        c=c.lower()
        c=_LEET333.get(c,c)
        if c.isalnum(): out333+=c
    return out333
def _chat_norm_word333(word):
    # kata config -> bentuk cocok (tanpa pemisah, huruf
    # berulang diringkas); frasa boleh, spasi diabaikan.
    out333=""
    for ch in str(word or ""):
        for c in _chat_norm_char333(ch):
            if not out333 or out333[-1]!=c: out333+=c
    return out333
def _chat_clean_words333(raw):
    if isinstance(raw,str):
        items=re.split(r"[\\n,;]+",raw)
    elif isinstance(raw,(list,tuple)):
        items=list(raw)
    else:
        items=[]
    out333=[]; seen=set()
    for it in items:
        w=str(it or "").strip().strip("#").strip()
        if not w or w.startswith("#"): continue
        w=w[:64]
        key=_chat_norm_word333(w)
        if not key or key in seen: continue
        seen.add(key); out333.append(w)
        if len(out333)>=500: break
    return out333
def _chat_clean_config333(raw):
    if not isinstance(raw,dict): raw={}
    words=_chat_clean_words333(raw.get("words")) if "words" in raw else list(_CHAT_CENSOR_DEFAULT333)
    allow=_chat_clean_words333(raw.get("allowWords")) if "allowWords" in raw else []
    return {"enabled":bool(raw.get("enabled",True)),
            "words":words,"allowWords":allow}
def chat_censor_config333(refresh=False):
    with _CHAT_CENSOR_LOCK333:
        if _CHAT_CENSOR_CACHE333[0] is None or refresh:
            try: raw=(load_state() or {}).get("chatCensor333")
            except Exception: raw=None
            _CHAT_CENSOR_CACHE333[0]=_chat_clean_config333(raw)
        cfg=_CHAT_CENSOR_CACHE333[0]
        return {"enabled":cfg["enabled"],"words":list(cfg["words"]),
                "allowWords":list(cfg["allowWords"])}
def _chat_stream333(txt):
    # [(char_norm, indeks_asli)] huruf berulang diringkas;
    # rentang asli dari indeks pertama s/d terakhir.
    stream=[]
    for i,ch in enumerate(txt):
        # !/+/@/$ hanya leetspeak bila diapit huruf/angka;
        # "anjing!" tanda seru akhir bukan huruf i.
        if ch in "@$!+" and not (0<i<len(txt)-1
                and txt[i-1].isalnum() and txt[i+1].isalnum()):
            continue
        for c in _chat_norm_char333(ch):
            if stream and stream[-1][0]==c:
                stream[-1]=(c,stream[-1][1],i)
            else:
                stream.append((c,i,i))
    return stream
def _chat_spans333(txt,words):
    stream=_chat_stream333(txt)
    chars="".join(x[0] for x in stream)
    spans=[]
    suffixes=("lah","kah","nya","ku","mu")
    for word in words:
        pat=_chat_norm_word333(word)
        if not pat: continue
        start=0
        while True:
            j=chars.find(pat,start)
            if j<0: break
            k=j+len(pat)
            # batas kiri: huruf sebelumnya menempel langsung
            # (tanpa pemisah) berarti kata lain, lewati.
            left_ok=(j==0 or stream[j][1]-stream[j-1][2]>1)
            # batas kanan: akhir, pemisah, atau akhiran umum
            # yang diikuti akhir/pemisah.
            right_ok=False; end=k
            if k>=len(stream) or stream[k][1]-stream[k-1][2]>1:
                right_ok=True
            else:
                for suf in suffixes:
                    if chars[k:k+len(suf)]==suf:
                        e=k+len(suf)
                        if e>=len(stream) or stream[e][1]-stream[e-1][2]>1:
                            right_ok=True; end=k; break
            if left_ok and right_ok:
                spans.append((stream[j][1],stream[end-1][2]+1))
                start=k
            else:
                start=j+1
    return spans
def censor_chat333(txt):
    body=str(txt or "")
    if not body: return body,0
    # template/emoji asli: payload kunci, bukan teks bebas.
    if re.match(r"(?i)^(emoji|sticker|gif|balloon|emote|gesture)=",body):
        return body,0
    if re.match(r"^[a-z][a-z0-9]*(?:_[a-z0-9]+)+$",body):
        return body,0
    cfg=chat_censor_config333()
    if not cfg["enabled"] or not cfg["words"]: return body,0
    allow_spans=_chat_spans333(body,cfg["allowWords"])
    spans=[]
    for a,b in _chat_spans333(body,cfg["words"]):
        if any(a>=x and b<=y for x,y in allow_spans): continue
        spans.append((a,b))
    if not spans: return body,0
    chars=list(body); hits=0
    for a,b in spans:
        hit=False
        for i in range(a,b):
            if chars[i].isalnum() or chars[i] in "@$!+":
                if chars[i]!="*": hit=True
                chars[i]="*"
        if hit: hits+=1
    return "".join(chars),hits
''')

# --- state panel memuat config sensor ---
rep("""            "settings":settings,
            "settingsMeta":""",
"""            "settings":settings,
            "chatCensor":chat_censor_config333(),
            "settingsMeta":""")

# --- action panel simpan sensor ---
rep("""    if action in ("settings","settings_reset"):""",
'''    if action=="save_chat_censor":
        cfg=_chat_clean_config333({"enabled":obj.get("enabled",True),
            "words":obj.get("words"),"allowWords":obj.get("allowWords")})
        with _state_lock:
            st=load_state(); st["chatCensor333"]=cfg
            _admin_audit(st,"system","Sensor chat",
                "aktif" if cfg["enabled"] else "nonaktif",
                "%d kata, %d pengecualian"%(len(cfg["words"]),len(cfg["allowWords"])))
            save_state(st)
        with _CHAT_CENSOR_LOCK333:
            _CHAT_CENSOR_CACHE333[0]=_chat_clean_config333(cfg)
        log_block("chat-v333","config sensor disimpan aktif=%s kata=%d pengecualian=%d"%(
            cfg["enabled"],len(cfg["words"]),len(cfg["allowWords"])))
        return 200,{"ok":True,
            "message":"Sensor chat tersimpan dan langsung berlaku untuk chat berikutnya.",
            "chatCensor":cfg}
    if action in ("settings","settings_reset"):''')

# --- panel Pengaturan: kartu sensor di atas setting angka ---
rep(""" +`<section class="card card-body mb"><label class="search-field">${icon('search')}<input id="settingsSearch\"""",
""" +`<form data-form="chat-censor"><section class="card card-body settings-group"><h2 class="mb">Sensor chat</h2><p class="muted small">Kata di bawah diganti asterisk di bubble pemain lain dan echo pengirim. Huruf besar, aksen, leetspeak (anj1ng), huruf berulang (anjiiing), dan pemisah (a.n.j.i.n.g) ikut terdeteksi. Template dan emoji asli tidak disentuh. Satu kata/frasa per baris, maks 500.</p><div class="form-grid mt">${selectField('Sensor aktif','chatCensorEnabled',[['1','Aktif'],['0','Nonaktif']],(S.chatCensor&&S.chatCensor.enabled)?'1':'0')}<div class="field full-width textarea-field"><label>Kata yang disensor</label><textarea name="chatCensorWords" rows="8">${esc(((S.chatCensor||{}).words||[]).join('\\n'))}</textarea></div><div class="field full-width textarea-field"><label>Pengecualian (tidak disensor)</label><textarea name="chatCensorAllow" rows="3">${esc(((S.chatCensor||{}).allowWords||[]).join('\\n'))}</textarea></div></div><div class="form-footer"><button class="btn btn-primary" type="submit">${icon('check')}<span class="btn-label">Simpan sensor chat</span></button></div></section></form><section class="card card-body mb"><label class="search-field">${icon('search')}<input id="settingsSearch\"""")
rep("""  else if(form.dataset.form==='settings'){const settings={};(S.settingsMeta||[]).forEach(m=>settings[m.key]=Number(fd.get(m.key)||0));await act({action:'settings',settings})}""",
"""  else if(form.dataset.form==='chat-censor'){await act({action:'save_chat_censor',enabled:get('chatCensorEnabled')==='1',words:get('chatCensorWords'),allowWords:get('chatCensorAllow')})}
  else if(form.dataset.form==='settings'){const settings={};(S.settingsMeta||[]).forEach(m=>settings[m.key]=Number(fd.get(m.key)||0));await act({action:'settings',settings})}""")

# --- jalur chat: sensor sebelum relay + echo ---
rep("""                _prefix295=""
                if _txt[:2] in ("!●","@●"):
                    _prefix295=_txt[:2]; _txt=_txt[2:]
                _txt=_prefix295+_v295_clean_text(_txt,200)
                if _txt and _v295_rate("chat",8,10):
                    _pl=event(8,"chat_message",pb_int(2,_pid)+pb_str(3,_txt))
                    _n=relay_to_others(_pl); send(frame(_pl))
                    log_block("interaksi-v295","chat relay pid=%d ke=%d len=%d"%(_pid,_n,len(_txt)))""",
"""                _prefix295=""
                if _txt[:2] in ("!●","@●"):
                    _prefix295=_txt[:2]; _txt=_txt[2:]
                _body333=_v295_clean_text(_txt,200,censor=False)
                _body333,_hits333=censor_chat333(_body333)
                _txt=_prefix295+_body333
                if _txt and _v295_rate("chat",8,10):
                    _pl=event(8,"chat_message",pb_int(2,_pid)+pb_str(3,_txt))
                    _n=relay_to_others(_pl); send(frame(_pl))
                    log_block("chat-v333","chat relay pid=%d ke=%d len=%d sensor=%d"%(_pid,_n,len(_txt),_hits333))""")

open(sys.argv[2],"w",encoding="utf-8").write(out)
print("patch v333 OK",len(src),"->",len(out))
