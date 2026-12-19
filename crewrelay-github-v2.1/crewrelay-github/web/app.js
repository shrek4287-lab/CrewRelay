function prettyDate(s){if(!s)return 'Not scheduled';let d=new Date(s);return isNaN(d)?s:d.toLocaleString(undefined,{dateStyle:'medium',timeStyle:'short'})}
const $=s=>document.querySelector(s), main=$('#main');sessionStorage.removeItem('tf');let token=false, me, view='board', filter='All', timer;const esc=x=>String(x??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
async function api(path,data,method='POST',signal){let opt={signal,headers:{'X-CrewRelay-Session':'cookie'},credentials:'same-origin'};if(data!==undefined){opt.method=method;if(data instanceof FormData)opt.body=data;else{opt.headers['Content-Type']='application/json';opt.body=JSON.stringify(data)}}let r=await fetch('/api'+path,opt);if(!r.ok){let x=await r.json().catch(()=>({}));throw Object.assign(Error(typeof x.detail==='string'?x.detail:'Request failed: '+r.status),{status:r.status})}return r.json()}
function toast(s){$('#toast').textContent=s;$('#toast').style.display='block';setTimeout(()=>$('#toast').style.display='none',4000)}function safe(fn){return async(...a)=>{try{await fn(...a)}catch(e){toast(e.message)}}}function form(id,fn){$(id).onsubmit=safe(async e=>{e.preventDefault();let controls=[...e.target.querySelectorAll('button[type=submit],button:not([type])')];if(e.target.dataset.pending)return;if(view==='detail'&&(anotherDraft(e.target)||main.querySelector('.tech-guide[data-saving]')))return;e.target.dataset.pending='1';controls.forEach(b=>b.disabled=true);try{await fn(Object.fromEntries(new FormData(e.target)),e.target)}finally{delete e.target.dataset.pending;controls.forEach(b=>b.disabled=false)}})}const input=(n,l,t='text',v='',req=true)=>`<label>${l}<input name="${n}" type="${t}" value="${esc(v)}" ${req?'required':''}></label>`;const select=(n,l,opts,v)=>`<label>${l}<select name="${n}">${opts.map(([a,b])=>`<option value="${esc(a)}" ${String(a)===String(v)?'selected':''}>${esc(b)}</option>`).join('')}</select></label>`;const area=(n,l,v='')=>`<label>${l}<textarea name="${n}">${esc(v)}</textarea></label>`;
function auth(register=false){FieldStore.stop();stopSync();view='auth';let tech=!register&&new URLSearchParams(location.search).get('tech')==='1';clearInterval(timer);$('#nav').innerHTML='';$('#identity').textContent='';$('#logout').hidden=true;main.innerHTML=`<section style="max-width:460px;margin:auto"><h1>${register?'Create company':tech?'Technician sign in':'Sign in'}</h1>${tech?'<p class="muted">Use the email and password your office gave you.</p>':''}<form id="auth">${register?input('company','Company')+input('name','Your name'):''}${input('email','Email','email')}${input('password',register?'Password (12+ characters)':'Password','password')}${register?`<p class="agreement">By registering, you confirm you can act for your company and agree to the <a href="/terms.html" target="_blank" rel="noopener">Terms of service</a>. Review our <a href="/privacy.html" target="_blank" rel="noopener">Privacy policy</a> and <a href="/cancellation.html" target="_blank" rel="noopener">Cancellation and refunds</a>. The trial is free for 30 days. No card is required.</p>`:''}<button>${register?'Register':'Sign in'}</button></form><button class="secondary" id="switch">${register?'Back to sign in':tech?'Office sign in':'Create company'}</button></section>`;$('#switch').onclick=()=>{if(tech)location.href='/app.html';else auth(!register)};if(!tech&&!register)$('#auth').insertAdjacentHTML('afterend','<a class="tech-link" href="/app.html?tech=1">Technician sign in</a>');form('#auth',async d=>{if(register){if(d.password.length<12)throw Error('Use at least 12 characters');await api('/register',d);}let x=await api('/login',{email:d.email,password:d.password,technician:tech});token=true;await start()})}
async function start(){me=await api('/me');token=true;await FieldStore.start(me);$('#identity').textContent=me.company_name+' · '+me.name+' · '+me.role;$('#logout').hidden=false;$('#nav').innerHTML=[...(me.role==='tech'?['My jobs','Team board']:['Team board','My jobs']),'Schedule','Activity','Account',...(me.role==='office'?['Customers','Team','New job','Invoices']:[])].map(n=>`<button data-nav="${n}">${n}</button>`).join('');document.querySelectorAll('[data-nav]').forEach(b=>b.onclick=safe(()=>navigate(b.dataset.nav)));await navigate(me.role==='tech'?'My jobs':'Team board');beginSync()}
$('#logout').onclick=safe(async()=>{await api('/logout',{});FieldStore.stop();token=false;auth()});async function navigate(n){view=n;if(n==='Invoices')return invoiceList();filter=n==='My jobs'?'Open':'All';if(n==='Schedule')return;if(['Team board','My jobs'].includes(n))return board();if(n==='Account'){main.innerHTML=`<h1>Account</h1><section><form id="pw">${input('current','Current password','password')}${input('new','New password (12+ characters)','password')}<button>Change password</button></form></section>`;form('#pw',async d=>{await api('/password',d);token=false;auth();toast('Password changed. Sign in again.')});return}if(n==='Customers')return customers();if(n==='Team')return team();if(n==='New job')return newjob();if(n==='Activity'){let a=await api('/activity');if(view!==n)return;main.innerHTML='<h1>Team activity</h1>'+a.map(x=>`<section>${esc(x.name)} · Job ${x.job} · ${esc(x.action)}<p class="muted">${esc(x.created)} UTC</p></section>`).join('')}}
let boardRun=0;async function board(){let run=++boardRun,current=view, all=await DayPack.jobs();if(view!==current||run!==boardRun)return;if(view==='My jobs'){myJobs(all);DayPack.offer(all);return}if(me.role==='office')return officeBoard(all);let j=all;let active=x=>!['Unassigned','Completed','Closed','Cancelled'].includes(x.status);let done=x=>['Completed','Closed'].includes(x.status);let f=j.filter(x=>filter==='All'||filter==='Unassigned'&&x.status==='Unassigned'||filter==='Active'&&active(x)||filter==='Done'&&done(x));main.innerHTML=`<div class="row"><h1>${view}</h1></div><div class="stats">${[['Total',j.length],['Unassigned',j.filter(x=>x.status==='Unassigned').length],['Active',j.filter(active).length],['Done',j.filter(done).length]].map(([l,n])=>`<section>${l}<b>${n}</b></section>`).join('')}</div><section class="row">${['All','Unassigned','Active','Done'].map(x=>`<button class="${filter===x?'':'secondary'}" data-filter="${x}">${x}</button>`).join('')}</section><div class="grid">${f.map(x=>`<article class="card"><div class="row"><small>JOB-${x.id}</small><span class="pill">${esc(x.status)}</span></div><h2>${esc(x.title)}</h2><div class="job-meta"><span>${esc(x.priority)} priority</span><span>${x.photo_count} photos</span></div>${x.customer_name?`<p>${esc(x.customer_name)}</p>`:''}<p>${esc(x.technician||'Awaiting office assignment')}</p><p class="muted">${esc(prettyDate(x.scheduled))} · ${esc(x.type)}</p><div class="bar"><i style="width:${Number(x.progress)}%"></i></div><div class="row"><span>${x.progress}% checklist</span><button data-job="${x.id}">View job</button></div></article>`).join('')||'<p>No jobs in this view.</p>'}</div>`;document.querySelectorAll('[data-filter]').forEach(b=>b.onclick=safe(()=>{filter=b.dataset.filter;return board()}));document.querySelectorAll('[data-job]').forEach(b=>b.onclick=safe(()=>detail(+b.dataset.job)))}
async function customers(){
 let a=await api('/customers');if(view!=='Customers')return;
 main.innerHTML=`<h1>Customers</h1><section><h2>Add customer</h2><form id="add">${input('name','Name')}${input('phone','Phone','tel','',false)}${input('email','Email','email','',false)}${input('address','Full street address, city, province, postal code')}<button>Add customer</button></form></section><div class="row"><h2>Customer directory</h2><label>Filter customers<input id="customer-filter" type="search" placeholder="Name or address"></label></div><div id="customer-list"></div>`;
 const list=$('#customer-list');
 function render(){
  let term=$('#customer-filter').value.toLowerCase().trim();
  list.innerHTML=a.filter(x=>[x.name,x.address,x.email,x.phone].some(v=>String(v||'').toLowerCase().includes(term))).map(x=>`<section><div class="row"><h3>${esc(x.name)}</h3><button data-customer-files="${x.id}">Customer files & history</button><button class="secondary" data-invoices="${x.id}">Invoices</button></div>${mapPanel(x.address)}<p>${esc([x.phone,x.email].filter(Boolean).join(' · ')||'No contact details recorded')}</p></section>`).join('')||'<p>No matching customers.</p>';
  list.querySelectorAll('[data-customer-files]').forEach(b=>b.onclick=safe(()=>openCustomerArchive(+b.dataset.customerFiles,()=>navigate('Customers'),'← Customers')));
  list.querySelectorAll('[data-invoices]').forEach(b=>b.onclick=safe(()=>invoiceList(+b.dataset.invoices)));
  bindMapPanels(list);
 }
 $('#customer-filter').oninput=render;render();
 form('#add',async d=>{await api('/customers',d);await customers()})
}
async function team(){let a=await api('/team');main.innerHTML=`<h1>Team</h1>${me.is_owner?`<section><form id="add">${input('name','Name')}${input('email','Email','email')}${input('password','Initial password (12+ characters)','password')}${select('role','Role',[['tech','Technician'],['office','Office']])}<button>Add employee</button></form><p class="muted">Share the initial password privately. Technicians can change it under Account.</p><p>Technician login · <a href="/app.html?tech=1" target="_blank" rel="noopener">${esc(location.origin)}/app.html?tech=1</a></p></section>`:''}${a.map(x=>`<section class="row"><span>${esc(x.name)} · ${esc(x.role)}${x.is_owner?' · Owner':''}${x.disabled?' · Access revoked':''}</span>${me.is_owner&&!x.is_owner&&!x.disabled?`<button class="secondary" data-revoke="${x.id}">Revoke access</button>`:''}</section>`).join('')}`;if($('#add'))form('#add',async d=>{await api('/team',d);await team()});document.querySelectorAll('[data-revoke]').forEach(b=>b.onclick=safe(async()=>{if(confirm('Revoke this team member’s access? Their work history will be retained.')){await api('/team/'+b.dataset.revoke+'/revoke',{});await team()}}))}
const techopts=a=>[['','Unassigned'],...a.filter(x=>x.role==='tech'&&!x.disabled).map(x=>[x.id,x.name])];async function newjob(context=null){let [a,t,catalog]=await Promise.all([api('/customers'),api('/team'),api('/checklists')]);if(view!=='New job')return;main.innerHTML=`<h1>Create job</h1><section><form id="add">${select('customer','Customer',a.map(x=>[x.id,context?x.name+' · '+x.address:x.name]))}${select('tech','Technician',techopts(t))}${input('title','Job title')}${select('type','Type',[['Installation','Installation'],['Service','Service'],['Maintenance','Maintenance'],['Warranty','Warranty']])}<label>Job checklist<select name="checklist" required></select></label><details class="check-preview"></details>${input('scheduled','Scheduled local time','datetime-local','',false)}${input('scheduled_end','Estimated finish · defaults to a 1-hour booking','datetime-local','',false)}${select('priority','Priority',['Low','Normal','High','Emergency'].map(x=>[x,x]),'Normal')}${area('equipment_plan','Planned equipment / capacity')}${area('materials','Required materials')}${area('access_notes','Site access and parking')}${area('instructions','Scope of work and instructions')}${photoPicker()}<button>Create job</button></form></section>`;const createForm=$('#add'),sendPhotos=bindPicker(createForm);checklistPreview(createForm,catalog);if(context)bookingForm(createForm,context);form('#add',async d=>{d.customer=+d.customer;d.tech=d.tech?+d.tech:null;let x=await api('/jobs',d);createForm.onsubmit=e=>e.preventDefault();createForm.querySelector('button:not([type])').textContent='Job created';let failed=await sendPhotos(x.id);if(!createForm.isConnected)return;
if(context&&!failed.length){await returnToCalendar(context,x.id,d.scheduled.slice(0,10));toast('Job #'+x.id+' scheduled for '+prettyDate(d.scheduled));return}
await detail(x.id);if(failed.length&&currentJob===x.id){const warning=document.createElement('section');warning.setAttribute('role','alert');warning.textContent='Job created. Please reselect these photos below and save again. '+failed.join(' · ');main.prepend(warning)}})}
async function detail(i,j,o){view='detail';let p='/jobs/'+i, final=['Completed','Closed','Cancelled'].includes(j.status), editable=j.editable&&!final;let t=j.team;if(view!=='detail'||i!==currentJob)return;main.innerHTML=`<button class="secondary" id="back">${me.role==='tech'?'← My jobs':'← Team board'}</button><h1>${esc(j.title)}</h1><p>JOB-${i} · ${esc(j.status)} · ${esc(prettyDate(j.scheduled))} · ${esc(j.priority)} priority</p>${j.customer_info?`<section data-tool="Brief"><h2>Customer</h2>${esc(j.customer_info.name)}<p>${esc(j.customer_info.phone)}</p>${mapPanel(j.customer_info.address)}<p><button class="secondary" id="job-customer-files">Customer files & job history</button></p><h2>Instructions</h2><p>${esc(j.instructions||'No instructions recorded')}</p><h3>Planned equipment</h3><p>${esc(j.equipment_plan||'No equipment plan recorded')}</p><h3>Materials</h3><p>${esc(j.materials||'No materials listed')}</p><h3>Site access</h3><p>${esc(j.access_notes||'No access instructions recorded')}</p><h3>Estimated finish</h3><p>${esc(prettyDate(j.scheduled_end))}</p></section>`:''}${me.role==='office'&&!final?`<section><h2>Office dispatch</h2><form id="dispatch">${select('tech','Technician',techopts(t),j.tech??'')}${input('scheduled','Scheduled local time','datetime-local',j.scheduled,false)}${input('scheduled_end','Estimated finish','datetime-local',j.scheduled_end,false)}<small>Blank finish reserves one hour. Adjust the finish when changing the start.</small><button>Save assignment</button></form></section>`:''}<section data-tool="Work"><h2>${esc(j.checklist_name||'Checklist & work')}</h2><form id="work">${readingCards(j,editable)}${editable?select('status','Status',[...new Set([j.status,...(j.status==='Completed'?['Closed']:([...( {Assigned:['En route','On site','In progress','On hold'],'En route':['On site','On hold'],'On site':['In progress','On hold'],'In progress':['On hold','Completed'],'On hold':['In progress','En route'],Unassigned:[]}[j.status]||[]),...(me.role==='office'?['Cancelled']:[])]))])].map(x=>[x,x]),j.status)+area('notes',j.type==='Service'?'Work notes · diagnosis, action and follow-up':'Work notes',j.notes)+'<button>Save work</button>':''}</form></section>${j.editable?`<section data-tool="Equipment"><h2>Equipment</h2>${j.equipment.map(x=>`<p>${esc(x.manufacturer)} · ${esc(x.model)} · ${esc(x.serial)}</p>`).join('')}${editable?`<form id="equipment">${input('manufacturer','Manufacturer')}${input('model','Model')}${input('serial','Serial')}<button>Add equipment</button></form>`:''}</section>`:''}<section data-tool="Photos"><h2>Job photos & attachments</h2><div class="grid photos">${j.attachments.filter(x=>x.office_note==null).map(x=>`<div><p>${esc(x.name)}</p>${x.mime.startsWith('image/')?`<img data-photo="${x.id}" alt="Job photo">`:''}<button data-file="${x.id}">Open file</button></div>`).join('')}</div>${editable?'<form id="upload"><input name="file" type="file" accept="image/jpeg,image/png,application/pdf" multiple required><p class="muted">Choose one or more files (10 MB maximum each).</p><label class="row"><input type="checkbox" name="share" value="true">Share selected progress photos with the team (only with permission; no sensitive details)</label><button>Upload files</button></form>':''}</section>${j.editable?`<section data-tool="Finish"><h2>Customer acknowledgment</h2>${j.signature?`<p>Signed by ${esc(j.signer)} · ${esc(j.signed_at)} UTC</p><img style="max-width:100%" src="${esc(j.signature)}" alt="Signature">`:''}${editable?`<p>I acknowledge the work described in this job record.</p><form id="sign">${input('signer','Customer name')}<canvas width="600" height="180"></canvas><div class="row"><button type="button" class="secondary" id="clear">Clear</button><button>Save signature</button></div></form>`:''}</section>`:''}`;$('#back').onclick=safe(()=>navigate(me.role==='tech'?'My jobs':'Team board'));if($('#job-customer-files'))$('#job-customer-files').onclick=safe(()=>openCustomerArchive(j.customer,()=>detail(i),'← Job details'));bindMapPanels();if($('#dispatch'))form('#dispatch',async d=>{d.tech=d.tech?+d.tech:null;await api(p+'/dispatch',{...d,version:j.version});await detail(i)});if($('#work button:not([type])'))form('#work',async(d,f)=>{const result=await FieldStore.submit(j,f);if(result.queued){toast('Saved on device · waiting for sync');return}await detail(i);toast('Work saved')});if($('#equipment'))form('#equipment',async d=>{await api(p+'/equipment',d);await detail(i)});if($('#upload'))form('#upload',async(d,f)=>{let files=[...f.elements.file.files,...(f.elements.camera?.files||[])],share=f.elements.share.checked,saved=0,queued=0;try{for(const file of files){let fd=new FormData();fd.append('file',file);fd.append('share',String(share));const a=await FieldStore.photo(i,fd);if(a.queued)queued++;else saved++}if(queued){f.reset();delete f.dataset.dirty;f.elements.file.dispatchEvent(new Event('change'));toast(saved+' saved · '+queued+' queued on device');return}await detail(i);toast(saved+' file(s) saved to customer history.')}catch(e){if(saved)await detail(i);throw Error(saved+' of '+files.length+' files saved. '+e.message)}});async function blob(id){let r=await fetch('/api/attachments/'+id,{credentials:'same-origin'});if(!r.ok)throw Error('File access denied');return URL.createObjectURL(await r.blob())}document.querySelectorAll('[data-photo]').forEach(async el=>{try{el.src=await blob(el.dataset.photo);el.onload=()=>URL.revokeObjectURL(el.src)}catch(e){toast(e.message)}});document.querySelectorAll('[data-file]').forEach(el=>el.onclick=safe(async()=>{let url=await blob(el.dataset.file);let a=document.createElement('a');a.href=url;a.download=j.attachments.find(x=>x.id===+el.dataset.file).name;a.click();setTimeout(()=>URL.revokeObjectURL(url),30000)}));if($('#sign')){let c=$('canvas'),ctx=c.getContext('2d'),drawing=false,ink=false;ctx.lineWidth=3;ctx.lineCap='round';function pos(e){let b=c.getBoundingClientRect();return [(e.clientX-b.left)*c.width/b.width,(e.clientY-b.top)*c.height/b.height]}c.onpointerdown=e=>{drawing=true;c.setPointerCapture(e.pointerId);ctx.beginPath();ctx.moveTo(...pos(e))};c.onpointermove=e=>{if(drawing){ctx.lineTo(...pos(e));ctx.stroke();ink=true}};c.onpointerup=c.onpointercancel=()=>drawing=false;$('#clear').onclick=()=>{ctx.clearRect(0,0,c.width,c.height);ink=false};form('#sign',async d=>{if(!ink)throw Error('Draw signature first');await api(p+'/signature',{signer:d.signer,image:c.toDataURL()});await detail(i)})}}

function launchAccount(){if(view!=='Account')return;let s=document.createElement('section');s.innerHTML='<h2>Account services</h2><form id="verify-email">'+input('email','Your email','email')+'<button>Send verification link</button></form>';main.append(s);form('#verify-email',async d=>{await api('/account-link/verify',d);toast('If eligible, an email will be sent.')});for(let k of ['checkout','portal'])if($('#'+k))$('#'+k).onclick=safe(async()=>{location.href=(await api('/billing/'+k,{})).url})}
const oldNavigate=navigate;navigate=async n=>{await oldNavigate(n);launchAccount();if(n==='Schedule')await calendarView()};
let calendarMonth,calendarRequest=0;
function bookingDay(value){
  const [year,month,day]=value.split('-').map(Number);
  return new Date(year,month-1,day);
}
async function calendarView(keep=false,focusId=null){
  const request=++calendarRequest;
  const jobs=await api('/jobs');
  if(view!=='Schedule'||request!==calendarRequest)return;
  const office=me.role==='office';
  const date=keep&&calendarMonth?calendarMonth:new Date();
  let year=date.getFullYear(),month=date.getMonth();
  const scroll=keep?main.querySelector('.calendar')?.scrollLeft||0:0;
  function render(){
    calendarMonth=new Date(year,month,1);
    const days=new Date(year,month+1,0).getDate();
    const monthName=calendarMonth.toLocaleDateString(undefined,{month:'long',year:'numeric'});
    main.innerHTML='<h1>Dispatch calendar</h1><section class="row"><button id="prev-month">Previous</button><b>'+esc(monthName)+'</b><button id="next-month">Next</button></section>'+
      (office?'<p class="muted">Choose a day to create a job. Drag an existing booking to move it.</p>':'')+
      '<div class="calendar">'+['Sun','Mon','Tue','Wed','Thu','Fri','Sat'].map(x=>'<b>'+x+'</b>').join('')+
      '<div></div>'.repeat(calendarMonth.getDay())+
      Array.from({length:days},(_,index)=>{
        const day=index+1,key=year+'-'+String(month+1).padStart(2,'0')+'-'+String(day).padStart(2,'0');
        const slots=jobs.filter(j=>j.scheduled?.startsWith(key));
        return '<section data-day="'+key+'"><b>'+day+'</b>'+
          (office?'<button type="button" class="new-slot" data-book="'+key+'" aria-label="New job on '+key+'">+ New job</button>':'')+
          slots.map(j=>'<button data-calendar-job="'+j.id+'">'+esc(j.scheduled.slice(11,16))+' '+esc(j.title)+' · '+esc(j.technician||'Unassigned')+'</button>').join('')+'</section>';
      }).join('')+'</div>';
    $('#prev-month').onclick=()=>{if(--month<0){month=11;year--}render()};
    $('#next-month').onclick=()=>{if(++month>11){month=0;year++}render()};
    const grid=main.querySelector('.calendar');
    grid.querySelectorAll('[data-calendar-job]').forEach(b=>{
      const id=Number(b.dataset.calendarJob);
      b.onclick=safe(()=>detail(id));
      if(office&&!finished(jobs.find(j=>j.id===id).status)){
        b.draggable=true;b.ondragstart=e=>e.dataTransfer.setData('application/x-crewrelay-job',String(id));
      }
    });
    if(!office)return;
    for(const cell of grid.querySelectorAll('[data-day]')){
      const key=cell.dataset.day;
      cell.onclick=safe(async e=>{
        if(e.target.closest('[data-calendar-job]')||view!=='Schedule')return;
        const context={key,jobs,scroll:grid.scrollLeft,y:window.scrollY};
        view='New job';
        try{await newjob(context)}catch(err){if(view==='New job')view='Schedule';throw err}
      });
      cell.ondragover=e=>e.preventDefault();
      cell.ondrop=safe(async e=>{
        e.preventDefault();
        const id=Number(e.dataTransfer.getData('application/x-crewrelay-job'));
        const j=jobs.find(x=>x.id===id);
        if(!j||finished(j.status)||j.scheduled.startsWith(key))return;
        await api('/jobs/'+id+'/dispatch',{tech:j.tech,version:j.version,scheduled:key+'T'+(j.scheduled.slice(11,16)||'08:00')});
        if(view==='Schedule')await calendarView(true);
      });
    }
    const target=focusId&&grid.querySelector('[data-calendar-job="'+focusId+'"]');
    if(target){target.classList.add('booking-saved');target.focus();target.scrollIntoView({block:'center',inline:'nearest'})}
  }
  render();
  if(!focusId)main.querySelector('.calendar').scrollLeft=scroll;
}

async function returnToCalendar(context,id,date){
  calendarMonth=bookingDay(date||context.key);
  view='Schedule';
  await calendarView(true,id);
  if(!id&&view==='Schedule'){
    const grid=main.querySelector('.calendar');
    grid.scrollLeft=context.scroll;window.scrollTo(0,context.y);
  }
}

function bookingForm(f,context){
  const day=bookingDay(context.key);
  main.querySelector('h1').textContent='New job · '+day.toLocaleDateString(undefined,{weekday:'short',month:'short',day:'numeric',year:'numeric'});
  const cancel=document.createElement('button');
  cancel.type='button';cancel.className='secondary';cancel.id='cancel-booking';cancel.textContent='← Cancel and return to calendar';
  main.prepend(cancel);
  cancel.onclick=safe(()=>{if(!f.dataset.pending)return returnToCalendar(context)});
  const start=f.elements.scheduled,end=f.elements.scheduled_end;
  start.value=context.key+'T08:00';start.required=true;
  const summary=document.createElement('p');summary.className='day-summary';
  function update(){
    const date=start.value.slice(0,10);
    const list=context.jobs.filter(x=>x.scheduled?.startsWith(date)&&date&&!finished(x.status));
    summary.textContent=list.length?list.map(x=>x.scheduled.slice(11,16)+' · '+(x.technician||'Unassigned')+' · '+x.title).join('\n'):'No other active bookings on this day.';
  }
  start.addEventListener('change',update);update();
  f.prepend(start.parentElement,end.parentElement,summary);
  const customer=f.elements.customer;
  customer.required=true;
  customer.prepend(new Option('Select a customer',''));customer.value='';
  const extra=document.createElement('details');extra.className='quick-customer-add';
  extra.innerHTML='<summary>+ Add a customer</summary><form id="booking-customer">'+input('name','Customer name')+input('phone','Phone','tel','',false)+input('email','Email','email','',false)+input('address','Full jobsite address')+'<button>Save customer and select</button></form>';
  f.before(extra);extra.open=customer.options.length===1;
  form('#booking-customer',async(d,el)=>{
    const saved=await api('/customers',d);
    customer.add(new Option(d.name+' · '+d.address,saved.id));customer.value=saved.id;
    el.reset();extra.open=false;toast('Customer saved');customer.focus();
  });
  window.scrollTo(0,0);
}

const oldAuth=auth;auth=function(register=false){
 oldAuth(register);if(register)return;
 let b=document.createElement('button');b.textContent='Forgot password?';b.className='secondary';b.type='button';main.querySelector('section').append(b);
 b.onclick=()=>{
  main.innerHTML='<section class="recovery-card"><h1>Reset your password</h1><p>Enter the email associated with your CrewRelay account.</p><form id="recover"><label>Email address<input name="email" type="email" autocomplete="email" required maxlength="254"></label><button>Send reset link</button></form><p id="recovery-result" role="status"></p><button class="secondary" id="recover-back">Back to sign in</button></section>';
  $('#recover-back').onclick=()=>auth();
  form('#recover',async d=>{
   try{await api('/account-link/reset',d);$('#recovery-result').textContent='If an eligible account exists, a password reset link will be emailed. Check your inbox and spam folder. The link expires in 30 minutes.'}
   catch(e){$('#recovery-result').textContent=e.message}
  });
 };
};

const baseDetail=detail;detail=async function(i,refresh=false){
 if(!refresh&&currentJob!==i){displayedRevision=-1;main.innerHTML='<section>Loading job…</section>'}
 const seq=refresh?detailSequence:++detailSequence;currentJob=i;view='detail';
 const [j,o,team]=await DayPack.detailData(i,refresh);j.team=team;
 if(view!=='detail'||seq!==detailSequence)return;
 if(refresh&&(j.revision<displayedRevision||deferUpdate(j)))return;
 const prevY=window.scrollY;
 const officePane=main.querySelector('[data-office-job]')?.dataset;
 const lastPane=main.querySelector('[data-guide]')?.dataset;
 const savedPane=lastPane?.guide===String(i)?{...lastPane}:null;
 await baseDetail(i,j,o);
 if(view!=='detail'||seq!==detailSequence)return;
 let p='/ops/'+i,edit=j.editable&&!['Completed','Closed','Cancelled'].includes(j.status);let s=document.createElement('section');s.innerHTML='<h2>Field operations</h2>';s.innerHTML+='<h3 data-group="Timeline">Job timeline (UTC)</h3>'+o.timeline.map(x=>`<p>${esc(x.created)} · ${esc(x.name)} · ${esc(x.action)}</p>`).join('');if(o.records){s.innerHTML+='<h3 data-group="Records">Readings and comments</h3>'+o.records.map(x=>`<p><b>${esc(x.kind==='commissioning'?readingsTitle(j):x.kind)} · ${esc(x.name)} · ${esc(x.created)}</b><br>${esc(x.body).replace(/\n/g,'<br>')}</p>`).join('')+'<h3 data-group="Parts">Materials</h3>'+o.parts.map(x=>`<p>${esc(x.name)} — ${x.used} / ${x.quantity} used ${edit?`<button data-used="${x.id}" data-max="${x.quantity}">Update usage</button>`:''}</p>`).join('')+'<h3 data-group="History">Equipment history for this customer</h3>'+o.history.map(x=>`<p>${esc(x.serial)} · ${esc(x.event)} · Warranty: ${esc(x.warranty)} · ${esc(x.created)}</p>`).join('')+'<h3 data-group="Time">Labor (UTC)</h3>'+o.labor.map(x=>`<p>${esc(x.name)} · ${esc(x.arrival)} → ${esc(x.departure||'Active')} · ${x.departure?((Date.parse(x.departure.replace(' ','T')+'Z')-Date.parse(x.arrival.replace(' ','T')+'Z'))/3600000).toFixed(2)+' h':''}</p>`).join('');if(edit)s.innerHTML+='<button id="clockin">Clock in</button> <button id="clockout">Clock out</button><h3 data-group="Readings">'+readingsTitle(j)+'</h3><form id="commission">'+(j.reading_fields?.length?j.reading_fields:['Inlet gas pressure (in. w.c.)','Manifold gas pressure (in. w.c.)','Temperature rise (°F)','External static pressure (in. w.c.)','Voltage (V)','Current (A)','Manufacturer limits / notes']).map((x,n)=>input('r'+n,x,'text','',false)).join('')+'<button>Save readings</button></form><form id="comment">'+area('body','Job comment','')+'<button>Post comment</button></form><form id="part">'+input('name','Material')+input('quantity','Required quantity','number')+'<button>Add material</button></form><form id="asset">'+input('serial','Equipment serial')+area('event','Installation / repair details','')+input('warranty','Warranty information','text','',false)+'<button>Add history</button></form>';if(['Completed','Closed'].includes(j.status))s.innerHTML+='<button id="report">Download completion PDF</button>'}main.append(s);installFieldTools(j,o);showOfficePhotos(j,me.role==="office"&&edit);if(refresh)window.scrollTo(0,prevY);let save=async(path,d)=>{await api(p+path,d);await detail(i)};if(edit&&o.records){form('#commission',async(d,f)=>save('/record',{kind:'commissioning',body:[...f.querySelectorAll('label')].map(l=>l.textContent.trim()+': '+(l.querySelector('input')?.value||'Not recorded')).join('\n')}));form('#comment',d=>save('/record',{kind:'comment',body:d.body}));form('#part',d=>save('/parts',{name:d.name,quantity:+d.quantity}));form('#asset',d=>save('/asset',d));for(let a of ['in','out'])$('#clock'+a).onclick=safe(()=>save('/clock/'+a,{}));s.querySelectorAll('[data-used]').forEach(b=>b.onclick=safe(async()=>{let v=prompt('Used quantity (max '+b.dataset.max+')');if(v!==null)await save('/parts/'+b.dataset.used,{used:Number(v)})}))}if($('#report'))$('#report').onclick=safe(async()=>{let r=await fetch('/api'+p+'/report',{credentials:'same-origin'});if(!r.ok)throw Error('Report unavailable');let url=URL.createObjectURL(await r.blob()),a=document.createElement('a');a.href=url;a.download='work-order-'+i+'.pdf';a.click();setTimeout(()=>URL.revokeObjectURL(url),30000)});
 setupReadings(j);prepareSections(j);
 if(me.role==='office')officeJob(j,o,s,officePane,refresh,prevY);
 if(me.role==='tech'&&j.editable&&o.records)technicianGuide(j,o,s,savedPane,refresh,prevY);
 if(edit)await FieldStore.bind(j);
 if(j.offlineCopy){
   main.insertAdjacentHTML('afterbegin','<p class="attention">Offline visit · Save checklist readings, notes and photos here. Reconnect to see current assignments, photos and signatures, record time or finish.</p>');
   displayedRevision=-1;
 }
};
const baseStart=start;start=async function(){await baseStart();for(let n of ['Search','Announcements',...(me.is_owner?['Billing']:[])]){let b=document.createElement('button');b.textContent=n;b.onclick=safe(()=>navigate(n));$('#nav').append(b)}};const baseNav=navigate;navigate=async function(n){if(n==='Search'){view=n;main.innerHTML='<h1>Search</h1><section><form id="search">'+input('q','Job, customer, address or serial')+'<button>Search</button></form><div id="results"></div></section>';form('#search',async d=>{let a=await api('/search?q='+encodeURIComponent(d.q));$('#results').innerHTML=a.map(x=>`<p><button data-result="${x.id}">${esc(x.title)} · ${esc(x.status)}</button></p>`).join('')||'No results';document.querySelectorAll('[data-result]').forEach(b=>b.onclick=safe(()=>detail(+b.dataset.result)))});return}if(n==='Announcements'){view=n;let a=await api('/announcements');main.innerHTML='<h1>Office announcements</h1><section>'+a.map(x=>`<p><b>${esc(x.name)} · ${esc(x.created)}</b><br>${esc(x.body)}</p>`).join('')+(me.role==='office'?'<form id="announce">'+area('body','Announcement','')+'<button>Publish</button></form>':'')+'</section>';if($('#announce'))form('#announce',async d=>{await api('/announcements',d);await navigate(n)});return}await baseNav(n)};




// A tab change keeps each form mounted. Leaving the job discards local inputs.
function hasFieldDraft(){return view==='detail'&&main.querySelector('.tech-guide,.office-view')&&draftForms().length}
document.addEventListener('click',e=>{
 if(!e.target.closest('#back,#nav button,#job-customer-files,#logout,.app-brand,[data-used],[data-office-invoice]')||!hasFieldDraft())return;
 if(!confirm('You have unsaved job changes. Leave this form? Work drafts saved on this device will remain until synced or discarded.')){
   e.preventDefault();e.stopImmediatePropagation();
 }
},true);
window.addEventListener('beforeunload',e=>{if(hasFieldDraft()){e.preventDefault();e.returnValue=''}});
