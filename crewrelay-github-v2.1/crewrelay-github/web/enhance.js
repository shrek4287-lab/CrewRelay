/* Public signup, billing and onboarding integrated with the existing operations app. */
const priorBoard=board;
board=async function(){
 await priorBoard();
 if(!['Team board','My jobs'].includes(view))return;
 let cards=[...main.querySelectorAll('.card')];
 try{
  let all=await api('/jobs');if(!['Team board','My jobs'].includes(view))return;
  for(const card of cards){
   if(!card.isConnected)continue;
   let id=Number(card.querySelector('[data-job]')?.dataset.job), j=all.find(x=>x.id===id);
   if(!j)continue;
   if(j.photo_id){
    let el=document.createElement('img');el.className='board-photo';el.alt='Latest job photograph';card.prepend(el);
    fetch('/api/attachments/'+j.photo_id,{credentials:'same-origin'}).then(async r=>{
     if(!r.ok||!el.isConnected)return;let url=URL.createObjectURL(await r.blob());el.onload=el.onerror=()=>URL.revokeObjectURL(url);el.src=url;
    }).catch(()=>{});
   }
  }
  if(!all.length&&me.role==='office'&&!main.querySelector('.getting-started')){
   const intro=document.createElement('section');intro.className='getting-started';
   intro.innerHTML='<h2>Set up your first job</h2><p>Start with a technician and a customer, then create a job and assign it to the crew.</p><div class="row"><button data-setup="Team">1. Add team</button><button data-setup="Customers">2. Add customer</button><button data-setup="New job">3. Create job</button></div>';
   main.prepend(intro);intro.querySelectorAll('[data-setup]').forEach(b=>b.onclick=safe(()=>navigate(b.dataset.setup)));
  }
 }catch{}
}
const priorNavigate=navigate;
navigate=async function(n){
 document.querySelectorAll('#nav button').forEach(b=>b.classList.toggle('active-nav',b.textContent===n));
 if(n!=='Billing'){await priorNavigate(n);return}
 view=n;let b=await api('/billing/status');if(view!==n)return;
 const label={demo:'Demo access',trial:'Free trial',active:'Active subscription',trialing:'Stripe trial',grace:'Payment grace period',read_only:'Read-only access'}[b.access]||b.access;
 const date=x=>x?new Date(x*1000).toLocaleDateString('en-CA'):'—';
 main.innerHTML='<h1>Company billing</h1><section class="billing-card"><div class="row"><div><h2>CrewRelay Complete</h2><p class="billing-price">$50 <small>CAD / month per company</small></p></div><span class="pill">'+esc(label)+'</span></div><p>'+ (b.mode==='demo'?'Demo mode: no payment is required or processed. Configure Stripe sandbox on the server to test subscriptions.':b.writable?'Your company can create and edit work records.':'Your records are available to read and export. Renew to edit jobs.')+'</p><dl><dt>Trial ends</dt><dd>'+date(b.trial_end)+'</dd><dt>Stripe status</dt><dd>'+esc(b.stripe_status)+'</dd><dt>Paid period ends</dt><dd>'+date(b.period_end)+'</dd></dl>'+(me.is_owner&&b.mode!=='demo'?'<div class="row"><button id="subscribe">Subscribe — $50 CAD/month</button><button class="secondary" id="manage">Manage billing</button><button class="secondary" id="refresh-billing">Refresh status</button></div>':'')+'</section>'+(me.role==='office'?'<section><h2>Your company records</h2><p>Download structured records as JSON. Attachment files can be downloaded separately from their jobs.</p><button id="export">Export company records</button></section>':'<section>Ask your office administrator to manage the company subscription.</section>');
 for(let [id,path] of [['subscribe','checkout'],['manage','portal']])if($('#'+id))$('#'+id).onclick=safe(async()=>{let res=await api('/billing/'+path,{});location.href=res.url});
 if($('#refresh-billing'))$('#refresh-billing').onclick=safe(async()=>{await api('/billing/refresh',{});await navigate('Billing');await statusBanner()});
 if($('#export'))$('#export').onclick=safe(async()=>{let r=await fetch('/api/export',{credentials:'same-origin'});if(!r.ok)throw Error('Export failed');let url=URL.createObjectURL(await r.blob()),a=document.createElement('a');a.href=url;a.download='crewrelay-export.json';a.click();setTimeout(()=>URL.revokeObjectURL(url),30000)});
}
async function statusBanner(){
 let banner=$('#account-banner');if(!banner)return;
 if(!token){banner.hidden=true;return}
 try{let b=await api('/billing/status');if(!token)return;banner.hidden=false;banner.textContent=b.mode==='demo'?'Demo workspace · Use fictional records only.':b.access==='read_only'?'Read-only: subscription required to make changes.':b.access==='trial'?'Free trial · '+Math.max(0,Math.ceil((b.trial_end-Date.now()/1000)/86400))+' days remaining':b.access==='grace'?'Payment needs attention · Grace period active.':b.mode==='sandbox'?'Stripe sandbox · No real charges.':'Subscription active';}catch{banner.hidden=true}
}
const originalStart=start;
start=async function(){await originalStart();await statusBanner();if(location.hash==='#billing'){history.replaceState(null,'',location.pathname);await navigate('Billing')}};
const finalAuth=auth;auth=function(register=false){finalAuth(register);$('#account-banner').hidden=true;let h=main.querySelector('section');if(h){let a=document.createElement('a');a.href='/';a.className='back-home';a.textContent='← Back to CrewRelay';h.prepend(a);if(register){let p=document.createElement('p');p.className='muted';p.textContent='Create your company workspace and invite your crew. In preview or sandbox mode, use fictional records only.';h.querySelector('h1').after(p)}}}
let linkMatch=location.hash.match(/^#(reset|verify)=([\w-]+)$/);
if(linkMatch){
 history.replaceState(null,'',location.pathname);main.innerHTML='<section><h1>Account confirmation</h1><form id="redeem">'+(linkMatch[1]==='reset'?input('new','New password','password'):'')+'<button>Confirm</button></form></section>';
 form('#redeem',async d=>{await api('/redeem/'+linkMatch[1],{...d,token:linkMatch[2]});token=false;auth();toast('Account updated')})
}else start().catch(()=>{token=false;auth(new URLSearchParams(location.search).get('signup')==='1')});
