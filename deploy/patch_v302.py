#!/usr/bin/env python3
# Patch v301 -> v302 Builder/UGC lengkap.
import io, os, sys
src_path, dst_path = sys.argv[1], sys.argv[2]
s = io.open(src_path, encoding="utf-8").read()
module = io.open(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                              "ugc_module.py"), encoding="utf-8").read()

def rep(old, new, count=1, label=""):
    global s
    assert old in s, "anchor tidak ditemukan: " + (label or old[:80])
    s = s.replace(old, new, count)

rep("SERVER_VERSION=301", "SERVER_VERSION=302", label="version")

# Setting panel Builder (mini terlabel)
rep('    ("passBonusBankGems","Bonus bank pass gems cadangan lama (v299 tidak dipakai; pool lootbox asli capture)","Pass & kalender",10,0,100000),',
    '    ("passBonusBankGems","Bonus bank pass gems cadangan lama (v299 tidak dipakai; pool lootbox asli capture)","Pass & kalender",10,0,100000),\n'
    '    ("ugcMaxActivities","Builder maks activity per akun (mini terlabel)","Builder/UGC",20,1,1000),\n'
    '    ("ugcMaxItems","Builder maks item per activity (mini terlabel)","Builder/UGC",2000,1,100000),\n'
    '    ("ugcMaxRooms","Builder maks room per activity (mini terlabel)","Builder/UGC",64,1,1000),\n'
    '    ("ugcRequireTerrain","Builder wajib punya terrain saat create 1=ya 0=tidak (server asli menolak DOES_NOT_POSSESS, syarat persis belum terbukti)","Builder/UGC",0,0,1),\n'
    '    ("ugcRequireItems","Builder wajib punya item saat edit 1=ya 0=tidak (server asli MissingNeededItems)","Builder/UGC",0,0,1),\n'
    '    ("ugcRequireThumbnail","Builder wajib thumbnail saat publish 1=ya 0=tidak","Builder/UGC",0,0,1),',
    label="settings")

# Modul UGC sebelum mechanic_response
rep("def mechanic_response(name,data):",
    module + "\n\ndef mechanic_response(name,data):", label="module")

# Dispatch mechanic Builder di awal dispatcher
rep('    f=parse_pb(data); eid=f_int(f,1,0); now=int(time.time())',
    '    f=parse_pb(data); eid=f_int(f,1,0); now=int(time.time())\n'
    '    _ugc302=_ugc302_mechanic(name,data)\n'
    '    if _ugc302 is not None: return _ugc302',
    label="mechanic dispatch")

# HTTP metadata activities sebelum Youni
rep('    if path.startswith("/api/v1/") or path.startswith("/api/"):',
    '    _ugc302_http=_ugc302_route(path,req,method,bearer,body)\n'
    '    if _ugc302_http is not None: return _ugc302_http\n'
    '    if path.startswith("/api/v1/") or path.startswith("/api/"):',
    label="http route")

# Allocation activity divalidasi
rep('        if _act: _room="activity:"+_act',
    '        if _act:\n'
    '            _ugc302_alloc=_ugc302_alloc_check(_uid,_act)\n'
    '            if _ugc302_alloc: return _ugc302_alloc\n'
    '            _room="activity:"+_act',
    label="allocation")

# Thumbnail biner di Handler sebelum config portal
rep('        if any(k in path_only for k in ("recurrent_activities_config"',
    '        if _ugc302_thumb_handle(self,path_only,body): return\n'
    '        if any(k in path_only for k in ("recurrent_activities_config"',
    label="thumbnail handler")

# State panel + aksi panel
rep('            "eventCurrencies":list(EVENT_CURRENCIES)+["Xmas2026"]}',
    '            "eventCurrencies":list(EVENT_CURRENCIES)+["Xmas2026"],\n'
    '            "ugc":_ugc302_admin_summary()}',
    label="admin state")
rep('    action=str(obj.get("action") or "")',
    '    action=str(obj.get("action") or "")\n'
    '    _ugc302_admin=_ugc302_admin_action(obj)\n'
    '    if _ugc302_admin is not None:\n'
    '        return _ugc302_admin if isinstance(_ugc302_admin,tuple) else (200,_ugc302_admin)',
    label="admin action")

# Panel: halaman Builder/UGC
rep("events:['Progres & event','calendar']",
    "events:['Progres & event','calendar'],builder:['Builder/UGC','box']",
    label="panel pages")
s = s.replace("'moderation','events']", "'moderation','events','builder']")
rep("events:renderEvents,server:renderServer",
    "events:renderEvents,builder:renderBuilder,server:renderServer",
    label="panel dispatch")
