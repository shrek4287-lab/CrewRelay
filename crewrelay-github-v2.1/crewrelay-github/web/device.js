// Private work outbox. Only the signed-in user can obtain the per-account key.
// Never persist a session token, decryption key, signature or downloaded job.
const FieldStore=(()=>{
  let session=null,chain=Promise.resolve(),flushing=false;
  const enc=new TextEncoder(),dec=new TextDecoder();
  const random=()=>Array.from(crypto.getRandomValues(new Uint8Array(16)),b=>b.toString(16).padStart(2,'0')).join('');
  const serial=fn=>{const p=chain.then(fn);chain=p.catch(()=>{});return p};
  const dbOpen=()=>new Promise((ok,no)=>{
    const req=indexedDB.open('crewrelay-field',1);
    req.onupgradeneeded=()=>req.result.createObjectStore('outbox');
    req.onsuccess=()=>ok(req.result);req.onerror=()=>no(req.error);
  });
  function db(s,op,...args){
    return new Promise((ok,no)=>{
      const tx=s.db.transaction('outbox',op==='get'||op==='getAllKeys'?'readonly':'readwrite');
      const req=tx.objectStore('outbox')[op](...args);
      tx.oncomplete=()=>ok(req.result);tx.onabort=()=>no(tx.error);
    });
  }
  async function put(s,id,data){
    const iv=crypto.getRandomValues(new Uint8Array(12));
    const body=await crypto.subtle.encrypt({name:'AES-GCM',iv,additionalData:enc.encode(id)},s.key,enc.encode(JSON.stringify(data)));
    await db(s,'put',{iv,body},id);
  }
  async function get(s,id){
    const item=await db(s,'get',id);if(!item)return;
    const raw=await crypto.subtle.decrypt({name:'AES-GCM',iv:item.iv,additionalData:enc.encode(id)},s.key,item.body);
    return JSON.parse(dec.decode(raw));
  }
  const keys=async s=>(await db(s,'getAllKeys')).filter(k=>k.startsWith(s.prefix));
  const key=(s,j,type)=>s.prefix+j.id+':'+type+':'+j.version;
  function stop(){DayPack.clear();session=null;document.getElementById('outbox')?.remove()}
  async function start(user){
    stop();
    const box=document.createElement('aside');box.id='outbox';box.hidden=true;
    document.querySelector('#main').before(box);
    try{
      const [auth,store]=await Promise.all([api('/device-key'),dbOpen()]);
      if(auth.uid!==user.id||auth.company!==user.company)throw Error();
      const raw=Uint8Array.from(auth.key.match(/../g),x=>parseInt(x,16));
      const secret=await crypto.subtle.importKey('raw',raw,'AES-GCM',false,['encrypt','decrypt']);
      if(!box.isConnected)return;
      session={actor:user.id,key:secret,db:store,prefix:auth.company+'-'+auth.uid+':',box,errors:new Map()};
      await display(session);void flush();
    }catch{box.hidden=false;box.textContent='Online only · Device drafts are unavailable. Save before leaving this page.'}
  }
  async function display(s){
    if(!s||s!==session)return;
    const all=await keys(s),pending=all.filter(x=>!x.includes(':draft:'));
    const box=s.box;
    box.hidden=navigator.onLine&&!all.length;
    box.textContent=(navigator.onLine?'':'Offline · Keep the job open. ')+pending.length+' waiting to sync · '+(all.length-pending.length)+' local drafts ';
    if(!all.length)return;
    const button=(parent,text,fn)=>{
      const b=document.createElement('button');b.type='button';b.className='secondary';b.textContent=text;b.onclick=safe(fn);parent.append(b)
    };
    if(pending.length)button(box,'Retry sync',flush);
    const list=document.createElement('details');list.innerHTML='<summary>Review device copies</summary>';box.append(list);
    for(const id of all){
      const [,job,kind]=id.split(':');
      const row=document.createElement('p');
      row.textContent='Job #'+job+' · '+kind+' · '+(s.errors.get(id)||(kind==='draft'?'Open the job to resume':'Waiting for confirmation'))+' ';
      button(row,'Review',async()=>{
        const d=await get(s,id);if(!d||s!==session)return;
        if(d.kind==='photo'){
          const a=document.createElement('a');a.href=d.data;a.download=d.name;a.click();return;
        }
        const pre=document.createElement('pre');pre.textContent=JSON.stringify(d.payload,null,2);row.append(pre);
      });
      button(row,'Discard local copy',async()=>{
        if(!confirm('Remove only this device copy? Unsynced changes will be lost. An upload already sent may still finish.'))return;
        await serial(()=>db(s,'delete',id));await display(s);
      });
      list.append(row);
    }
  }
  function snapshot(j,f){
    const data=new FormData(f);
    const pairs=sel=>[...f.querySelectorAll(sel)];
    return {notes:data.get('notes')||'',status:data.get('status')||j.status,version:j.version,
      done:data.getAll('done').map(Number),
      readings:Object.fromEntries(pairs('[data-reading]').map(x=>[x.dataset.reading,x.value])),
      exceptions:Object.fromEntries(pairs('[data-reason]:enabled').map(x=>[x.dataset.reason,x.value]))};
  }
  async function bind(j){
    const s=session,f=$('#work');if(!s||!f?.elements.notes)return;
    const id=key(s,j,'draft'),note=document.createElement('small');note.className='device-note';f.prepend(note);
    let edits=0;
    const save=()=>{
      const payload=snapshot(j,f),rev=++edits;
      note.textContent='Saving device draft…';
      serial(async()=>{
        if(rev!==edits||session!==s)return;
        await put(s,id,{kind:'draft',payload});
        note.textContent='Draft saved on device · Tap Save work to sync';
        await display(s);
      }).catch(()=>{note.textContent='Device save failed. Keep this page open and save online.'});
    };
    f.addEventListener('input',save);f.addEventListener('change',save);
    await chain;
    const draft=await get(s,id)||await get(s,key(s,j,'work'));
    if(!draft||edits||s!==session||!f.isConnected)return;
    const d=draft.payload;
    f.elements.notes.value=d.notes;
    if([...f.elements.status.options].some(o=>o.value===d.status))f.elements.status.value=d.status;
    for(const el of f.querySelectorAll('[name=done]'))el.checked=d.done.includes(+el.value);
    for(const el of f.querySelectorAll('[data-reading]'))el.value=d.readings[el.dataset.reading]||'';
    for(const el of f.querySelectorAll('[data-reason]')){
      const skip=el.closest('.reading-body').querySelector('[data-skip]');
      skip.checked=Object.prototype.hasOwnProperty.call(d.exceptions,el.dataset.reason);
      el.hidden=el.disabled=!skip.checked;el.required=skip.checked;el.value=d.exceptions[el.dataset.reason]||'';
    }
    f.previousElementSibling?.refresh?.();
    f.dataset.dirty='1';f.closest('.tech-guide')?.updateDock();
    note.textContent=draft.kind==='draft'?'Device draft restored · Review and save':'Waiting for sync · Use Retry sync';
  }
  async function send(s,id,d){
    if(s!==session)throw Error('Sign in again');
    const [,job,kind]=id.split(':');
    let body;
    if(kind==='photo'){
      const bin=atob(d.data.split(',')[1]);
      body=new FormData();
      body.append('file',new Blob([Uint8Array.from(bin,x=>x.charCodeAt(0))],{type:d.type}),d.name);
      for(const [k,v] of Object.entries(d.fields))body.append(k,v);
      body.append('sync_id',d.token);body.append('actor',s.actor);
    }else body={...d.payload,sync_id:d.token,actor:s.actor};
    const timeout=new AbortController(),timer=setTimeout(()=>timeout.abort(),kind==='photo'?60000:25000);
    let result;
    try{result=await api('/jobs/'+job+(kind==='photo'?'/attachments':'/work'),body,'POST',timeout.signal)}
    finally{clearTimeout(timer)}
    await db(s,'delete',id);s.errors.delete(id);
    return result;
  }
  async function deliver(s,id,d){
    try{
      if(!navigator.onLine)throw Error('Waiting for connection');
      if(d.kind==='work'&&!d.attempted){d.attempted=true;await put(s,id,d)}
      return await send(s,id,d);
    }catch(e){
      s.errors.set(id,e.status===409?'Job changed. Review this copy against the current job before re-entering changes.':e.message);
      if(e.status&&e.status<500&&e.status!==429){
        if([400,413,422].includes(e.status)){await db(s,'delete',id);s.errors.delete(id);if(d.kind==='work')await put(s,id.replace(':work:',':draft:'),{kind:'draft',payload:d.payload})}
        throw e;
      }
      return {queued:true};
    }finally{await display(s)}
  }
  async function flush(){
    const s=session;if(flushing||!s||!navigator.onLine)return;
    flushing=true;
    try{
      const all=(await keys(s)).filter(id=>!id.includes(':draft:')).sort();
      for(const id of all){
        if(session!==s)return;
        await serial(async()=>{
          if(s.errors.get(id)?.startsWith('Job changed'))return;
          const d=await get(s,id);if(!d)return;
          const result=await deliver(s,id,d);
          if(result.queued||s!==session)return;
          const job=+id.split(':')[1];
          if(view==='detail'&&currentJob===job){
            const f=$('#work');
            if(d.kind==='work'&&f&&!(await keys(s)).some(k=>k.startsWith(s.prefix+job+':draft:')))delete f.dataset.dirty;
            if(!draftForms().length)setTimeout(()=>{if(view==='detail'&&currentJob===job)detail(job,true).catch(()=>{})},0);
          }
          toast('Job #'+job+' · '+d.kind+' synced');
        }).catch(()=>{});
      }
    }finally{flushing=false;await display(s)}
  }
  async function blocked(job){
    if(!session)return false;
    await chain;
    return (await keys(session)).some(k=>k.startsWith(session.prefix+job+':'));
  }
  async function submit(j,f){
    const s=session,payload=snapshot(j,f);
    if(!s||['Completed','Cancelled','Closed'].includes(payload.status)){
      await chain;
      if(s&&(await keys(s)).some(k=>k.startsWith(s.prefix+j.id+':')&&k!==key(s,j,'draft')))throw Error('Sync pending files and work before changing this status.');
      const result=await api('/jobs/'+j.id+'/work',payload);
      if(s){await db(s,'delete',key(s,j,'draft'));await display(s)}
      return result;
    }
    return serial(async()=>{
      const id=key(s,j,'work'),draft=key(s,j,'draft');
      const previous=await get(s,id);
      if(previous?.attempted&&JSON.stringify(previous.payload)!==JSON.stringify(payload))throw Error('Sync the earlier work first. Your newer edits are saved separately.');
      const d=previous?.attempted?previous:{kind:'work',payload,token:random()};
      await put(s,id,d);await db(s,'delete',draft);
      return deliver(s,id,d);
    });
  }
  async function compress(file){
    if(!['image/jpeg','image/png'].includes(file.type)||file.size<600000||typeof createImageBitmap!=='function')return file;
    try{
      const img=await createImageBitmap(file);
      const ratio=Math.min(1,2400/Math.max(img.width,img.height));
      const c=document.createElement('canvas');c.width=Math.round(img.width*ratio);c.height=Math.round(img.height*ratio);
      const ctx=c.getContext('2d');ctx.fillStyle='#fff';ctx.fillRect(0,0,c.width,c.height);ctx.drawImage(img,0,0,c.width,c.height);img.close();
      const blob=await new Promise(resolve=>c.toBlob(resolve,'image/jpeg',0.88));
      if(blob&&blob.size<file.size)return new File([blob],file.name.replace(/\.[^.]+$/,'')+'.jpg',{type:'image/jpeg'});
    }catch{}
    return file;
  }
  async function photo(job,fd){
    const s=session,file=await compress(fd.get('file'));
    if(file.size>10485760)throw Error('File over 10 MB after compression');
    fd.set('file',file);
    if(!s||fd.has('reference')||!['image/jpeg','image/png'].includes(file.type))return api('/jobs/'+job+'/attachments',fd);
    if(session!==s)throw Error('Sign in again');
    const data=await new Promise((resolve,reject)=>{
      const reader=new FileReader();reader.onload=()=>resolve(reader.result);reader.onerror=()=>reject(reader.error);reader.readAsDataURL(file);
    });
    const fields=Object.fromEntries(fd);delete fields.file;
    const d={kind:'photo',name:file.name,type:file.type,token:random(),data,fields};
    const id=s.prefix+job+':photo:'+d.token;
    return serial(async()=>{
      await put(s,id,d);
      return deliver(s,id,d);
    });
  }
  window.addEventListener('online',()=>void flush());
  window.addEventListener('offline',()=>void display(session));
  setInterval(()=>{if(session&&!document.hidden)void flush()},45000);
  return {start,stop,bind,blocked,submit,photo};
})();

