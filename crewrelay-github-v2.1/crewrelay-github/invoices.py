"""Office-only CAD invoices. Customer payments are recorded manually."""
import json, re, time
from datetime import date
from decimal import Decimal, ROUND_HALF_UP
from io import BytesIO
from xml.sax.saxutils import escape
from fastapi import Request, Response
from pydantic import BaseModel, Field, ConfigDict
from app import app,db,user,fail,rows
import email_delivery

with db() as c:
    c.executescript("""
    CREATE TABLE IF NOT EXISTS invoices(
      id INTEGER PRIMARY KEY, company INTEGER NOT NULL REFERENCES companies(id),
      job INTEGER UNIQUE NOT NULL REFERENCES jobs(id), serial INTEGER NOT NULL,
      version INTEGER NOT NULL DEFAULT 1, body TEXT NOT NULL, total INTEGER NOT NULL,
      status TEXT NOT NULL DEFAULT 'Draft', recipient TEXT, sent_at TEXT,
      sending INTEGER NOT NULL DEFAULT 0, paid_at TEXT, updated_by INTEGER,
      UNIQUE(company,serial));
    """)

class Line(BaseModel):
    model_config=ConfigDict(str_strip_whitespace=True)
    description:str=Field(min_length=1,max_length=180)
    quantity:Decimal=Field(gt=0,le=9999,max_digits=6,decimal_places=2)
    price:Decimal=Field(ge=0,le=999999,max_digits=8,decimal_places=2)

class Revision(BaseModel):
    version:int=Field(ge=0)

class Draft(Revision):
    etransfer_agreed:bool=False
    etransfer_email:str=Field(default='',max_length=254)
    issued:date
    due:date
    contact:str=Field(min_length=1,max_length=400)
    tax_label:str=Field(default='Tax',max_length=40)
    tax_rate:Decimal=Field(ge=0,le=100,decimal_places=2)
    notes:str=Field(default='',max_length=1200)
    lines:list[Line]=Field(min_length=1,max_length=40)

class Delivery(Revision):
    recipient:str=Field(max_length=254)

def source(c,u,i):
    row=c.execute("""SELECT j.id,j.title,j.status,j.customer,k.name customer_name,k.email,
      k.address,co.name company_name FROM jobs j JOIN companies co ON co.id=j.company
      JOIN customers k ON k.id=j.customer AND k.company=j.company
      WHERE j.id=? AND j.company=?""",(i,u['company'])).fetchone()
    if not row:fail(404,'Job not found')
    return dict(row)

def lookup(c,u,i,version=None):
    row=c.execute('SELECT * FROM invoices WHERE company=? AND job=?',(u['company'],i)).fetchone()
    if version is not None:
        if version!=(row['version'] if row else 0):fail(409,'Invoice changed. Reopen it before continuing.')
        if row and row['sending']:fail(409,'Check the status of the previous email before continuing')
    if not row:return None
    return dict(dict(row),body=json.loads(row['body']))

def number(n):return f'INV-{n:05d}'

def amounts(d):
    if d.due<d.issued:fail(400,'Due date must follow or equal the invoice date')
    if not d.contact.strip():fail(400,'Enter business contact details')
    result=d.model_dump(mode='json')
    dest=d.etransfer_email.strip()
    if d.etransfer_agreed:
        if not re.fullmatch(r"[a-zA-Z0-9_+.'%-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,63}",dest):fail(400,'Enter the business e-Transfer receiving email')
        result['etransfer_email']=dest
    elif dest:fail(400,'Confirm the agreed payment method first')
    for line,x in zip(result['lines'],d.lines):
        line['amount']=int((x.quantity*x.price*100).quantize(Decimal(1),rounding=ROUND_HALF_UP))
    result['subtotal']=sum(x['amount'] for x in result['lines'])
    if not result['subtotal']:fail(400,'Add a positive charge')
    result['tax']=int((d.tax_rate*result['subtotal']/100).quantize(Decimal(1),rounding=ROUND_HALF_UP))
    return result

@app.get('/api/invoices')
def invoice_list(r:Request):
    with db() as c:
        u=user(r,c,True)
        return rows(c,"""SELECT j.id,j.title,j.status job_status,k.name customer_name,j.customer,v.serial,
         v.total,COALESCE(v.status,'Not invoiced') status,v.sent_at,v.recipient,v.paid_at
         FROM jobs j JOIN customers k ON k.id=j.customer AND k.company=j.company
         LEFT JOIN invoices v ON v.job=j.id AND v.company=j.company
         WHERE j.company=? ORDER BY j.id DESC""",(u['company'],))

