import {spawnSync} from 'node:child_process';
import {createHash} from 'node:crypto';
import {readFileSync} from 'node:fs';
import {fileURLToPath,pathToFileURL} from 'node:url';

export const pagesInstallArgs=[
  '--filter','@workspace/ea-cloud...',
  '--filter','@workspace/ea-app...',
  // Shared schema is imported directly from source, not through workspace:*.
  '--filter','@workspace/api-zod...',
  'install','--frozen-lockfile','--prefer-offline','--prod=false',
  '--network-concurrency=4','--fetch-retries=4','--fetch-timeout=120000',
];
export function validatePagesInstallEnvironment(env){
  if(['1','true'].includes(env.CF_PAGES)&&!['1','true'].includes(env.SKIP_DEPENDENCY_INSTALL))
    throw Error('Set SKIP_DEPENDENCY_INSTALL=1 in Pages build variables before using the frontend-only installer.');
}
export function buildPagesCI({env=process.env,run=spawnSync,root=fileURLToPath(new URL('../',import.meta.url))}={}){
  validatePagesInstallEnvironment(env);
  const lock=new URL('../pnpm-lock.yaml',import.meta.url);
  const digest=()=>createHash('sha256').update(readFileSync(lock)).digest('hex');
  const before=digest();
  const installed=run('pnpm',pagesInstallArgs,{cwd:root,env,stdio:'inherit'});
  if(digest()!==before)throw Error('Frozen frontend installation changed pnpm-lock.yaml; refusing to build.');
  if(installed.error)throw installed.error;
  if(installed.status!==0)throw Error(`Frontend dependency installation failed (exit ${installed.status}); build was not started.`);
  const built=run(process.execPath,['scripts/build-pages.mjs'],{cwd:root,env,stdio:'inherit'});
  if(built.error)throw built.error;
  if(built.status!==0)throw Error(`Pages build failed (exit ${built.status}).`);
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href)buildPagesCI();
