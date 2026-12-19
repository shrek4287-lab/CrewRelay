import io, unittest
import test_app
from fastapi.testclient import TestClient
from PIL import Image
from launch import app

class ReadingCards(unittest.TestCase):
 def test_visit(self):
  c=TestClient(app,client=('192.0.2.31',50000))
  def post(path,data,h=None,status=200):
   r=c.post('/api/'+path,json=data,headers=h or {})
   self.assertEqual(r.status_code,status,r.text)
   return r.json()
  def account(name,owner=None):
   creds=dict(email=name+'@readings.local',password='ExampleTesting123!')
   row=post('team' if owner else 'register',dict(creds,name=name,**({} if owner else {'company':'Example'})),owner)
   return row.get('id'),{'Authorization':'Bearer '+post('login',creds)['token']}
  _,office=account('Office')
  uid,tech=account('Assigned',office)
  _,other=account('Another',office)
  cust=post('customers',dict(name='Example',address='Sample Street'),office)['id']
  buf=io.BytesIO()
  Image.new('RGB',(5,5)).save(buf,format='PNG')
  def upload(n,h=tech,share=False,raw=buf.getvalue()):
   return c.post('/api/'+path+'/attachments',headers=h,data={'section_key':str(n),'share':str(share)},files={'file':('meter.png',raw,'image/png')})
  for spec in ['furnace_maintenance','fireplace_maintenance']:
   job=post('jobs',dict(title=spec,checklist=spec,type='Maintenance',customer=cust,tech=uid),office)['id']
   path='jobs/'+str(job)
   def read(h=office):return c.get('/api/'+path,headers=h).json()
   j=read()
   self.assertEqual([s['title'] for s in j['reading_sections']],[t['phase'] for t in j['tasks']])
   self.assertIn('Glass and seal' if 'fireplace' in spec else 'Blower amps',str(j['tasks']))
   self.assertEqual(upload(1,other).status_code,403)
   self.assertEqual(upload(99).status_code,400)
   self.assertEqual(upload(1,share=True).status_code,400)
   self.assertEqual(upload(1,raw=b'%PDF-bad').status_code,400)
   for n in [0,1,1,2,3,4,5,6,7]:
    photo=upload(n)
    self.assertEqual(photo.status_code,200,photo.text)
    self.assertIn(j['reading_sections'][n]['title'],photo.json()['name'])
   files=read()['attachments']
   for n in range(8):
    self.assertTrue(any(x['section_key']==str(n) and x['name'].startswith(j['reading_sections'][n]['title']) for x in files))
   data=dict(status='Assigned',version=j['version'],notes='Test',done=[j['tasks'][0]['id']])
   post(path+'/work',dict(data,readings={'unknown':'x'}),tech,400)
   post(path+'/work',dict(data,readings={'Model':'Example','Serial number':'123','Ambient CO (ppm)':'sample'}),tech)
   post(path+'/work',dict(data,version=read()['version'],readings={'Serial number':'124'}),tech)
   self.assertEqual([x['serial'] for x in read()['equipment']],['124'])
   self.assertEqual(read()['reading_values']['Ambient CO (ppm)'],'sample')
   self.assertEqual(read(other)['reading_values'],{})
   self.assertFalse(read(other)['attachments'])
   self.assertEqual(c.get('/api/attachments/'+str(photo.json()['id']),headers=other).status_code,403)
   history=c.get(f'/api/customers/{cust}/files',headers=office).json()['jobs'][0]
   self.assertEqual(history['id'],job)
   self.assertEqual(len([a for a in history['files'] if a['section_key']=='1']),2)

 def test_appliances(self):
  from checklists import CATALOG,equipment
  self.assertEqual(len(equipment),31)
  for key,spec in CATALOG.items():
   if 'sections' not in spec:continue
   self.assertLessEqual(len(key),40)
   self.assertEqual(len(spec['fields']),len(set(spec['fields'])),key)
   self.assertEqual([t['phase'] for t in spec['tasks']],[g['title'] for g in spec['sections']])
   self.assertEqual(len(set(t['phase'] for t in spec['tasks'])),len(spec['tasks']))
  groups=CATALOG['furnace_maintenance']['sections']
  required=['Rating plate','Ambient CO','Flue CO','Temperature rise','Blower amps','Inducer amps','Inlet gas pressure','Manifold gas pressure']
  self.assertEqual(len({g['photo'] for g in groups if g['title'] in required and g['photo']}),len(required))
