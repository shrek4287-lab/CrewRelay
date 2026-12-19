// Technician queue and live activity. All access decisions are made by the API.
let currentJob=null, detailSequence=0, displayedRevision=-1, wasAssigned=false;
let syncStop=null;
const finished=s=>['Completed','Closed','Cancelled'].includes(s);
function myJobs(all){
  const today=new Date().toLocaleDateString('sv-SE');
  const jobs=all.filter(j=>j.tech===me.id);
  const oldShifts=all.filter(j=>j.tech!==me.id&&j.my_open_clock);
  const upcoming=j=>!finished(j.status);
  const isToday=j=>upcoming(j)&&j.scheduled?.slice(0,10)===today;
  const group=j=>j.my_open_clock?'Clocked in':finished(j.status)?'History':['On site','In progress','En route'].includes(j.status)?'Underway':j.status==='On hold'?'On hold':isToday(j)?'Today':!j.scheduled?'Unscheduled':j.scheduled.slice(0,10)<today?'Past due':'Upcoming';
  const rank=j=>['Clocked in','Underway','Today','Past due','On hold','Upcoming','Unscheduled','History'].indexOf(group(j));
  jobs.sort((a,b)=>rank(a)-rank(b)||(finished(a.status)?-1:1)*(a.scheduled||'').localeCompare(b.scheduled||''));
  const tabs={Open:upcoming,Today:isToday,History:j=>finished(j.status),All:()=>true};
  const selected=jobs.filter(tabs[filter]||tabs.Open);
  const sections=[...new Set(selected.map(group))];
  main.innerHTML=`<div class="row"><h1>My jobs</h1><span class="muted">${esc(new Date().toLocaleDateString(undefined,{weekday:'long',month:'short',day:'numeric'}))}</span></div>
  ${oldShifts.map(j=>`<section><p>You have an open time entry on job #${Number(j.id)}. This job is no longer assigned to you.</p><button data-end-shift="${Number(j.id)}">Clock out</button></section>`).join('')}
  <div class="job-tabs">${Object.entries(tabs).map(([name,test])=>`<button type="button" class="${filter===name?'':'secondary'}" aria-pressed="${filter===name}" data-scope="${name}">${name} · ${jobs.filter(test).length}</button>`).join('')}</div>
  ${sections.map(name=>`<h2 class="queue-group">${name}</h2><div class="grid crew-queue">${selected.filter(j=>group(j)===name).map(j=>`<article class="card">
  <div class="row"><small>JOB-${j.id}</small><span class="pill">${esc(j.status)}</span></div>
  <h2>${esc(j.title)}</h2><button type="button" class="visit-customer" data-visit-customer="${j.customer_id}"><strong>${esc(j.customer_name)}</strong><small>Contact, history &amp; photos ›</small></button>
  <p>${esc(prettyDate(j.scheduled))}${j.scheduled_end?' · Finish '+esc(prettyDate(j.scheduled_end)):''}</p>${j.correction&&!finished(j.status)?'<strong class="attention">Correction requested</strong>':''}<div class="job-meta"><span>${esc(j.checklist_name||j.type)}</span><span>${esc(j.priority)} priority</span><span>${j.photo_count} photos</span>${j.office_photos?`<b class="ref-label">${Number(j.office_photos)} from office</b>`:''}</div>
  ${j.address?`<a class="queue-address" href="${esc(mapLinks(j.address).directions)}" target="_blank" rel="noopener noreferrer" title="Get directions in Google Maps">${esc(j.address)} ↗</a>`:''}
  <div class="bar"><i style="width:${Number(j.progress)}%"></i></div><div class="row"><small>${j.progress}% checklist</small><button data-job="${j.id}">${j.my_open_clock||group(j)==='Underway'?'Continue job':finished(j.status)?'Review job':'View job'}</button></div></article>`).join('')}</div>`).join('')||'<section>No jobs in this view. Your office assigns your work.</section>'}`;
  main.querySelectorAll('[data-visit-customer]').forEach(b=>b.onclick=safe(async()=>{
    const y=window.scrollY,scope=filter;
    const back=async()=>{view='My jobs';filter=scope;await board();window.scrollTo(0,y)};
    await openCustomerArchive(Number(b.dataset.visitCustomer),back,'← My jobs');
  }));
  main.querySelectorAll('[data-end-shift]').forEach(b=>b.onclick=safe(async()=>{
    if(!confirm('Clock out of job #'+b.dataset.endShift+' now?'))return;
    await api('/ops/'+b.dataset.endShift+'/clock/out',{});await board();
  }));
  main.querySelectorAll('[data-scope]').forEach(b=>b.onclick=safe(()=>{filter=b.dataset.scope;return board()}));
  main.querySelectorAll('[data-job]').forEach(b=>b.onclick=safe(()=>detail(+b.dataset.job)));
}
function draftForms(){
  return [...main.querySelectorAll('form[data-dirty],form[data-pending]')];
}
function anotherDraft(target){
  const others=draftForms().filter(f=>f!==target);
  return others.some(f=>f.dataset.pending)||!!(others.length&&!confirm('Saving this form will discard unsaved changes in another form. Continue?'));
}
function deferUpdate(j){
  if(wasAssigned&&!j.editable)return false;
  if(displayedRevision===j.revision)return true;
  if(!draftForms().length&&!main.querySelector('.map-preview:not([hidden])'))return false;
  const banner=$('#edit-warning');
  if(banner){
    banner.hidden=false;
    banner.querySelector('span').textContent='Job updated · '+j.status+' · '+prettyDate(j.scheduled)+'. Your edits are still here. Copy any notes before reloading.';
    const latest=banner.querySelector('p');
    latest.textContent=j.notes?'Latest saved notes: '+j.notes:'';
  }
  return true;
}
function installFieldTools(j,o){
  displayedRevision=j.revision;wasAssigned=j.editable;
  const banner=document.createElement('aside');banner.id='edit-warning';banner.hidden=true;banner.setAttribute('role','status');
  banner.innerHTML='<span></span><p></p><button type="button">Reload job</button>';
  banner.querySelector('button').onclick=safe(()=>{if(!draftForms().length||confirm('Discard local edits and reload this job?'))return detail(j.id)});
  main.prepend(banner);
  for(const f of main.querySelectorAll('form')){
    const mark=()=>{f.dataset.dirty='1'};
    f.addEventListener('input',mark);f.addEventListener('change',mark);
    f.querySelector('canvas')?.addEventListener('pointerdown',mark);
  }
  if(me.role==='tech'||!j.editable||finished(j.status))return;
  const work=$('#work'), next={'Assigned':['En route','En route'],'En route':['On site','Arrived'],'On site':['In progress','Start work'],'On hold':['In progress','Resume work'],'In progress':['Completed','Complete job']}[j.status];
  const box=document.createElement('section');box.className='field-tools';
  box.innerHTML='<div class="field-actions"></div><div class="field-jumps"></div>';
  const actions=box.firstElementChild,jumps=box.lastElementChild;
  const jump=el=>{el.scrollIntoView({behavior:'smooth',block:'start'})};
  const action=(label,fn,parent=actions)=>{
    const b=document.createElement('button');b.type='button';b.textContent=label;b.onclick=safe(fn);parent.append(b);return b;
  };
  if(next&&work.querySelector('select')){
    action(next[1],()=>{
      if(next[0]==='Completed'){
        if(work.querySelector('input[name=done]:not(:checked)')){jump(work);return toast('Finish the checklist before completing this job.')}
        if(!j.signature){jump($('#sign'));return toast('Save the checklist and collect the customer signature first.')}
        if(o.labor.some(l=>!l.departure))return toast('Close any open time entries first.');
        if(!confirm('Complete this job and send it to the office for review?'))return;
      }
      if(work.dataset.pending)return;
      work.elements.status.value=next[0];work.requestSubmit();
    });
  }
  const clocked=o.labor.some(l=>l.uid===me.id&&!l.departure);
  const clock=clocked?'out':'in';
  action(clocked?'Clock out':'Clock in',async e=>{
    if(draftForms().length)return toast('Save your current edits before using the clock.');
    const b=e.currentTarget;b.disabled=true;
    try{await api('/ops/'+j.id+'/clock/'+clock,{});await detail(j.id,true);toast('Clocked '+clock)}
    finally{b.disabled=false}
  }).className='secondary';
  for(const [sel,label] of [['#work','Checklist & notes'],['#upload','Photos'],['#comment','Comment'],['#sign','Signature']]){
    const el=$(sel);if(el)action(label,()=>jump(el),jumps);
  }
  main.querySelector('h1').nextElementSibling.after(box);
  if($('#clockin'))$('#clockin').hidden=true;
  if($('#clockout'))$('#clockout').hidden=true;
}
function stopSync(){
  syncStop?.();syncStop=null;
  if(typeof dispatchReturn!=='undefined')dispatchReturn=null;
  $('#sync').hidden=true;currentJob=null;detailSequence++;displayedRevision=-1;
}
function beginSync(){
  stopSync();
  const badge=$('#sync'),uid=me.id;
  let ws,stopped=false,last=-1,busy=false,queued=false,online=false,lastMessage=0,polling=false;
  const show=(label,on=false)=>{if(!stopped){badge.hidden=false;badge.classList.toggle('connected',on);badge.textContent=label}};
  const expire=()=>{if(!stopped){token=false;auth();toast('Session ended. Please sign in again.')}};
  async function update(){
    if(stopped||document.hidden)return;
    if(busy){queued=true;return}
    busy=true;
    try{
      if(['Team board','My jobs'].includes(view))await board();
      else if(view==='detail'&&currentJob&&$('#edit-warning'))await detail(currentJob,true);
      else if(view==='Activity')await navigate(view);
      else if(view==='Schedule')await calendarView(true);
    }catch(e){last=-1;show('Update delayed · retrying')}
    finally{busy=false;if(queued){queued=false;update()}}
  }
  function receive(data){
    if(stopped)return;
    if(data.uid!==uid)return expire();
    if(data.revision!==last){last=data.revision;update()}
  }
  async function poll(){
    if(stopped||polling||document.hidden)return;
    polling=true;
    try{
      const r=await fetch('/api/revision',{cache:'no-store',credentials:'same-origin'});
      if(r.status===401)return expire();
      if(!r.ok)throw Error();
      receive(await r.json());
      if(!online)show('Checking for changes every 5 seconds');
    }catch{show('Connection lost · updates may be delayed')}
    finally{polling=false}
  }
  function connect(){
    if(stopped||ws)return;
    try{ws=new WebSocket((location.protocol==='https:'?'wss://':'ws://')+location.host+'/api/live')}
    catch{show('Checking for changes every 5 seconds');return}
    ws.onmessage=e=>{if(stopped)return;lastMessage=Date.now();online=true;show('Live updates',true);receive(JSON.parse(e.data))};
    ws.onclose=e=>{ws=null;online=false;if(stopped)return;if(e.code===4401)return expire();show('Reconnecting…');poll()};
  }
  function resume(){if(!document.hidden){last=-1;poll();connect()}}
  const backup=setInterval(()=>{if(!online||last<0||Date.now()-lastMessage>25000){if(online&&Date.now()-lastMessage>25000){online=false;ws?.close()}poll()}},5000);
  const retry=setInterval(connect,15000);
  document.addEventListener('visibilitychange',resume);window.addEventListener('online',resume);
  syncStop=()=>{stopped=true;clearInterval(backup);clearInterval(retry);ws?.close();document.removeEventListener('visibilitychange',resume);window.removeEventListener('online',resume)};
  show('Connecting…');connect();
}

// Office photos are private job attachments. An empty caption still marks a reference.
function photoPicker(){
  return `<fieldset class="ref-picker"><legend>Office jobsite photos</legend>
    <small>For the assigned technician only. JPEG or PNG, up to 10 MB each. Excluded from customer PDFs.</small>
    <label>Add photos<input type="file" accept="image/jpeg,image/png" multiple></label>
    <div class="ref-list"></div><output aria-live="polite"></output></fieldset>`;
}
function bindPicker(root){
  const box=root.querySelector('.ref-picker'),picker=box.querySelector('input'),list=box.querySelector('.ref-list'),out=box.querySelector('output');
  const rows=new Map();
  picker.onchange=()=>{
    out.textContent='';
    for(const file of picker.files){
      if(file.size>10485760||!['image/jpeg','image/png'].includes(file.type)){
        out.textContent+=file.name+' skipped. Choose a JPEG or PNG up to 10 MB. ';continue;
      }
      const row=document.createElement('div');
      row.innerHTML='<img alt="Selected photo"><label><span></span><textarea maxlength="400" rows="2" placeholder="What should the technician look for?"></textarea></label><button type="button" class="secondary">Remove</button>';
      row.querySelector('span').textContent='Crew note · '+file.name;
      const img=row.querySelector('img'),url=URL.createObjectURL(file);
      img.onload=img.onerror=()=>URL.revokeObjectURL(url);img.src=url;
      row.querySelector('button').onclick=()=>{rows.delete(row);row.remove()};
      list.append(row);rows.set(row,file);
    }
    picker.value='';
  };
  return async id=>{
    const failed=[];
    box.disabled=true;
    try{
      for(const [row,file] of rows){
        out.textContent='Uploading '+file.name+'…';
        const data=new FormData();
        data.append('file',file);data.append('reference','true');data.append('caption',row.querySelector('textarea').value);
        try{await FieldStore.photo(id,data);rows.delete(row);row.remove()}
        catch(e){failed.push(file.name+' — '+e.message)}
      }
      out.textContent=failed.length?'Upload failed. '+failed.join(' · '):'Photos saved';
      return failed;
    }finally{box.disabled=false}
  };
}
function showOfficePhotos(j,canAdd){
  const photos=j.attachments.filter(a=>a.office_note!=null);
  if(!canAdd&&!photos.length)return;
  const section=document.createElement('section');section.className='office-photos';
  section.innerHTML=`<h2>Jobsite photos from the office · ${photos.length}</h2>
    ${photos.length?`<p>Review before starting work. Tap a photo to open it full size.</p><div class="archive-grid">${photos.map(customerFileCard).join('')}</div>`:''}
    ${canAdd?`<form id="office-upload">${photoPicker()}<button>Save jobsite photos</button></form>`:''}`;
  main.querySelector('h1').nextElementSibling.after(section);
  const upload=section.querySelector('form');
  if(upload){
    const send=bindPicker(upload);
    form('#office-upload',async()=>{
      if(!upload.querySelector('.ref-list').children.length)return toast('Select a photo first.');
      const failed=await send(j.id);
      if(!failed.length){await detail(j.id);toast('Office photos saved')}
      else toast('Retry the remaining photos.');
    });
  }
}

// Time entries stay with the original technician.
function fieldPlan(j,o,uid){
  const active=o.labor.filter(x=>!x.departure),mine=active.some(x=>x.uid===uid);
  const hoursLogged=o.labor.some(x=>x.uid===uid);
  const left=j.tasks.filter(x=>!x.done).length;
  const blocked=left>0||!j.signature||active.length>0||j.status!=='In progress';
  const next={
    Assigned:['En route','En route','Review the instructions and office photos before leaving.'],
    'En route':['Arrived','On site','Mark arrival once you reach the site.'],
    'On site':['Start work','In progress',mine?'Your clock is running.':'Clock in to record your time on site.'],
    'On hold':['Resume work','In progress','Check crew comments before resuming.']
  }[j.status];
  const pane=finished(j.status)?'Finish':j.status==='In progress'?(left?'Work':'Finish'):'Brief';
  return {mine,active,left,blocked,next,pane,hoursLogged};
}

function technicianGuide(j,o,ops,saved,refresh,prevY){
  const plan=fieldPlan(j,o,me.id),final=finished(j.status),work=$('#work');
  const host=document.createElement('div');
  host.className='tech-guide';host.dataset.guide=j.id;host.dataset.status=j.status;
  const tabs=['Brief','Work','Photos','Crew','Finish'],panels={};
  const info=main.querySelector('h1').nextElementSibling;
  info.after(host);
  const actions=document.createElement('div'),bar=document.createElement('div');
  actions.className='guide-actions';bar.className='guide-tabs';bar.setAttribute('role','group');bar.setAttribute('aria-label','Job sections');
  host.append(actions,bar);
  for(const key of tabs){
    const panel=document.createElement('div');panel.className='guide-panel';panel.id='pane-'+key;
    panels[key]=panel;host.append(panel);
  }
  function show(key,scroll=true){
    host.dataset.pane=key;
    for(const b of bar.children){
      const on=b.dataset.key===key;
      b.setAttribute('aria-pressed',String(on));panels[b.dataset.key].hidden=!on;
    }
    if(host.updateDock)host.updateDock();
    if(scroll)bar.scrollIntoView({block:'start'});
  }
  function button(parent,label,handler,secondary=false){
    const b=document.createElement('button');b.type='button';b.textContent=label;
    if(secondary)b.className='secondary';
    b.onclick=safe(handler);parent.append(b);return b;
  }
  for(const key of tabs){
    const b=button(bar,key==='Crew'?'Updates':key,()=>show(key));b.dataset.key=key;b.setAttribute('aria-controls','pane-'+key);
  }
  const tool=key=>main.querySelector('[data-tool="'+key+'"]');
  const brief=tool('Brief'),office=main.querySelector('.office-photos');
  const phone=(j.customer_info.phone||'').replace(/[^0-9+]/g,'');
  if(phone){
    const call=document.createElement('a');call.href='tel:'+phone;call.className='link-button secondary-link';call.textContent='Call customer';
    brief.querySelector('p').append(' ',call);
  }
  if(j.correction)host.insertAdjacentHTML('afterbegin','<p class="attention">Office correction · '+esc(j.correction)+'</p>');
  panels.Brief.append(brief);
  if(office){
    const link=button(brief,'Review office photos · '+j.attachments.filter(x=>x.office_note!=null).length,()=>office.scrollIntoView({block:'start'}),true);
    brief.querySelector('h2').after(link);panels.Brief.append(office);
  }
  panels.Work.append(tool('Work'));panels.Photos.append(tool('Photos'));
  const sign=tool('Finish');
  // Move the existing forms intact so their handlers and unsaved inputs survive tab changes.
  const groups={};let group;
  for(const node of [...ops.childNodes]){
    if(node.dataset?.group)group=groups[node.dataset.group]=document.createElement('div');
    if(group)group.append(node);
  }
  const folds=[];
  function fold(parent,key,label,...nodes){
    const box=document.createElement('details');box.className='guide-fold';box.dataset.fold=key;
    const title=document.createElement('summary');title.textContent=label;
    box.append(title,...nodes.filter(Boolean));parent.append(box);folds.push(box);
    box.open=(saved?.open||'').split(',').includes(key);
    box.ontoggle=()=>{host.dataset.open=folds.filter(x=>x.open).map(x=>x.dataset.fold).join(',')};
  }
  const part=groups.Readings?.querySelector('#part'),asset=groups.Readings?.querySelector('#asset'),comment=groups.Readings?.querySelector('#comment');
  fold(panels.Work,'equipment','Equipment & service history',tool('Equipment'),groups.History,asset);
  fold(panels.Work,'parts','Materials · '+o.parts.length,groups.Parts,part);
  if(groups.Readings&&!j.reading_sections?.length)fold(panels.Work,'readings',readingsTitle(j),groups.Readings);
  const crew=document.createElement('section');crew.innerHTML='<h2>Job updates</h2>';
  if(comment)crew.append(comment);
  crew.append(groups.Records);panels.Crew.append(crew);
  fold(panels.Crew,'timeline','Job timeline',groups.Timeline);
  const report=groups.Time.querySelector('#report');
  for(const b of groups.Time.querySelectorAll('#clockin,#clockout'))b.remove();
  ops.remove();
  const check=document.createElement('section');check.className='handoff';
  check.innerHTML=`<h2>${final?esc(j.status):'Ready to finish?'}</h2>
    <p>${plan.left?plan.left+' checklist items left':'Checklist resolved · '+j.tasks.filter(t=>t.skipped).length+' not applicable'}</p>
    <p>${j.signature?'✓ Signed by '+esc(j.signer):'Customer signature missing'}</p>
    <p>${plan.active.length?'Still clocked in · '+plan.active.map(x=>esc(x.name)).join(', '):'Clocked out'}</p>
    ${!plan.hoursLogged?'<small>No time recorded for you on this job.</small>':''}
    ${!final&&j.status!=='In progress'?'<p>Start or resume work before completing this job.</p>':''}`;
  check.insertAdjacentHTML('beforeend',evidencePanel(j));panels.Finish.append(check,sign);
  fold(panels.Finish,'time','Time entries',groups.Time);
  if(report)check.append(report);
  if(final&&j.notes){const text=document.createElement('p');text.textContent=j.notes;tool('Work').append(text)}
  if(!final){
    // Completion always goes through the reviewed Finish screen.
    work.querySelector('option[value="Completed"]')?.remove();
    const setAction=async(status,clock)=>{
      if(draftForms().length){
        const f=draftForms()[0];const parent=f.closest('.guide-panel');
        if(parent)show(parent.id.slice(5));
        const d=f.closest('details');if(d)d.open=true;
        f.scrollIntoView({block:'center'});return toast('Save these edits first.');
      }
      if(host.dataset.saving)return;
      if(status==='Completed'&&await FieldStore.blocked(j.id))return toast('Sync pending work and photos first.');
      if(status==='Completed'&&evidence(j).some(x=>x.missing.length)&&!confirm('Some readings or photos are missing. Send these gaps to the office for review?'))return;
      if(status==='Completed'&&!confirm('Complete this job and send it to the office?'))return;
      host.dataset.saving='1';
      const controls=[...host.querySelectorAll('input,textarea,select,button')].filter(x=>!x.disabled);
      controls.forEach(x=>x.disabled=true);
      try{
        if(clock)await api('/ops/'+j.id+'/clock/'+clock,{});
        else await api('/jobs/'+j.id+'/work',{status,version:j.version,notes:j.notes||'',done:j.tasks.filter(x=>x.done).map(x=>x.id)});
        if(view==='detail'&&currentJob===j.id)await detail(j.id);
        toast(clock==='start'?'Clocked in · work started':clock?'Clocked '+clock:status==='Completed'?'Completed · sent to office':status);
      }finally{delete host.dataset.saving;controls.forEach(x=>x.disabled=false)}
    };
    const hint=document.createElement('p');actions.append(hint);
    hint.textContent=plan.next?.[2]||(plan.left?plan.left+' checklist items left. Save your work as you go.':'Review your photos and collect the customer signature.');
    if(j.status==='On site'&&!plan.mine&&!plan.hoursLogged){
      hint.textContent='Start your shift and mark this job in progress together.';
      button(actions,'Clock in & start work',()=>setAction(null,'start'));
    }else if(plan.next)button(actions,plan.next[0],()=>setAction(plan.next[1]));
    else if(j.status==='In progress')button(actions,plan.left?'Open checklist':'Review & finish',()=>show(plan.left?'Work':'Finish'));
    if(j.status!=='On site'||plan.mine||plan.hoursLogged)button(actions,plan.mine?'Clock out':'Clock in',()=>setAction(null,plan.mine?'out':'in'),true);
    if(plan.left)button(check,'Return to checklist',()=>show('Work'),true);
    if(plan.mine)button(check,'Clock out',()=>setAction(null,'out'),true);
    if(!plan.blocked)button(check,'Complete job',()=>setAction('Completed'));
    if(j.signature){
      const form=sign.querySelector('form');if(form){form.hidden=true;button(sign,'Replace signature',()=>{form.hidden=false},true)}
    }
  }else{
    button(actions,'Return to my jobs',()=>navigate('My jobs'));
  }
  const stageChanged=saved&&saved.status!==j.status;
  const key=saved&&!stageChanged?saved.pane:plan.pane;
  host.dataset.open=folds.filter(x=>x.open).map(x=>x.dataset.fold).join(',');
  host.addEventListener('input',()=>{
    for(const b of bar.children)b.classList.toggle('unsaved',!!panels[b.dataset.key].querySelector('form[data-dirty]'));
  });
  if(!final){
    const tag=document.createElement('small');tag.className='clock-state';
    tag.textContent=plan.mine?'● Clocked in':'○ Clocked out';
    actions.append(tag);
    installPhoneTools(host,panels,actions,check,show,button,j,plan);
  }
  show(tabs.includes(key)?key:'Brief',false);
  if(!saved||stageChanged)window.scrollTo(0,0);
  else if(refresh)window.scrollTo(0,prevY);
}

function installPhoneTools(host,panels,actions,check,show,button,j,plan){
  const upload=panels.Photos.querySelector('#upload'),work=panels.Work.querySelector('#work');
  const file=upload.elements.file;
  const camera=document.createElement('input');
  camera.type='file';camera.name='camera';camera.accept='image/jpeg,image/png';camera.setAttribute('capture','environment');camera.hidden=true;
  const previews=document.createElement('div');previews.className='shot-preview';
  const take=button(upload,'Take photo',()=>{if(!camera.files.length||confirm('Replace this unsaved photo?'))camera.click()},true);
  upload.prepend(take,camera);file.after(previews);
  const files=()=>[...file.files,...camera.files];
  function preview(){
    previews.textContent='';file.required=!camera.files.length;
    for(const item of files()){
      const itemBox=document.createElement('div');
      if(['image/jpeg','image/png'].includes(item.type)){
        const image=document.createElement('img'),url=URL.createObjectURL(item);
        image.alt=item.name;image.onload=image.onerror=()=>URL.revokeObjectURL(url);image.src=url;
        itemBox.append(image);
      }
      itemBox.append(document.createTextNode(item.name));previews.append(itemBox);
    }
    if(files().length)button(previews,'Clear selection',()=>{
      camera.value='';file.value='';preview();
      if(!upload.elements.share.checked)delete upload.dataset.dirty;
      host.updateDock();
    },true);
    host.updateDock();
  }
  camera.onchange=file.onchange=preview;
  const dock=document.createElement('div');dock.className='field-dock';host.append(dock);
  const caption=document.createElement('small');dock.append(caption);
  let run;
  const shortcut=button(dock,'',()=>run());
  const gotoForm=f=>{
    show(f.closest('.guide-panel').id.slice(5),false);
    const fold=f.closest('details');if(fold)fold.open=true;
    f.scrollIntoView({block:'center'});
  };
  host.updateDock=()=>{
    const key=host.dataset.pane,active=panels[key];
    if(!active)return;
    const dirty=draftForms(),f=dirty.find(el=>active.contains(el))||dirty[0];
    const checked=work.querySelectorAll('[name=done]:checked').length;
    caption.textContent=checked+' / '+j.tasks.length+' tasks · '+(plan.mine?'Clocked in':'Clocked out');
    const action=(text,handler)=>{shortcut.textContent=text;run=handler};
    const finish=check.querySelector('button:not(.secondary)');
    if(f){
      caption.textContent=f.dataset.pending?'Saving…':'Unsaved · '+(f===work?checked+' / '+j.tasks.length+' tasks':f.closest('.guide-panel').id.slice(5));
      if(!active.contains(f)||f.closest('details:not([open])'))return action('Review edits',()=>gotoForm(f));
      const submit=f.querySelector('button:not([type]),button[type=submit]');
      return action(submit?.textContent||'Save',()=>{if(!f.dataset.pending)f.requestSubmit()});
    }
    if(key==='Photos')return action('Take photo',()=>take.click());
    if(plan.next){
      const primary=actions.querySelector('button');
      return action(primary.textContent,()=>primary.click());
    }
    if(plan.left)return action('Checklist',()=>gotoForm(work));
    if(key!=='Finish')return action('Review & finish',()=>show('Finish'));
    if(!j.signature)return action('Get signature',()=>gotoForm(panels.Finish.querySelector('#sign')));
    if(plan.mine)return action('Clock out',()=>actions.querySelector('button.secondary').click());
    if(finish)return action('Complete job',()=>finish.click());
    action('Review time',()=>{const time=panels.Finish.querySelector('details');time.open=true;time.scrollIntoView()});
  };
  for(const event of ['input','change','pointerdown','toggle']){
    host.addEventListener(event,e=>{
      if(event!=='pointerdown'||e.target.tagName==='CANVAS')queueMicrotask(host.updateDock);
    },true);
  }
}

function checklistPreview(form,catalog){
  const kind=form.elements.type,choice=form.elements.checklist,preview=form.querySelector('.check-preview');
  function render(){
    const spec=catalog[choice.value];
    const shots=spec.sections?.filter(x=>x.photo).length||0;
    preview.innerHTML='<summary>Preview · '+spec.tasks.length+' tasks'+(shots?' · '+shots+' photo prompts':'')+'</summary>'+
      spec.tasks.map((task,i)=>{
        const group=spec.sections?.[i];
        return '<h3>'+(i+1)+' · '+esc(task.phase)+'</h3><p>'+esc(task.label)+'</p>'+
          (group?'<p>'+group.fields.map(esc).join(' · ')+'</p>'+(group.photo?'<p class="photo-tip">Photo · '+esc(group.photo)+'</p>':''):'');
      }).join('')+(spec.sections?'':'<p>'+spec.fields.map(esc).join(' · ')+'</p>');
  }
  function options(){
    const rows=Object.entries(catalog).filter(([,s])=>s.kind===kind.value);
    const category=rows.filter(([,s])=>!s.sections);
    const specific=rows.filter(([,s])=>s.sections).sort((a,b)=>a[1].name.localeCompare(b[1].name));
    const list=arr=>arr.map(([k,s])=>'<option value="'+esc(k)+'">'+esc(s.name)+'</option>').join('');
    choice.innerHTML=list(category)+'<optgroup label="Choose equipment">'+list(specific)+'</optgroup>';
    render();
  }
  kind.addEventListener('change',options);
  choice.addEventListener('change',render);options();
}
function checklistItems(tasks,editable){
  return tasks.map((task,i)=>{
    const heading=task.phase&&tasks[i-1]?.phase!==task.phase?`<h3 class="task-phase">${esc(task.phase)}</h3>`:'';
    return heading+`<label><input type="checkbox" name="done" value="${task.id}" ${task.done?'checked':''} ${editable?'':'disabled'}>${esc(task.label)}</label>`;
  }).join('');
}
function readingsTitle(j){
  return ['Service','Maintenance','Warranty'].includes(j.type)&&j.checklist_name?'Visit findings':'Commissioning readings';
}

// Keep measurements and checkmarks in the same versioned work submission.
function readingCards(j,edit){
  const groups=j.reading_sections||[];
  if(!groups.length)return checklistItems(j.tasks,edit);
  const paired=groups.length===j.tasks.length&&groups.every((g,n)=>g.title===j.tasks[n].phase);
  const first=paired?j.tasks.findIndex(t=>!t.done):0;
  const hint=edit?'<p class="muted">Photos upload automatically. Check the sync status before leaving. Tap Save work for readings and checkmarks. Tap Does not apply to skip an irrelevant item.</p>':'';
  return (paired?'':checklistItems(j.tasks,edit))+hint+groups.map((g,n)=>{
    const images=j.attachments.filter(a=>a.section_key===String(n));
    const task=paired?j.tasks[n]:null;
    const fields=g.fields.map(label=>edit?
      '<label>'+esc(label)+'<input type="text" data-reading="'+esc(label)+'" maxlength="'+(['Manufacturer','Model','Serial number'].includes(label)?120:240)+'" value="'+esc(j.reading_values[label])+'"></label>':
      '<p>'+esc(label)+' · <strong>'+esc(j.reading_values[label]||'Not recorded')+'</strong></p>').join('');
    const check=task?checklistItems([{...task,phase:''}],edit):'';
    const controls=edit?'<div class="shot-actions"><button type="button" data-shot="camera">Take photo</button><button type="button" class="secondary" data-shot="library">Choose photos</button></div><small role="status">Private · JPEG or PNG · 10 MB each</small>':'';
    return '<details class="reading-card" data-section="'+n+'" '+(n===first?'open':'')+'><summary><span>'+esc(g.title)+'</span> <small>'+ (task?.done&&!task.skipped?'✓ · ':'')+'<span data-count>'+images.length+'</span> 📷</small></summary><div class="reading-body">'+(g.photo?'<p class="photo-tip"><strong>Photo</strong> · '+esc(g.photo)+'</p>':g.photo===''?'<p class="muted">Optional photo</p>':'')+fields+
      '<div class="reading-images">'+images.map(a=>readingImage(a.id,g.title)).join('')+'</div>'+controls+check+'</div></details>';
  }).join('');
}
function readingImage(id,label){
  const url='/api/attachments/'+Number(id)+'?preview=1';
  return '<a target="_blank" rel="noopener" href="'+url+'"><img loading="lazy" src="'+url+'" alt="'+esc(label)+' photo"></a>';
}
function setupReadings(j){
  const work=$('#work');
  if(!work||!j.reading_sections?.length)return;
  readingNavigator(work,j);
  // The legacy form stays available on jobs without a saved field list.
  $('#commission')?.remove();
  if(me.role==='office')main.querySelector('[data-group="Readings"]')?.remove();
  for(const button of work.querySelectorAll('[data-shot]')){
    button.onclick=()=>{
      if(work.dataset.pending)return;
      const picker=document.createElement('input');
      picker.type='file';picker.accept='image/jpeg,image/png';
      if(button.dataset.shot==='camera')picker.setAttribute('capture','environment');
      else picker.multiple=true;
      picker.onchange=async()=>{
        if(!picker.files.length||work.dataset.pending||!work.isConnected)return;
        const card=button.closest('details'),key=card.dataset.section;
        const title=j.reading_sections[key].title,info=card.querySelector('[role=status]');
        const dock=work.closest('.tech-guide'),shots=work.querySelectorAll('[data-shot]');
        work.dataset.pending='1';shots.forEach(b=>b.disabled=true);
        dock?.updateDock();
        let saved=0,queued=0;const failed=[];
        try{
          for(const file of picker.files){
            info.textContent='Uploading '+file.name+'…';
            try{

              const fd=new FormData();fd.append('file',file);fd.append('section_key',key);
              const a=await FieldStore.photo(j.id,fd);if(a.queued){queued++;continue}
              saved++;
              card.querySelector('.reading-images').insertAdjacentHTML('beforeend',readingImage(a.id,title));
              card.querySelector('[data-count]').textContent=card.querySelectorAll('.reading-images a').length;
              if(work.isConnected)main.querySelector('.grid.photos')?.insertAdjacentHTML('beforeend','<div><p>'+esc(a.name)+'</p>'+readingImage(a.id,title)+'</div>');
            }catch(e){failed.push(file.name+' — '+e.message)}
          }
          info.textContent=saved+' saved to '+title+(queued?' · '+queued+' queued on device':'')+(failed.length?' · Retry failed files. '+failed.join(' · '):'');
        }finally{
          delete work.dataset.pending;shots.forEach(b=>b.disabled=false);dock?.updateDock();
        }
      };
      picker.click();
    };
  }
}

function readingNavigator(work,j){
  const cards=[...work.querySelectorAll('.reading-card')];
  if(!cards.length)return;
  const box=document.createElement('div');
  box.className='reading-nav';
  box.innerHTML='<label>Jump to a section<select><option value="">Choose a reading or task</option></select></label><button type="button" class="secondary">Next missing photo</button><small role="status"></small>';
  const select=box.querySelector('select'),button=box.querySelector('button'),status=box.querySelector('small');
  j.reading_sections.forEach((g,n)=>select.add(new Option((n+1)+' · '+g.title,String(n))));
  function go(n){
    cards[n].open=true;select.value=String(n);
    cards[n].scrollIntoView({block:'start'});
    cards[n].querySelector('summary').focus({preventScroll:true});
  }
  select.onchange=()=>{if(select.value!=='')go(+select.value)};
  function missing(){
    return cards.map((c,i)=>i).filter(i=>j.reading_sections[i].photo!==''&&
      !(cards[i].querySelector('[data-skip]')?.checked??j.exceptions[i])&&!cards[i].querySelector('.reading-images img'));
  }
  function refresh(){
    const gaps=missing();button.disabled=!gaps.length;
    status.textContent=gaps.length?gaps.length+' sections without a confirmed photo':'No outstanding photo prompts';
  }
  button.onclick=()=>{const gaps=missing();if(gaps.length)go(gaps.find(n=>n>Number(select.value||-1))??gaps[0])};
  work.before(box);work.addEventListener('change',refresh);
  const observer=new MutationObserver(refresh);
  cards.forEach(c=>observer.observe(c.querySelector('.reading-images'),{childList:true}));
  refresh();box.refresh=refresh;
}
