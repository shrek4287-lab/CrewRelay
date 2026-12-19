from checklists import CATALOG, DEFAULTS
import os, sqlite3, secrets, hashlib, hmac, time, json, base64, re
from pathlib import Path
from contextlib import contextmanager, closing
from fastapi import FastAPI, Request, HTTPException, UploadFile, File, Form
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
import billing_state
from deployment import validate_settings,bind_database_mode,public_url,secure_cookie
from security import BodyLimitMiddleware
DEPLOYMENT_MODE=validate_settings()
ROOT=Path(__file__).parent; DATA=Path(os.getenv('DATA_DIR',str(ROOT/'data'))); DATA.mkdir(parents=True,exist_ok=True); (DATA/'files').mkdir(exist_ok=True)
app=FastAPI(title='CrewRelay HVAC',docs_url=None,redoc_url=None,openapi_url=None)
app.add_middleware(BodyLimitMiddleware)
@contextmanager
def db():
 c=sqlite3.connect(DATA/'crewrelay.db',timeout=15); c.row_factory=sqlite3.Row; c.execute('PRAGMA foreign_keys=ON'); c.execute('BEGIN IMMEDIATE') if not initializing else None
 try:
  with c: yield c
 finally: c.close()
initializing=True
with db() as c:
 c.executescript('''PRAGMA journal_mode=WAL;
 CREATE TABLE IF NOT EXISTS companies(id INTEGER PRIMARY KEY,name TEXT NOT NULL);
 CREATE TABLE IF NOT EXISTS users(id INTEGER PRIMARY KEY,company INTEGER REFERENCES companies(id),name TEXT,email TEXT UNIQUE,password TEXT,role TEXT CHECK(role IN ('office','tech')));
 CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY,uid INTEGER REFERENCES users(id),expires INTEGER);
 CREATE TABLE IF NOT EXISTS customers(id INTEGER PRIMARY KEY,company INTEGER REFERENCES companies(id),name TEXT,phone TEXT,email TEXT,address TEXT);
 CREATE TABLE IF NOT EXISTS jobs(id INTEGER PRIMARY KEY,company INTEGER REFERENCES companies(id),customer INTEGER REFERENCES customers(id),tech INTEGER REFERENCES users(id),title TEXT,type TEXT,instructions TEXT,scheduled TEXT,status TEXT,notes TEXT DEFAULT '',signature TEXT DEFAULT '',signer TEXT DEFAULT '',signed_at TEXT DEFAULT '',version INTEGER DEFAULT 0);
 CREATE TABLE IF NOT EXISTS tasks(id INTEGER PRIMARY KEY,job INTEGER REFERENCES jobs(id),label TEXT,done INTEGER DEFAULT 0);
 CREATE TABLE IF NOT EXISTS equipment(id INTEGER PRIMARY KEY,job INTEGER REFERENCES jobs(id),manufacturer TEXT,model TEXT,serial TEXT);
 CREATE TABLE IF NOT EXISTS attachments(id INTEGER PRIMARY KEY,job INTEGER REFERENCES jobs(id),name TEXT,path TEXT,mime TEXT);
 CREATE TABLE IF NOT EXISTS activity(id INTEGER PRIMARY KEY,company INTEGER,job INTEGER,uid INTEGER,action TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP);
 CREATE TABLE IF NOT EXISTS attempts(key TEXT PRIMARY KEY,count INTEGER,until INTEGER);''')
with db() as c:
 for name,default in [('checklist_name',''),('reading_fields','[]'),('reading_sections','[]'),('reading_values','{}'),('exceptions','{}'),('correction',''),('plate_id',''),('priority','Normal'),('scheduled_end',''),('materials',''),('access_notes',''),('equipment_plan','')]:
  if name not in {r['name'] for r in c.execute('PRAGMA table_info(jobs)')}:
   c.execute(f"ALTER TABLE jobs ADD COLUMN {name} TEXT NOT NULL DEFAULT '{default}'")
 if 'phase' not in {r['name'] for r in c.execute('PRAGMA table_info(tasks)')}:
  c.execute("ALTER TABLE tasks ADD COLUMN phase TEXT NOT NULL DEFAULT ''")
initializing=False
with db() as c:
 bind_database_mode(c,DEPLOYMENT_MODE)
 cols={r['name'] for r in c.execute('PRAGMA table_info(users)')}
 if 'is_owner' not in cols:
  c.execute('ALTER TABLE users ADD COLUMN is_owner INTEGER NOT NULL DEFAULT 0')
  c.execute("UPDATE users SET is_owner=1 WHERE id IN (SELECT MIN(id) FROM users WHERE role='office' GROUP BY company)")
 if 'disabled' not in cols: c.execute('ALTER TABLE users ADD COLUMN disabled INTEGER NOT NULL DEFAULT 0')
 if 'shared' not in {r['name'] for r in c.execute('PRAGMA table_info(attachments)')}: c.execute('ALTER TABLE attachments ADD COLUMN shared INTEGER NOT NULL DEFAULT 0')
 # Additive migration: preserve all existing files and billing records.
 if 'history_visible' not in {r['name'] for r in c.execute('PRAGMA table_info(attachments)')}:
  c.execute('ALTER TABLE attachments ADD COLUMN history_visible INTEGER NOT NULL DEFAULT 0')
 if 'section_key' not in {r['name'] for r in c.execute('PRAGMA table_info(attachments)')}:
  c.execute("ALTER TABLE attachments ADD COLUMN section_key TEXT NOT NULL DEFAULT ''")
 if 'office_note' not in {r['name'] for r in c.execute('PRAGMA table_info(attachments)')}:
  c.execute("ALTER TABLE attachments ADD COLUMN office_note TEXT")
 if 'created_at' not in {r['name'] for r in c.execute('PRAGMA table_info(attachments)')}:
  c.execute("ALTER TABLE attachments ADD COLUMN created_at TEXT NOT NULL DEFAULT ''")
 c.execute('CREATE TABLE IF NOT EXISTS account_links(token TEXT PRIMARY KEY,uid INTEGER,kind TEXT,expires INTEGER)')
 c.execute('CREATE INDEX IF NOT EXISTS jobs_company_customer ON jobs(company,customer,id)')
 c.execute('CREATE INDEX IF NOT EXISTS jobs_company_schedule ON jobs(company,scheduled)')
 c.execute('CREATE INDEX IF NOT EXISTS attachments_job ON attachments(job)')
 c.execute('CREATE INDEX IF NOT EXISTS tasks_job ON tasks(job)')
 c.execute('CREATE INDEX IF NOT EXISTS activity_job ON activity(job,id)')
 c.execute('CREATE INDEX IF NOT EXISTS activity_company ON activity(company,id)')
 c.execute("CREATE TABLE IF NOT EXISTS job_reviews(job INTEGER,uid INTEGER,decision TEXT,reason TEXT,version INTEGER,signed_copy TEXT,created TEXT DEFAULT CURRENT_TIMESTAMP)")
 c.execute("CREATE TABLE IF NOT EXISTS device_keys(uid INTEGER PRIMARY KEY, secret TEXT NOT NULL)")
 c.execute("CREATE TABLE IF NOT EXISTS sync_receipts(uid INTEGER,job INTEGER,kind TEXT,token TEXT,response TEXT,PRIMARY KEY(uid,job,kind,token))")
 billing_state.init(c)
