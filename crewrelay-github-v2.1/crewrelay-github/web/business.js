(async()=>{
  try{
    const response=await fetch('/api/public-config',{cache:'no-store'});
    if(!response.ok)return;
    const config=await response.json();
    if(config.business_name)for(const node of document.querySelectorAll('[data-operator]'))node.textContent=config.business_name;
    if(/^[a-z0-9_+.'%-]+@[a-z0-9.-]+\.[a-z]{2,63}$/i.test(config.support_email||'')){
      for(const link of document.querySelectorAll('[data-mail]')){
        link.textContent=config.support_email;
        link.href='mailto:'+config.support_email.replace(/%/g,'%25')+'?subject='+encodeURIComponent(link.dataset.mail);
      }
    }
    const recovery=document.querySelector('[data-recovery]');
    if(recovery&&!config.email_recovery)recovery.textContent='Password reset email is currently unavailable. Contact support from your registered address and include your company name. Never send your password.';
  }catch{/* The published contact details and policy content work without the API. */}
})();
