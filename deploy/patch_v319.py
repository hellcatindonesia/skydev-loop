import sys
src = open(sys.argv[1]).read()
assert "SERVER_VERSION=318" in src
src = src.replace("SERVER_VERSION=318", "SERVER_VERSION=319", 1)

def rep(old, new, n=1):
    global src
    assert src.count(old) == n, (src.count(old), old[:160])
    src = src.replace(old, new, n)

# --- v319 Builder Game Buatanku masih satu cell offline ---
# Laporan Bartes 2027-01-02 13:39 WIB: daftar Builder ada,
# Game Buatanku satu cell TESTING offline, toggle tidak bisa,
# thumbnail tidak ada.
# Log 13:38-13:39: draft/list total=2 draft=1, searchByUser
# incl=False nick Admin#000 rows=1 wire=Active. Dua sumber
# menjawab, client hanya menampilkan cell draft.
# Probe server asli run 53262065219 (secret dihapus, 404):
# metadata searchByUser asli status="ACTIVE"/"INACTIVE"
# HURUF BESAR, keys persis ccu,id,name,protocolVersion,
# status,tags,thumbnail,type,userId,userNickname.
# Listing main asli tanpa status, dengan isFeatured.
# includeUnlistable true/false sama-sama memuat INACTIVE.
# Jadi perubahan v317 ACTIVE->Active salah: client membaca
# status tidak dikenal -> cell published jatuh offline/Error
# dan toggle mati. Kembalikan huruf besar persis asli,
# samakan kunci metadata, searchByUser ikut asli.

rep('''    return {"ACTIVE":"Active","INACTIVE":"Inactive",
            "ERROR":"Error"}.get(_pub,"Inactive")''',
    '''    # v319 probe asli: wire status HURUF BESAR persis
    # "ACTIVE"/"INACTIVE" (bukan nama enum Active/Inactive).
    return {"ACTIVE":"ACTIVE","INACTIVE":"INACTIVE",
            "ERROR":"ERROR"}.get(_pub,"INACTIVE")''')

# Kunci metadata persis asli: buang ownerUserId/visits/
# publicationId yang tidak ada di wire asli.
rep('''    return {"id":rec.get("id"),"userId":rec.get("ownerId") or "",
            "ownerUserId":rec.get("ownerId") or "",''',
    '''    return {"id":rec.get("id"),"userId":rec.get("ownerId") or "",''')
rep('''            "status":_ugc317_wire_status(rec),
            "visits":int(rec.get("visits",0) or 0),
            "publicationId":rec.get("publicationId") or ""}''',
    '''            "status":_ugc317_wire_status(rec)}''')

# searchByUser asli: incl true/false sama-sama memuat
# ACTIVE+INACTIVE milik nickname itu. Own+incl tetap ikut.
rep('''                if (_incl and _mine317) or \\
                        (_rn.lower()==_nick.lower() and _pub317=="ACTIVE"):''',
    '''                if (_incl and _mine317) or \\
                        (_rn.lower()==_nick.lower() and
                         _pub317 in ("ACTIVE","INACTIVE")):''')

open(sys.argv[2], "w").write(src)
print("patch v319 OK")