def fail(code,msg): raise HTTPException(code,msg)
def password(p,s=None):
 s=s or secrets.token_hex(16); return s+':'+hashlib.scrypt(p.encode(),salt=bytes.fromhex(s),n=16384,r=8,p=1).hex()
def verify(p,v): return hmac.compare_digest(password(p,v.split(':')[0]),v)
def tokenhash(t): return hashlib.sha256(t.encode()).hexdigest()
def request_token(r):
 auth=r.headers.get('Authorization','')
 if auth.startswith('Bearer '): return auth[7:]
 return r.cookies.get('crewrelay_session','')
def require_origin(r):
 expected=public_url()
 # Local test and browser origin are permitted only when the URL matches.
 if r.headers.get('origin')!=expected: fail(403,'Request origin not allowed')
def user(r,c,office=False):
 t=request_token(r)
 if not r.headers.get('Authorization','').startswith('Bearer ') and r.method not in ('GET','HEAD','OPTIONS'): require_origin(r)
 u=c.execute('SELECT users.* FROM sessions JOIN users ON uid=users.id WHERE token=? AND expires>? AND users.disabled=0',(tokenhash(t),int(time.time()))).fetchone()
 if not u: fail(401,'Sign in required')
 if office and u['role']!='office': fail(403,'Office only')
 # Billing management, password changes and clock-out remain available in read-only mode.
 if r.method not in ('GET','HEAD','OPTIONS') and not r.url.path.startswith('/api/billing/') and r.url.path!='/api/password' and not r.url.path.endswith('/clock/out') and not (r.url.path.startswith('/api/team/') and r.url.path.endswith('/revoke')):
  if not billing_state.state(c,u['company'])['writable']: fail(402,'Subscription required. Existing records remain available; contact your office to renew.')
 return u
def owner(r,c):
 u=user(r,c,True)
 if not u['is_owner']: fail(403,'Only the company owner can manage team access or billing')
 return u
def job(c,u,i,write=False):
 j=c.execute('SELECT * FROM jobs WHERE id=? AND company=?',(i,u['company'])).fetchone()
 if not j: fail(404,'Job not found')
 if write and u['role']!='office' and j['tech']!=u['id']: fail(403,'Not your assigned job')
 return j
def audit(c,u,i,a): c.execute('INSERT INTO activity(company,job,uid,action) VALUES(?,?,?,?)',(u['company'],i,u['id'],a))
def rows(c,q,args=()): return [dict(x) for x in c.execute(q,args)]
class Login(BaseModel):
 email:str=Field(max_length=254); password:str=Field(min_length=1,max_length=128)
class SignIn(Login):
 technician:bool=False
class Register(Login):
 name:str=Field(min_length=1,max_length=120); company:str=Field(min_length=1,max_length=120)
class Team(Login):
 name:str=Field(min_length=1,max_length=120); role:str='tech'
class Customer(BaseModel):
 name:str=Field(min_length=1,max_length=120); phone:str=''; email:str=''; address:str=Field(min_length=1,max_length=500)
class Job(BaseModel):
 checklist:str|None=Field(default=None,max_length=40)
 customer:int; tech:int|None=None; title:str=Field(min_length=1,max_length=160); type:str; instructions:str=''; scheduled:str=''
 priority:str=Field(default='Normal',pattern='^(Low|Normal|High|Emergency)$')
 scheduled_end:str=Field(default='',max_length=40)
 materials:str=Field(default='',max_length=10000)
 access_notes:str=Field(default='',max_length=5000)
 equipment_plan:str=Field(default='',max_length=5000)
class Dispatch(BaseModel):
 tech:int|None=None; scheduled:str=''
 scheduled_end:str|None=None
 version:int|None=None

def check_slot(c,u,tech,start,finish,skip=0):
 from datetime import datetime,timedelta
 def interval(a,b):
  left=datetime.fromisoformat(a)
  right=datetime.fromisoformat(b) if b else left+timedelta(hours=1)
  if left.tzinfo or right.tzinfo or right<=left:raise ValueError()
  return left,right
 if not start and not finish:return
 try:left,right=interval(start,finish)
 except (ValueError,OverflowError):fail(400,'Choose a start and a later finish in local time')
 if not tech:return
 for x in c.execute("SELECT id,scheduled,scheduled_end FROM jobs WHERE company=? AND tech=? AND id<>? AND scheduled<>'' AND status NOT IN ('Cancelled','Closed','Completed')",(u['company'],tech,skip)):
  try:a,b=interval(x['scheduled'],x['scheduled_end'])
  except (ValueError,OverflowError):continue
  if left<b and right>a:fail(409,f"Overlaps job #{x['id']} ({a:%b %d %H:%M} to {b:%b %d %H:%M}). Choose another time or technician.")