@app.get('/api/invoices/{i}')
def invoice_view(i:int,r:Request):
    with db() as c:
        u=user(r,c,True)
        info=source(c,u,i)
        prior=c.execute('SELECT body FROM invoices WHERE company=? ORDER BY id DESC LIMIT 1',(u['company'],)).fetchone()
        return dict(job=info,invoice=lookup(c,u,i),contact=json.loads(prior[0])['contact'] if prior else '',
                    email_ready=email_delivery.email_ready())

@app.post('/api/invoices/{i}')
def save_invoice(i:int,v:Draft,r:Request):
    with db() as c:
        u=user(r,c,True)
        info=source(c,u,i)
        old=lookup(c,u,i,v.version)
        if old and old['status']!='Draft':fail(409,'Invoice is locked')
        body=amounts(v)
        for key in ('company_name','customer_name','address','title'):body[key]=info[key]
        total=body['subtotal']+body['tax']
        if old:
            c.execute('UPDATE invoices SET body=?,total=?,version=version+1,updated_by=? WHERE id=?',
                      (json.dumps(body),total,u['id'],old['id']))
        else:
            n=c.execute('SELECT COALESCE(MAX(serial),0)+1 FROM invoices WHERE company=?',(u['company'],)).fetchone()[0]
            c.execute('INSERT INTO invoices(company,job,serial,body,total,updated_by) VALUES(?,?,?,?,?,?)',
                      (u['company'],i,n,json.dumps(body),total,u['id']))
        return lookup(c,u,i)

def cad(n):return f'${n//100:,}.{n%100:02d}'

def instructions(v):
    if not v['body'].get('etransfer_agreed') or v['paid_at']:return ''
    return f"Interac e-Transfer agreed. Send {cad(v['total'])} CAD to {v['body']['etransfer_email']}. Include {number(v['serial'])} in the message. Verify the recipient before sending."

def render(v):
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle
    from reportlab.lib.styles import ParagraphStyle
    from reportlab.lib.pagesizes import letter
    buf=BytesIO()
    doc=SimpleDocTemplate(buf,pagesize=letter,leftMargin=42,rightMargin=42,topMargin=42,bottomMargin=54)
    b=v['body']
    def p(s,size=10,bold=False,color='#142d48',align=0):
        clean=re.sub(r'[\x00-\x08\x0b-\x1f]','',str(s))
        return Paragraph(escape(clean).replace('\n','<br/>'),ParagraphStyle('txt',fontName='Helvetica-Bold' if bold else 'Helvetica',fontSize=size,leading=size+4,textColor=color,alignment=align))
    title=number(v['serial'])
    state='DRAFT' if v['status']=='Draft' else 'PAID' if v['paid_at'] else 'INVOICE'
    story=[p(state+'    '+title,21,True,'#1e54aa'),Spacer(1,12),p(b['company_name'],15,True),p(b['contact']),
           Spacer(1,14),p('BILL TO',9,True,'#1e54aa'),p(b['customer_name'],12,True),p(b['address']),
           Spacer(1,12),p(f"Invoice date   {b['issued']}      •      Due   {b['due']}",11,True),
           p(f"Job #{v['job']}   ·   {b['title']}"),Spacer(1,14)]
    data=[[p(x,9,True,'#ffffff',2 if n else 0) for n,x in enumerate(['Description','Qty','Rate (CAD)','Amount (CAD)'])]]
    for line in b['lines']:
        data.append([p(line['description']),p(line['quantity'],10,False,align=2),
                     p(cad(int(Decimal(line['price'])*100)),10,False,align=2),p(cad(line['amount']),10,False,align=2)])
    t=Table(data,colWidths=[248,60,95,125],repeatRows=1)
    t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),'#163957'),('ROWBACKGROUNDS',(0,1),(-1,-1),['#eef4fb','#ffffff']),
                           ('VALIGN',(0,0),(-1,-1),'TOP'),('TOPPADDING',(0,0),(-1,-1),7),('BOTTOMPADDING',(0,0),(-1,-1),7)]))
    story.extend([t,Spacer(1,12),p('Subtotal     '+cad(b['subtotal']),align=2),
                  p(f"{b['tax_label']} ({b['tax_rate']}%)     "+cad(b['tax']),align=2),
                  p('Total CAD     '+cad(v['total']),14,True,align=2)])
    if v['paid_at']:story.append(p('Paid in full · '+v['paid_at']+' UTC',11,True,align=2))
    if instructions(v):story.extend([Spacer(1,12),p('Payment by Interac e-Transfer',11,True),p(instructions(v))])
    if v['paid_at'] and b.get('etransfer_agreed'):story.append(p('Received by Interac e-Transfer',10,True,align=2))
    if b['notes']:story.extend([Spacer(1,15),p('Payment instructions and notes',11,True),p(b['notes'])])
    def footer(canvas,doc):
        canvas.setFont('Helvetica',9);canvas.drawString(42,26,state+'   '+title)
        canvas.drawRightString(570,26,'Page '+str(doc.page))
    doc.build(story,onFirstPage=footer,onLaterPages=footer)
    return buf.getvalue()

