// The shared board continues to use the technician view. These views use
// authenticated office data only and never supply sample job information.
function officeWhen(value,utc=false){
  if(!value)return 'Unscheduled';
  const date=new Date(utc?value.replace(' ','T')+'Z':value);
  if(!Number.isFinite(+date))return 'Check date';
  return date.toLocaleString('en-CA',{month:'short',day:'numeric',year:date.getFullYear()!==new Date().getFullYear()?'numeric':undefined,hour:'numeric',minute:'2-digit'});
}
function officePhone(phone){
  const digits=(phone||'').replace(/[^+0-9]/g,'');
  return digits?`<a href="tel:${digits}">${esc(phone)}</a>`:'';
}
function officeStatus(j){
  const urgent=['Emergency','High'].includes(j.priority);
  return `<div class="dispatch-states"><span class="pill">${esc(j.status)}</span><span class="${urgent?'urgent':''}">${esc(j.priority)} priority</span></div>`;
}
let dispatchReturn=null;
function officeBoard(jobs){
  const day=new Date().toLocaleDateString('sv-SE');
  const filters={
    All:()=>true,Today:x=>x.scheduled?.slice(0,10)===day&&!finished(x.status),
    Assigned:x=>x.status==='Assigned',Underway:x=>['En route','On site','In progress'].includes(x.status),
    'On hold':x=>x.status==='On hold',Unassigned:x=>!x.tech&&!finished(x.status),
    'Finished today':x=>['Completed','Closed'].includes(x.status)&&x.completed_at&&new Date(x.completed_at.replace(' ','T')+'Z').toLocaleDateString('sv-SE')===day,'Late':isLate,'Needs review':x=>x.status==='Completed','Ready to invoice':x=>x.status==='Closed'&&!x.invoiced,'Corrections':x=>x.correction&&!finished(x.status),Closed:x=>x.status==='Closed',Cancelled:x=>x.status==='Cancelled'
  };
  const tier=j=>j.correction&&!finished(j.status)?0:finished(j.status)?7:j.priority==='Emergency'?0:filters.Underway(j)?1:filters.Today(j)?2:j.status==='On hold'?3:!j.tech?4:j.scheduled?5:6;
  const sorted=[...jobs].sort((a,b)=>tier(a)-tier(b)||(finished(a.status)?-1:1)*(a.scheduled||'').localeCompare(b.scheduled||'')||b.id-a.id);
  if(!filters[filter])filter='All';
  if(!$('#dispatch-results')){
    main.innerHTML=`<div class="row"><h1>Team board</h1><button id="office-new">+ New job</button></div>
      <section class="dispatch-filter"><label for="dispatch-find">Find a job</label>
      <input id="dispatch-find" type="search" placeholder="Job number, customer, address, phone or technician">
      <div class="dispatch-tabs" id="dispatch-filters"></div></section>
      <div id="dispatch-results"></div>`;
    $('#office-new').onclick=safe(()=>navigate('New job'));
  }
  const find=$('#dispatch-find'),result=$('#dispatch-results');
  function render(){
    const term=find.value.trim().toLowerCase().replace(/^(job-|#)/,'');
    const digits=term.replace(/\D/g,'');
    const matches=sorted.filter(j=>[j.title,j.customer_name,j.address,j.id,j.technician,j.checklist_name,j.type,j.priority,j.status,j.phone].join(' ').toLowerCase().includes(term)||
      (digits.length>=3&&/^[+()\d. -]+$/.test(term)&&(j.phone||'').replace(/\D/g,'').includes(digits)));
    $('#dispatch-filters').innerHTML=Object.entries(filters).map(([name,test])=>`<button data-filter="${name}" aria-pressed="${name===filter}" class="${name===filter?'':'secondary'}">${name} · ${matches.filter(test).length}</button>`).join('');
    $('#dispatch-filters').querySelectorAll('button').forEach(b=>b.onclick=()=>{filter=b.dataset.filter;render()});
    const list=matches.filter(filters[filter]);
    result.innerHTML=list.map(j=>`<article class="dispatch-row">
      <div class="dispatch-heading"><small>JOB-${j.id} · ${esc(j.checklist_name||j.type)}</small>${officeStatus(j)}</div>
      ${isLate(j)?'<b class="attention">Past scheduled time</b>':''}${j.correction&&!finished(j.status)?'<b class="attention">Correction requested</b>':''}<div class="dispatch-grid"><div><button class="job-title" data-job="${j.id}">${esc(j.title)}</button>
      <b>${esc(j.customer_name)}</b><span>${esc(j.address)}</span>${officePhone(j.phone)}</div>
      <div><small>Technician</small><b>${esc(j.technician||'Unassigned')}</b><span>${officeWhen(j.scheduled)}</span>
      ${j.clock_start?`<strong class="clock-on">Clocked in · ${officeWhen(j.clock_start,true)}</strong>`:''}</div>
      <div><small>${Number(j.progress)}% checklist · ${j.photo_count} photos</small><progress value="${j.progress}" max="100"></progress>
      ${j.updated?`<span>${esc(j.latest_action)} · ${officeWhen(j.updated,true)}</span>`:''}</div>
      ${j.photo_id?`<img class="office-thumb" loading="lazy" alt="Latest job photo" src="/api/attachments/${Number(j.photo_id)}?preview=1">`:''}
      <button data-job="${j.id}">View job</button></div></article>`).join('')||
      (jobs.length?'<section>No matching jobs. Clear the search or choose another status.</section>':'<section><h2>No jobs yet</h2><p>Add a customer and a technician to schedule your first job.</p><button data-start="Customers">Customers</button> <button data-start="Team">Team</button></section>');
    result.querySelectorAll('[data-job]').forEach(b=>b.onclick=safe(()=>{dispatchReturn={id:+b.dataset.job,term:find.value,filter,y:window.scrollY};return detail(+b.dataset.job)}));
    result.querySelectorAll('[data-start]').forEach(b=>b.onclick=safe(()=>navigate(b.dataset.start)));
  }
  find.oninput=render;render();
}
function officeJob(j,o,ops,prior,refresh,prevY){
  if(dispatchReturn&&dispatchReturn.id===j.id){
    $('#back').onclick=safe(async()=>{
      const last=dispatchReturn;
      await navigate('Team board');
      const find=$('#dispatch-find');
      if(find){filter=last.filter;find.value=last.term;find.oninput();window.scrollTo(0,last.y)}
    });
  }
  const previous=prior?.officeJob===String(j.id)?prior:null;
  const tech=j.team.find(x=>x.id===j.tech);
  const customer=j.customer_info;
  const tasks=j.tasks.filter(x=>x.done).length,remaining=j.tasks.find(x=>!x.done);
  const images=j.attachments.filter(a=>a.mime.startsWith('image/')).sort((a,b)=>b.id-a.id);
  const open=o.labor.filter(l=>!l.departure),clock=open.find(l=>l.uid===j.tech);
  const event=o.timeline[0],comment=o.records.find(x=>x.kind==='comment');
  const office=main.querySelector('.office-photos'),tools=main.querySelector('.field-tools');
  const node=k=>main.querySelector('[data-tool="'+k+'"]');
  const dispatch=$('#dispatch')?.closest('section');
  const report=$('#report'),invoice=j.invoice_summary;
  const info=main.querySelector('h1').nextElementSibling;
  const host=document.createElement('div');host.className='office-view';host.dataset.officeJob=j.id;
  info.replaceWith(host);
  const metric=(label,value,sub='')=>`<div><small>${esc(label)}</small><b>${esc(value)}</b>${sub?`<span>${esc(sub)}</span>`:''}</div>`;
  const email=/^[^@\s?&#]+@[^@\s?&#]+$/.test(customer.email||'')?`<a href="mailto:${esc(encodeURIComponent(customer.email).replace('%40','@'))}">${esc(customer.email)}</a>`:'';
  const meta=event?[event.action,event.name,officeWhen(event.created,true)].join(' · '):'';
  const pct=j.tasks.length?Math.round(tasks*100/j.tasks.length):0;
  const summary=document.createElement('section');summary.className='office-summary';
  summary.innerHTML=`<div class="dispatch-heading"><small>JOB-${j.id} · ${esc(j.checklist_name||j.type)}</small>${officeStatus(j)}</div>
  <div class="office-metrics">
    ${metric('Assigned technician',tech?.name||(j.tech?'Check team access':'Unassigned'),tech?.disabled?'Account disabled':clock?'Clocked in · '+officeWhen(clock.arrival,true):tech?(o.labor.some(l=>l.uid===j.tech)?'Clocked out':'No time logged'):'')}
    ${metric('Appointment',officeWhen(j.scheduled),j.scheduled_end?'Planned finish · '+officeWhen(j.scheduled_end):'')}
    <div><small>Checklist · ${pct}%</small><b>${tasks-j.tasks.filter(t=>t.skipped).length} done · ${j.tasks.filter(t=>t.skipped).length} N/A · ${j.tasks.length-tasks} left</b><progress max="100" value="${pct}"></progress></div>
    ${metric('Documentation',images.length+' photos',j.signature?'Signed by '+j.signer:'Signature pending')}
  </div>
  <div class="quick-customer"><div><small>Customer</small><b>${esc(customer.name)}</b>
   <a href="${esc(mapLinks(customer.address).search)}" rel="noopener noreferrer" target="_blank">${esc(customer.address)}</a></div>
   <div>${officePhone(customer.phone)||'<span>No phone on file</span>'}${email||'<span>No email on file</span>'}</div></div>
  ${meta?`<p class="last-event"><strong>Latest activity</strong> · ${esc(meta)}</p>`:''}
  <div class="office-shortcuts"></div>`;
  host.append(summary);
  const tabs=document.createElement('div');tabs.className='dispatch-tabs office-tabs';tabs.setAttribute('aria-label','Job sections');host.append(tabs);
  const panels={};
  function show(key,scroll=true){
    host.dataset.pane=key;
    for(const [name,p] of Object.entries(panels)){
      p.hidden=name!==key;
      const button=tabs.querySelector('[data-pane="'+name+'"]');
      button.classList.toggle('secondary',p.hidden);button.setAttribute('aria-pressed',String(!p.hidden));
    }
    if(scroll)tabs.scrollIntoView({block:'start'});
  }
  function add(where,text,handler){
    const b=document.createElement('button');b.type='button';b.textContent=text;b.onclick=safe(handler);where.append(b);return b;
  }
  function panel(key,...elements){
    const container=document.createElement('div');container.className='office-panel';panels[key]=container;
    add(tabs,key,()=>show(key)).dataset.pane=key;container.append(...elements.filter(Boolean));host.append(container);
  }
  const highlights=document.createElement('section');highlights.className='job-highlights';
  const part=(label,value)=>value?.trim()?`<div><small>${esc(label)}</small><p>${esc(value)}</p></div>`:'';
  const notes=part('Job instructions',j.instructions)+part('Site access',j.access_notes)+part('Planned equipment',j.equipment_plan)+part('Materials',j.materials)+
    part('Work notes',j.notes)+part('Next unchecked item',remaining?.label);
  highlights.innerHTML=`<div class="highlight-copy">${comment?`<div class="office-comment"><small>Last comment · ${esc(comment.name)} · ${officeWhen(comment.created,true)}</small><p>${esc(comment.body)}</p></div>`:''}
    ${notes}${j.equipment.map(x=>part(x.manufacturer,[x.model,x.serial].filter(Boolean).join(' · '))).join('')}
    ${open.length?part('Active time entries',open.map(x=>x.name+' · '+officeWhen(x.arrival,true)).join('\n')):''}
    ${!notes&&!comment&&!j.equipment.length&&!open.length?'<p>No work notes or site instructions recorded.</p>':''}</div>
    ${images.length?`<div class="recent-photos"><small>Latest photos</small>${images.slice(0,3).map(a=>`<a target="_blank" rel="noopener noreferrer" href="/api/attachments/${a.id}?preview=1"><img src="/api/attachments/${a.id}?preview=1" alt="${esc(a.name)}"><span>${esc(a.office_note??a.name)||'Office photo'}</span></a>`).join('')}</div>`:''}`;
  const brief=node('Brief'),files=$('#job-customer-files');
  const shortcuts=summary.querySelector('.office-shortcuts');
  if(dispatch)add(shortcuts,'Edit assignment',()=>show('Dispatch'));
  if(files)shortcuts.append(files);
  if(report){
    shortcuts.append(report);
    if(j.status==='Closed'||invoice)add(shortcuts,invoice?invoiceNo(invoice.serial)+' · '+invoice.status:'Create invoice',()=>openInvoice(j.id)).dataset.officeInvoice='1';
  }
  panel('Overview',officeReview(j,o,add,show),highlights);
  panel('Dispatch',dispatch,brief);
  panel('Work',tools,node('Work'),node('Equipment'));
  panel('Photos',office,node('Photos'));
  const updates=document.createElement('section'),form=$('#comment');
  if(form){
    updates.innerHTML='<h2>Post a job update</h2>';updates.append(form);
    add(shortcuts,'Add comment',()=>{show('Updates');form.querySelector('textarea').focus()}).className='secondary';
  }
  panel('Updates',form?updates:null,ops);
  panel('Signature',node('Finish'));
  if(tools){
    tools.querySelector('.field-jumps')?.remove();
    const actions=tools.querySelectorAll('.field-actions button');
    for(const b of actions){
      if(b.textContent.startsWith('Clock '))b.textContent+=' · my time';
      if(b.textContent==='Complete job'&&!j.signature)b.onclick=()=>{show('Signature');toast('Collect the customer signature first.')};
    }
  }
  for(const name of Object.keys(panels)){
    const panelEl=panels[name];
    for(const eventName of ['input','change','pointerdown'])panelEl.addEventListener(eventName,e=>{
      if(eventName!=='pointerdown'||e.target.tagName==='CANVAS')tabs.querySelector('[data-pane="'+name+'"]').classList.add('office-dirty');
    });
  }
  show(previous?.pane&&panels[previous.pane]?previous.pane:'Overview',false);
  if(!previous)window.scrollTo(0,0);else if(refresh)window.scrollTo(0,prevY);
}