def receipt(c,u,i,kind,key,result=None):
 if not key:return
 args=(u['id'],i,kind,key)
 if result is not None:
  c.execute('INSERT INTO sync_receipts VALUES(?,?,?,?,?)',(*args,json.dumps(result)))
 else:
  row=c.execute('SELECT response FROM sync_receipts WHERE uid=? AND job=? AND kind=? AND token=?',args).fetchone()
  if row:return json.loads(row[0])

@app.get('/api/device-key')
def device_key(r:Request):
 with db() as c:
  u=user(r,c)
  c.execute('INSERT OR IGNORE INTO device_keys VALUES(?,?)',(u['id'],secrets.token_hex(32)))
  return dict(uid=u['id'],company=u['company'],key=c.execute('SELECT secret FROM device_keys WHERE uid=?',(u['id'],)).fetchone()[0])

def reading_sections(j):
 groups=json.loads(j['reading_sections'])
 return groups or [dict(title=f,fields=[f]) for f in json.loads(j['reading_fields'])]

def save_readings(c,u,j,values):
 labels=json.loads(j['reading_fields'])
 if not set(values)<=set(labels) or any(len(x)>240 or '\n' in x or '\r' in x for x in values.values()):
  fail(400,'Invalid checklist reading')
 previous=json.loads(j['reading_values'])
 changed={k:values[k].strip() for k in labels if k in values and values[k].strip()!=previous.get(k,'')}
 if not changed:return
 previous.update(changed)
 c.execute('UPDATE jobs SET reading_values=? WHERE id=?',(json.dumps(previous),j['id']))
 body='\n'.join(k+': '+(v or 'Cleared') for k,v in changed.items())
 c.execute("INSERT INTO field_records(job,uid,kind,body) VALUES(?,?,'commissioning',?)",(j['id'],u['id'],body))
 audit(c,u,j['id'],'Checklist readings updated')
 if 'Model' in changed or 'Serial number' in changed or 'Manufacturer' in changed:
  plate=[previous.get(k,'') for k in ('Manufacturer','Model','Serial number')]
  if any(len(x)>120 for x in plate): fail(400,'Equipment fields must be 120 characters or shorter')
  if j['plate_id']:
   c.execute('UPDATE equipment SET manufacturer=?,model=?,serial=? WHERE job=? AND id=?',(*plate,j['id'],j['plate_id']))
  elif all(plate[1:]):
   exists=c.execute('SELECT id FROM equipment WHERE job=? AND model=? AND serial=?',(j['id'],*plate[1:])).fetchone()
   if not exists:
    key=c.execute('INSERT INTO equipment(job,manufacturer,model,serial) VALUES(?,?,?,?)',(j['id'],*plate)).lastrowid
    c.execute('UPDATE jobs SET plate_id=? WHERE id=?',(str(key),j['id']))

def checklist_keys(j,tasks):
 groups=reading_sections(j)
 paired=len(groups)==len(tasks) and all(g['title']==t['phase'] for g,t in zip(groups,tasks))
 return [str(n) if paired else 'task:'+str(t['id']) for n,t in enumerate(tasks)]

class Work(BaseModel):
 actor:int|None=None
 sync_id:str=Field(default='',max_length=80)
 exceptions:dict[str,str]|None=None
 review:str=Field(default='',max_length=500)
 readings:dict[str,str]=Field(default_factory=dict)
 status:str; notes:str=Field(max_length=20000); done:list[int]; version:int
class Equipment(BaseModel):
 manufacturer:str=Field(max_length=120); model:str=Field(max_length=120); serial:str=Field(max_length=120)
class Signature(BaseModel):
 signer:str=Field(min_length=1,max_length=120); image:str=Field(max_length=500000)
def adduser(c,company,name,email,p,role,is_owner=False):
 if len(p)<12: fail(400,'Password needs 12 characters')
 if role not in ('office','tech'): fail(400,'Invalid role')
 if not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+',email.strip()): fail(400,'Enter a valid email address')
 try: return c.execute('INSERT INTO users(company,name,email,password,role,is_owner) VALUES(?,?,?,?,?,?)',(company,name,email.strip().lower(),password(p),role,int(is_owner))).lastrowid
 except sqlite3.IntegrityError: fail(409,'Email already used')
@app.post('/api/register')
def register(v:Register,r:Request):
 if os.getenv('ALLOW_REGISTRATION','0' if billing_state.mode()=='live' else '1')!='1': fail(403,'Registration disabled')
 with db() as c:
  key='register:'+ (r.client.host if r.client else 'unknown'); now=int(time.time())
  attempt=c.execute('SELECT * FROM attempts WHERE key=?',(key,)).fetchone()
  if attempt and attempt['until']>now and attempt['count']>=15: fail(429,'Too many registrations. Try again later.')
  c.execute('INSERT INTO attempts VALUES(?,1,?) ON CONFLICT(key) DO UPDATE SET count=CASE WHEN until>? THEN count+1 ELSE 1 END,until=CASE WHEN until>? THEN until ELSE excluded.until END',(key,now+3600,now,now))
  co=c.execute('INSERT INTO companies(name) VALUES(?)',(v.company,)).lastrowid; adduser(c,co,v.name,v.email,v.password,'office',True); billing_state.ensure(c,co)
 return {'ok':True}
