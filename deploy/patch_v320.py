#!/usr/bin/env python3
"""Patch v319 -> v320 Builder satu cell offline.

Akar terbukti dump: My Activities = slot inventory terrain;
InsertAllDrafts lalu InsertAllActivities menimpa slot tipe sama
(UpdateInsideCache: tipe sama + Id beda). Dua record TESTING
tipe 11944 milik Admin dengan 1 terrain = berebut satu slot,
cell draft offline menang di layar, toggle/edit published mati.

v320: heal duplikat draft+published nama+tipe sama jadi satu
record (isi draft = revisi kotor, snapshot publikasi lama
dipertahankan untuk tamu), draft/list hanya draft belum
publish, create tidak membuat record dobel bila slot terrain
habis, tag wire nama enum client, protocolVersion 0.2.93
persis probe asli.
"""
import sys

src = open(sys.argv[1], encoding="utf-8").read()
out = src

def rep(old, new, n=1):
    global out
    assert out.count(old) == n, (old[:80], out.count(old))
    out = out.replace(old, new)

rep("SERVER_VERSION=319", "SERVER_VERSION=320")

# --- helper v320 sesudah _ugc317_draft_listed ---
old = '''def _ugc317_draft_listed(rec):
    # activityDraft/list hanya draft belum publish atau revisi
    # kotor sesudah publish. Activity published bersih hanya
    # tampil lewat metadata searchByUser sebagai cell
    # online/offline, tidak dobel sebagai draft.
    if not isinstance(rec,dict) or rec.get("deleted"): return False
    if not _ugc317_publication_status(rec): return True
    return bool(rec.get("draftDirty317"))
'''
new = '''def _ugc317_draft_listed(rec):
    # v320: activityDraft/list HANYA draft belum publish.
    # Dump InsertAllDrafts memberi cellType NotPublished dan
    # UpdateInsideCache menimpa slot terrain tipe sama;
    # memasukkan revisi kotor published membuat cell online
    # jatuh offline. Published tampil lewat searchByUser.
    if not isinstance(rec,dict) or rec.get("deleted"): return False
    return not _ugc317_publication_status(rec)

def _ugc320_snapshot(rec):
    # Snapshot isi publikasi terakhir; tamu melihat ini,
    # pemilik mengedit items/rooms/name/tags/thumb draft.
    return {"items":list(rec.get("items") or []),
            "rooms":list(rec.get("rooms") or []),
            "name":rec.get("name") or "",
            "tags":list(rec.get("tags") or []),
            "thumbnailUrl":rec.get("thumbnailUrl") or "",
            "thumbnailB64":rec.get("thumbnailB64") or "",
            "thumbnailSupabaseUrl":rec.get("thumbnailSupabaseUrl") or "",
            "thumbnailSupabasePath":rec.get("thumbnailSupabasePath") or ""}

def _ugc320_pub_view(rec):
    # Tampilan publikasi: snapshot bila revisi draft kotor.
    if not isinstance(rec,dict): return rec
    _snap=rec.get("publishedSnapshot320")
    if not rec.get("draftDirty317") or not isinstance(_snap,dict):
        return rec
    _view=dict(rec); _view.update(_snap)
    return _view

def _ugc320_heal_duplicates(st):
    # Gabung draft belum publish yang nama+tipe+owner sama
    # dengan record published: isi draft jadi revisi kotor
    # record published, snapshot lama dipertahankan, draft
    # ditandai deleted+mergedInto320 (isi tetap tersimpan).
    _acts=((st.get("ugc302") or {}).get("activities") or {})
    _changed=False
    for _draft in list(_acts.values()):
        if not isinstance(_draft,dict) or _draft.get("deleted"):
            continue
        if _draft.get("system") or _ugc317_publication_status(_draft):
            continue
        for _pub in _acts.values():
            if _pub is _draft or not isinstance(_pub,dict):
                continue
            if _pub.get("deleted") or _pub.get("system"):
                continue
            if not _ugc317_publication_status(_pub):
                continue
            if str(_pub.get("ownerId") or "")!=str(_draft.get("ownerId") or ""):
                continue
            if int(_pub.get("type",0) or 0)!=int(_draft.get("type",0) or 0):
                continue
            if str(_pub.get("name") or "").strip().lower()!=str(_draft.get("name") or "").strip().lower():
                continue
            if not isinstance(_pub.get("publishedSnapshot320"),dict):
                _pub["publishedSnapshot320"]=_ugc320_snapshot(_pub)
            _pub["items"]=list(_draft.get("items") or [])
            _pub["rooms"]=list(_draft.get("rooms") or [])
            if _draft.get("tags"):
                _pub["tags"]=list(_draft.get("tags") or [])
            _pub["draftDirty317"]=True
            _pub["updatedAt"]=max(int(_pub.get("updatedAt",0) or 0),
                                  int(_draft.get("updatedAt",0) or 0))
            _draft["deleted"]=True
            _draft["mergedInto320"]=str(_pub.get("id") or "")
            _changed=True
            log_block("ugc-v320","heal duplikat draft=%s -> published=%s nama=%r items=%d"%(
                str(_draft.get("id"))[:8],str(_pub.get("id"))[:8],
                _pub.get("name"),len(_pub.get("items") or [])))
            break
    return _changed
'''
rep(old, new)

