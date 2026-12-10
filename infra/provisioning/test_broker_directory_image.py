import importlib.util,tempfile,unittest,json
from pathlib import Path
s=importlib.util.spec_from_file_location('public_assets',Path(__file__).with_name('prepare-broker-directory-image.py'));m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
class Tests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.images=self.root/'images';self.images.mkdir();self.base=self.images/'approved';(self.base/'python').mkdir(parents=True);(self.base/'terminal').mkdir();(self.base/'python/python.exe').write_bytes(b'MZfixture');(self.base/'terminal/terminal64.exe').write_bytes(b'MZterminal')
  self.public=self.root/'broker';self.public.mkdir();(self.public/'servers.dat').write_bytes(b'public-directory-only');(self.public/'accounts.dat').write_bytes(b'MUST_NEVER_COPY_SECRET');(self.public/'Password.ini').write_text('MUST_NEVER_COPY_SECRET');self.compiler=self.root/'compiler.exe';self.compiler.write_bytes(b'MZpublic-compiler')
 def tearDown(self):self.tmp.cleanup()
 def test_all_configured_brokers_get_only_public_directory_and_programs(self):
  for broker in sorted(m.ALLOWED):
   v=m.publish(broker,self.base,self.public/'servers.dat',self.compiler,self.images);image=Path(v['image']);self.assertFalse(v['account_profiles_or_prefixes_copied']);self.assertIn('terminal/Config/servers.dat',v['manifest']);self.assertIn('terminal/MetaEditor64.exe',v['manifest'])
   for p in image.rglob('*'):
    if p.is_file():self.assertNotIn(b'MUST_NEVER_COPY_SECRET',p.read_bytes())
   self.assertFalse((image/'wine').exists());self.assertFalse((image/'terminal/Config/accounts.dat').exists())
 def test_symlink_and_non_directory_payload_are_rejected(self):
  link=self.root/'servers.dat';link.symlink_to(self.public/'servers.dat')
  with self.assertRaises(ValueError):m.publish('exness',self.base,link,self.compiler,self.images)
  with self.assertRaises(ValueError):m.publish('exness',self.base,self.public/'accounts.dat',self.compiler,self.images)
 def test_existing_image_cannot_be_overwritten(self):
  args=('exness',self.base,self.public/'servers.dat',self.compiler,self.images);m.publish(*args)
  with self.assertRaises(ValueError):m.publish(*args)
if __name__=='__main__':unittest.main()
