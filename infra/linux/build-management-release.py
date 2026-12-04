#!/usr/bin/env python3
"""Build the accepted management API with the two account-limit source fixes.
Does not alter the separate frontend or normal checkout dist.
"""
import argparse,hashlib,json,os,shutil,subprocess,tarfile,time
from pathlib import Path
BASE='7d68249aa149513fa71dbda31bd0eb40ee911aa2'
ROOT=Path(__file__).resolve().parents[2]
OUT=Path('/var/lib/ea-cloud/validation/engine-management-build-20261117-final')
def main():
 parser=argparse.ArgumentParser();parser.add_argument('--refresh-candidate',action='store_true');args=parser.parse_args()
 if OUT.exists() and (OUT.is_symlink() or ((OUT/'manifest.json').exists() and not args.refresh_candidate)):raise ValueError('Validated or untrusted build destination exists')
 OUT.mkdir(mode=0o755,exist_ok=True)
 archive=subprocess.Popen(['git','-C',str(ROOT),'archive',BASE,'artifacts/api-server','lib/db','lib/api-zod','lib/api-spec','tsconfig.base.json'],stdout=subprocess.PIPE)
 with tarfile.open(fileobj=archive.stdout,mode='r|') as tar:tar.extractall(OUT,filter='data')
 if archive.wait()!=0:raise ValueError('Accepted source archive failed')
 for target,source in [(OUT/'node_modules',Path('/opt/ea-cloud/node_modules')),(OUT/'artifacts/api-server/node_modules',Path('/opt/ea-cloud/artifacts/api-server/node_modules')),(OUT/'lib/db/node_modules',Path('/opt/ea-cloud/lib/db/node_modules')),(OUT/'lib/api-zod/node_modules',Path('/opt/ea-cloud/lib/api-zod/node_modules'))]:
  if target.is_symlink():
   if target.resolve()!=source.resolve():raise ValueError('Unexpected build dependency link')
  else:target.symlink_to(source,target_is_directory=True)
 patches={}
 paths=['artifacts/api-server/src/lib/'+name for name in ['mt5-account-inventory.ts','mt5-provisioning.ts','mt5-provisioning-consumer.ts','mt5-provisioning-port.ts','mt5-provisioning-runtime.ts','observer-vps.ts','observer-execution.ts','copy-engine.ts','mt5-account-status.ts','mt5-endpoint.ts','release-mode.ts','signal-worker.ts','backend-lifecycle.ts','receiving-account.ts']]
 paths+=['artifacts/api-server/src/lib/ea-builder/'+name for name in ['contracts.ts','pending.ts','reconcile.ts','routing.ts']]
 paths+=['artifacts/api-server/src/routes/ea-builder.ts','lib/db/src/schema/observer-routing.ts']
 for name in paths:
  source=ROOT/name;target=OUT/name
  shutil.copy2(source,target);patches[name]=hashlib.sha256(source.read_bytes()).hexdigest()
 # An explicit write gate supplements the accepted management-only startup mode.
 app=OUT/'artifacts/api-server/src/app.ts'
 text=app.read_text();marker='app.use(requireApiOrigin);'
 if text.count(marker)!=1:raise ValueError('Accepted origin boundary changed')
 gate=r"""
app.use((req,res,next)=>{if(process.env.EA_MT5_MANAGEMENT_ONLY==='1'&&!['GET','HEAD','OPTIONS'].includes(req.method)&&(/^\/api\/(?:signals|robots)(?:\/|$)/.test(req.path)||/\/enable-copy\/?$/.test(req.path))){res.status(403).json({code:'FINANCIAL_EXECUTION_DISABLED'});return;}next();});
"""
 app.write_text(text.replace(marker,marker+gate))
 # Pin DB/Zod imports to the accepted source schema, not mutable workspace links.
 build=OUT/'artifacts/api-server/build.mjs';text=build.read_text();text=text.replace('    platform: "node",','    platform: "node",\n    alias:'+json.dumps({'@workspace/db':str(OUT/'lib/db/src/index.ts'),'@workspace/api-zod':str(OUT/'lib/api-zod/src/index.ts')})+',')
 build.write_text(text)
 subprocess.run(['/usr/bin/node',str(build)],cwd=OUT,check=True,timeout=120)
 bundle=OUT/'artifacts/api-server/dist/index.mjs'
 subprocess.run(['/usr/bin/node','--check',str(bundle)],check=True)
 report={'observed_at':time.time(),'base_commit':BASE,'source_patches':patches,'bundle':str(bundle),'sha256':hashlib.sha256(bundle.read_bytes()).hexdigest(),'frontend_changed':False,'financial_execution_enabled':False,'builder_sha256':hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),'management_app_sha256':hashlib.sha256(app.read_bytes()).hexdigest()}
 (OUT/'manifest.json').write_text(json.dumps(report,indent=2)+'\n');print(json.dumps(report))
if __name__=='__main__':main()
