"""Disposable stop files and simulated systemd calls; never touches real gates."""
import importlib.util,tempfile,unittest,subprocess,os,stat
from pathlib import Path
from types import SimpleNamespace as NS
spec=importlib.util.spec_from_file_location('restoration',Path(__file__).resolve().parents[1]/'linux/demo-stop-restoration.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
class StopRestorationTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);base=Path(self.tmp.name);self.stops=base/'stops';self.stops.mkdir();self.calls=[]
  for n in m.NAMES:(self.stops/n).write_bytes(('ORIGINAL '+n).encode())
  def run(args,**kw):self.calls.append(args);return NS(stdout=b'',returncode=0)
  self.guard=m.Restoration(base/'private',self.stops,run=run,boot='first-boot');self.guard.protected()
 def test_arm_never_clears_stops_or_authorizes_execution(self):
  result=self.guard.arm(3600);self.assertFalse(result['stops_cleared']);self.assertFalse(result['execution_authorized']);self.assertTrue(all((self.stops/n).exists() for n in m.NAMES));self.assertTrue(any('--on-active=3600s' in c for c in self.calls))
 def test_deadline_restores_exact_retired_markers(self):
  self.guard.arm(30)
  for n in m.NAMES:(self.stops/n).unlink()
  mask=os.umask(0o077)
  try:self.assertTrue(self.guard.restore('deadline')['restored'])
  finally:os.umask(mask)
  for n in m.NAMES:self.assertEqual(stat.S_IMODE((self.stops/n).stat().st_mode),0o644)
  for n in m.NAMES:self.assertEqual((self.stops/n).read_bytes(),('ORIGINAL '+n).encode())
  self.assertIsNone(self.guard.state())
 def test_existing_newer_operator_stop_is_never_overwritten(self):
  self.guard.arm(30);(self.stops/m.NAMES[0]).write_bytes(b'NEW OPERATOR STOP');(self.stops/m.NAMES[1]).unlink();self.guard.restore('operator');self.assertEqual((self.stops/m.NAMES[0]).read_bytes(),b'NEW OPERATOR STOP')
 def test_reboot_restores_without_unattended_resume_or_duration_extension(self):
  self.guard.arm(3600)
  for n in m.NAMES:(self.stops/n).unlink()
  self.assertFalse(self.guard.restore('same-boot',boot_only=True)['restored']);self.guard.boot='new-boot';self.assertTrue(self.guard.restore('boot',boot_only=True)['restored'])
 def test_rearm_cannot_extend_an_existing_window(self):
  self.guard.arm(30)
  with self.assertRaises(ValueError):self.guard.arm(3600)
  self.assertEqual(len([c for c in self.calls if c[0]=='systemd-run']),1)
 def test_timer_failure_restores_and_retires_pending_state(self):
  def fail(args,**kw):
   if args[0]=='systemd-run':raise subprocess.CalledProcessError(1,args)
   return NS(stdout=b'',returncode=0)
  self.guard.run=fail
  with self.assertRaises(ValueError):self.guard.arm(30)
  self.assertIsNone(self.guard.state());self.assertTrue(all((self.stops/n).exists() for n in m.NAMES))
if __name__=='__main__':unittest.main()
