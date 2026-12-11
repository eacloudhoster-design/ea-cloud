#!/usr/bin/env python3
"""Run offline engine tests in an owned, resource-bounded simulation workspace.

No application sessions, MT5 credentials or production journals are copied.
Native Windows and financial execution are not claimed by these tests.
"""
import argparse,json,os,pwd,shutil,subprocess,time
from pathlib import Path

def main():
 p=argparse.ArgumentParser(description=__doc__);p.add_argument('--python',type=Path,default=Path('/opt/ea-cloud/infra/linux/.venv/bin/python'));p.add_argument('--user',default='ea-simulation');p.add_argument('--output-dir',type=Path,default=Path('/var/lib/ea-cloud/validation'));a=p.parse_args()
 if os.geteuid()!=0:raise SystemExit('ROOT_OPERATOR_REQUIRED_FOR_ISOLATED_TEST_SETUP')
 user=pwd.getpwnam(a.user)
 if user.pw_uid==0:raise SystemExit('UNPRIVILEGED_TEST_USER_REQUIRED')
 source=Path(__file__).resolve().parents[2];base=Path(user.pw_dir);root=base/('core-suite-'+str(time.time_ns()));root.mkdir(mode=0o700)
 for name in ['vps-mt5-service','tools','infra/linux','infra/provisioning']:
  shutil.copytree(source/name,root/name,ignore=shutil.ignore_patterns('__pycache__','.venv'))
 runtime=root/'runtime';(runtime/'bin').mkdir(parents=True);shutil.copy2(a.python.resolve(),runtime/'bin/python');shutil.copy2(a.python.parent.parent/'pyvenv.cfg',runtime/'pyvenv.cfg')
 version=subprocess.check_output([str(a.python),'-c','import sys;print(f"python{sys.version_info.major}.{sys.version_info.minor}")'],text=True).strip();(runtime/'lib'/version).mkdir(parents=True);(runtime/'lib'/version/'site-packages').symlink_to(a.python.parent.parent/'lib'/version/'site-packages',target_is_directory=True)
 for directory,dirs,files in os.walk(root,followlinks=False):
  os.chown(directory,user.pw_uid,user.pw_gid);os.chmod(directory,0o700)
  for name in files:
   file=Path(directory)/name;os.chown(file,user.pw_uid,user.pw_gid);file.chmod(0o700 if file==runtime/'bin/python' else 0o600)
 runner=root/'run-suite.py';runner.write_text("import unittest,sys\nfrom pathlib import Path\ndef main():\n root=Path(__file__).parent/'vps-mt5-service/tests';sys.path.insert(0,str(root));sys.path.insert(0,str(root.parent));privileged={'test_execution_gates','test_stop_directory_attestation','test_engine_inventory'};modules=sorted(p.stem for p in root.glob('test*.py') if (p.stem in privileged)==('--root' in sys.argv));suite=unittest.TestSuite(unittest.defaultTestLoader.loadTestsFromName(m) for m in modules);return not unittest.TextTestRunner(verbosity=1).run(suite).wasSuccessful()\nif __name__=='__main__':raise SystemExit(main())\n");os.chown(runner,user.pw_uid,user.pw_gid);runner.chmod(0o600)
 a.output_dir.mkdir(mode=0o700,exist_ok=True);report={'workspace':str(root),'financial_orders':0,'native_windows_acceptance_claimed':False}
 isolated=['systemd-run','--quiet','--wait','--collect','--pipe','--unit=ea-core-regression-'+str(time.time_ns()),'-p','User='+a.user,'-p','WorkingDirectory='+str(root),'-p','CPUQuota=100%','-p','MemoryHigh=384M','-p','MemoryMax=640M','-p','TasksMax=128','-p','RuntimeMaxSec=1200','-p','KillMode=control-group','-p','ProtectSystem=strict','-p','ProtectHome=yes','-p','PrivateTmp=yes','-p','ReadWritePaths='+str(root)+' /tmp','/usr/bin/env','PYTHONDONTWRITEBYTECODE=1',str(runtime/'bin/python'),str(runner)]
 for name,args in [('unprivileged',isolated),('root',[str(a.python),str(runner),'--root'])]:
  log=a.output_dir/('core-engine-'+name+'.log')
  with log.open('w') as stream:report[name]=subprocess.run(args,cwd=root,stdout=stream,stderr=subprocess.STDOUT).returncode
  log.chmod(0o600)
 path=a.output_dir/'CORE_ENGINE_REGRESSION_RUN.json';path.write_text(json.dumps(report,indent=2));path.chmod(0o600);print(json.dumps(report));raise SystemExit(any(report[k] for k in ['unprivileged','root']))
if __name__=='__main__':main()
