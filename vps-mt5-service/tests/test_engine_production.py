"""New production-boundary tests. SDK objects are explicitly offline fixtures."""
import importlib.util,json,sys,tempfile,unittest
from pathlib import Path
from fastapi.testclient import TestClient
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from account_dispatch import create_dispatch_app
from readonly_account_relay import Binding,create_app
from account_workers import Account,AccountWorkers
from demo_worker import AccountRiskPolicy,create_demo_app
from private_ipc import sign
from real_mt5_adapter import RealMt5Adapter,Mt5IntegrationError,assignment_digest,verify_session_grant
from session_authority import make_grant
import test_real_mt5_adapter as fixtures

class NewBoundaries(unittest.TestCase):
    def harness(self):
        from types import MethodType
        h=fixtures.RealAdapterTests();h.setUp();self.addCleanup(h.tearDown)
        h.cfg.account_mode='live';h.sdk.identity.trade_mode=2
        h.cfg.risk_policy=AccountRiskPolicy(tenant_id='fixture-owner',allowed_sources={'a'*64:['EURUSD']},max_volume=1,max_exposure_lots=2,max_open_trades=10,max_daily_drawdown=5)
        def frame(h,**kw):
            value=dict(protocol='ea-mt5-session-v1',scope='connect-execute-live',authorization_id='b'*32,assignment_digest=assignment_digest(h.cfg,h.gateway),issued_ms=99999,expires_ms=200000);value.update(kw);return sign(value,h.key)
        h.frame=MethodType(frame,h)
        return h
    def test_signed_live_lifecycle_idempotency_and_persistent_holds(self):
        h=self.harness();d=h.driver();h.own(d)
        for revision,target,sl in [(1,.1,0),(1,.1,0),(2,.1,1),(3,.05,1),(4,0,1)]:self.assertTrue(h.run_sync(d,revision,target,sl)['success'])
        self.assertEqual(len(h.sdk.sent),4);self.assertEqual(h.sdk.positions,[])
    def test_live_scope_requires_separate_protocol_policy_and_exact_mode(self):
        h=self.harness()
        for kwargs in [dict(protocol='ea-mt5-demo-session-v1'),dict(scope='connect-execute-demo')]:
            with self.assertRaises(Mt5IntegrationError):h.driver(**kwargs)
        h.cfg.risk_policy=None
        with self.assertRaises(Mt5IntegrationError):h.driver()
        self.assertEqual(h.loads,0)
    def test_live_worker_enforces_tenant_source_symbol_and_risk_caps_before_sdk(self):
        h=self.harness();d=h.driver()
        with TestClient(create_demo_app(h.cfg,d,'test-only-secret','t'*64,stop_checker=lambda:False)) as client:
            base=h.target().model_dump(mode='json');base['password']='test-only-secret';base['maxExposureLots']=2
            for changed in [dict(sourceKey='b'*64),dict(symbol='GBPUSD'),dict(maxVolume=2),dict(maxOpenTrades=11),dict(maxExposureLots=3),dict(maxDailyDrawdown=6)]:
                r=client.post('/observer/sync-position',json={**base,**changed},headers={'Authorization':'Bearer '+'t'*64})
                self.assertEqual(r.status_code,403)
            self.assertEqual(h.sdk.sent,[]);self.assertEqual(h.loads,0)
    def test_netting_lifecycle_and_external_exposure_refusal(self):
        h=self.harness();h.sdk.identity.margin_mode=0;d=h.driver();h.own(d)
        self.assertTrue(h.run_sync(d)['success']);self.assertTrue(h.run_sync(d,2,.05)['success']);self.assertTrue(h.run_sync(d,3,0)['success'])
        h.sdk.positions.append(__import__('types').SimpleNamespace(ticket=987,magic=77,type=0,volume=.1,sl=0,tp=0,symbol='EURUSD'))
        self.assertFalse(h.run_sync(d,4,.1)['success']);self.assertEqual(len(h.sdk.sent),3)
    def test_short_lived_issuer_read_only_does_not_imply_execution(self):
        h=self.harness()
        frame=make_grant(h.cfg,h.gateway,h.key,'connect-read',60,now=h.clock)
        self.assertEqual(verify_session_grant(frame,h.key,h.cfg,h.gateway,h.clock).scope,'connect-read')
        with self.assertRaises(ValueError):make_grant(h.cfg,h.gateway,h.key,'connect-read',3601,now=h.clock)
    def test_router_and_relay_accept_more_than_old_two_and_eight_limits(self):
        bindings=[dict(login=i+1,server='Fixture',mode='demo',broker='deriv',role='client',url='http://127.0.0.1:'+str(9000+i),token=f'{i:064x}') for i in range(32)]
        client=TestClient(create_dispatch_app(bindings,'z'*64,lambda *a:None))
        self.assertEqual(client.get('/healthz',headers={'Authorization':'Bearer '+'z'*64}).json()['accounts'],32)
        relay=[Binding(b['broker'],b['login'],b['server'],b['role'],b['url'],'fixture',b['token']) for b in bindings]
        self.assertEqual(TestClient(create_app(relay,'z'*64)).get('/healthz',headers={'Authorization':'Bearer '+'z'*64}).json()['accounts'],32)
        with tempfile.TemporaryDirectory() as root:
            pool=AccountWorkers([Account('account-'+str(i),'deriv',i+1,'SimulationOnly') for i in range(32)],root)
            self.assertEqual(len(pool.accounts),32);pool.close()
    def test_oversized_stream_never_reaches_worker(self):
        calls=[];b=dict(login=1,server='Fixture',mode='demo',broker='deriv',role='client',url='http://127.0.0.1:9000',token='a'*64)
        client=TestClient(create_dispatch_app([b],'b'*64,lambda *args:calls.append(args)))
        result=client.post('/observer/sync-position',content=iter([b'x'*20000,b'x'*20000]),headers={'Authorization':'Bearer '+'b'*64})
        self.assertEqual(result.status_code,413);self.assertEqual(calls,[])
    def test_empty_router_reports_zero_and_rejects_execution(self):
        client=TestClient(create_dispatch_app([],'b'*64));headers={'Authorization':'Bearer '+'b'*64}
        self.assertEqual(client.get('/healthz',headers=headers).json()['accounts'],0)
        self.assertEqual(client.get('/observer/capabilities',headers=headers).status_code,503)


    def test_router_projects_only_bound_sizing_plan(self):
        b=dict(login=1,server='Fixture',mode='live',broker='deriv',role='client',url='http://127.0.0.1:9000',token='a'*64)
        ack=dict(success=True,submitted=False,account_mode='live',method='fixed',lots=.1,entry=1.1,estimated_margin=10,password='must-not-escape')
        client=TestClient(create_dispatch_app([b],'b'*64,lambda *args:(200,ack)))
        body=dict(login=1,server='Fixture',password='private',symbol='EURUSD',side=0,method='fixed',volume=.1,max_lots=1)
        response=client.post('/observer/size-position',json=body,headers={'Authorization':'Bearer '+'b'*64})
        self.assertEqual(response.status_code,200);self.assertNotIn('must-not-escape',response.text)
        ack['lots']=2
        self.assertEqual(client.post('/observer/size-position',json=body,headers={'Authorization':'Bearer '+'b'*64}).status_code,409)
