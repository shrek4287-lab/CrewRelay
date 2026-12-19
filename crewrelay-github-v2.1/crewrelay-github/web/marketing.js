(async()=>{try{let c=await fetch('/api/public-config').then(r=>r.json());if(c.billing_mode!=='live'){let n=document.createElement('div');n.className='notice';n.textContent=c.billing_mode==='sandbox'?'Stripe sandbox — test payments and fictional jobs only.':'Preview environment — explore the software with fictional records. Payments are disabled.';document.querySelector('.top').after(n)}if(!c.registration)document.querySelectorAll('a[href*="signup=1"]').forEach(a=>{a.href='/app.html';a.textContent='Sign in'});}catch{}})();

(async()=>{
 const picker=document.querySelector('#catalog-job'),body=document.querySelector('#catalog-body');
 if(!picker||!body)return;
 try{
  const res=await fetch('/api/public-checklists');if(!res.ok)return;
  const list=await res.json();
  for(const label of ['maintenance','installation','service','warranty','general']){
   const group=document.createElement('optgroup');group.label=label[0].toUpperCase()+label.slice(1);
   for(const [key,spec] of Object.entries(list).sort((a,b)=>a[1].name.localeCompare(b[1].name))){
    const category=['maintenance','installation','service','warranty'].find(x=>spec.name.toLowerCase().endsWith(' '+x))||'general';
    if(category===label)group.append(new Option(spec.name,key));
   }
   picker.append(group);
  }
  picker.value='furnace_maintenance';picker.hidden=false;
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