# heal dipanggil di _ugc302_store
old = '''def _ugc302_store(st):
'''
assert out.count(old) == 1
# cari badan fungsi untuk sisip sebelum return
import re
m = re.search(r"def _ugc302_store\(st\):\n(.*?)\n(?=def )", out, re.S)
assert m, "store body"
body = m.group(1)
assert "_ugc320_heal_duplicates" not in body
# sisipkan heal sebelum return terakhir di badan fungsi
idx = body.rfind("\n    return")
assert idx > 0, body[-400:]
newbody = body[:idx] + "\n    if _ugc320_heal_duplicates(st): save_state(st)" + body[idx:]
out = out[:m.start(1)] + newbody + out[m.end(1):]

# --- metadata: snapshot publikasi + tag enum + protocol 0.2.93 ---
rep('''def _ugc302_metadata(st,rec):
    _owner=(st.get("accounts") or {}).get(str(rec.get("ownerId") or "")) or {}''',
'''def _ugc302_metadata(st,rec):
    rec=_ugc320_pub_view(rec)
    _owner=(st.get("accounts") or {}).get(str(rec.get("ownerId") or "")) or {}''')
rep('"protocolVersion":"0.2.94"', '"protocolVersion":"0.2.93"')

# tag wire nama enum client (GameType/Roleplay), internal tetap snake
old = '''            "tags":_ugc306_tags_norm(rec.get("tags") or []),'''
new = '''            "tags":[{"tagType":"GameType",
                     "tagId":str(t.get("tagId") or "").replace("_"," ").title().replace(" ","")}
                    for t in _ugc306_tags_norm(rec.get("tags") or [])],'''
rep(old, new)

# --- create: jangan dobel bila slot terrain tipe itu habis ---
old = '''            if len(_mine)>=max(1,admin_setting("ugcMaxActivities")):
                log_block("ugc-v302","create DITOLAK limit uid=%s total=%d"%(_uid[:8],len(_mine)))
                return _ugc302_err(_resp,0)'''
new = '''            if len(_mine)>=max(1,admin_setting("ugcMaxActivities")):
                log_block("ugc-v302","create DITOLAK limit uid=%s total=%d"%(_uid[:8],len(_mine)))
                return _ugc302_err(_resp,0)
            # v320 satu slot inventory per terrain dimiliki:
            # record tipe sama yang sudah mengisi semua slot
            # dikembalikan, bukan dibuat duplikat berebut slot.
            _same320=[r for r in _mine
                      if int(r.get("type",0) or 0)==int(_type or 0)]
            _owned320=list(_acc.get("owned") or []).count(_type)
            if _type and _same320 and len(_same320)>=max(1,_owned320):
                _same320.sort(key=lambda r:(
                    not bool(_ugc317_publication_status(r)),
                    -int(r.get("updatedAt",0) or 0)))
                log_block("ugc-v320","create pakai record lama uid=%s id=%s terrain=%d slot=%d"%(
                    _uid[:8],str(_same320[0].get("id"))[:8],_type,_owned320))
                return _resp,pb_str(1,str(_same320[0].get("id") or ""))'''
rep(old, new)

# --- activity/get tamu: snapshot publikasi ---
old = '''            _data304=_ugc302_data_bytes(_rec,published=_published)'''
new = '''            _view320=_rec if _owner else _ugc320_pub_view(_rec)
            _data304=_ugc302_data_bytes(_view320,published=_published)'''
rep(old, new)

# --- publish: snapshot = isi sekarang ---
old = '''            _rec["status"]="ACTIVE"
            _rec["publicationStatus317"]="ACTIVE"
            _rec["draftDirty317"]=False'''
new = '''            _rec["status"]="ACTIVE"
            _rec["publicationStatus317"]="ACTIVE"
            _rec["draftDirty317"]=False
            _rec["publishedSnapshot320"]=_ugc320_snapshot(_rec)'''
rep(old, new)

# log draft/list ids untuk verdict berikutnya
old = '''            log_block("ugc-v317","draft/list uid=%s total=%d draft=%d published_bersih=%d status=%s"%(
                _uid[:8],len(_all317),len(_mine),
                len(_all317)-len(_mine),
                ",".join(sorted(_ugc317_wire_status(r) for r in _all317))))'''
new = '''            log_block("ugc-v320","draft/list uid=%s total=%d draft=%d published=%d ids=%s status=%s"%(
                _uid[:8],len(_all317),len(_mine),
                len(_all317)-len(_mine),
                ",".join(str(r.get("id"))[:8] for r in _mine),
                ",".join(sorted(_ugc317_wire_status(r) for r in _all317))))'''
rep(old, new)

open(sys.argv[2], "w", encoding="utf-8").write(out)
print("patch v320 OK", len(out))