// Prepared visits exist only in this authenticated tab. Do not put GET responses in
// Cache Storage. Network errors may use the brief, permission errors never do.
const DayPack=(()=>{
  const visits=new Map();
  let list=[],owner='',expires=0;
  const who=()=>me.company+'-'+me.id;
  function clear(){visits.clear();list=[];owner='';expires=0}
  function active(){return me?.role==='tech'&&owner===who()&&expires>Date.now()}
  async function load(id){
    const pair=await Promise.all([api('/jobs/'+id),api('/ops/'+id)]);
    if(!pair[0].editable||pair[0].tech!==me.id||finished(pair[0].status))visits.delete(id);
    return pair;
  }
  function remember(id,pair){
    const [j,o]=pair;
    if(!active()||j.tech!==me.id||!j.editable||finished(j.status))return;
    visits.set(id,[{...j,signature:'',attachments:[],team:[]},
      {...o,records:[],history:[],timeline:[]}]);
  }
  async function jobs(){
    try{
      const all=await api('/jobs');
      if(active()){
        list=all.filter(j=>j.tech===me.id&&!finished(j.status));
        for(const id of visits.keys())if(!list.some(j=>j.id===id))visits.delete(id);
      }
      return all;
    }catch(e){
      if(e.status||!active()||!visits.size)throw e;
      toast('Offline · Showing prepared visits only');
      return list.filter(j=>visits.has(j.id)).map(j=>({...j,photo_id:null}));
    }
  }
  function offer(all){
    if(me.role!=='tech')return;
    const b=document.createElement('button');b.className='secondary';
    const ids=all.filter(x=>x.tech===me.id&&!finished(x.status)).sort((a,b)=>(a.scheduled||'9999').localeCompare(b.scheduled||'9999')).slice(0,12);
    if(!ids.length)return;
    b.textContent=active()?'Refresh offline visits · '+visits.size+' ready':'Prepare up to 12 visits for offline use';
    main.querySelector('h1').parentElement.after(b);
    b.onclick=safe(async()=>{
      clear();owner=who();expires=Date.now()+12*3600000;list=ids;
      b.disabled=true;
      try{
        for(const j of ids){
          if(!active())break;
          b.textContent='Preparing job #'+j.id+'…';remember(j.id,await load(j.id));
        }
      }finally{
        b.disabled=false;b.textContent=visits.size+' ready · Keep this tab open';
        toast('Work and photo capture available in this tab. Reconnect for time, sign-off and existing photos.');
      }
    });
  }
  async function detailData(i,refresh){
    if(me.role!=='tech')return Promise.all([api('/jobs/'+i),api('/ops/'+i),api('/team')]);
    try{
      const pair=await load(i);
      if(visits.has(i))remember(i,pair);
      return [...pair,[]];
    }catch(e){
      if(e.status){visits.delete(i);throw e}
      if(refresh||!active()||!visits.has(i))throw e;
      const [j,o]=visits.get(i);
      return [{...j,offlineCopy:true},o,[]];
    }
  }
  return {clear,jobs,offer,detailData};
})();
