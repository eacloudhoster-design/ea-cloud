import importlib.util,json,sqlite3,tempfile,unittest,hashlib
from pathlib import Path
from unittest.mock import patch
spec=importlib.util.spec_from_file_location('enrollment',Path(__file__).with_name('engine-enrollment.py'));m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.config=self.root/'config.json';self.slot={'id':'ss-fixture','home':'/var/lib/ea-cloud/selfservice-accounts/ss-fixture'}
  self.cfg={'login':123,'server':'ExactDemo','broker':'justmarkets','role':'mentor','account_mode':'demo'};self.record={'login':123,'server':'ExactDemo','broker':'justmarkets','role':'mentor','mode':'demo','owner_kind':'mentor','owner_id':7};self.state=self.root/'allocations.sqlite3'
  account=hashlib.sha256(json.dumps(['123','ExactDemo'],sort_keys=True,separators=(',',':')).encode()).hexdigest()
  with sqlite3.connect(self.state) as d:d.executescript('CREATE TABLE allocations(request TEXT,account TEXT,owner TEXT,slot TEXT,state TEXT);CREATE TABLE runtime_slots(id TEXT,config TEXT)');d.execute('INSERT INTO allocations VALUES(?,?,?,?,?)',['request',account,json.dumps(['mentor',7]),'ss-fixture','verified_readonly']);d.execute('INSERT INTO runtime_slots VALUES(?,?)',['ss-fixture',json.dumps(self.slot)])
  self.config.write_text(json.dumps({'state_root':str(self.root),'slots':[]}));self.config.chmod(0o600)
  current=self
  class Host:
   def __init__(self,c):pass
   def decrypt(self,name,path):return json.dumps(current.cfg) if name=='account.json' else 'fixture-only'
  self.host=Host
 def tearDown(self):self.tmp.cleanup()
 def test_dynamic_slot_read_without_allocator_writes(self):
  statements=[];connect=sqlite3.connect
  def readonly(database,**kw):
   self.assertTrue(database.endswith('?mode=ro'));self.assertTrue(kw.get('uri'));db=connect(database,**kw);db.set_trace_callback(statements.append);return db
  with patch.object(m.sqlite3,'connect',side_effect=readonly):alias,cfg,password,home=m.dynamic_source(self.record,self.config,self.host)
  self.assertEqual(alias,'ss-fixture');self.assertTrue(all(s.startswith('SELECT') for s in statements));self.assertEqual(password,'fixture-only')
 def test_another_owner_refused(self):
  with self.assertRaises(ValueError):m.dynamic_source(self.record|{'owner_id':9},self.config,self.host)
 def test_unverified_allocation_refused(self):
  with sqlite3.connect(self.state) as db:db.execute("UPDATE allocations SET state='stopped_retained'")
  with self.assertRaises(ValueError):m.dynamic_source(self.record,self.config,self.host)
 def test_changed_identity_refused(self):
  self.cfg['login']=124
  with self.assertRaises(ValueError):m.dynamic_source(self.record,self.config,self.host)
 def test_unsafe_home_refused(self):
  self.slot['home']='/another/account'
  with sqlite3.connect(self.state) as db:db.execute('UPDATE runtime_slots SET config=?',[json.dumps(self.slot)])
  with self.assertRaises(ValueError):m.dynamic_source(self.record,self.config,self.host)
if __name__=='__main__':unittest.main()
