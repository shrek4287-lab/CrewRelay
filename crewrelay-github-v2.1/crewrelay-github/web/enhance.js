/* Public signup, billing and onboarding integrated with the existing operations app. */
const priorBoard=board;
board=async function(){
 await priorBoard();
 if(view==='Team board'&&me?.role==='office')return;
 if(!['Team board','My jobs'].includes(view))return;
 let cards=[...main.querySelectorAll('.card')];
 try{
  let all=await api('/jobs');if(!['Team board','My jobs'].includes(view))return;
  for(const card of cards){
   if(!card.isConnected)continue;
   let id=Number(card.querySelector('[data-job]')?.dataset.job), j=all.find(x=>x.id===id);
   if(!j)continue;
   if(j.photo_id&&!card.querySelector('.board-photo')){
    let el=document.createElement('img');el.className='board-photo';el.alt='Latest job photograph';card.prepend(el);
    fetch('/api/attachments/'+j.photo_id,{credentials:'same-origin'}).then(async r=>{
     if(!r.ok||!el.isConnected)return;let url=URL.createObjectURL(await r.blob());el.onload=el.onerror=()=>URL.revokeObjectURL(url);el.src=url;
    }).catch(()=>{});
   }
  }
  if(!all.length&&me.role==='office'&&!main.querySelector('.getting-started')){
   const intro=document.createElement('section');intro.className='getting-started';
   intro.innerHTML='<h2>Set up your first job</h2><p>Add a customer and technician, then assign the first job.</p><div class="row"><button data-setup="Team">1. Add team</button><button data-setup="Customers">2. Add customer</button><button data-setup="New job">3. Create job</button></div>';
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
 main.innerHTML='<h1>Company billing</h1><section class="billing-card"><div class="row"><div><h2>CrewRelay Complete</h2><p class="billing-price">$50 <small>CAD / month per company</small></p></div><span class="pill">'+esc(label)+'</span></div><p>'+ (b.mode==='demo'?'Demo mode: no payment is required or processed. Configure Stripe sandbox on the server to test subscriptions.':b.writable?'Your company can create and edit work records.':'Your records are available to read and export. Renew to edit jobs.')+'</p><dl><dt>Trial ends</dt><dd>'+date(b.trial_end)+'</dd><dt>Stripe status</dt><dd>'+esc(b.stripe_status)+'</dd><dt>Paid period ends</dt><dd>'+date(b.period_end)+'</dd></dl>'+(me.is_owner&&b.mode!=='demo'?'<div class="row">'+(!['active','trialing','past_due','unpaid','incomplete','paused'].includes(b.stripe_status)?'<button id="subscribe">Subscribe — $50 CAD/month</button>':'')+'<button class="secondary" id="manage">Manage billing</button><button class="secondary" id="refresh-billing">Refresh status</button></div>':'')+'</section>'+(me.role==='office'?'<section><h2>Your company records</h2><p>Download structured records as JSON. Attachment files can be downloaded separately from their jobs.</p><button id="export">Export company records</button></section>':'<section>Ask your office administrator to manage the company subscription.</section>');
 const policy=document.createElement('div');policy.className='agreement';
 policy.innerHTML=($('#subscribe')?'Subscribing starts paid billing immediately, including during the trial. $50 CAD per company plus applicable taxes renews monthly until cancelled. ':'')+'Unused time is non-refundable except for billing errors or where required by law. <a href="/cancellation.html" target="_blank" rel="noopener">Cancellation and refunds</a> · <a href="/terms.html" target="_blank" rel="noopener">Terms</a> · <a href="/support.html#billing" target="_blank" rel="noopener">Billing support</a>';
 if(b.mode!=='demo')main.querySelector('.billing-card dl').after(policy);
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
const finalAuth=auth;auth=function(register=false){finalAuth(register);$('#account-banner').hidden=true;let h=main.querySelector('section');if(h){let a=document.createElement('a');a.href='/';a.className='back-home';a.textContent='← Back to CrewRelay';h.prepend(a);if(register){let p=document.createElement('p');p.className='muted';p.textContent='Create the owner account, then add technicians under Team.';h.querySelector('h1').after(p)}}}
let linkMatch=location.hash.match(/^#(reset|verify)=([\w-]+)$/);
if(linkMatch){
 const kind=linkMatch[1], recoveryToken=linkMatch[2];
 history.replaceState(null,'',location.pathname);
 main.innerHTML='<section class="recovery-card"><h1>'+(kind==='reset'?'Choose a new password':'Verify your email')+'</h1><p>'+(kind==='reset'?'Use at least 12 characters. Resetting will sign your account out of all devices.':'Confirm the email address associated with your CrewRelay account.')+'</p><form id="redeem">'+(kind==='reset'?'<label>New password<input name="new" type="password" minlength="12" maxlength="128" autocomplete="new-password" required></label><label>Confirm new password<input name="confirm" type="password" minlength="12" maxlength="128" autocomplete="new-password" required></label>':'')+'<button>'+(kind==='reset'?'Reset password':'Confirm email')+'</button></form><p id="reset-result" role="status"></p><button class="secondary" id="reset-back">Back to sign in</button></section>';
 $('#reset-back').onclick=()=>auth();
 form('#redeem',async d=>{
  if(kind==='reset'&&d.new!==d.confirm){$('#reset-result').textContent='Passwords do not match.';return}
  try{await api('/redeem/'+kind,{new:d.new||'',token:recoveryToken});token=false;auth();toast(kind==='reset'?'Password reset. Sign in with your new password.':'Email verified.')}
  catch(e){$('#reset-result').textContent=e.message}
 });
}else start().catch(()=>{token=false;auth(new URLSearchParams(location.search).get('signup')==='1')});
