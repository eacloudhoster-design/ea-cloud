import sys,unittest
from pathlib import Path
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from account_dispatch import create_dispatch_app
class DispatchTests(unittest.TestCase):
 def setUp(self):
  self.calls=[];self.binding={'broker':'deriv','login':1,'server':'DemoFixture','mode':'demo','role':'client','url':'http://127.0.0.1:8201','token':'a'*64}
  def forward(binding,path,payload=None):
   self.calls.append((binding,path,payload))
   return 200,{'success':True,'simulation':False,'account_mode':'demo','version':2,'persistentJournal':True,'absoluteTargets':True,'execution_enabled':True,'emergency_stop_active':False,'journal_holds':0,'login':1,'server':'DemoFixture'}
  self.forward=forward;self.client=TestClient(create_dispatch_app([self.binding],'b'*64,forward));self.headers={'Authorization':'Bearer '+'b'*64}
  self.payload={'login':1,'server':'DemoFixture','password':'must-stay-out-of-worker-request','sourceKey':'a'*64,'revision':1,'symbol':'EURUSD','target':.1,'sl':0,'tp':0,'maxVolume':1}
 def test_binding_authentication_and_password_is_not_forwarded(self):
  self.assertEqual(self.client.get('/observer/capabilities').status_code,401)
  self.assertEqual(self.client.get('/observer/capabilities',headers=self.headers).status_code,200)
  result=self.client.post('/observer/sync-position',headers=self.headers,json=self.payload)
  self.assertTrue(result.json()['success']);self.assertNotIn('must-stay-out-of-worker-request',str(self.calls))
  self.payload['login']=2;self.assertEqual(self.client.post('/observer/sync-position',headers=self.headers,json=self.payload).status_code,403)
 def test_simulation_cannot_masquerade_as_demo_execution(self):
  client=TestClient(create_dispatch_app([self.binding],'b'*64,lambda *a:(200,{'success':True,'simulation':True})))
  self.assertEqual(client.get('/observer/capabilities',headers=self.headers).status_code,503)
  self.assertEqual(client.post('/observer/sync-position',headers=self.headers,json=self.payload).status_code,503)
 def test_validation_exposes_field_paths_without_private_inputs(self):
  client=TestClient(create_dispatch_app([self.binding],'b'*64,self.forward))
  r=client.post('/observer/scanner-check-order',headers=self.headers,json={'password':'private-value-must-not-leak'})
  self.assertEqual(r.status_code,422);self.assertTrue(r.json()['validation']);self.assertNotIn('private-value-must-not-leak',r.text)
 def test_owned_scanner_check_routes_complete_payload(self):
  binding={**self.binding,'enrollment_state':'owned_session','owner_kind':'client','owner_id':7}
  paths=[]
  def forward(binding,path,payload):paths.append((path,payload));return 200,{'brokerChecked':True}
  client=TestClient(create_dispatch_app([binding],'b'*64,forward))
  r=client.post('/observer/scanner-check-order',headers=self.headers,json=dict(login=1,server='DemoFixture',password='fixture-private',symbol='EURUSD',direction='BUY',orderType='MARKET',entry=1.1,stopLoss=1.09,takeProfit=1.12,volume=.01))
  self.assertEqual(r.status_code,200);self.assertEqual(paths[0][0],'/v1/scanner-check-order');self.assertEqual(paths[0][1]['volume'],.01)

 def test_remote_worker_and_live_mode_are_rejected(self):
  for changed in [{'url':'http://203.0.113.1:8201'},{'mode':'contest'}]:
   with self.assertRaises(ValueError):create_dispatch_app([{**self.binding,**changed}],'b'*64,self.forward)
 def test_real_http_forward_preserves_only_safe_pre_submission_retry(self):
  import http.server,json,threading
  mode=['offline']
  class Handler(http.server.BaseHTTPRequestHandler):
   def log_message(self,*args):pass
   def do_POST(handler):
    handler.rfile.read(int(handler.headers.get('content-length','0')))
    body={'success':False,'retriable':True,'submission_started':False,'message':'fixture-secret-must-be-suppressed'}
    if mode[0]=='uncertain':body['uncertain']=True
    handler.send_response(503);handler.send_header('Content-Type','application/json');handler.end_headers();handler.wfile.write(json.dumps(body).encode())
  server=http.server.ThreadingHTTPServer(('127.0.0.1',0),Handler);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
  try:
   binding={**self.binding,'url':'http://127.0.0.1:'+str(server.server_port)}
   client=TestClient(create_dispatch_app([binding],'b'*64))
   response=client.post('/observer/sync-position',headers=self.headers,json=self.payload)
   self.assertEqual(response.status_code,503);self.assertTrue(response.json()['retriable']);self.assertNotIn('fixture-secret',response.text)
   mode[0]='uncertain';response=client.post('/observer/sync-position',headers=self.headers,json=self.payload)
   self.assertFalse(response.json()['retriable'])
  finally:server.shutdown();server.server_close();thread.join()

 def test_account_status_projection_and_mentor_execution_rejection_for_all_profiles(self):
  for broker in ['deriv','exness','justmarkets','xm','rcg']:
   for role in ['mentor','client']:
    binding={**self.binding,'broker':broker,'role':role}
    def forward(binding,path,payload=None):
     self.assertEqual(path,'/v1/account-status');self.assertEqual(payload['password'],'fixture-private')
     return 200,dict(success=True,connected=True,simulation=False,account_mode='demo',broker=broker,role=role,login=1,server='DemoFixture',execution_enabled=False,emergency_stop_active=True,journal_bound=True,journal_holds=0,open_positions=0,pending_orders=0,password='must-never-escape')
    client=TestClient(create_dispatch_app([binding],'b'*64,forward))
    result=client.post('/observer/account-status',headers=self.headers,json={'login':1,'server':'DemoFixture','password':'fixture-private'})
    self.assertEqual(result.status_code,200);self.assertNotIn('must-never-escape',result.text)
    if role=='mentor':self.assertEqual(client.post('/observer/sync-position',headers=self.headers,json=self.payload).status_code,403)
 def test_account_status_rejects_misbound_and_simulated_acknowledgements(self):
  for changes in [dict(simulation=True),dict(login=2),dict(broker='xm'),dict(role='mentor'),dict(connected=False)]:
   base=dict(success=True,connected=True,simulation=False,account_mode='demo',login=1,server='DemoFixture',broker='deriv',role='client')
   client=TestClient(create_dispatch_app([self.binding],'b'*64,lambda *a:(200,{**base,**changes})))
   self.assertEqual(client.post('/connect-mt5',headers=self.headers,json={'login':1,'server':'DemoFixture','password':'fixture'}).status_code,503)
 def test_mentor_only_registry_never_advertises_execution_readiness(self):
  calls=[];client=TestClient(create_dispatch_app([{**self.binding,'role':'mentor'}],'b'*64,lambda *a:calls.append(a)))
  result=client.get('/observer/capabilities',headers=self.headers)
  self.assertEqual(result.status_code,503);self.assertFalse(result.json()['success']);self.assertEqual(calls,[])
 def test_invalid_or_shared_account_credentials_rejected_before_startup(self):
  for change in [{'login':True},{'login':0},{'server':' DemoFixture'},{'token':'b'*64}]:
   with self.assertRaises(ValueError):create_dispatch_app([{**self.binding,**change}],'b'*64,self.forward)
  second={**self.binding,'login':2,'url':'http://127.0.0.1:8202'}
  with self.assertRaises(ValueError):create_dispatch_app([self.binding,second],'b'*64,self.forward)

 def test_mixed_router_counts_only_ready_receivers(self):
  mentor={**self.binding,'role':'mentor'};receiver={**self.binding,'login':2,'token':'c'*64,'url':'http://127.0.0.1:8202'};calls=[]
  def forward(binding,path,payload=None):
   calls.append(binding['role']);return 200,dict(version=2,persistentJournal=True,absoluteTargets=True,simulation=False,account_mode='demo',execution_enabled=True,emergency_stop_active=False,journal_holds=0,login=2,server='DemoFixture')
  client=TestClient(create_dispatch_app([mentor,receiver],'b'*64,forward));r=client.get('/observer/capabilities',headers=self.headers)
  self.assertEqual(r.status_code,200);self.assertEqual(r.json()['accounts'],1);self.assertEqual(r.json()['registeredAccounts'],2);self.assertEqual(calls,['client'])
 def test_blocked_or_contradictory_worker_never_advertises_ready(self):
  for flags in [dict(execution_enabled=False),dict(execution_enabled=True,emergency_stop_active=True),dict(execution_enabled=True,emergency_stop_active=False,journal_holds=1)]:
   ack=dict(success=True,connected=True,simulation=False,account_mode='demo',broker='deriv',role='client',login=1,server='DemoFixture',version=2,persistentJournal=True,absoluteTargets=True,execution_enabled=False,emergency_stop_active=True,journal_bound=True,journal_holds=0,open_positions=0,pending_orders=0);ack.update(flags)
   client=TestClient(create_dispatch_app([self.binding],'b'*64,lambda *a:(200,ack)))
   self.assertEqual(client.get('/observer/capabilities',headers=self.headers).status_code,503)
   if not ack['execution_enabled']:pass
   else:self.assertEqual(client.post('/observer/account-status',headers=self.headers,json={'login':1,'server':'DemoFixture','password':'fixture'}).status_code,503)

 def test_router_advertises_only_exact_receiving_assignments_without_credentials(self):
  response=self.client.get('/observer/capabilities',headers=self.headers)
  data=response.json();self.assertEqual(data['service'],'ea-cloud-account-router-v1')
  self.assertEqual(data['assignments'],[dict(login=1,server='DemoFixture',broker='deriv',role='client')])
  self.assertNotIn('a'*64,response.text);self.assertNotIn('8201',response.text)
  with self.assertRaises(ValueError):create_dispatch_app([self.binding,{**self.binding,'broker':'xm','url':'http://127.0.0.1:8202','token':'c'*64}],'b'*64,self.forward)

 def test_contradictory_or_queued_receipts_are_uncertain_not_success(self):
  base=dict(success=True,simulation=False,account_mode='demo')
  for status,data in [(200,{**base,'uncertain':True}),(200,{**base,'retriable':True}),(200,{**base,'uncertain':'true'}),(202,base),(200,{})]:
   with self.subTest(status=status,data=data):
    client=TestClient(create_dispatch_app([self.binding],'b'*64,lambda *a:(status,data)))
    response=client.post('/observer/sync-position',headers=self.headers,json=self.payload)
    self.assertEqual(response.status_code,503);self.assertFalse(response.json()['success']);self.assertTrue(response.json()['uncertain'])

 def test_runtime_registry_hot_reload_does_not_restart_or_fallback(self):
  rows=[];failed=False
  def loader():
   if failed:raise ValueError('Private loader unavailable')
   return list(rows)
  client=TestClient(create_dispatch_app([],'b'*64,self.forward,registry_loader=loader))
  self.assertEqual(client.get('/healthz',headers=self.headers).json()['accounts'],0)
  rows.append(self.binding)
  self.assertEqual(client.get('/healthz',headers=self.headers).json()['accounts'],1)
  self.assertEqual(client.post('/observer/sync-position',headers=self.headers,json=self.payload).status_code,200)
  failed=True
  r=client.post('/observer/sync-position',headers=self.headers,json=self.payload)
  self.assertEqual(r.status_code,503);self.assertFalse(r.json()['submission_started'])

 def test_receiving_sessions_expose_only_explicit_owned_sessions_without_tokens(self):
  self.assertEqual(self.client.get('/observer/receiving-sessions',headers=self.headers).json()['sessions'],[])
  binding={**self.binding,'owner_kind':'client','owner_id':7,'standby':False,'enrollment_state':'owned_session'}
  client=TestClient(create_dispatch_app([binding],'b'*64,self.forward))
  data=client.get('/observer/receiving-sessions',headers=self.headers).json()
  self.assertEqual(len(data['sessions']),1);self.assertEqual(data['sessions'][0]['owner_id'],7)
  self.assertNotIn('token',str(data));self.assertNotIn('url',str(data))

 def test_suspended_owner_is_denied_before_any_worker_call(self):
  binding={**self.binding,'owner_kind':'client','owner_id':7,'standby':False,'enrollment_state':'owner_suspended'}
  client=TestClient(create_dispatch_app([binding],'b'*64,self.forward));self.calls.clear()
  self.assertEqual(client.post('/observer/sync-position',headers=self.headers,json=self.payload).status_code,403)
  self.assertEqual(client.post('/observer/account-capabilities',headers=self.headers,json={k:self.payload[k] for k in ['login','server','password']}).status_code,403)
  self.assertEqual(self.calls,[])

 def test_authoritative_assignment_roster_is_authenticated_and_contains_no_worker_secrets(self):
  self.assertEqual(self.client.get('/observer/assignments').status_code,401)
  result=self.client.get('/observer/assignments',headers=self.headers).json()
  self.assertEqual(result,{'version':1,'assignments':[{'login':1,'server':'DemoFixture','broker':'deriv','role':'client'}]})
  self.assertNotIn(self.binding['token'],str(result));self.assertNotIn(self.binding['url'],str(result))

 def inline_proof(self,**changes):
  return dict(success=True,connected=True,simulation=False,account_mode='demo',broker='deriv',role='client',login=1,server='DemoFixture',execution_enabled=True,emergency_stop_active=False,journal_bound=True,journal_holds=0,open_positions=0,pending_orders=0,observerInterfaceVersion=2,persistentJournal=True,absoluteTargets=True,pendingOrders=True,**changes)
 def test_inline_capability_proof_uses_one_fresh_credential_bound_request(self):
  calls=[]
  def forward(binding,path,payload=None):calls.append(path);return 200,self.inline_proof()
  client=TestClient(create_dispatch_app([self.binding],'b'*64,forward));r=client.post('/observer/account-capabilities',headers=self.headers,json={'login':1,'server':'DemoFixture','password':'fixture-private'})
  self.assertEqual(r.status_code,200);self.assertTrue(r.json()['execution_enabled']);self.assertEqual(calls,['/v1/account-status']);self.assertNotIn('fixture-private',r.text)
 def test_partial_or_invalid_inline_capability_facts_never_fall_back(self):
  for changes in [{'pendingOrders':False},{'observerInterfaceVersion':True},{'persistentJournal':False},{'journal_holds':1}]:
   proof=self.inline_proof();proof.update(changes);calls=[]
   def forward(binding,path,payload=None):calls.append(path);return 200,proof
   client=TestClient(create_dispatch_app([self.binding],'b'*64,forward));r=client.post('/observer/account-capabilities',headers=self.headers,json={'login':1,'server':'DemoFixture','password':'fixture-private'})
   self.assertEqual(r.status_code,503);self.assertEqual(calls,['/v1/account-status'])
 def test_old_worker_retains_separate_capability_validation(self):
  proof=self.inline_proof();[proof.pop(k) for k in ('observerInterfaceVersion','persistentJournal','absoluteTargets','pendingOrders')];calls=[]
  def forward(binding,path,payload=None):
   calls.append(path)
   return 200,proof if path=='/v1/account-status' else dict(login=1,server='DemoFixture',account_mode='demo',simulation=False,execution_enabled=True,emergency_stop_active=False,journal_holds=0,persistentJournal=True,absoluteTargets=True,version=2,pendingOrders=True)
  client=TestClient(create_dispatch_app([self.binding],'b'*64,forward));r=client.post('/observer/account-capabilities',headers=self.headers,json={'login':1,'server':'DemoFixture','password':'fixture-private'})
  self.assertEqual(r.status_code,200);self.assertEqual(calls,['/v1/account-status','/observer/capabilities'])

 def test_atomic_dispatch_is_one_bound_rpc_and_requires_scoped_proof(self):
  calls=[];proof=dict(version=1,login=1,server='DemoFixture',persistentJournal=True,absoluteTargets=True,pendingOrders=True)
  def forward(binding,path,payload):
   calls.append(path);self.assertEqual(payload['password'],self.payload['password']);return 200,dict(success=True,simulation=False,account_mode='demo',atomic_capabilities=proof)
  client=TestClient(create_dispatch_app([self.binding],'b'*64,forward));r=client.post('/observer/sync-position-verified',headers=self.headers,json=self.payload);self.assertEqual(r.status_code,200);self.assertEqual(calls,['/observer/sync-position-verified'])
  proof['server']='Other';r=client.post('/observer/sync-position-verified',headers=self.headers,json=self.payload);self.assertEqual(r.status_code,503);self.assertTrue(r.json()['uncertain']);self.assertFalse(r.json()['retriable'])
 def test_atomic_dispatch_never_falls_back_to_unverified_worker(self):
  client=TestClient(create_dispatch_app([self.binding],'b'*64,self.forward));r=client.post('/observer/sync-position-verified',headers=self.headers,json=self.payload);self.assertEqual(r.status_code,503);self.assertTrue(r.json()['uncertain']);self.assertEqual(len(self.calls),1)
