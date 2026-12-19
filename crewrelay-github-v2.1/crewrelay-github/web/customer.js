/* Customer files and on-demand maps. No address is sent to Maps before a click. */
function mapLinks(address) {
  const query=String(address||'').trim();
  const search=new URL('https://www.google.com/maps/search/');
  search.searchParams.set('api','1');search.searchParams.set('query',query);
  const directions=new URL('https://www.google.com/maps/dir/');
  directions.searchParams.set('api','1');directions.searchParams.set('destination',query);
  directions.searchParams.set('travelmode','driving');directions.searchParams.set('dir_action','navigate');
  return {search:search.href,directions:directions.href};
}
function mapPanel(address){
  if(!String(address||'').trim())return '<p class="muted">No jobsite address recorded.</p>';
  const urls=mapLinks(address);
  return `<div class="job-map" data-map-address="${esc(address)}">
    <a class="map-address" href="${esc(urls.search)}" target="_blank" rel="noopener noreferrer">${esc(address)}</a>
    <div class="map-actions"><a class="link-button" href="${esc(urls.directions)}" target="_blank" rel="noopener noreferrer">Get driving directions ↗</a><a class="link-button secondary-link" href="${esc(urls.search)}" target="_blank" rel="noopener noreferrer">Open Google Maps ↗</a></div>
    <p class="muted map-note">Opening maps shares the jobsite address with Google Maps.</p><div class="map-preview" hidden></div>
  </div>`;
}
let mapConfigPromise;
async function bindMapPanels(root=main){
  const panels=[...root.querySelectorAll('.job-map:not([data-map-bound])')];
  if(!panels.length)return;
  panels.forEach(p=>p.dataset.mapBound='1');
  // A browser-visible API key is optional; no customer address is sent by this request.
  if(!mapConfigPromise)mapConfigPromise=api('/maps/config').catch(()=>{mapConfigPromise=null;return {embed_key:''}});
  const {embed_key:key}=await mapConfigPromise;
  if(!key)return; // Standard map and driving links work without an API key.
  panels.forEach(panel=>{
    if(!panel.isConnected)return;
    const address=panel.dataset.mapAddress, anchor=panel.querySelector('.map-address'), preview=panel.querySelector('.map-preview');
    anchor.setAttribute('aria-expanded','false');
    anchor.title='Show map of this jobsite';
    function display(type){
      const url=new URL('https://www.google.com/maps/embed/v1/place');
      url.searchParams.set('key',key);url.searchParams.set('q',address);url.searchParams.set('maptype',type);
      const frame=document.createElement('iframe');frame.src=url.href;frame.title='Jobsite map';frame.referrerPolicy='strict-origin-when-cross-origin';frame.loading='lazy';frame.allowFullscreen=true;
      preview.querySelector('iframe')?.remove();preview.append(frame);
      preview.querySelectorAll('[data-map-type]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.mapType===type)));
    }
    anchor.addEventListener('click',e=>{
      // Modified clicks retain the normal external Google Maps link.
      if(e.ctrlKey||e.metaKey||e.shiftKey||e.altKey)return;
      e.preventDefault();
      if(!preview.hidden){preview.hidden=true;preview.replaceChildren();anchor.setAttribute('aria-expanded','false');return}
      preview.hidden=false;anchor.setAttribute('aria-expanded','true');
      const controls=document.createElement('div');controls.className='map-actions';
      for(const [type,label] of [['roadmap','Map'],['satellite','Satellite']]){
        let b=document.createElement('button');b.type='button';b.className='secondary';b.dataset.mapType=type;b.textContent=label;b.onclick=()=>display(type);controls.append(b);
      }
      preview.append(controls);display('roadmap');
    });
  });
}
function customerFileCard(file,allowHistory=false){
  const id=Number(file.id), image=file.mime.startsWith('image/'), url='/api/attachments/'+id;
  const date=file.created_at?prettyDate(file.created_at.replace(' ','T')+'Z'):'Upload date not recorded';
  return `<article class="archive-file">${image?`<a href="${url}?preview=1" target="_blank" rel="noopener noreferrer"><img src="${url}?preview=1" loading="lazy" alt="${esc(file.name)}"></a>`:'<div class="file-icon">PDF</div>'}
  ${file.office_note!=null?`<b class="ref-label">Office reference</b><strong class="ref-note">${esc(file.office_note||file.name)}</strong>`:`<strong>${esc(file.name)}</strong>`}<small>${esc(date)}</small><a class="link-button secondary-link" href="${url}" download>Download</a>${image&&allowHistory===true&&!file.shared?`<button class="secondary" data-history-photo="${id}" aria-pressed="${!!file.history_visible}">${file.history_visible?'Remove from technician history':'Allow in technician history'}</button>`:''}</article>`;
}
async function openCustomerArchive(id,back,backLabel='Back'){
  view='customer-files';
  const marker=document.createElement('div');marker.innerHTML='<p class="muted">Loading customer files…</p>';main.textContent='';main.append(marker);
  let data;
  try{data=await api('/customers/'+id+'/files')}
  catch(e){
    if(!marker.isConnected)return;
    marker.innerHTML='<button class="secondary">'+esc(backLabel)+'</button><p role="alert">'+esc(e.status?e.message:'Reconnect to view customer history and photos.')+'</p>';
    marker.querySelector('button').onclick=safe(back);return;
  }
  if(!marker.isConnected)return;
  const customer=data.customer,phone=(customer.phone||'').replace(/[^+0-9]/g,''),email=(customer.email||'').trim();
  const contact='<div class="map-actions">'+
    (phone?'<a class="link-button" href="tel:'+phone+'">Call '+esc(customer.phone)+'</a>':'<span>No phone on file</span>')+
    (email?'<a class="link-button secondary-link" href="mailto:'+esc(encodeURIComponent(email).replace(/%40/g,'@'))+'">'+esc(email)+'</a>':'<span>No email on file</span>')+'</div>';
  main.innerHTML=`<button class="secondary" id="archive-back">${esc(backLabel)}</button><h1 class="archive-title">${esc(customer.name)}</h1><section class="archive-contact"><h2>Contact</h2>${contact}<h3>Jobsite address</h3>${mapPanel(customer.address)}</section><h2>Customer files & job history</h2><p class="muted">${me.role==='office'?'For completed jobs, allow individual photos in technician history to show them to technicians with an active assignment for this customer.':'Tap a photo for a full-size view. Other technicians’ completed visits show equipment and approved photos only.'}</p><div id="archive-jobs"></div><button class="secondary" id="archive-more" hidden>Load older jobs</button>`;
  $('#archive-back').onclick=safe(back);
  const list=$('#archive-jobs'),more=$('#archive-more');
  function append(page){
    if(!list.isConnected)return;
    if(!page.jobs.length&&!list.children.length){list.innerHTML='<section>No jobs yet for this customer.</section>'}
    for(const j of page.jobs){
      const section=document.createElement('section');section.className='archive-job';
      section.innerHTML=`<div class="row"><div><small class="muted">JOB-${Number(j.id)} · ${esc(j.type)} · ${esc(prettyDate(j.scheduled))}</small><h3>${esc(j.title)}</h3></div><span class="pill">${esc(j.status)}</span></div>${j.notes?'<p class="archive-notes">'+esc(j.notes)+'</p>':''}${(j.equipment||[]).map(x=>'<p class="archive-unit"><b>'+esc(x.manufacturer)+' '+esc(x.model)+'</b> · Serial '+esc(x.serial)+'</p>').join('')}<div class="row"><p class="muted">${j.photo_count} photo${j.photo_count===1?'':'s'} · ${j.files.length} file${j.files.length===1?'':'s'}</p><button class="secondary archive-open-job">View job</button></div>${j.files.length?`<div class="archive-grid">${j.files.map(file=>customerFileCard(file,me.role==='office'&&['Completed','Closed'].includes(j.status))).join('')}</div>`:'<p class="muted">No accessible files uploaded to this job.</p>'}`;
      const open=section.querySelector('.archive-open-job');
      if(j.own)open.onclick=safe(()=>detail(Number(j.id)));else open.remove();
      section.querySelectorAll('[data-history-photo]').forEach(b=>b.onclick=safe(async()=>{
        const visible=b.getAttribute('aria-pressed')!=='true';
        if(visible&&!confirm('Allow current and future technicians with an active job for this customer to view and download this photo and its caption?'))return;
        b.disabled=true;
        try{
          await api('/attachments/'+b.dataset.historyPhoto+'/history',{visible});
          b.setAttribute('aria-pressed',String(visible));
          b.textContent=visible?'Remove from technician history':'Allow in technician history';
          toast(visible?'Photo available in technician history':'Technician history permission removed');
        }finally{b.disabled=false}
      }));
      list.append(section);
    }
    more.hidden=!page.next_before_id;
    if(page.next_before_id)more.onclick=safe(async()=>{more.disabled=true;try{append(await api('/customers/'+id+'/files?before_id='+page.next_before_id))}finally{more.disabled=false}});
  }
  append(data);await bindMapPanels();
}