@app.post('/api/login')
def login(v:SignIn,r:Request):
 key=(r.client.host if r.client else 'unknown'); now=int(time.time()); email=v.email.strip().lower()
 with db() as c:
  a=c.execute('SELECT * FROM attempts WHERE key=?',(key,)).fetchone()
  if a and a['until']>now and a['count']>=20: fail(429,'Try again in 15 minutes')
  c.execute('INSERT INTO attempts VALUES(?,1,?) ON CONFLICT(key) DO UPDATE SET count=CASE WHEN until>? THEN count+1 ELSE 1 END,until=CASE WHEN until>? THEN until ELSE excluded.until END',(key,now+900,now,now))
  u=c.execute('SELECT * FROM users WHERE email=? AND disabled=0',(email,)).fetchone()
  if not u or not verify(v.password,u['password']) or (v.technician and u['role']!='tech'): return JSONResponse({'detail':'Invalid credentials'},401)
  c.execute('DELETE FROM attempts WHERE key=?',(key,)); t=secrets.token_urlsafe(32); c.execute('DELETE FROM sessions WHERE expires<=?',(now,)); c.execute('INSERT INTO sessions VALUES(?,?,?)',(tokenhash(t),u['id'],now+43200))
  if r.headers.get('X-CrewRelay-Session')=='cookie':
   require_origin(r); response=JSONResponse({'ok':True}); response.set_cookie('crewrelay_session',t,max_age=43200,httponly=True,secure=secure_cookie(r),samesite='lax',path='/'); return response
  return {'token':t}
@app.post('/api/logout')
def logout(r:Request):
 if not r.headers.get('Authorization','').startswith('Bearer '): require_origin(r)
 with db() as c: c.execute('DELETE FROM sessions WHERE token=?',(tokenhash(request_token(r)),))
 response=JSONResponse({'ok':True}); response.delete_cookie('crewrelay_session',path='/',httponly=True,secure=secure_cookie(r),samesite='lax'); return response
@app.get('/api/me')
def me(r:Request):
 with db() as c:
  u=user(r,c); result={k:u[k] for k in ('id','name','role','company','is_owner')}; result['company_name']=c.execute('SELECT name FROM companies WHERE id=?',(u['company'],)).fetchone()[0]; result['billing']=billing_state.state(c,u['company']); return result
class PasswordChange(BaseModel):
 current:str=Field(max_length=128); new:str=Field(min_length=12,max_length=128)
@app.post('/api/password')
def change_password(v:PasswordChange,r:Request):
 with db() as c:
  u=user(r,c)
  if not verify(v.current,u['password']): fail(400,'Incorrect current password')
  c.execute('UPDATE users SET password=? WHERE id=?',(password(v.new),u['id']))
  c.execute('DELETE FROM sessions WHERE uid=?',(u['id'],))
  c.execute("DELETE FROM account_links WHERE uid=? AND kind='reset'",(u['id'],))
 return {'ok':True}
@app.get('/api/team')
def team(r:Request):
 with db() as c:
  u=user(r,c); return rows(c,'SELECT id,name,role,is_owner,disabled FROM users WHERE company=?',(u['company'],))
@app.post('/api/team')
def addteam(v:Team,r:Request):
 with db() as c:
  u=owner(r,c); return {'id':adduser(c,u['company'],v.name,v.email,v.password,v.role)}
@app.post('/api/team/{i}/revoke')
def revoke_team(i:int,r:Request):
 with db() as c:
  u=owner(r,c); target=c.execute('SELECT * FROM users WHERE id=? AND company=?',(i,u['company'])).fetchone()
  if not target: fail(404,'Team member not found')
  if target['is_owner']: fail(409,'Cannot revoke the company owner')
  if c.execute('SELECT 1 FROM labor WHERE uid=? AND departure IS NULL',(i,)).fetchone(): fail(409,'Clock out this team member first')
  c.execute('UPDATE users SET disabled=1 WHERE id=?',(i,)); c.execute('DELETE FROM sessions WHERE uid=?',(i,)); c.execute('DELETE FROM account_links WHERE uid=?',(i,))
  return {'ok':True}
@app.get('/api/customers')
def customers(r:Request):
 with db() as c:
  u=user(r,c,True); return rows(c,'SELECT * FROM customers WHERE company=?',(u['company'],))
@app.post('/api/customers')
def customer(v:Customer,r:Request):
 with db() as c:
  u=user(r,c,True); return {'id':c.execute('INSERT INTO customers(company,name,phone,email,address) VALUES(?,?,?,?,?)',(u['company'],v.name,v.phone,v.email,v.address)).lastrowid}
def active_visit(c,u,customer):
 return bool(c.execute("SELECT 1 FROM jobs WHERE company=? AND customer=? AND tech=? AND status NOT IN ('Closed','Completed','Cancelled') LIMIT 1",(u['company'],customer,u['id'])).fetchone())

class HistoryAccess(BaseModel):
 visible:bool

@app.post('/api/attachments/{i}/history')
def history_access(i:int,v:HistoryAccess,r:Request):
 with db() as c:
  u=user(r,c,True)
  a=c.execute("SELECT * FROM attachments WHERE id=? AND mime LIKE 'image/%' AND shared=0",(i,)).fetchone()
  if not a:fail(404,'Photo unavailable')
  j=job(c,u,a['job'])
  if v.visible and j['status'] not in ('Completed','Closed'):fail(409,'Complete the job first')
  c.execute('UPDATE attachments SET history_visible=? WHERE id=?',(int(v.visible),i))
  audit(c,u,j['id'],f"Customer history photo #{i} "+('enabled' if v.visible else 'restricted'))
 return {'ok':True}

