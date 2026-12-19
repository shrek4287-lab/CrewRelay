// Customer invoicing is separate from the company's CrewRelay subscription.
const invoiceNo=n=>'INV-'+String(n).padStart(5,'0');
const invoiceCAD=n=>new Intl.NumberFormat('en-CA',{style:'currency',currency:'CAD'}).format(n/100);
let invoiceSeq=0;
async function invoiceList(customer=0){
  const seq=++invoiceSeq;view='Invoices';
  const all=await api('/invoices');if(seq!==invoiceSeq||view!=='Invoices')return;
  const jobs=all.filter(x=>!customer||x.customer===customer);
  const total=state=>invoiceCAD(jobs.filter(x=>x.status===state).reduce((n,x)=>n+Number(x.total||0),0));
  main.innerHTML=`<h1>Customer invoices</h1><section class="row"><b>Sent and unpaid · ${total('Sent')}</b><b>Issued manually · ${total('Issued')}</b><b>Marked paid · ${total('Paid')}</b><b>Drafts · ${total('Draft')}</b></section><p>All job stages · CAD</p>
    ${customer?'<button id="all-invoices" class="secondary">All customers</button>':''}
    <section><div class="inv-pair"><label>Find a job or customer<input type="search" id="inv-search"></label>
    <label>Status<select id="inv-filter"><option>All</option><option>Not invoiced</option><option>Draft</option><option>Issued</option><option>Sent</option><option>Paid</option></select></label></div>
    <div id="inv-list"></div></section>`;
  if(customer)$('#all-invoices').onclick=safe(()=>invoiceList());
  function render(){
    const q=$('#inv-search').value.trim().toLowerCase(),state=$('#inv-filter').value;
    const data=jobs.filter(x=>(state==='All'||x.status===state)&&[x.customer_name,x.title,x.id,x.serial?invoiceNo(x.serial):''].join(' ').toLowerCase().includes(q));
    $('#inv-list').innerHTML=data.map(x=>`<div class="inv-item"><div><b>${esc(x.customer_name)}</b><p>#${x.id} · ${esc(x.title)} · ${esc(x.job_status)}</p>
      <small>${x.serial?invoiceNo(x.serial)+' · '+invoiceCAD(x.total)+' CAD · ':''}${esc(x.status)}</small></div>
      <button data-inv="${x.id}">${x.serial?'View invoice':'Create invoice'}</button></div>`).join('')||'<p>No matching jobs.</p>';
    main.querySelectorAll('[data-inv]').forEach(b=>b.onclick=safe(()=>openInvoice(+b.dataset.inv)));
  }
  $('#inv-search').oninput=$('#inv-filter').onchange=render;render();
}
async function openInvoice(id){
  const seq=++invoiceSeq;view='Invoice';
  const path='/invoices/'+id;
  const {job,invoice:v,email_ready,contact}=await api(path);
  if(seq!==invoiceSeq||view!=='Invoice')return;
  if(v?.sending){
    main.innerHTML='<section><h2>Email submission pending</h2><p>Refresh to check delivery. If the server restarted, check your email provider logs before clearing the attempt. Clearing it does not recall an email or send another one.</p><button id="refresh-mail">Refresh</button> <button class="secondary" id="unlock-mail">Clear interrupted attempt</button></section>';
    $('#refresh-mail').onclick=safe(()=>openInvoice(id));
    $('#unlock-mail').onclick=safe(async()=>{
      if(!confirm('Have you checked provider logs and confirmed that the email was not sent?'))return;
      await api(path+'/unlock',{version:v.version});await openInvoice(id);
    });
    return;
  }
  const b=v?.body,editable=!v||v.status==='Draft',today=new Date();
  const localDate=d=>d.toLocaleDateString('sv-SE');
  const later=new Date(today);later.setDate(later.getDate()+30);
  main.innerHTML=`<button class="secondary" id="back-inv">← Invoices</button>
  <h1>${v?invoiceNo(v.serial)+' · '+v.status:'New customer invoice'}</h1>
  <section><h2>${esc(job.customer_name)}</h2><p>${esc(job.address)}</p><p>Job #${id} · ${esc(job.title)} · ${esc(job.status)}</p><strong>${esc(job.company_name)}</strong></section>
  <section><form id="invoice-edit"><fieldset class="invoice-fields" ${editable?'':'disabled'}>
  <div class="inv-pair">${input('issued','Invoice date','date',b?.issued||localDate(today))}${input('due','Due date','date',b?.due||localDate(later))}</div>
  <label>Business address, contact and tax registration if applicable<textarea name="contact" maxlength="400" required>${esc(b?.contact||contact)}</textarea></label>
  <h2>Charges in CAD</h2><div id="inv-lines"></div>
  ${editable?'<button class="secondary" type="button" id="inv-add">+ Add line</button>':''}
  <div class="inv-pair">${input('tax_label','Tax name','text',b?.tax_label||'Tax')}
  <label>Tax rate (%)<input name="tax_rate" type="number" required min="0" max="100" step="0.01" placeholder="Enter 0 if none" value="${esc(b?.tax_rate??'')}"></label></div>
  <section class="transfer-box"><h3>Customer payment</h3>
  <label class="row"><input type="checkbox" name="transfer" ${b?.etransfer_agreed?'checked':''}> Customer agreed to pay by Interac e-Transfer</label>
  <div id="transfer-details">${input('deposit','Business e-Transfer receiving email','email',b?.etransfer_email||'',false)}
  <small>Verify the destination with your business. This address and invoice number appear on the PDF and in the email. Never enter a banking password or security answer.</small></div></section>
  <label>Payment instructions and customer notes<textarea maxlength="1200" name="notes">${esc(b?.notes||'')}</textarea></label>
  <div class="inv-total" aria-live="polite"></div>
  ${editable?'<button>Save draft</button>':''}</fieldset></form></section>
  <section id="inv-delivery" ${v?'':'hidden'}><h2>Review and delivery</h2>
  <a href="/api/invoices/${id}/pdf" class="link-button" download>Download PDF</a>
  ${v?.sent_at?`<p>Last submitted to ${esc(v.recipient)} · ${esc(v.sent_at)} UTC</p>`:''}
  ${v?.paid_at?`<p>Recorded paid · ${esc(v.paid_at)} UTC ${b?.payment_method?'<br>Interac e-Transfer · '+esc(b.payment_reference||'No reference'):''}</p>`:`
  <p>${email_ready?'Check the address before sending. Sending locks the invoice amounts.':'Email is not configured. Set up your email provider before sending.'}</p>
  ${editable?'<button id="issue-manual" class="secondary">Issue without email</button>':''}
  <form id="invoice-email">${input('recipient','Customer email','email',v?.recipient||job.email||'')}
  <button ${email_ready?'':'disabled'}>${v?.sent_at?'Resend invoice':'Email invoice'}</button></form>
  ${['Issued','Sent'].includes(v?.status)?(b?.etransfer_agreed?
    '<h3>Confirm Interac e-Transfer</h3><p>Verify the deposit in the business bank account for '+esc(b.etransfer_email)+'. A notification alone is insufficient.</p><form id="received-transfer"><label>Amount deposited (CAD)<input type="number" min="0.01" step="0.01" name="amount" required></label><label>Bank reference (optional, office only)<input maxlength="80" name="reference"></label><label class="row"><input type="checkbox" required> I verified the full deposit in the bank account.</label><button>Record e-Transfer received</button></form>':
    '<button id="inv-paid" class="secondary">Mark paid in full</button>'):''}`}</section>
  <p id="inv-notice" role="alert"></p>`;
  $('#back-inv').onclick=safe(()=>invoiceList());
  const f=$('#invoice-edit'),lines=$('#inv-lines'),delivery=$('#inv-delivery');
  const transfer=f.elements.transfer,deposit=f.elements.deposit;
  function paymentFields(){
    $('#transfer-details').hidden=!transfer.checked;
    deposit.required=transfer.checked;
  }
  transfer.onchange=paymentFields;paymentFields();
  if($('#issue-manual'))$('#issue-manual').onclick=safe(async()=>{
    if(f.dataset.changed||!confirm('Lock the amounts and issue the invoice for manual delivery? No email will be sent.'))return;
    await api(path+'/issue',{version:v.version});await openInvoice(id);toast('Issued · download the final PDF to deliver it.');
  });
  if($('#received-transfer'))form('#received-transfer',async data=>{
    const amount=Math.round(Number(data.amount)*100);
    if(amount!==v.total)return toast('Enter the full invoice amount of '+invoiceCAD(v.total)+' CAD. Leave partial payments unpaid.');
    if(!confirm('Record '+invoiceCAD(amount)+' CAD received for '+invoiceNo(v.serial)+'?'))return;
    await api(path+'/paid',{version:v.version,deposit_confirmed:true,amount_cents:amount,reference:data.reference});
    await openInvoice(id);toast('Payment recorded. Paid PDF available.');
  });
  const entries=()=>[...lines.children].map(row=>Object.fromEntries([...row.querySelectorAll('input')].map(el=>[el.name,el.value])));
  const scaled=s=>BigInt(Math.round(Math.min(999999,Math.max(0,Number(s)||0))*100));
  function calculate(){
    const total=entries().reduce((sum,x)=>sum+(scaled(x.quantity)*scaled(x.price)+50n)/100n,0n);
    const tax=(total*scaled(f.elements.tax_rate.value)+5000n)/10000n;
    f.querySelector('.inv-total').textContent='Subtotal '+invoiceCAD(Number(total))+'  ·  Tax '+invoiceCAD(Number(tax))+'  ·  Total '+invoiceCAD(Number(total+tax))+' CAD';
  }
  function dirty(){
    f.dataset.changed='1';delivery.hidden=true;calculate();
    $('#inv-notice').textContent='Save the draft to review and email it.';
  }
  function add(x){
    if(lines.children.length>=40)return toast('Maximum 40 lines');
    const row=document.createElement('div');row.className='inv-line';
    row.innerHTML=`<label>Description<input name="description" required maxlength="180" value="${esc(x.description)}"></label>
      <label>Quantity<input name="quantity" type="number" step=".01" min=".01" max="9999" value="${esc(x.quantity)}" required></label>
      <label>Unit price ($)<input name="price" type="number" step=".01" min="0" max="999999" value="${esc(x.price)}" required></label>
      ${editable?'<button type="button" class="secondary">Remove</button>':''}`;
    if(editable)row.querySelector('button').onclick=()=>{
      if(lines.children.length===1)return toast('Keep at least one line');row.remove();dirty();
    };
    lines.append(row);
  }
  (b?.lines||[{description:job.title,quantity:1,price:''}]).forEach(add);calculate();
  if(editable){
    $('#inv-add').onclick=()=>{add({description:'',quantity:1,price:''});dirty()};
    f.oninput=dirty;
    form('#invoice-edit',async data=>{
      const body={etransfer_agreed:transfer.checked,etransfer_email:transfer.checked?deposit.value.trim():'',issued:data.issued,due:data.due,contact:data.contact,notes:data.notes,tax_rate:data.tax_rate,tax_label:data.tax_label,lines:entries(),version:v?.version||0};
      f.querySelector('fieldset').disabled=true;
      try{await api(path,body);delete f.dataset.changed;if(seq===invoiceSeq&&view==='Invoice'){await openInvoice(id);$('#inv-delivery')?.scrollIntoView();toast('Draft saved')}}
      finally{f.querySelector('fieldset').disabled=false}
    });
  }
  const send=$('#invoice-email');
  if(send&&email_ready&&v)form('#invoice-email',async data=>{
    if(!v||!email_ready||f.dataset.changed||!confirm('Email '+invoiceNo(v.serial)+' for '+invoiceCAD(v.total)+' CAD to '+data.recipient+'?'))return;
    const notice=$('#inv-notice');notice.textContent='Submitting email…';f.querySelector('fieldset').disabled=true;
    if($('#inv-paid'))$('#inv-paid').disabled=true;
    try{
      await api(path+'/send',{version:v.version,recipient:data.recipient});
      if(seq===invoiceSeq&&view==='Invoice'){await openInvoice(id);toast('Email accepted by the provider')}
    }catch(e){
      if(seq===invoiceSeq&&view==='Invoice'){await openInvoice(id);$('#inv-notice').textContent=e.message;$('#inv-notice').scrollIntoView()}
    }
  });
  if($('#inv-paid'))$('#inv-paid').onclick=safe(async()=>{
    if(!confirm('Confirm full payment received? This records payment and does not charge the customer.'))return;
    await api(path+'/paid',{version:v.version});await openInvoice(id);
  });
}
document.addEventListener('click',e=>{
  if(e.target.closest('#back-inv,#nav button,#logout,.app-brand')&&document.querySelector('#invoice-edit[data-changed]')&&!confirm('Discard unsaved invoice edits?')){
    e.preventDefault();e.stopImmediatePropagation();
  }
},true);
