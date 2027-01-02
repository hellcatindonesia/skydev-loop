#!/usr/bin/env python3
"""Patch v324 -> v325 Builder avatar invisible: layer PL.

Analisis mendalam tiga jalur (dump render, probe timeline
asli, log kita 15:06-15:08 WIB 2027-01-02):
- Dump: RemotePlayerController.IsRemotePlayerVisible()
  membandingkan _networkLayer lokal vs remote persis;
  beda -> UpdatePlayerCameraLayer memindah model ke
  InvisibleForCameras (objek+collider hidup: Terdekat,
  kursi terisi, klik kosong popup profil tetap jalan).
  LocationNetworkLayers: Activity=28 -> layer 300;
  UgcInitStep.HandleActivityServer menyetel lokal 300.
  Layer remote HANYA dari frame PL (OnPlayerLayerUpdate
  -> NetworkLayer state, default 0); var A/s/ht/o/aaa
  bukan gerbang render. Pet terlihat karena spawn pet
  sesudah PL terakhir melewati UpdatePetCameraLayer.
- Log kita: PL client dua arah DITOLAK len=21 tepat
  sebelum C-pertama activity: pl_parse v295 menolak
  layer >128, padahal client activity mengirim 300.
  PL sintetis kita layer0 mengunci avatar invisible.
- Probe asli mengoreksi v322/v324: announce pendatang
  var publik lengkap sekali saat login (6 var artefak
  decoder), tetapi gerbang render tetap layer PL.

v325 satu variabel layer:
- pl_parse terima layer -1..1000 (300 Activity,
  301+slot DraftActivity, 302-304 lokasi lain).
- PL sintetis activity (pos-frames resync + PL
  pendatang) memakai layer sesi subject bila ada,
  selain itu 300; tidak lagi 0.
- Log PL DITOLAK mencatat nilai layer mentah.
World/house tidak diubah perilakunya (layer rumah
100+slot tetap dalam rentang lama).
"""
import sys
src=open(sys.argv[1],encoding="utf-8").read(); out=src
def rep(old,new,n=1):
    global out
    assert out.count(old)==n,(old[:100],out.count(old))
    out=out.replace(old,new)
rep("SERVER_VERSION=324","SERVER_VERSION=325")

# pl_parse: terima layer activity 300 dst
rep("""    _layer295=struct.unpack(">i",bytes(data[:4]))[0]
    if _layer295<-1 or _layer295>128: return None""",
"""    _layer295=struct.unpack(">i",bytes(data[:4]))[0]
    # v325 layer Activity=300, DraftActivity=301+slot,
    # Hospital/Shopping/FTUE=302-304 (LocationNetworkLayers
    # dump); batas lama 128 menolak PL client activity
    # sehingga avatar lawan terkunci InvisibleForCameras.
    if _layer295<-1 or _layer295>1000: return None""")

# PL sintetis resync activity: layer subject / 300, bukan 0
rep("""            if _act323:
                # v323 PL layer0 sesudah C ganda persis probe
                # asli pendatang; layer sesi basi dari world
                # tidak boleh memindah avatar activity.
                out.append(event(8,"PL",
                    bytes([view_slot(viewer_pid,subject["pid"])&255,
                           _fresh_seq315(viewer_pid,subject["pid"],_lp[1])])
                    +bytes(_lp[2:18])+struct.pack(">i",0)))""",
"""            if _act323:
                # v325 PL activity layer sesi subject, atau
                # 300 (Activity) bila PL client belum tiba.
                # Layer0 v323 membuat IsRemotePlayerVisible
                # false (lokal 300) -> model invisible.
                _lay325=subject.get("layer")
                if _lay325 is None or int(_lay325)<300: _lay325=300
                out.append(event(8,"PL",
                    bytes([view_slot(viewer_pid,subject["pid"])&255,
                           _fresh_seq315(viewer_pid,subject["pid"],_lp[1])])
                    +bytes(_lp[2:18])+struct.pack(">i",int(_lay325))))""")

# PL pendatang activity: layer pemain lama / 300
rep("""    # v322 posisi pemain lama ke pendatang activity sebagai
    # PL layer0 sesudah activity/get, persis probe asli
    # (B menerima PL A slot0 xyzrot layer0; A sendiri PL
    # kosong). Tanpa ini avatar lawan yang diam tidak
    # pernah masuk scene pendatang.""",
"""    # v325 posisi pemain lama ke pendatang activity sebagai
    # PL layer pemain lama (atau 300 Activity) sesudah
    # activity/get. Layer0 v322 mengunci avatar lawan di
    # InvisibleForCameras karena lokal activity layer300.""")
rep("""            _send(frame(event(8,"PL",
                bytes([view_slot(pid,_o["pid"])&255,
                       _fresh_seq315(pid,_o["pid"],_lp[1])])
                +bytes(_lp[2:18])+struct.pack(">i",0))))""",
"""            _lay325=_o.get("layer")
            if _lay325 is None or int(_lay325)<300: _lay325=300
            _send(frame(event(8,"PL",
                bytes([view_slot(pid,_o["pid"])&255,
                       _fresh_seq315(pid,_o["pid"],_lp[1])])
                +bytes(_lp[2:18])+struct.pack(">i",int(_lay325)))))""")
rep('log_block("ugc-v322","PL pendatang','log_block("ugc-v325","PL pendatang layer300')

# log PL ditolak: nilai layer mentah
rep("""                    # v295 PL rusak tidak di-relay mentah.
                    log_block("house-v295","PL DITOLAK pid=%d len=%d"%(_pid,len(data)))""",
"""                    # v295 PL rusak tidak di-relay mentah.
                    _rawlay325=struct.unpack(">i",bytes(data[:4]))[0] if len(data)>=4 else None
                    log_block("house-v295","PL DITOLAK pid=%d len=%d layer=%s"%(_pid,len(data),_rawlay325))""")

open(sys.argv[2],"w",encoding="utf-8").write(out)
print("patch v325 OK")