@app.get('/api/customers/{i}/files')
def customer_files(i:int,r:Request,before_id:int=0):
 # Office sees the whole customer archive. Assigned technicians retain their
 # existing job/photo permissions; they cannot discover other customers' files.
 with db() as c:
  u=user(r,c); co=u['company']; uid=u['id']; office=u['role']=='office'
  customer=c.execute('SELECT * FROM customers WHERE id=? AND company=?',(i,co)).fetchone()
  if not customer: fail(404,'Customer not found')
  assigned="(j.tech=?)"
  if not office and not c.execute('SELECT 1 FROM jobs j WHERE company=? AND customer=? AND '+assigned,(co,i,uid)).fetchone():
   fail(404,'Customer not found')
  active=not office and active_visit(c,u,i)
  sql='SELECT j.id,j.title,j.type,j.status,j.scheduled,j.checklist_name FROM jobs j WHERE j.company=? AND j.customer=?'
  args=[co,i]
  if not office:
   sql+=' AND ('+assigned+(" OR j.status IN ('Completed','Closed')" if active else '')+" OR EXISTS(SELECT 1 FROM attachments a WHERE a.job=j.id AND a.shared=1 AND a.mime LIKE 'image/%'))"
   args.append(uid)
  if before_id>0: sql+=' AND j.id<?'; args.append(before_id)
  jobs=rows(c,sql+' ORDER BY j.id DESC LIMIT 21',args)
  more=len(jobs)>20; jobs=jobs[:20]
  for j in jobs:
   own=office or bool(c.execute('SELECT 1 FROM jobs j WHERE j.id=? AND '+assigned,(j['id'],uid)).fetchone())
   past=active and j['status'] in ('Completed','Closed')
   j['own']=own
   if own or past:
    j['equipment']=rows(c,'SELECT manufacturer,model,serial FROM equipment WHERE job=?',(j['id'],))
   if own:j['notes']=c.execute('SELECT notes FROM jobs WHERE id=?',(j['id'],)).fetchone()[0]
   files="SELECT id,name,mime,shared,created_at,office_note,section_key,history_visible FROM attachments WHERE job=?"
   if not own:files+=" AND mime LIKE 'image/%' AND (shared=1"+(' OR history_visible=1' if past else '')+')'
   j['files']=rows(c,files+' ORDER BY id DESC',(j['id'],))
   j['photo_count']=sum(a['mime'].startswith('image/') for a in j['files'])
  return {'customer':dict(customer),'jobs':jobs,'next_before_id':jobs[-1]['id'] if more else None}

@app.get('/api/maps/config')
def maps_config(r:Request):
 with db() as c: user(r,c)
 # Browser-visible key, restricted to Maps Embed API and approved HTTP referrers.
 return {'embed_key':os.getenv('MAPS_EMBED_API_KEY','').strip()}

def checktech(c,u,t):
 if t is not None and not c.execute("SELECT 1 FROM users WHERE id=? AND company=? AND role='tech' AND disabled=0",(t,u['company'])).fetchone(): fail(400,'Invalid technician')
@app.get('/api/jobs')
def jobs(r:Request):
 with db() as c:
  u=user(r,c); data=rows(c,'''SELECT j.id,j.title,j.type,j.tech,j.scheduled,j.status,j.priority,j.scheduled_end,j.checklist_name,(SELECT id FROM attachments WHERE job=j.id AND mime LIKE 'image/%' AND (shared=1 OR ?='office' OR j.tech=?) ORDER BY id DESC LIMIT 1) photo_id,EXISTS(SELECT 1 FROM labor WHERE job=j.id AND uid=? AND departure IS NULL) my_open_clock,CASE WHEN ? = 'office' OR j.tech=? THEN customers.name ELSE NULL END customer_name, CASE WHEN ?='office' OR j.tech=? THEN j.customer END customer_id,
 CASE WHEN ?='office' OR j.tech=? THEN customers.address END address,
 CASE WHEN ?='office' OR j.tech=? THEN (SELECT COUNT(*) FROM attachments WHERE job=j.id AND office_note IS NOT NULL) ELSE 0 END office_photos,
 (SELECT COUNT(*) FROM attachments WHERE job=j.id AND mime LIKE 'image/%' AND (shared=1 OR ?='office' OR j.tech=?)) photo_count,users.name technician,COALESCE((SELECT ROUND(100.0*AVG(done)) FROM tasks WHERE job=j.id),0) progress FROM jobs j LEFT JOIN users ON j.tech=users.id LEFT JOIN customers ON j.customer=customers.id WHERE j.company=? ORDER BY j.scheduled,j.id''',(u['role'],u['id'],u['id'])+(u['role'],u['id'])*5+(u['company'],))
  if u['role']=='tech':
   fixes={x['id']:x['correction'] for x in c.execute("SELECT id,correction FROM jobs WHERE company=? AND tech=? AND correction<>''",(u['company'],u['id']))}
   for row in data:
    if row['id'] in fixes: row['correction']=fixes[row['id']]
  if u['role']=='office':
   # Private dispatch fields stay off the shared technician response.
   extra=rows(c,'''SELECT j.id,j.version,j.correction,(SELECT MAX(created) FROM activity WHERE job=j.id AND action='Work updated: Completed') completed_at,EXISTS(SELECT 1 FROM invoices WHERE job=j.id) invoiced,k.phone,a.created updated,a.action latest_action,
     (SELECT MAX(arrival) FROM labor WHERE job=j.id AND uid=j.tech AND departure IS NULL) clock_start
     FROM jobs j JOIN customers k ON k.id=j.customer AND k.company=j.company
     LEFT JOIN activity a ON a.id=(SELECT MAX(id) FROM activity WHERE company=j.company AND job=j.id)
     WHERE j.company=?''',(u['company'],))
   lookup={row['id']:row for row in extra}
   for row in data: row.update(lookup.get(row['id'],{}))
  return data

@app.get('/api/public-checklists')
def public_checklists():
 # Only shipped task definitions. No company or customer records.
 return {key:{'name':spec['name'],'tasks':spec['tasks']} for key,spec in CATALOG.items()}

@app.get('/api/checklists')
def checklist_catalog(r:Request):
 with db() as c: user(r,c,True)
 return CATALOG

