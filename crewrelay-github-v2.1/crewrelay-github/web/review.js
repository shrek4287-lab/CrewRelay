// A warning prompts human review. No measurement is classified as safe by the app.
function isLate(j){
  if(finished(j.status)||!j.scheduled)return false;
  const time=['Assigned','Unassigned','En route'].includes(j.status)?j.scheduled:j.scheduled_end;
  return !!time && new Date(time).getTime()<Date.now();
}
function evidence(j){
  return j.reading_sections.map((g,n)=>{
    const reason=j.exceptions[n],photos=j.attachments.filter(a=>a.section_key===String(n)).length;
    const blank=g.fields.filter(f=>!j.reading_values[f]?.trim());
    const missing=reason?[]:[...blank,...(photos||g.photo===''?[]:['photo'])];
    return {name:g.title,missing,reason,photos};
  });
}
function evidencePanel(j){
  const items=evidence(j),count=items.filter(x=>x.missing.length).length;
  if(!items.length)return '';
  return '<details class="evidence" '+(count?'open':'')+'><summary>Documentation · '+(count?count+' sections to review':'all sections accounted for')+'</summary>'+
    items.map(x=>'<p><b>'+esc(x.name)+'</b> · '+x.photos+' photos<br>'+
    (x.reason?'N/A · '+esc(x.reason):x.missing.length?'<span class="attention">Missing '+esc(x.missing.join(', '))+'</span>':'Recorded')+'</p>').join('')+'</details>';
}
function officeReview(j,o,add,show){
  const box=document.createElement('section');
  const minutes=o.labor.reduce((n,x)=>n+(x.departure?Math.max(0,Date.parse(x.departure.replace(' ','T')+'Z')-Date.parse(x.arrival.replace(' ','T')+'Z'))/60000:0),0);
  box.innerHTML='<h2>'+ (j.status==='Completed'?'Review before invoicing':'Job documentation')+'</h2>'+
    '<p>'+Math.round(minutes||0)+' min logged · '+(j.signature?'Signed by '+esc(j.signer):'Signature missing')+'</p>'+
    (j.correction?'<p class="attention">Previous correction request · '+esc(j.correction)+'</p>':'')+
    evidencePanel(j)+(j.reviews||[]).map(r=>'<p>'+esc(r.created)+' UTC · '+esc(r.name)+' · '+esc(r.decision)+' · '+esc(r.reason)+'</p>').join('');
  const actions=document.createElement('div');actions.className='review-buttons';box.append(actions);
  add(actions,'Review readings and photos',()=>show('Work')).className='secondary';
  if(j.status==='Completed'){
    const decide=async invoice=>{
      if(draftForms().length)return toast('Save your edits first.');
      const gaps=evidence(j).filter(x=>x.missing.length);
      const review=gaps.length?prompt('Explain why the '+gaps.length+' incomplete sections can be accepted. The explanation is kept in the office review record.'):'Reviewed';
      if(!review?.trim()||!confirm('Approve this work and close the job?'))return;
      await api('/jobs/'+j.id+'/work',{status:'Closed',version:j.version,done:[],notes:'',review});
      if(invoice)await openInvoice(j.id);else await detail(j.id);
    };
    add(actions,'Approve & close',()=>decide(false));
    if(!j.invoice_summary){
      add(actions,'Approve & prepare invoice',()=>decide(true));
      add(actions,'Return for correction',async()=>{
        const reason=prompt('What must the technician correct? This puts the job on hold and requires a new signature.');
        if(!reason?.trim())return;
        await api('/jobs/'+j.id+'/return',{version:j.version,reason});await detail(j.id);
      }).className='secondary';
    }
  }
  if(finished(j.status)&&j.customer_info){
    add(actions,'Schedule return visit',async()=>{
      await navigate('New job');const f=$('#add');if(!f)return;
      f.elements.customer.value=j.customer;
      f.elements.type.value=j.type;f.elements.type.dispatchEvent(new Event('change'));
      const opt=[...f.elements.checklist.options].find(x=>x.text===j.checklist_name);
      if(opt){f.elements.checklist.value=opt.value;f.elements.checklist.dispatchEvent(new Event('change'))}
      f.elements.title.value=('Return visit · '+j.title).slice(0,160);
      f.elements.instructions.value='Follow up on job #'+j.id+'.';
      f.elements.scheduled.focus();
    }).className='secondary';
  }
  return box;
}
function installSkip(work,card,done,key,reason,title,editable){
  const label=done?.closest('label');
  const holder=document.createElement('div');holder.className='skip-line';
  if(card)card.querySelector('summary').append(holder);
  else label.after(holder);
  if(!editable){
    if(reason){
      holder.textContent='Does not apply'+(reason==='Does not apply'?'':' · '+reason);
      holder.classList.add('na-state');
      if(label){label.querySelector('input').checked=false;label.classList.add('skipped-task')}
    }
    return;
  }
  const skip=document.createElement('input'),value=document.createElement('input');
  skip.type='checkbox';skip.hidden=true;skip.dataset.skip='';skip.checked=!!reason;
  value.type='hidden';value.dataset.reason=key;value.value=reason||'Does not apply';
  const b=document.createElement('button');b.type='button';b.className='skip-action';
  holder.append(skip,value,b);
  const paint=()=>{
    const off=skip.checked;
    value.disabled=!off;
    b.textContent=off?'N/A · Undo':'Does not apply';
    b.setAttribute('aria-pressed',String(off));
    b.setAttribute('aria-label',(off?'Undo does not apply for ':'Does not apply to ')+title);
    if(done){
      if(off)done.checked=true;
      label.classList.toggle('skipped-task',off);
    }
    if(card){
      card.classList.toggle('skipped-card',off);
      const body=card.querySelector('.reading-body');
      body.hidden=off;
      if(off)card.open=false;
      const small=card.querySelector('summary small');
      if(small?.firstChild?.nodeType===3)small.firstChild.textContent='';
      card.classList.toggle('done-card',!!done?.checked&&!off);
    }
  };
  value.restoreSkip=(active,text)=>{
    skip.checked=active;value.value=text||'Does not apply';paint();
  };
  b.onclick=e=>{
    e.preventDefault();e.stopPropagation();
    skip.checked=!skip.checked;
    if(done)done.checked=skip.checked;
    paint();
    if(card&&!skip.checked)card.open=true;
    skip.dispatchEvent(new Event('input',{bubbles:true}));
    skip.dispatchEvent(new Event('change',{bubbles:true}));
    work.closest('.tech-guide')?.updateDock();
  };
  if(done)done.addEventListener('change',paint);
  paint();
}
function prepareSections(j){
  const work=$('#work');
  for(const done of work.querySelectorAll('[name=done]')){
    if(done.closest('.reading-card'))continue;
    const k='task:'+done.value;
    installSkip(work,null,done,k,j.exceptions[k],done.parentElement.textContent,!done.disabled);
  }
  for(const card of work.querySelectorAll('.reading-card')){
    const k=card.dataset.section,reason=j.exceptions[k]||'';
    const editable=!!card.querySelector('[data-reading]');
    installSkip(work,card,card.querySelector('[name=done]'),k,reason,j.reading_sections[k].title,editable);
    if(!editable)continue;
    const find=key=>card.querySelector('[data-reading="'+key+'"]');
    const supply=find('Supply air (°F)'),ret=find('Return air (°F)'),rise=find('Temperature rise (°F)');
    if(supply&&ret&&rise){
      const calc=document.createElement('button');calc.type='button';calc.className='secondary';calc.textContent='Calculate temperature rise';
      calc.onclick=()=>{
        const a=supply.value.trim(),b=ret.value.trim();
        if(!a||!b||!Number.isFinite(+a- +b))return toast('Enter both temperatures as numbers in °F.');
        rise.value=String(Math.round((+a- +b)*10)/10);rise.dispatchEvent(new Event('input',{bubbles:true}));
      };
      rise.parentElement.after(calc);
    }
  }
}
