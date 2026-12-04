#!/usr/bin/env python3
"""Install reviewed Start/Stop controller, disabled for Start; never changes stops."""
import argparse,hashlib,json,os,shutil,subprocess,tarfile,tempfile
from pathlib import Path

def run(args,**kw):return subprocess.run(args,check=True,**kw)
def main():
 p=argparse.ArgumentParser();p.add_argument('--app-checkout',required=True,type=Path);a=p.parse_args()
 if os.geteuid()!=0:raise RuntimeError('Root required')
 engine=Path(__file__).resolve().parents[2];app=a.app_checkout.resolve()
 for repo in [engine,app]:
  if subprocess.check_output(['git','-C',str(repo),'status','--porcelain']).strip():raise RuntimeError('Commit reviewed changes first')
 sha=lambda repo:subprocess.check_output(['git','-C',str(repo),'rev-parse','HEAD'],text=True).strip()
 if subprocess.run(['systemctl','is-active','--quiet','ea-copy-engine']).returncode==0:raise RuntimeError('Drain active execution session before deployment')
 if subprocess.check_output(['systemctl','list-units','ea-engine-worker@*.service','--state=active','--no-legend'],text=True).strip():raise RuntimeError('Active SDK session: stop through original owner first')
 stopdir=Path('/etc/ea-cloud/acceptance');stops={n:hashlib.sha256((stopdir/n).read_bytes()).hexdigest() for n in ['XAUUSD.STOP','XAUUSD.CLEANUP_STOP']}
 release=Path('/opt/ea-cloud/releases')/('bot-controller-'+sha(engine)[:12]+'-'+sha(app)[:12])
 if release.exists():raise RuntimeError('Immutable release already exists')
 release.mkdir(mode=0o755)
 with tempfile.TemporaryFile() as f:
  run(['git','-C',str(engine),'archive','HEAD','infra/provisioning','infra/linux','vps-mt5-service'],stdout=f);f.seek(0)
  with tarfile.open(fileobj=f) as t:t.extractall(release,filter='data')
 dist=release/'artifacts/api-server/dist';dist.parent.mkdir(parents=True)
 shutil.copytree(app/'artifacts/api-server/dist',dist)
 # Use original active authenticated binding with strict TLS, no migration replay.
 env=dict(os.environ,EA_ENGINE_DATABASE_CONFIG='/etc/ea-cloud/production-compatibility/active.json')
 script="""import{readFileSync}from'node:fs';import{createRequire}from'node:module';const pg=createRequire(process.cwd()+'/lib/db/package.json')('pg');const b=JSON.parse(readFileSync(process.env.EA_ENGINE_DATABASE_CONFIG));const u=new URL(b.DATABASE_URL);u.searchParams.set('sslmode','verify-full');const c=new pg.Client({connectionString:u.href});await c.connect();try{const r=await c.query("SELECT to_regclass('ea_bot_commands') commands,to_regclass('ea_bot_runtime') runtime");if(!r.rows[0].commands||!r.rows[0].runtime)await c.query(readFileSync(process.argv[1],'utf8'));console.log('BOT_COMMAND_SCHEMA_READY');}finally{await c.end();}"""
 run(['node','--input-type=module','-e',script,str(app/'migrations/20261128_bot_execution_commands.sql')],cwd=app,env=env)
 units=Path('/etc/systemd/system')
 for name in ['ea-bot-session-controller.service','ea-bot-session-controller.timer','ea-provisioning-intent-consumer.service','ea-provisioning-intent-consumer.timer','ea-demo-stop-restoration.service']:
  text=(release/'infra/linux'/name).read_text().replace('REPLACE_RELEASE',release.name);(units/name).write_text(text)
 drop=units/'ea-copy-engine.service.d';drop.mkdir(exist_ok=True)
 (drop/'30-bot-controller.conf').write_text('[Service]\nLoadCredential=\nLoadCredential=backend.json:/etc/ea-cloud/production-compatibility/active.json\nLoadCredential=engine-router-token:/etc/ea-cloud/engine-router/router-token\nLoadCredential=copy-authorization:/etc/ea-cloud/copy-engine/authorization.json\nExecStart=\nExecStart=/usr/bin/node '+str(dist/'lib/standalone-copy-engine.mjs')+'\nTimeoutStopSec=75\n')
 run(['systemctl','daemon-reload']);run(['systemd-analyze','verify',str(units/'ea-bot-session-controller.service'),str(units/'ea-bot-session-controller.timer')])
 run(['systemctl','start','ea-bot-session-controller.service']);run(['systemctl','enable','--now','ea-bot-session-controller.timer'])
 run(['systemctl','start','ea-provisioning-intent-consumer.service']);run(['systemctl','enable','--now','ea-provisioning-intent-consumer.timer'])
 run(['systemctl','enable','--now','ea-demo-stop-restoration.service'])
 assert stops=={n:hashlib.sha256((stopdir/n).read_bytes()).hexdigest() for n in stops}
 manifest={'engine_commit':sha(engine),'application_commit':sha(app),'release':str(release),'start_enabled':False,'stops_unchanged':True,'orders_submitted':0,'bundles':{n:hashlib.sha256((dist/n).read_bytes()).hexdigest() for n in ['lib/bot-session-host.mjs','lib/standalone-copy-engine.mjs']}}
 (release/'deployment.json').write_text(json.dumps(manifest,indent=2)+'\n');print(json.dumps(manifest))
if __name__=='__main__':main()