@app.post('/api/jobs')
def create(v:Job,r:Request):
 with db() as c:
  u=user(r,c,True); checktech(c,u,v.tech)
  if v.type not in ('Installation','Service','Maintenance','Warranty') or not c.execute('SELECT 1 FROM customers WHERE id=? AND company=?',(v.customer,u['company'])).fetchone(): fail(400,'Invalid job')
  check_slot(c,u,v.tech,v.scheduled,v.scheduled_end)
  i=c.execute('INSERT INTO jobs(company,customer,tech,title,type,instructions,scheduled,status) VALUES(?,?,?,?,?,?,?,?)',(u['company'],v.customer,v.tech,v.title,v.type,v.instructions,v.scheduled,'Assigned' if v.tech else 'Unassigned')).lastrowid
  c.execute('UPDATE jobs SET priority=?,scheduled_end=?,materials=?,access_notes=?,equipment_plan=? WHERE id=?',(v.priority,v.scheduled_end,v.materials,v.access_notes,v.equipment_plan,i))
  key=DEFAULTS[v.type] if v.checklist is None else v.checklist
  spec=CATALOG.get(key)
  if not spec or spec['kind']!=v.type: fail(400,'Choose a checklist that matches the job type')
  c.execute('UPDATE jobs SET checklist_name=?,reading_fields=?,reading_sections=? WHERE id=?',(spec['name'],json.dumps(spec['fields']),json.dumps(spec.get('sections',[])),i))
  c.executemany('INSERT INTO tasks(job,phase,label) VALUES(?,?,?)',[(i,x['phase'],x['label']) for x in spec['tasks']])
  audit(c,u,i,'Created'); return {'id':i}
@app.get('/api/jobs/{i}')
def detail(i:int,r:Request):
 with db() as c:
  u=user(r,c); j=job(c,u,i); d=dict(j); own=u['role']=='office' or j['tech']==u['id']; d['editable']=own
  d['revision']=c.execute('SELECT COALESCE(MAX(id),0) FROM activity WHERE company=? AND job=?',(u['company'],i)).fetchone()[0]
  if u['role']=='office':
   invoice=c.execute('SELECT serial,status FROM invoices WHERE job=? AND company=?',(i,u['company'])).fetchone()
   d['invoice_summary']=dict(invoice) if invoice else None
  if u['role']=='office':d['reviews']=rows(c,'SELECT decision,reason,created,users.name FROM job_reviews JOIN users ON users.id=uid WHERE job=? ORDER BY job_reviews.rowid DESC',(i,))
  if own: d['customer_info']=dict(c.execute('SELECT * FROM customers WHERE id=?',(j['customer'],)).fetchone())
  else:
   for k in ('customer','instructions','notes','signature','signer','signed_at','materials','access_notes','equipment_plan'): d.pop(k,None)
  d['exceptions']=json.loads(j['exceptions']) if own else {}
  if not own:d.pop('correction',None)
  d['reading_sections']=reading_sections(j) if own else []
  d['reading_values']=json.loads(j['reading_values']) if own else {}
  d['reading_fields']=json.loads(d['reading_fields'])
  d['tasks']=rows(c,'SELECT * FROM tasks WHERE job=? ORDER BY id',(i,))
  for task,key in zip(d['tasks'],checklist_keys(j,d['tasks'])):
   task['skipped']=key in d['exceptions']
   if task['skipped']:task['done']=1
  d['equipment']=rows(c,'SELECT * FROM equipment WHERE job=?',(i,)) if own else []; d['attachments']=rows(c,'SELECT id,name,mime,shared,created_at,office_note,section_key FROM attachments WHERE job=?'+('' if own else " AND mime LIKE 'image/%' AND shared=1"),(i,)); return d
@app.post('/api/jobs/{i}/dispatch')
def dispatch(i:int,v:Dispatch,r:Request):
 with db() as c:
  u=user(r,c,True); j=job(c,u,i); checktech(c,u,v.tech)
  if j['status'] in ('Completed','Closed','Cancelled'): fail(409,'Job is finalized')
  if j['tech']!=v.tech and j['tech'] is not None and c.execute('SELECT 1 FROM labor WHERE job=? AND uid=? AND departure IS NULL',(i,j['tech'])).fetchone(): fail(409,'Technician must clock out before reassignment')
  status=j['status'] if j['tech']==v.tech and v.tech else ('Assigned' if v.tech else 'Unassigned')
  if v.version is not None and j['version']!=v.version:fail(409,'Assignment changed. Reload before dispatch.')
  end=j['scheduled_end']
  if j['scheduled']!=v.scheduled and end:
   from datetime import datetime
   try: end=(datetime.fromisoformat(v.scheduled)+(datetime.fromisoformat(end)-datetime.fromisoformat(j['scheduled']))).isoformat(timespec='minutes')
   except ValueError: end=''
  if v.scheduled_end is not None:end=v.scheduled_end
  check_slot(c,u,v.tech,v.scheduled,end,i)
  c.execute('UPDATE jobs SET tech=?,scheduled=?,scheduled_end=?,status=?,version=version+1 WHERE id=?',(v.tech,v.scheduled,end,status,i)); audit(c,u,i,'Dispatch updated')
 return {'ok':True}
