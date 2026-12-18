from app import app,db,user,job,mutable,audit,rows,checktech,fail
from fastapi import Request
from fastapi.responses import Response
from pydantic import BaseModel,Field
from datetime import datetime
from io import BytesIO
with db() as c:
 c.executescript('''CREATE TABLE IF NOT EXISTS helpers(job INTEGER,uid INTEGER,PRIMARY KEY(job,uid));
 CREATE TABLE IF NOT EXISTS field_records(id INTEGER PRIMARY KEY,job INTEGER,uid INTEGER,kind TEXT,body TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);
 CREATE TABLE IF NOT EXISTS announcements(id INTEGER PRIMARY KEY,company INTEGER,uid INTEGER,body TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);
 CREATE TABLE IF NOT EXISTS labor(id INTEGER PRIMARY KEY,job INTEGER,uid INTEGER,arrival TEXT DEFAULT CURRENT_TIMESTAMP,departure TEXT);
 CREATE UNIQUE INDEX IF NOT EXISTS one_open_labor ON labor(uid) WHERE departure IS NULL;
 CREATE TABLE IF NOT EXISTS parts(id INTEGER PRIMARY KEY,job INTEGER,name TEXT,quantity REAL,used REAL DEFAULT 0);
 CREATE TABLE IF NOT EXISTS asset_history(id INTEGER PRIMARY KEY,job INTEGER,serial TEXT,event TEXT,warranty TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);''')
class Helpers(BaseModel):
 ids:list[int]=Field(max_length=30)
class Record(BaseModel):
 kind:str; body:str=Field(min_length=1,max_length=12000)
class Part(BaseModel):
 name:str=Field(min_length=1,max_length=200); quantity:float=Field(gt=0,le=100000)
class Used(BaseModel):
 used:float=Field(ge=0,le=100000)
class Asset(BaseModel):
 serial:str=Field(min_length=1,max_length=120); event:str=Field(min_length=1,max_length=3000); warranty:str=Field(max_length=300)
class Message(BaseModel):
 body:str=Field(min_length=1,max_length=3000)
@app.get('/api/ops/{i}')
def ops(i:int,r:Request):
 with db() as c:
  u=user(r,c); j=job(c,u,i); own=u['role']=='office' or j['tech']==u['id'] or c.execute('SELECT 1 FROM helpers WHERE job=? AND uid=?',(i,u['id'])).fetchone()
  result={'helpers':rows(c,'SELECT users.id,users.name FROM helpers JOIN users ON uid=users.id WHERE job=?',(i,)), 'timeline':rows(c,'SELECT action,created,users.name FROM activity JOIN users ON uid=users.id WHERE job=? AND activity.company=? ORDER BY activity.id DESC',(i,u['company']))}
  if own:
   result.update(records=rows(c,'SELECT field_records.*,users.name FROM field_records JOIN users ON uid=users.id WHERE job=? ORDER BY id DESC'.replace('ORDER BY id','ORDER BY field_records.id'),(i,)),parts=rows(c,'SELECT * FROM parts WHERE job=?',(i,)),labor=rows(c,'SELECT labor.*,users.name FROM labor JOIN users ON uid=users.id WHERE job=?',(i,)),history=rows(c,'SELECT asset_history.* FROM asset_history JOIN jobs ON jobs.id=asset_history.job WHERE jobs.company=? AND jobs.customer=? ORDER BY asset_history.id DESC',(u['company'],j['customer'])))
  return result
@app.post('/api/ops/{i}/helpers')
def helpers(i:int,v:Helpers,r:Request):
 with db() as c:
  u=user(r,c,True); j=job(c,u,i); mutable(j)
  for t in set(v.ids):
   checktech(c,u,t)
   if t==j['tech']: fail(400,'Lead cannot also be helper')
  if any(x['uid'] not in v.ids and x['uid']!=j['tech'] for x in rows(c,'SELECT uid FROM labor WHERE job=? AND departure IS NULL',(i,))): fail(409,'Crew must clock out before removal')
  c.execute('DELETE FROM helpers WHERE job=?',(i,)); c.executemany('INSERT INTO helpers VALUES(?,?)',[(i,t) for t in set(v.ids)]); audit(c,u,i,'Crew updated')
 return {'ok':True}
@app.post('/api/ops/{i}/record')
def record(i:int,v:Record,r:Request):
 if v.kind not in ('commissioning','comment'): fail(400,'Invalid record')
 with db() as c:
  u=user(r,c); mutable(job(c,u,i,True)); c.execute('INSERT INTO field_records(job,uid,kind,body) VALUES(?,?,?,?)',(i,u['id'],v.kind,v.body)); audit(c,u,i,v.kind+' added')
 return {'ok':True}
@app.post('/api/ops/{i}/parts')
def part(i:int,v:Part,r:Request):
 with db() as c:
  u=user(r,c); mutable(job(c,u,i,True)); c.execute('INSERT INTO parts(job,name,quantity) VALUES(?,?,?)',(i,v.name,v.quantity)); audit(c,u,i,'Material added')
 return {'ok':True}
