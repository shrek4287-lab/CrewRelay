// Technician queue and live activity. All access decisions are made by the API.
let currentJob=null, detailSequence=0, displayedRevision=-1, wasAssigned=false;
let syncStop=null;
const finished=s=>['Completed','Closed','Cancelled'].includes(s);
function myJobs(all){
  const today=new Date().toLocaleDateString('sv-SE');
  const jobs=all.filter(j=>j.tech===me.id||String(j.helper_ids||'').split(',').includes(String(me.id)));
  const upcoming=j=>!finished(j.status);
  const isToday=j=>upcoming(j)&&j.scheduled?.slice(0,10)===today;
  const rank=j=>['On site','In progress','En route'].includes(j.status)?0:isToday(j)?1:finished(j.status)?3:2;
  jobs.sort((a,b)=>rank(a)-rank(b)||(a.scheduled||'z').localeCompare(b.scheduled||'z'));
  const tabs={Open:upcoming,Today:isToday,History:j=>finished(j.status),All:()=>true};
  const selected=jobs.filter(tabs[filter]||tabs.Open);
  main.innerHTML=`<div class="row"><h1>My jobs</h1><span class="muted">${esc(new Date().toLocaleDateString(undefined,{weekday:'long',month:'short',day:'numeric'}))}</span></div>
  <div class="job-tabs">${Object.entries(tabs).map(([name,test])=>`<button type="button" class="${filter===name?'':'secondary'}" aria-pressed="${filter===name}" data-scope="${name}">${name} · ${jobs.filter(test).length}</button>`).join('')}</div>
  <div class="grid crew-queue">${selected.map(j=>`<article class="card">
  <div class="row"><small>JOB-${j.id} · ${j.tech===me.id?'Lead':'Helper'}</small><span class="pill">${esc(j.status)}</span></div>
  <h2>${esc(j.title)}</h2><strong>${esc(j.customer_name)}</strong>
  <p>${esc(prettyDate(j.scheduled))}</p><div class="job-meta"><span>${esc(j.type)}</span><span>${esc(j.priority)} priority</span><span>${j.photo_count} photos</span></div>
  ${j.address?`<a class="queue-address" href="${esc(mapLinks(j.address).directions)}" target="_blank" rel="noopener noreferrer" title="Get directions in Google Maps">${esc(j.address)} ↗</a>`:''}
  <div class="bar"><i style="width:${Number(j.progress)}%"></i></div><div class="row"><small>${j.progress}% checklist</small><button data-job="${j.id}">View job</button></div></article>`).join('')||'<section>No jobs in this view. Your office assigns your work.</section>'}</div>`;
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
  if(!j.editable||finished(j.status))return;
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
        if(o.labor.some(l=>!l.departure))return toast('All crew members must clock out first.');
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
