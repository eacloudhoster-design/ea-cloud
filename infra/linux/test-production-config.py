import importlib.util,os,tempfile,unittest
from pathlib import Path
spec=importlib.util.spec_from_file_location('config',Path(__file__).with_name('production-config.py'))
m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class ConfigurationTests(unittest.TestCase):
 def test_remote_only_and_no_embedded_credentials(self):
  self.assertEqual(m.remote_repository('s3:https://storage.example/bucket'),'s3:https://storage.example/bucket')
  for value in ['/tmp/local','s3:https://localhost/bucket','rest:https://user:password@storage.example/','s3:https://storage.example/bucket?token=secret']:
   with self.assertRaises(ValueError):m.remote_repository(value)
 def test_private_atomic_replacement_retains_original(self):
  with tempfile.TemporaryDirectory() as directory:
   path=Path(directory)/'private.env';m.atomic_private(path,'first');m.atomic_private(path,'second')
   self.assertEqual(path.read_text(),'second');self.assertEqual(path.stat().st_mode&0o777,0o600)
   self.assertEqual(next(Path(directory).glob('*.before-*')).read_text(),'first')
 def test_environment_rejects_multiline(self):
  with self.assertRaises(ValueError):m.environment({'KEY':'value\nINJECTED=1'})
if __name__=='__main__':unittest.main()
