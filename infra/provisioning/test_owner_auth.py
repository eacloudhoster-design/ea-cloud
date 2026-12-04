import importlib.util,http.cookiejar,json,os,tempfile,unittest
from pathlib import Path
from unittest.mock import Mock
spec=importlib.util.spec_from_file_location('owner_auth',Path(__file__).with_name('owner-auth.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Transport:
 def __init__(self,identity,token='a'*64):self.identity=identity;self.value=token;self.calls=[]
 def request(self,method,path,body=None):self.calls.append((method,path,body));return self.identity if method=='GET' else {'token':'identity-hint-is-not-authentication'}
 def token(self,name):
  if self.value is None:raise m.Held('SESSION_COOKIE_REQUIRED')
  return self.value
class Tests(unittest.TestCase):
 def setUp(self):self.pair={'mentor':{'owner_id':2,'cookie_file':'/fixture/mentor.cookie','login':1794,'server':'ExactDemo'},'client':{'owner_id':7,'cookie_file':'/fixture/client.cookie','login':1588,'server':'ExactDemo'}}
 def test_genuine_endpoint_and_profile_are_required_before_save(self):
  t=Transport({'id':2,'role':'mentor','status':'approved'});save=Mock();m.login('mentor',self.pair,'owner@example.invalid','fixture-password',t,save)
  self.assertEqual(t.calls,[('POST','/api/auth/login',{'email':'owner@example.invalid','password':'fixture-password'}),('GET','/api/auth/me',None)]);save.assert_called_once_with(Path('/fixture/mentor.cookie'),'ea_portal_session','a'*64)
 def test_wrong_owner_is_logged_out_and_never_saved(self):
  t=Transport({'id':99,'role':'mentor','status':'approved'});save=Mock()
  with self.assertRaisesRegex(m.Held,'WRONG_OWNER'):m.login('mentor',self.pair,'x','fixture-password',t,save)
  save.assert_not_called();self.assertEqual(t.calls[-1][:2],('POST','/api/auth/logout'))
 def test_client_licence_must_resolve_to_original_source_owner(self):
  t=Transport({'id':7,'status':'approved','mentorId':99});save=Mock()
  with self.assertRaisesRegex(m.Held,'LICENCE_MISMATCH'):m.login('client',self.pair,'x','fixture-password',t,save)
  save.assert_not_called();self.assertEqual(t.calls[-1][:2],('POST','/api/app/logout'))
 def test_pending_account_cannot_authorize(self):
  with self.assertRaisesRegex(m.Held,'ACCOUNT_NOT_APPROVED'):m.validate_identity('mentor',{'id':2,'role':'mentor','status':'pending'},self.pair)
 def test_identity_hint_without_cookie_is_not_authentication(self):
  t=Transport({'id':2,'status':'approved','role':'mentor'},token=None);save=Mock()
  with self.assertRaisesRegex(m.Held,'SESSION_COOKIE_REQUIRED'):m.login('mentor',self.pair,'x','fixture-password',t,save)
  save.assert_not_called()
 def test_insecure_or_foreign_cookie_refused(self):
  for secure,domain in [(False,m.HOST),(True,'other.invalid')]:
   t=m.HTTPS();t.jar.set_cookie(http.cookiejar.Cookie(0,'ea_portal_session','a'*64,None,False,domain,False,False,'/api',True,secure,None,True,None,None,{'HttpOnly':None},False))
   with self.assertRaisesRegex(m.Held,'SESSION_COOKIE_REQUIRED'):t.token('ea_portal_session')
 def test_pinned_origin_does_not_allow_order_or_arbitrary_routes(self):
  with self.assertRaises(m.Held):m.HTTPS().request('POST','/api/app/trading-controls',{'copyingEnabled':True})
  with self.assertRaises(m.Held):m.HTTPS().request('POST','https://other.invalid/api/auth/login',{})
 def test_redirects_cannot_forward_credentials(self):self.assertIsNone(m.NoRedirect().redirect_request(None,None,307,'',{},'https://other.invalid'))
 def test_pair_verification_requires_actual_selected_demo_connections(self):
  class Endpoint:
   def __init__(self,response):self.response=response
   def request(self,*args):return self.response
  mentor=Endpoint({'verified':True,'login':1794,'server':'ExactDemo','accountMode':'demo'});client=Endpoint({'account':{'login':'1588','server':'ExactDemo'},'connection':{'verified':True,'mode':'demo'}})
  m.pair_connections(self.pair,mentor,client);client.response['connection']['mode']='live'
  with self.assertRaisesRegex(m.Held,'CONNECTION_UNVERIFIED'):m.pair_connections(self.pair,mentor,client)
 def test_browser_email_normalization_and_password_byte_preservation(self):
  t=Transport({'id':7,'status':'approved','mentorId':2});save=Mock();password='  Tëst-ß!$&+\\π  '
  m.login('client',self.pair,'  OWNER@EXAMPLE.INVALID ',password,t,save)
  self.assertEqual(t.calls[0][2],{'email':'owner@example.invalid','password':password})
 def test_terminal_paste_framing_never_reaches_network(self):
  t=Transport({'id':7,'status':'approved','mentorId':2})
  with self.assertRaisesRegex(m.Held,'INPUT_CONTROL_CHARACTERS'):m.login('client',self.pair,'x@example.invalid','\x1b[200~fixture\x1b[201~',t,Mock())
  self.assertEqual(t.calls,[])
 def test_precise_errors_do_not_reflect_passwords_or_tokens(self):
  e=m.api_error('POST','/api/app/login',401,{'Content-Type':'application/json'},b'{"error":"Invalid credentials"}')
  self.assertEqual(str(e),'INVALID_CREDENTIALS');self.assertEqual(e.diagnostic['http_status'],401)
  e=m.api_error('POST','/api/app/login',401,{'Content-Type':'application/json'},b'{"code":"ORIGIN_AUTH_REQUIRED"}');self.assertEqual(str(e),'ORIGIN_AUTH_REQUIRED')
  e=m.api_error('GET','/api/app/me',401,{'Content-Type':'application/json'},b'{"code":"SESSION_LICENCE_EXPIRED"}');self.assertEqual(str(e),'SESSION_LICENCE_EXPIRED')
  e=m.api_error('POST','/api/app/login',401,{},b'{"error":"secret-password-cookie-do-not-echo"}');self.assertNotIn('secret',str(e)+str(e.diagnostic))
 def test_master_service_error_is_not_reported_as_session_failure(self):
  e=m.api_error('GET','/api/admin/mt5/status',503,{},b'{"code":"MENTOR_VERIFICATION_UNAVAILABLE"}')
  self.assertEqual(str(e),'MASTER_STATUS_UNAVAILABLE');self.assertEqual(e.diagnostic['phase'],'broker_verification')
 @unittest.skipUnless(os.geteuid()==0,'private operator file protection requires root')
 def test_atomic_private_storage_and_symlink_refusal(self):
  with tempfile.TemporaryDirectory(dir='/root') as tmp:
   p=Path(tmp)/'owner.cookie';m.save_cookie(p,'ea_portal_session','b'*64);self.assertEqual(p.stat().st_mode&0o777,0o600);self.assertEqual(m.protected(p),b'ea_portal_session='+b'b'*64+b'\n')
   target=Path(tmp)/'other';target.write_text('retain');p.unlink();p.symlink_to(target)
   with self.assertRaises((OSError,m.Held)):m.save_cookie(p,'ea_portal_session','c'*64)
   self.assertEqual(target.read_text(),'retain')
if __name__=='__main__':unittest.main()