@app.post('/api/jobs/{i}/work')
def work(i:int,v:Work,r:Request):
 with db() as c:
  u=user(r,c); j=job(c,u,i,True)
  if v.actor is not None and u['id']!=v.actor:fail(403,'Account changed. Sign in again.')
  prior=receipt(c,u,i,'work',v.sync_id)
  if prior:return prior
  if j['version']!=v.version: fail(409,'Job changed; reload')
  transitions={'Assigned':['En route','On site','In progress','On hold'],'En route':['On site','On hold'],'On site':['In progress','On hold'],'In progress':['On hold','Completed'],'On hold':['In progress','En route'],'Completed':['Closed'],'Unassigned':[],'Closed':[],'Cancelled':[]}
  allowed=transitions[j['status']]+[j['status']]
  if u['role']=='office' and j['status'] not in ('Closed','Cancelled'): allowed+=['Cancelled']
  if v.status not in allowed or (v.status=='Closed' and u['role']!='office'): fail(400,'Invalid status transition')
  if j['status'] in ('Completed','Closed','Cancelled'):
   if u['role']!='office' or v.status!='Closed' or j['status']!='Completed': fail(409,'Job is finalized')
   if not v.review.strip():fail(409,'Approve the documentation from the office overview first')
   c.execute("INSERT INTO job_reviews(job,uid,decision,reason,version) VALUES(?,?,'approved',?,?)",(i,u['id'],v.review.strip(),v.version))
   audit(c,u,i,'Office review approved')
   c.execute("UPDATE jobs SET status='Closed',version=version+1 WHERE id=?",(i,)); audit(c,u,i,'Closed'); return {'ok':True}
  tasks=rows(c,'SELECT id,phase FROM tasks WHERE job=? ORDER BY id',(i,)); ids={t['id'] for t in tasks}
  if not set(v.done)<=ids: fail(400,'Invalid checklist')
  if v.status in ('Completed','Cancelled') and c.execute('SELECT 1 FROM labor WHERE job=? AND departure IS NULL',(i,)).fetchone(): fail(409,'Close any open time entries first')
  keys=checklist_keys(j,tasks)
  exceptions=json.loads(j['exceptions']) if v.exceptions is None else v.exceptions
  valid=set(keys)|{str(n) for n in range(len(reading_sections(j)))}
  if any(k not in valid or not reason.strip() or len(reason)>240 for k,reason in exceptions.items()):fail(400,'Invalid checklist exception')
  resolved=set(v.done)|{t['id'] for t,k in zip(tasks,keys) if k in exceptions}
  if v.status=='Completed' and (resolved!=ids or not j['signature']): fail(400,'Checklist and signature required')
  if v.status=='Completed':c.execute("UPDATE jobs SET correction='' WHERE id=?",(i,))
  if v.exceptions is not None:
   c.execute('UPDATE jobs SET exceptions=? WHERE id=?',(json.dumps(v.exceptions),i))
  if v.readings:save_readings(c,u,j,v.readings)
  for t in ids: c.execute('UPDATE tasks SET done=? WHERE id=?',(int(t in resolved),t))
  c.execute('UPDATE jobs SET status=?,notes=?,version=version+1 WHERE id=?',(v.status,v.notes,i)); audit(c,u,i,'Work updated: '+v.status)
  receipt(c,u,i,'work',v.sync_id,{'ok':True})
 return {'ok':True}

class Correction(BaseModel):
 version:int
 reason:str=Field(min_length=3,max_length=500)

@app.post('/api/jobs/{i}/return')
def return_job(i:int,v:Correction,r:Request):
 with db() as c:
  u=user(r,c,True); j=job(c,u,i)
  if j['status']!='Completed' or j['version']!=v.version:fail(409,'Refresh and review this job again')
  if len(v.reason.strip())<3:fail(400,'Describe what needs correcting')
  signed={key:j[key] for key in ('notes','signature','signed_at','signer','reading_values','exceptions')}
  signed['tasks']=rows(c,'SELECT * FROM tasks WHERE job=?',(i,))
  c.execute("INSERT INTO job_reviews(job,uid,decision,reason,version,signed_copy) VALUES(?,?,'returned',?,?,?)",(i,u['id'],v.reason.strip(),v.version,json.dumps(signed)))
  c.execute("UPDATE jobs SET status=?,correction=?,signature=NULL,signer=NULL,signed_at=NULL,version=version+1 WHERE id=?",('On hold' if j['tech'] else 'Unassigned',v.reason.strip(),i))
  audit(c,u,i,'Returned for correction. New signature required.')
 return {'ok':True}
def mutable(j):
 if j['status'] in ('Completed','Closed','Cancelled'): fail(409,'Job is finalized')
@app.post('/api/jobs/{i}/equipment')
def equipment(i:int,v:Equipment,r:Request):
 with db() as c:
  u=user(r,c); mutable(job(c,u,i,True)); c.execute('INSERT INTO equipment(job,manufacturer,model,serial) VALUES(?,?,?,?)',(i,v.manufacturer,v.model,v.serial)); audit(c,u,i,'Equipment added')
 return {'ok':True}
@app.post('/api/jobs/{i}/signature')
def sign(i:int,v:Signature,r:Request):
 try:
  if not v.image.startswith('data:image/png;base64,'): raise ValueError()
  raw=base64.b64decode(v.image.split(',',1)[1],validate=True)
  if not raw.startswith(b'\x89PNG\r\n\x1a\n'): raise ValueError()
 except Exception: fail(400,'Invalid signature image')
 with db() as c:
  u=user(r,c); mutable(job(c,u,i,True)); c.execute('UPDATE jobs SET signature=?,signer=?,signed_at=CURRENT_TIMESTAMP,version=version+1 WHERE id=?',(v.image,v.signer,i)); audit(c,u,i,'Customer acknowledgment signed')
 return {'ok':True}
