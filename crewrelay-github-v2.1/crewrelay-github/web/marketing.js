(async()=>{try{let c=await fetch('/api/public-config').then(r=>r.json());if(c.billing_mode!=='live'){let n=document.createElement('div');n.className='notice';n.textContent=c.billing_mode==='sandbox'?'Stripe sandbox — test payments and fictional jobs only.':'Preview environment — explore the software with fictional records. Payments are disabled.';document.querySelector('.top').after(n)}if(!c.registration)document.querySelectorAll('a[href*="signup=1"]').forEach(a=>{a.href='/app.html';a.textContent='Sign in'});if(c.support_email&&/^[^@\s]+@[^@\s]+$/.test(c.support_email)){let a=document.createElement('a');a.href='mailto:'+c.support_email;a.textContent='Contact support';document.querySelector('#support').append(a)}}catch{}})();

(async()=>{
 const picker=document.querySelector('#catalog-job'),body=document.querySelector('#catalog-body');
 if(!picker||!body)return;
 try{
  const res=await fetch('/api/public-checklists');if(!res.ok)return;
  const list=await res.json();
  for(const [key,spec] of Object.entries(list))picker.add(new Option(spec.name,key));
  picker.value='furnace';picker.hidden=false;
  function draw(){
   const current=list[picker.value];body.textContent='';
   let phase='';
   for(const item of current.tasks){
    if(item.phase!==phase){
     phase=item.phase;const h=document.createElement('h3');h.textContent=phase;body.append(h);
    }
    const row=document.createElement('p');row.textContent=item.label;body.append(row);
   }
  }
  picker.onchange=draw;draw();
 }catch{picker.hidden=true}
})();
