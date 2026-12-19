import os, unittest,base64
from unittest.mock import patch
import test_app
from test_app import TestClient
from launch import app
from app import db
import email_delivery

class InvoiceTests(unittest.TestCase):
 def test_any_stage(self):
  c=TestClient(app)
  def post(p,data,h=None,code=200):
   r=c.post('/api/'+p,json=data,headers=h or {})
   self.assertEqual(r.status_code,code,r.text[:300])
   return r.json()
  password='TestingInvoices123!'
  def identity(name,register=True):
   auth=dict(email=name+'@invoice.test',password=password)
   if register:post('register',dict(auth,name=name,company=name))
   return {'Authorization':'Bearer '+post('login',auth)['token']}
  a,b=identity('North'),identity('South')
  tech=post('team',dict(name='Bob',email='bob@invoice.test',password=password),a)['id']
  t=identity('bob',False)
  cust=post('customers',dict(name='Sam & Lee',email='sam@example.test',address='Example Street'),a)['id']
  j=post('jobs',dict(customer=cust,tech=tech,title='Test service',instructions='private job notes',type='Service'),a)['id']
  path=f'invoices/{j}'
  def get(p,h=a,code=200):
   r=c.get('/api/'+p,headers=h)
   self.assertEqual(r.status_code,code)
   return r
  draft=dict(issued='2026-12-19',due='2027-01-18',contact='Test Co',tax_rate='13.00',tax_label='Tax',version=0,
             lines=[dict(description='Labour',quantity='1.25',price='100.00'),dict(description='Parts',quantity='2',price='10.01')])
  self.assertEqual(get('invoices').json()[0]['status'],'Not invoiced')
  post(path,draft,t,403)
  early=post('jobs',dict(customer=cust,title='Before dispatch',type='Service'),a)['id']
  first=f'invoices/{early}'
  post(first,dict(draft,etransfer_agreed=True),a,400)
  e=post(first,dict(draft,etransfer_agreed=True,etransfer_email='deposit@example.test'),a)
  post(first+'/issue',dict(version=e['version']),t,403)
  post(first+'/issue',dict(version=e['version']),a)
  issued=get(first).json()['invoice']
  self.assertEqual(issued['status'],'Issued')
  pay=dict(version=issued['version'],deposit_confirmed=True,amount_cents=issued['total'],reference='fixture')
  post(first+'/paid',pay,t,403)
  post(first+'/paid',dict(pay,amount_cents=1),a,400)
  post(first+'/paid',dict(pay,deposit_confirmed=False),a,400)
  post(first+'/paid',pay,a)
  post(first+'/paid',pay,a,409)
  self.assertEqual(get(first).json()['invoice']['body']['payment_reference'],'fixture')
  self.assertEqual(get(f'jobs/{early}').json()['status'],'Unassigned')
  self.assertTrue(get(first+'/pdf').content.startswith(b'%PDF'))
  get('invoices',t,403);get(path,t,403);get(path,b,404)
  post(path,dict(draft,due='2020-02-01'),a,400)
  inv=post(path,dict(draft,etransfer_agreed=True,etransfer_email="pay@example.test"),a)
  self.assertEqual(inv['total'],16387)
  self.assertEqual(get(f'jobs/{j}').json()['invoice_summary']['status'],'Draft')
  self.assertNotIn('invoice_summary',get(f'jobs/{j}',t).json())
  post(path,draft,a,409)
  get(path+'/pdf',t,403);get(path+'/pdf',b,404)
  self.assertTrue(get(path+'/pdf').content.startswith(b'%PDF'))
  v=inv['version']
  send=dict(version=v,recipient='sam@example.test')
  post(path+'/send',dict(send,recipient='a@example.test,b@example.test'),a,400)
  post(path+'/send',send,t,403);post(path+'/send',send,b,404)
  with patch.object(email_delivery,'email_ready',return_value=True):
   with patch.object(email_delivery,'send',side_effect=RuntimeError):post(path+'/send',send,a,502)
   inv=get(path).json()['invoice'];self.assertEqual(inv['status'],'Draft')
   send['version']=inv['version']
   with patch.object(email_delivery,'send') as mock:
    post(path+'/send',send,a)
    post(path+'/send',send,a,409)
    mock.assert_called_once()
    self.assertEqual(mock.call_args.args[0],'sam@example.test')
    self.assertTrue(mock.call_args.kwargs['pdf'].startswith(b'%PDF'))
    self.assertIn('pay@example.test',mock.call_args.args[2]);self.assertIn('INV-',mock.call_args.args[2])
    self.assertNotIn('private job notes',mock.call_args.args[2])
  inv=get(path).json()['invoice']
  self.assertEqual(inv['status'],'Sent')
  post(path,dict(draft,version=inv['version']),a,409)
  post(path+'/paid',dict(version=inv['version'],amount_cents=inv['total'],deposit_confirmed=True),a)
  self.assertEqual(get(path).json()['invoice']['status'],'Paid')
  self.assertTrue(get(path+'/pdf').content.startswith(b'%PDF'))
 def test_providers(self):
  with patch.dict(os.environ,dict(EMAIL_PROVIDER='resend',EMAIL_FROM='office@example.test',RESEND_API_KEY='placeholder')):
   with patch('email_delivery.httpx.Client') as client:
    email_delivery.send('sam@example.test','Test','Body',pdf=b'%PDF',filename='inv.pdf')
    payload=client.return_value.__enter__.return_value.post.call_args.kwargs['json']
    self.assertEqual(base64.b64decode(payload['attachments'][0]['content']),b'%PDF')
  with patch.dict(os.environ,dict(EMAIL_PROVIDER='smtp',SMTP_USER='test',SMTP_PASSWORD='placeholder',SMTP_FROM='office@example.test',SMTP_HOST='example.test',SMTP_PORT='465')):
   with patch('email_delivery.smtplib.SMTP_SSL') as smtp:
    email_delivery.send('sam@example.test','Test','Body',pdf=b'%PDF',filename='inv.pdf')
    msg=smtp.return_value.__enter__.return_value.send_message.call_args.args[0]
    self.assertEqual(next(msg.iter_attachments()).get_payload(decode=True),b'%PDF')