@app.get('/api/invoices/{i}/pdf')
def invoice_pdf(i:int,r:Request):
    with db() as c:
        u=user(r,c,True);source(c,u,i);v=lookup(c,u,i)
        if not v:fail(404,'Save a draft first')
    return Response(render(v),media_type='application/pdf',headers={'Content-Disposition':f'attachment; filename="{number(v["serial"])}.pdf"','Cache-Control':'no-store'})

@app.post('/api/invoices/{i}/send')
def send_invoice(i:int,d:Delivery,r:Request):
    email=d.recipient.strip()
    if not re.fullmatch(r"[a-zA-Z0-9_+.'%-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,63}",email):fail(400,'Enter one customer email')
    with db() as c:
        u=user(r,c,True);source(c,u,i);v=lookup(c,u,i,d.version)
        if not v or v['status'] not in ('Draft','Issued','Sent'):fail(409,'Save an unpaid invoice first')
        if not email_delivery.email_ready():fail(503,'Configure email delivery first')
        pdf=render(dict(v,status='Sent'))
        c.execute('UPDATE invoices SET sending=?,version=version+1 WHERE id=?',(int(time.time()),v['id']))
    ident=number(v['serial'])
    company=' '.join(v['body']['company_name'].split())
    message=f"Hello {v['body']['customer_name']},\n\nYour invoice {ident} from {company} is attached. The total is {cad(v['total'])} CAD, due {v['body']['due']}.\n\n{v['body']['contact']}"
    if instructions(v):message+='\n\n'+instructions(v)
    try:
        email_delivery.send(email,f'{company} | Invoice {ident}',message,pdf=pdf,filename=ident+'.pdf')
    except Exception:
        with db() as c:c.execute('UPDATE invoices SET sending=0,version=version+1 WHERE id=? AND version=?',(v['id'],v['version']+1))
        fail(502,'Delivery could not be confirmed. Check provider logs before resending.')
    with db() as c:
        c.execute("UPDATE invoices SET recipient=?,status='Sent',sent_at=CURRENT_TIMESTAMP,sending=0,updated_by=?,version=version+1 WHERE id=? AND version=?",(email,u['id'],v['id'],v['version']+1))
    return {'ok':True}

@app.post('/api/invoices/{i}/issue')
def issue(i:int,d:Revision,r:Request):
    with db() as c:
        u=user(r,c,True);source(c,u,i);v=lookup(c,u,i,d.version)
        if not v or v['status']!='Draft':fail(409,'Save a draft first')
        c.execute("UPDATE invoices SET status='Issued',version=version+1,updated_by=? WHERE id=?",(u['id'],v['id']))
    return {'ok':True}

class Payment(Revision):
    deposit_confirmed:bool=False
    reference:str=Field(default='',max_length=80)
    amount_cents:int|None=None

@app.post('/api/invoices/{i}/paid')
def paid(i:int,d:Payment,r:Request):
    with db() as c:
        u=user(r,c,True);source(c,u,i);v=lookup(c,u,i,d.version)
        if not v or v['status'] not in ('Issued','Sent'):fail(409,'Issue or email the invoice before recording payment')
        b=v['body']
        if b.get('etransfer_agreed'):
            if not d.deposit_confirmed or d.amount_cents!=v['total']:fail(400,'Verify the full deposit in the receiving bank account first')
            b['payment_reference']=d.reference.strip()
            b['payment_method']='Interac e-Transfer'
        c.execute("UPDATE invoices SET body=?,status='Paid',paid_at=CURRENT_TIMESTAMP,version=version+1,updated_by=? WHERE id=?",(json.dumps(b),u['id'],v['id']))
    return {'ok':True}


@app.post('/api/invoices/{i}/unlock')
def unlock(i:int,d:Revision,r:Request):
    # If the server restarted between provider submission and recording the
    # result, require an explicit office review rather than automatically retrying.
    with db() as c:
        u=user(r,c,True);source(c,u,i);v=lookup(c,u,i)
        if not v or v['version']!=d.version or not v['sending'] or v['sending']>time.time()-180:
            fail(409,'Wait at least three minutes and verify the provider logs before clearing an interrupted attempt')
        c.execute('UPDATE invoices SET sending=0,version=version+1,updated_by=? WHERE id=?',(u['id'],v['id']))
    return {'ok':True}