@app.post('/api/jobs/{i}/attachments')
async def upload(i:int,r:Request,file:UploadFile=File(...),share:bool=Form(False),reference:bool=Form(False),caption:str=Form('',max_length=400),section_key:str=Form('',max_length=6),sync_id:str=Form('',max_length=80),actor:int|None=Form(None)):
 with db() as c: u=user(r,c,reference); mutable(job(c,u,i,True))
 raw=await file.read(10*1024*1024+1)
 if len(raw)>10*1024*1024: fail(413,'10 MB limit')
 mime= 'image/png' if raw.startswith(b'\x89PNG\r\n\x1a\n') else 'image/jpeg' if raw.startswith(b'\xff\xd8\xff') else 'application/pdf' if raw.startswith(b'%PDF-') else None
 if not mime: fail(400,'PNG, JPEG or PDF only')
 if reference or section_key:
  if reference and section_key:fail(400,'Choose only one photo category')
  if share or not mime.startswith('image/'): fail(400,'Checklist and office photos must be private JPEG or PNG images')
  from io import BytesIO
  from PIL import Image
  try:
   with Image.open(BytesIO(raw),formats=['JPEG','PNG']) as img:
    if img.width*img.height>50000000: fail(400,'Use an image under 50 megapixels')
    img.verify()
  except (OSError,ValueError,SyntaxError,Image.DecompressionBombError): fail(400,'Invalid or damaged photo')
 name=Path(file.filename or 'attachment').name[:180]; path=secrets.token_hex(24)
 with db() as c:
  u=user(r,c,reference); j=job(c,u,i,True); mutable(j)
  if actor is not None and u['id']!=actor:fail(403,'Account changed. Sign in again.')
  prior=receipt(c,u,i,'photo',sync_id)
  if prior:return prior
  if section_key:
   groups=reading_sections(j)
   if section_key not in {str(n) for n in range(len(groups))}:fail(400,'Unknown checklist section')
   title=groups[int(section_key)]['title']
   name=(title.replace('/','-')+' - '+name)[:180]
  (DATA/'files'/path).write_bytes(raw); c.execute('INSERT INTO attachments(job,name,path,mime,shared,created_at,office_note,section_key) VALUES(?,?,?,?,?,CURRENT_TIMESTAMP,?,?)',(i,name,path,mime,int(share and mime.startswith('image/')),caption.strip() if reference else None,section_key))
  photo_id=c.execute('SELECT last_insert_rowid()').fetchone()[0]
  receipt(c,u,i,'photo',sync_id,dict(ok=True,id=photo_id,name=name))
  audit(c,u,i,'Office jobsite photo added' if reference else (title+' photo added' if section_key else 'Attachment added'))
 return {'ok':True,'id':photo_id,'name':name}
@app.get('/api/attachments/{i}')
def attachment(i:int,r:Request,preview:bool=False):
 with db() as c:
  u=user(r,c); a=c.execute('SELECT * FROM attachments WHERE id=?',(i,)).fetchone()
  if not a: fail(404,'Not found')
  j=job(c,u,a['job']);
  if not a['shared'] and u['role']!='office' and j['tech']!=u['id']:
   if not (a['history_visible'] and a['mime'].startswith('image/') and j['status'] in ('Completed','Closed') and active_visit(c,u,j['customer'])):fail(403,'Restricted attachment')
  return FileResponse(DATA/'files'/a['path'],media_type=a['mime'],filename=a['name'],content_disposition_type='inline' if preview and a['mime'].startswith('image/') else 'attachment',headers={'X-Content-Type-Options':'nosniff','Cache-Control':'no-store'})
@app.get('/api/activity')
def activity(r:Request):
 with db() as c:
  u=user(r,c); return rows(c,'SELECT activity.job,action,created,users.name FROM activity JOIN users ON users.id=uid WHERE activity.company=? ORDER BY activity.id DESC LIMIT 50',(u['company'],))
@app.middleware('http')
async def headers(r,call_next):
 response=await call_next(r); response.headers['Content-Security-Policy']="default-src 'self'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data: blob:; object-src 'none'; frame-src https://www.google.com; frame-ancestors 'none'; base-uri 'none'"; response.headers['Permissions-Policy']='camera=(), microphone=(), geolocation=()'; response.headers['X-Content-Type-Options']='nosniff'; response.headers['Referrer-Policy']='no-referrer'; response.headers['X-Frame-Options']='DENY'; response.headers['Cache-Control']='no-store';
 if secure_cookie(r): response.headers['Strict-Transport-Security']='max-age=31536000'
 return response
@app.get('/health')
def health():
 with db() as c: c.execute('SELECT 1').fetchone()
 return {'status':'ok'}
# Only send a revision number. The browser retrieves fresh data via the
# existing permission-checked endpoints, including after crew reassignment.
import asyncio
from fastapi import WebSocket, WebSocketDisconnect

def revision(session_hash):
 with closing(sqlite3.connect(DATA/'crewrelay.db',timeout=3)) as c:
  row=c.execute('''SELECT u.id, COALESCE((SELECT MAX(a.id) FROM activity a WHERE a.company=u.company),0)
    FROM sessions s JOIN users u ON s.uid=u.id
    WHERE s.token=? AND s.expires>? AND u.disabled=0''',(session_hash,int(time.time()))).fetchone()
 return {'uid':row[0],'revision':row[1]} if row else None

@app.get('/api/revision')
def revision_http(r:Request):
 value=revision(tokenhash(request_token(r)))
 if not value: fail(401,'Sign in required')
 return value

@app.websocket('/api/live')
async def live(ws:WebSocket):
 if ws.headers.get('origin')!=public_url():
  await ws.close(code=1008);return
 digest=tokenhash(ws.cookies.get('crewrelay_session',''))
 value=await asyncio.to_thread(revision,digest)
 if not value:
  await ws.close(code=1008);return
 await ws.accept()
 last=None; ticks=0
 try:
  while value:
   if value!=last or ticks>=15:
    await ws.send_json(value); last=value; ticks=0
   try:
    # Read-only stream. No client writes are accepted on this channel.
    await asyncio.wait_for(ws.receive(),timeout=1)
    break
   except asyncio.TimeoutError:
    ticks+=1; value=await asyncio.to_thread(revision,digest)
  if not value: await ws.close(code=4401)
 except (WebSocketDisconnect,OSError):
  pass

import operations
import invoices
app.mount('/',StaticFiles(directory=ROOT/'web',html=True),name='web')
