"""Healthy capture-only source reuse; stale/changed evidence must use full setup."""
import importlib.util,json,sys,tempfile,time,unittest,hashlib,datetime
from pathlib import Path
from types import SimpleNamespace as NS
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'vps-mt5-service'))
import session_authority
spec=importlib.util.spec_from_file_location('source_reuse',Path(__file__).with_name('cloud-source-installer.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class SourceReuseTests(unittest.TestCase):
 def test_only_current_account_bound_capture_is_reused(self):
  with tempfile.TemporaryDirectory() as tmp:
   root=Path(tmp);directory=root/'source-one';directory.mkdir();home=root/'home';home.mkdir();token='eacr_'+'a'*64
   cfg=dict(broker='xm',login=21,server='Fixture',role='mentor',terminal_path='Z:\\fixture\\terminal64.exe',journal_path='Z:\\fixture\\journal.db')
   (directory/'account.json').write_text(json.dumps(cfg));(directory/'host.json').write_text(json.dumps(dict(home=str(home),terminal_unit='ea-terminal.service')))
   saved=dict(token=token,template_revision='revision',bot_name='Mentor Bot');(directory/'source-observer.json').write_text(json.dumps(saved));(directory/'source-startup.json').write_text(json.dumps(dict(login=21,server='Fixture',expert='EACloudMaster\\Capture',symbol='EURUSD')))
   row=dict(source_account='21',source_server='Fixture',revoked_at=None,history_healthy=True,token_hash=hashlib.sha256(token.encode()).hexdigest(),last_heartbeat_at=datetime.datetime.now(datetime.timezone.utc).isoformat())
   owner=dict(mentor_id=1,sources=[dict(login='21',server='Fixture')],sourceObservers=[row],sourceTemplateRevision='revision',sourceBotName='Mentor Bot')
   class DB:
    def __enter__(self):return self
    def __exit__(self,*a):pass
    def execute(self,*a):return [('source-one',)]
   def package(*a,**k):raise ValueError('PACKAGE_REQUIRED')
   c=NS(root=root,active=lambda unit:True,db=package)
   with patch.dict(m.os.environ,EA_BOT_AUTHORIZATION_MODE='authenticated'),patch.object(m.sqlite3,'connect',lambda *a,**k:DB()),patch.object(m.pwd,'getpwnam',lambda *a:NS(pw_dir=str(home),pw_uid=home.stat().st_uid)),patch.object(session_authority,'private_file',lambda p:p.read_bytes()):
    result=m.install(c,dict(id='command',owner_id=3),owner);self.assertEqual(result,dict(sources_installed=1,financial_orders=0))
    for field,value in [('history_healthy',False),('token_hash','bad'),('last_heartbeat_at','2000-01-01T00:00:00+00:00')]:
     original=row[field];row[field]=value
     with self.assertRaisesRegex(ValueError,'PACKAGE_REQUIRED'):m.install(c,dict(id='command',owner_id=3),owner)
     row[field]=original
    owner['sourceTemplateRevision']='changed'
    with self.assertRaisesRegex(ValueError,'PACKAGE_REQUIRED'):m.install(c,dict(id='command',owner_id=3),owner)

class PermitFileModeTests(unittest.TestCase):
 def test_controller_private_umask_keeps_only_designated_reader_group_access(self):
  import os,stat
  spec=importlib.util.spec_from_file_location('copy_publish_mode',ROOT/'infra/linux/copy-session-authority.py');a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)
  with tempfile.TemporaryDirectory() as tmp:
   directory=Path(tmp);original=Path
   def mapped(value):return directory if str(value)=='/run/ea-cloud-execution-gate' else original(value)
   old=os.umask(0o077)
   try:
    with patch.object(a,'Path',mapped):a.publish_live_permit(dict(protocol='ea-copy-session-idle-v1',confirmed=True,issued_at=time.time(),accounts=[]))
   finally:os.umask(old)
   mode=(directory/'receiving-permit.json').stat()
   self.assertEqual(stat.S_IMODE(mode.st_mode),0o640);self.assertEqual(mode.st_uid,0)

class FreshOwnershipFrameTests(unittest.TestCase):
 def test_fresh_root_copy_facts_cannot_be_stale_future_ambiguous_or_wrong_role(self):
  spec=importlib.util.spec_from_file_location('copy_fresh_frame',ROOT/'infra/linux/copy-session-authority.py');a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)
  row=dict(login=1,server='Fixture',owner_kind='client',role='client',owner_id=2)
  value=dict(protocol='ea-fresh-copy-owners-v1',observed_at=200,accounts=[row]);self.assertEqual(a.fresh_ownership_frame(value,201),[row])
  for bad in [value|dict(observed_at=190),value|dict(observed_at=220),value|dict(accounts=[row,row]),value|dict(accounts=[row|dict(owner_kind='mentor')]),value|dict(accounts=[row|dict(login=True)])]:
   with self.assertRaises(ValueError):a.fresh_ownership_frame(bad,201)

 def test_an_available_peer_cannot_make_a_missing_target_appear_ready(self):
  spec=importlib.util.spec_from_file_location('copy_required_target',ROOT/'infra/linux/copy-session-authority.py');a=importlib.util.module_from_spec(spec);spec.loader.exec_module(a)
  sessions=[dict(login=1,server='Fixture')];identity=hashlib.sha256(json.dumps([1,'Fixture'],separators=(',',':')).encode()).hexdigest()
  a.require_receiving_identities(sessions,[identity])
  wrong=hashlib.sha256(json.dumps([2,'Fixture'],separators=(',',':')).encode()).hexdigest()
  with self.assertRaisesRegex(ValueError,'REQUIRED_RECEIVING_ACCOUNT_UNAVAILABLE'):a.require_receiving_identities(sessions,[wrong])