builder_js = r"""
function ugcActs(){return (S.ugc&&S.ugc.activities)||[]}
function renderBuilder(){
 const acts=ugcActs(),reports=(S.ugc&&S.ugc.reports)||[],slots=(S.ugc&&S.ugc.portalSlots)||[],aliases=(S.ugc&&S.ugc.portalAliases)||{};
 const cards=acts.map(a=>`<article class="card"><div class="card-body">
  <div class="between"><h3>${esc(a.name||'(tanpa nama)')}</h3>${badge(a.status,a.status==='ACTIVE'?'green':a.status==='DRAFT'?'gray':'red',true)}</div>
  <p class="muted small">${esc(a.userNickname||'')} · terrain ${num(a.type)} · ${num(a.items)} item · ${num(a.rooms)} room · ${num(a.visits)} kunjungan · ${num(a.ccu)} online${a.isFeatured?' · featured':''}${a.portalSlot?' · portal '+esc(a.portalSlot):''}</p>
  <p class="small wrap-anywhere">ID ${esc(a.id)}</p>
  <div class="card-actions">
   <button class="btn btn-sm" onclick="ugcAct('ugc_set_status','${esc(a.id)}',{status:'ACTIVE'})">Aktifkan</button>
   <button class="btn btn-sm btn-subtle" onclick="ugcAct('ugc_set_status','${esc(a.id)}',{status:'INACTIVE'})">Nonaktifkan</button>
   <button class="btn btn-sm btn-subtle" onclick="ugcAct('ugc_set_status','${esc(a.id)}',{status:'ERROR'})">Moderasi</button>
   <button class="btn btn-sm btn-subtle" onclick="ugcAct('ugc_featured','${esc(a.id)}',{featured:${a.isFeatured?'false':'true'}})">${a.isFeatured?'Hapus featured':'Featured'}</button>
   <button class="btn btn-sm btn-subtle" onclick="ugcRename('${esc(a.id)}')">Ganti nama</button>
   <button class="btn btn-sm btn-danger" onclick="ugcDelete('${esc(a.id)}','${esc(a.name||'')}')">Hapus</button>
  </div>
  <div class="card-actions">${slots.map(sl=>`<button class="btn btn-sm btn-subtle" onclick="ugcAct('ugc_portal_assign','${esc(a.id)}',{slot:'${esc(sl.slot)}'})">Portal ${esc(sl.slot)}</button>`).join('')}</div>
 </div></article>`).join('');
 const reps=reports.map(r=>`<div class="mini-row"><span class="grow"><strong>${esc(r.activityId)}</strong><br><small class="muted">${esc(r.reason||'(tanpa alasan)')} · ${esc(r.status)} · ${new Date(r.at*1000).toLocaleString('id-ID')}</small></span><button class="btn btn-sm" onclick="ugcAct('ugc_report_resolve','',{reportId:'${esc(r.id)}',status:'resolved'})">Selesai</button><button class="btn btn-sm btn-subtle" onclick="ugcAct('ugc_report_resolve','',{reportId:'${esc(r.id)}',status:'dismissed'})">Abaikan</button></div>`).join('');
 return heading('Builder/UGC','Draft, activity publish, portal, report, dan moderasi. Portal memakai ID config asli sebagai alias ke activity lokal.')
  +`<section class="card card-body mb"><h2>Slot portal</h2><p class="muted small">${slots.map(sl=>esc(sl.slot)+' → '+esc(aliases[sl.activityId]||sl.activityId)).join('<br>')}</p></section>`
  +(cards||emptyState('Belum ada activity','Buat draft dari menu Builder di game.'))
  +`<section class="card card-body mt"><h2>Report (${reports.length})</h2><div class="mini-list">${reps||'<p class="muted">Tidak ada report.</p>'}</div></section>`;
}
async function ugcAct(action,activityId,extra){try{await act(Object.assign({action,activityId},extra||{}));toast('Builder/UGC diperbarui')}catch(e){}}
function ugcRename(id){openModal('Ganti nama activity','Nama minimal 4 karakter.',`<form data-form="ugc-rename" data-id="${esc(id)}"><div class="form-grid">${field('Nama','name','',{required:true,full:true})}</div>${formActions('Simpan nama','builder')}</form>`)}
function ugcDelete(id,name){openModal('Hapus activity','Activity '+name+' akan dihapus dari daftar dan tidak bisa dikunjungi.',`<form data-form="ugc-delete" data-id="${esc(id)}">${formActions('Hapus activity','builder')}</form>`)}
"""
rep("function renderNav(){", builder_js + "\nfunction renderNav(){", label="panel builder js")

rep("  if(form.dataset.form==='create-player')",
    "  if(form.dataset.form==='ugc-rename'){await act({action:'ugc_rename',activityId:id,name:get('name')});closeModal()}\n"
    "  else if(form.dataset.form==='ugc-delete'){await act({action:'ugc_delete',activityId:id});closeModal()}\n"
    "  else if(form.dataset.form==='create-player')",
    label="panel form ugc")

io.open(dst_path, "w", encoding="utf-8").write(s)
print("patched", len(s))
