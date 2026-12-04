import json,tempfile,time,unittest,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from execution_gates import publish_stop_mirror,mirrored_stop_active
class Tests(unittest.TestCase):
 def test_unverified_or_missing_directory_cannot_clear_mirror_gate(self):
  with tempfile.TemporaryDirectory() as root:
   p=Path(root);stops=p/'stops';stops.mkdir();mirror=p/'state.json';names=[stops/'XAUUSD.STOP',stops/'XAUUSD.CLEANUP_STOP']
   data=publish_stop_mirror(p,names);self.assertTrue(data['directory_verified']);self.assertFalse(mirrored_stop_active(mirror,require_directory_verified=True))
   data.pop('directory_verified');mirror.write_text(json.dumps(data));self.assertTrue(mirrored_stop_active(mirror,require_directory_verified=True))
   stops.rmdir();data=publish_stop_mirror(p,names);self.assertFalse(data['directory_verified']);self.assertTrue(mirrored_stop_active(mirror,require_directory_verified=True))
 def test_real_stop_and_stale_attestation_remain_closed(self):
  with tempfile.TemporaryDirectory() as root:
   p=Path(root);names=[p/'XAUUSD.STOP',p/'XAUUSD.CLEANUP_STOP'];names[0].touch();publish_stop_mirror(p,names)
   self.assertTrue(mirrored_stop_active(p/'state.json',require_directory_verified=True));names[0].unlink();publish_stop_mirror(p,names,now=time.time()-10)
   self.assertTrue(mirrored_stop_active(p/'state.json',require_directory_verified=True))