@app.post('/api/ops/{i}/parts/{p}')
def used(i:int,p:int,v:Used,r:Request):
 with db() as c:
  u=user(r,c); mutable(job(c,u,i,True)); a=c.execute('SELECT * FROM parts WHERE id=? AND job=?',(p,i)).fetchone()
  if not a or v.used>a['quantity']: fail(400,'Invalid quantity')
  c.execute('UPDATE parts SET used=? WHERE id=?',(v.used,p)); audit(c,u,i,'Material usage updated')
 return {'ok':True}
@app.post('/api/ops/{i}/asset')
def asset(i:int,v:Asset,r:Request):
 with db() as c:
  u=user(r,c); mutable(job(c,u,i,True)); c.execute('INSERT INTO asset_history(job,serial,event,warranty) VALUES(?,?,?,?)',(i,v.serial,v.event,v.warranty)); audit(c,u,i,'Equipment history added')
 return {'ok':True}
@app.post('/api/ops/{i}/clock/{action}')
def clock(i:int,action:str,r:Request):
 with db() as c:
  u=user(r,c); mutable(job(c,u,i,True)); a=c.execute('SELECT * FROM labor WHERE uid=? AND departure IS NULL',(u['id'],)).fetchone()
  if action=='in' and not a: c.execute('INSERT INTO labor(job,uid) VALUES(?,?)',(i,u['id']))
  elif action=='out' and a and a['job']==i: c.execute('UPDATE labor SET departure=CURRENT_TIMESTAMP WHERE id=?',(a['id'],))
  else: fail(409,'Invalid clock action')
  audit(c,u,i,'Clock '+action)
 return {'ok':True}
@app.get('/api/announcements')
def announcements(r:Request):
 with db() as c:
  u=user(r,c); return rows(c,'SELECT announcements.*,users.name FROM announcements JOIN users ON uid=users.id WHERE announcements.company=? ORDER BY announcements.id DESC LIMIT 100',(u['company'],))
@app.post('/api/announcements')
def announce(v:Message,r:Request):
 with db() as c:
  u=user(r,c,True); c.execute('INSERT INTO announcements(company,uid,body) VALUES(?,?,?)',(u['company'],u['id'],v.body))
 return {'ok':True}
@app.get('/api/search')
def search(q:str,r:Request):
 with db() as c:
  u=user(r,c); term='%'+q[:120]+'%'; return rows(c,"""SELECT DISTINCT j.id,j.title,j.status FROM jobs j JOIN customers c ON c.id=j.customer LEFT JOIN equipment e ON e.job=j.id LEFT JOIN asset_history a ON a.job=j.id WHERE j.company=? AND (j.title LIKE ? OR CAST(j.id AS TEXT)=? OR ((?='office' OR j.tech=? OR EXISTS(SELECT 1 FROM helpers h WHERE h.job=j.id AND h.uid=?)) AND (c.name LIKE ? OR c.address LIKE ? OR e.serial LIKE ? OR a.serial LIKE ?))) LIMIT 100""",(u['company'],term,q,u['role'],u['id'],u['id'],term,term,term,term))
