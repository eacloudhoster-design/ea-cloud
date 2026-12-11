import sys,unittest,importlib.util
from pathlib import Path
spec=importlib.util.spec_from_file_location('engine_inventory',Path(__file__).resolve().parents[2]/'infra/linux/engine-inventory.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
class InventoryTests(unittest.TestCase):
 def base(self):return dict(services={'fixture':'active'},accounts=[{'alias':'fixture','journal_holds':None}],both_emergency_stops_active=True,active_execution_grant=False)
 def test_unprovisioned_journal_is_not_fabricated_as_a_hold_or_connection_proof(self):self.assertEqual(module.assess(self.base()),[])
 def test_unavailable_service_and_held_submission_are_reported(self):
  r=self.base();r['services']['fixture']='failed';r['accounts'][0]['journal_holds']=1;self.assertEqual(len(module.assess(r)),2)
 def test_cleared_stops_without_grant_are_reported(self):
  r=self.base();r['both_emergency_stops_active']=False;self.assertEqual(module.assess(r),[])
  r['engine_enrollments']=[dict(alias='fixture',state='owned_session',service_state='active',grant_verified=False,journal_holds=0)];self.assertEqual(len(module.assess(r)),1)

 def test_installed_publisher_with_unavailable_metadata_alarms(self):
  r=self.base();r['publisher']={'installed':True,'metadata_fresh':False};self.assertEqual(len(module.assess(r)),1)
  r['publisher']['installed']=False;self.assertEqual(module.assess(r),[])
 def test_journal_scope_rejects_cross_account_traversal_and_symlinks(self):
  import tempfile
  with tempfile.TemporaryDirectory() as folder:
   base=Path(folder);(base/'one').mkdir();(base/'two').mkdir();journal=base/'one/journal.db';journal.touch();other=base/'two/journal.db';other.touch()
   self.assertEqual(module.owned_journal(journal,'one',base),journal)
   self.assertIsNone(module.owned_journal(base/'one/../two/journal.db','one',base))
   (base/'one/link.db').symlink_to(other);self.assertIsNone(module.owned_journal(base/'one/link.db','one',base))

 def test_sdk_hold_without_order_intents_is_monitored(self):
  import tempfile,sqlite3
  with tempfile.TemporaryDirectory() as t:
   p=Path(t)/'engine-state.sqlite3'
   with sqlite3.connect(p) as db:db.executescript('CREATE TABLE allocations(phase text);CREATE TABLE pending_allocations(phase text);CREATE TABLE real_sdk_state(held integer);INSERT INTO real_sdk_state VALUES(1);')
   self.assertEqual(module.execution_holds(p),1)
   with sqlite3.connect(p) as db:db.execute('UPDATE real_sdk_state SET held=0')
   Path(str(p)+'.real-sdk-hold').touch();self.assertEqual(module.execution_holds(p),1)
   with sqlite3.connect(p) as db:db.execute('DROP TABLE pending_allocations')
   with self.assertRaises(sqlite3.OperationalError):module.execution_holds(p)

 def test_active_execution_metadata_requires_authentic_unexpired_account_grant(self):
  import tempfile,json
  from types import SimpleNamespace as NS
  from unittest.mock import patch
  from private_ipc import sign
  with tempfile.TemporaryDirectory() as t:
   if __import__('os').geteuid()!=0:self.skipTest('Root-owned signed grant attestation is verified in privileged tests')
   root=Path(t);key=b'k'*32;payload=dict(protocol='ea-mt5-session-v1',scope='connect-execute-demo',issued_ms=1000,expires_ms=2000)
   file=root/'mt5-session-authorization';file.write_bytes(sign(payload,key));file.chmod(0o600)
   (root/'mt5-session-verifier-key.cred').write_bytes(b'ENCRYPTED_FIXTURE');(root/'mt5-session-verifier-key.cred').chmod(0o600)
   config=dict(role='client',enabled=True,execution_approved=True,account_mode='demo')
   with patch.object(module.subprocess,'run',return_value=NS(stdout=key.hex().encode())):
    self.assertTrue(module.signed_execution_grant(root,config,1.5));self.assertFalse(module.signed_execution_grant(root,config,2))
    value=json.loads(file.read_bytes());value['message']['expires_ms']=3000;file.write_text(json.dumps(value));self.assertFalse(module.signed_execution_grant(root,config,1.5))
