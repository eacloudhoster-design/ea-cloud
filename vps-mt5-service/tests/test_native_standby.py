import sys,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from fastapi.testclient import TestClient
from standby_entry import app_from_packet
class StandbyTests(unittest.TestCase):
 def test_only_authenticated_liveness_and_no_execution_or_sdk(self):
  packet=dict(protocol='ea-denied-standby-v1',port=8301,token='x'*64)
  with TestClient(app_from_packet(packet)) as c:
   self.assertEqual(c.get('/livez').status_code,401)
   h={'Authorization':'Bearer '+'x'*64};data=c.get('/livez',headers=h).json()
   self.assertTrue(data['process_alive']);self.assertFalse(data['sdk_dispatch_permitted']);self.assertFalse(data['execution_readiness_claimed'])
   for method,path in [('get','/observer/capabilities'),('post','/observer/sync'),('post','/v1/account-snapshot'),('post','/livez'),('get','/docs')]:
    r=getattr(c,method)(path,headers=h);self.assertEqual(r.status_code,503);self.assertFalse(r.json()['submission_started'])
  self.assertNotIn('MetaTrader5',sys.modules)
 def test_no_extra_credentials_or_invalid_port(self):
  for packet in [dict(protocol='ea-denied-standby-v1',port=1,token='x'*64),dict(protocol='ea-denied-standby-v1',port=8301,token='x'*64,password='forbidden')]:
   with self.assertRaises(ValueError):app_from_packet(packet)