@app.get('/api/ops/{i}/report')
def report(i:int,r:Request):
 from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,Image as PDFImage
 from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
 from reportlab.lib import colors
 from reportlab.lib.enums import TA_RIGHT
 from reportlab.lib.units import inch
 from xml.sax.saxutils import escape
 from app import DATA
 import base64
 from PIL import Image
 with db() as c:
  u=user(r,c); j=dict(job(c,u,i,True))
  if j['status'] not in ('Completed','Closed'): fail(409,'Complete job first')
  customer=dict(c.execute('SELECT * FROM customers WHERE id=?',(j['customer'],)).fetchone())
  company=c.execute('SELECT name FROM companies WHERE id=?',(u['company'],)).fetchone()[0]
  lead=c.execute('SELECT name FROM users WHERE id=? AND company=?',(j['tech'],u['company'])).fetchone()
  helpers=rows(c,'SELECT users.name FROM helpers JOIN users ON uid=users.id WHERE job=?',(i,))
  equipment=rows(c,'SELECT * FROM equipment WHERE job=?',(i,))
  tasks=rows(c,'SELECT * FROM tasks WHERE job=?',(i,))
  readings=rows(c,"SELECT body,created FROM field_records WHERE job=? AND kind='commissioning' ORDER BY id",(i,))
  parts=rows(c,'SELECT * FROM parts WHERE job=?',(i,))
  history=rows(c,'SELECT * FROM asset_history WHERE job=?',(i,))
  labour=rows(c,'SELECT labor.*,users.name FROM labor JOIN users ON uid=users.id WHERE job=?',(i,))
  attachments=rows(c,'SELECT name,path,mime FROM attachments WHERE job=? AND office_note IS NULL ORDER BY id',(i,))
 styles=getSampleStyleSheet(); navy=colors.HexColor('#13293c'); blue=colors.HexColor('#1a5fe8')
 styles.add(ParagraphStyle(name='CrewTitle',fontName='Helvetica-Bold',fontSize=22,leading=26,textColor=navy,spaceAfter=10))
 styles.add(ParagraphStyle(name='CrewHeading',fontName='Helvetica-Bold',fontSize=12,leading=15,textColor=blue,spaceBefore=14,spaceAfter=6))
 styles.add(ParagraphStyle(name='CrewBody',fontName='Helvetica',fontSize=9.5,leading=13,textColor=navy,spaceAfter=5,wordWrap='CJK'))
 def para(text,style='CrewBody'):return Paragraph(escape(str(text or '—')).replace('\n','<br/>'),styles[style])
 story=[para(company,'CrewTitle'),para('CREWRELAY  •  CUSTOMER WORK ORDER','CrewHeading'),para(f'JOB-{i}  |  {j["status"]}  |  {j["type"]}'),para(j['title'],'Heading1')]
 def section(title,values):
  story.append(para(title,'CrewHeading'))
  story.extend([para(v) for v in values] or [para('No records.')])
 def table(title,headers,data,widths):
  story.append(para(title,'CrewHeading'))
  if not data:story.append(para('No records.'));return
  t=Table([[para(x) for x in headers]]+[[para(x) for x in row] for row in data],colWidths=widths,repeatRows=1,hAlign='LEFT')
  t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e4eeff')),('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),5),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#f4f7fa')]),('LINEBELOW',(0,0),(-1,0),0.5,colors.HexColor('#b7c8d9'))]))
  story.append(t)
 section('Customer and appointment',[customer['name'],customer['address'],f'Appointment: {j["scheduled"] or "Not scheduled"}',f'Lead: {lead["name"] if lead else "Not assigned"} | Helpers: '+(', '.join(x['name'] for x in helpers) or 'None')])
 section('Work instructions and notes',[j['instructions'] or 'No instructions',j['notes'] or 'No notes'])
 table('Equipment',['Manufacturer','Model','Serial'],[[e['manufacturer'],e['model'],e['serial']] for e in equipment],[170,170,170])
 section('Checklist',[('Complete — ' if t['done'] else 'Pending — ')+t['label'] for t in tasks])
 section('Commissioning readings',[x['created']+' UTC: '+x['body'] for x in readings])
 table('Materials',['Part','Required','Used'],[[x['name'],x['quantity'],x['used']] for x in parts],[330,90,90])
 section('Equipment history',[f'{x["serial"]}: {x["event"]} | Warranty: {x["warranty"]}' for x in history])
 table('Labour records',['Technician','Arrival (UTC)','Departure (UTC)'],[[x['name'],x['arrival'],x['departure'] or 'Open'] for x in labour],[170,170,170])
 section('Customer acknowledgment',[f'Signed by {j["signer"]} at {j["signed_at"]} UTC'])
 def add_image(source,max_w,max_h):
  try:
   with Image.open(source) as img:
    if img.width*img.height>16_000_000:return False
    img.thumbnail((1200,1200))
    if img.mode=='RGBA':
     background=Image.new('RGB',img.size,'white');background.paste(img,mask=img.getchannel('A'));img=background
    else:img=img.convert('RGB')
    stream=BytesIO();img.save(stream,'JPEG',quality=82);stream.seek(0)
    factor=min(max_w/img.width,max_h/img.height,1)
    story.append(PDFImage(stream,width=img.width*factor,height=img.height*factor,hAlign='LEFT'))
    story.append(Spacer(1,6));return True
  except Exception:return False
 if j['signature']:
  try:add_image(BytesIO(base64.b64decode(j['signature'].split(',',1)[1],validate=True)),240,85)
  except Exception:pass
 section('Attachments',[x['name'] for x in attachments])
 story.append(para('Selected completion photographs','CrewHeading'))
 shown=0
 for f in attachments:
  if shown>=4:break
  if f['mime'].startswith('image/') and add_image(DATA/'files'/f['path'],360,220):
   story.append(para(f['name']));shown+=1
 if shown==0:story.append(para('No photographs included.'))
 story.append(para('Documentation only; recorded readings and acknowledgment are not a regulatory safety certificate.'))
 def page(canvas,doc):
  canvas.setStrokeColor(blue);canvas.setLineWidth(1);canvas.line(48,43,564,43)
  canvas.setFont('Helvetica',8);canvas.setFillColor(navy);canvas.drawString(48,30,f'CrewRelay | JOB-{i}');canvas.drawRightString(564,30,'Page '+str(doc.page))
 b=BytesIO();SimpleDocTemplate(b,pagesize=(612,792),rightMargin=51,leftMargin=51,topMargin=42,bottomMargin=54,title=f'CrewRelay work order {i}',author=company).build(story,onFirstPage=page,onLaterPages=page)
 return Response(b.getvalue(),media_type='application/pdf',headers={'Content-Disposition':f'attachment; filename=work-order-{i}.pdf'})
