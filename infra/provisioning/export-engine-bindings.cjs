/** Root read-only ownership export. Broker reachability never revokes ownership. */
const fs=require('fs'),crypto=require('crypto');
const identity=r=>crypto.createHash('sha256').update(JSON.stringify([Number(r.login),r.server])).digest('hex');
function owner(r){return {identity:identity(r),login:Number(r.login),server:r.server,broker:r.broker,role:r.account_role,mode:r.account_mode,owner_kind:r.owner_kind,owner_id:r.owner_id};}
function mergeOwnershipRows(inventory,legacy){
 const found=new Map(),conflicts=new Set();
 for(const r of [...inventory,...legacy]){const key=identity(r),old=found.get(key);if(old&&(old.owner_kind!==r.owner_kind||old.owner_id!==r.owner_id||old.account_role!==r.account_role)){conflicts.add(key);continue;}if(!old)found.set(key,r);}
 return {rows:[...found].filter(([key])=>!conflicts.has(key)).map(([,row])=>row),conflicts:conflicts.size};
}
function approvedIdentity(rows,id){if(!/^[a-f0-9]{64}$/.test(id))throw Error('INVALID_ACCOUNT_IDENTITY');return rows.filter(r=>identity(r)===id).map(owner);}
async function collectSnapshot(rows,verify,{cursor=0,budgetMs=15000,parallel=8,clock=Date.now}={}){
 const approved=rows.map(owner),verified=[],unavailable=[];let claimed=0,completed=0;
 const start=rows.length?cursor%rows.length:0,deadline=clock()+budgetMs;
 async function consume(){
  while(claimed<rows.length&&clock()<deadline){
   const index=(start+claimed++)%rows.length,r=rows[index];
   try{
    const proof=await verify(r,Math.max(1,Math.min(18000,deadline-clock())));
    if(proof.success!==true||proof.connected!==true||proof.simulation!==false||typeof proof.execution_enabled!=='boolean'||proof.login!==Number(r.login)||proof.server!==r.server||(r.broker!=null&&proof.broker!==r.broker)||!['deriv','exness','justmarkets','xm','rcg'].includes(proof.broker)||proof.role!==r.account_role||(r.account_mode!=null&&proof.account_mode!==r.account_mode)||!['demo','live'].includes(proof.account_mode)||(proof.owner_kind!==undefined&&(proof.owner_kind!==r.owner_kind||proof.owner_id!==r.owner_id)))throw Error();
    verified.push({...owner(r),broker:proof.broker,mode:proof.account_mode,verified_at:clock()/1000,owner_approved:true});
   }catch{unavailable.push(identity(r));}finally{completed++;}
  }
 }
 await Promise.all(Array.from({length:Math.min(parallel,rows.length)},consume));
 return {protocol:'ea-original-owner-snapshot-v2',observed_at:clock()/1000,approved,verified,unavailable,attempted:completed,next_cursor:rows.length?(start+claimed)%rows.length:0};
}
function loadBackendBinding(path=process.env.EA_ENGINE_DATABASE_CONFIG||'/etc/ea-cloud/production-compatibility/active.json'){
 const fd=fs.openSync(path,fs.constants.O_RDONLY|fs.constants.O_NOFOLLOW);
 try{const m=fs.fstatSync(fd);if(!m.isFile()||m.uid!==0||(m.mode&0o077)!==0||m.size>32768)throw Error('PRIVATE_BACKEND_BINDING_REQUIRED');const binding=JSON.parse(fs.readFileSync(fd,'utf8'));const url=new URL(binding.DATABASE_URL);if(!['postgres:','postgresql:'].includes(url.protocol)||typeof binding.SESSION_SECRET!=='string'||binding.SESSION_SECRET.length<16)throw Error('PRIVATE_BACKEND_BINDING_REQUIRED');return binding;}finally{fs.closeSync(fd);}
}
async function main(){
 if(process.getuid()!==0)throw Error();
 const {Client}=require('/opt/ea-cloud/node_modules/.pnpm/pg@8.20.0/node_modules/pg');
 const binding=loadBackendBinding(),url=new URL(binding.DATABASE_URL);url.searchParams.set('sslmode','verify-full');
 const c=new Client({connectionString:url.href,connectionTimeoutMillis:10000,statement_timeout:10000});let rows,conflicts=0;
 try{
  await c.connect();
  const snapshot=(await c.query(`SELECT coalesce((SELECT json_agg(row_to_json(q)) FROM (SELECT i.* FROM mt5_account_inventory i LEFT JOIN users m ON i.owner_kind='mentor' AND m.id=i.owner_id LEFT JOIN app_access a ON i.owner_kind='client' AND a.id=i.owner_id LEFT JOIN users parent ON parent.id=a.mentor_id WHERE i.state='linked' AND ((i.owner_kind='mentor' AND m.status='approved' AND m.role IN ('mentor','superadmin')) OR (i.owner_kind='client' AND a.status='approved' AND parent.status='approved' AND parent.role IN ('mentor','superadmin'))) ORDER BY i.id) q),'[]'::json) AS inventory,
coalesce((SELECT json_agg(row_to_json(q)) FROM (SELECT c.mt5_login login,c.mt5_server server,CASE WHEN lower(c.mt5_broker) IN ('deriv','exness','justmarkets','xm','rcg') THEN lower(c.mt5_broker) ELSE NULL END broker,NULL::text account_mode,c.encrypted_mt5_password encrypted_password,'client' owner_kind,c.client_id owner_id,'client' account_role FROM client_settings c JOIN app_access a ON a.id=c.client_id JOIN users p ON p.id=a.mentor_id WHERE c.mt5_connected=true AND c.mt5_login IS NOT NULL AND c.mt5_server IS NOT NULL AND c.encrypted_mt5_password IS NOT NULL AND a.status='approved' AND p.status='approved' AND p.role IN ('mentor','superadmin') AND NOT EXISTS(SELECT 1 FROM mt5_account_inventory i WHERE i.login=c.mt5_login AND i.server=c.mt5_server)) q),'[]'::json) AS clients,
coalesce((SELECT json_agg(row_to_json(q)) FROM (SELECT m.mt5_login::text login,m.mt5_server server,NULL::text broker,NULL::text account_mode,to_jsonb(m)->>'encrypted_mt5_password' encrypted_password,'mentor' owner_kind,m.mentor_id owner_id,'mentor' account_role FROM mt5_connections m JOIN users u ON u.id=m.mentor_id WHERE m.status='connected' AND u.status='approved' AND u.role IN ('mentor','superadmin') AND to_jsonb(m)->>'encrypted_mt5_password' IS NOT NULL AND NOT EXISTS(SELECT 1 FROM mt5_account_inventory i WHERE i.login=m.mt5_login::text AND i.server=m.mt5_server) ORDER BY m.connected_at DESC) q),'[]'::json) AS mentors`)).rows[0];
  ({rows,conflicts}=mergeOwnershipRows(snapshot.inventory,[...snapshot.clients,...snapshot.mentors]));
 }finally{await c.end();}
 // Ownership is a fresh database fact; connectivity is separately checked by
 // the signed worker before any dispatch. Do not launch SDK readers here.
 if(process.argv[2]==='--owned-identities'&&process.argv.length===3){const ids=JSON.parse(fs.readFileSync(0,'utf8'));if(!Array.isArray(ids)||ids.some(v=>typeof v!=='string'||!(/^[a-f0-9]{64}$/).test(v)))throw Error();const allowed=new Set(ids);process.stdout.write(JSON.stringify(rows.filter(r=>allowed.has(identity(r))).map(owner)));return;}
 if(process.argv[2]==='--owned-identity'&&process.argv.length===4){process.stdout.write(JSON.stringify(approvedIdentity(rows,process.argv[3])));return;}
 const snapshot=process.argv[2]==='--snapshot';let cursor=0;
 if(snapshot){if(process.argv.length!==4||!/^\d+$/.test(process.argv[3]))throw Error();cursor=Number(process.argv[3]);}
 else if(process.argv[2]==='--identity'&&process.argv.length===4&&/^[a-f0-9]{64}$/.test(process.argv[3]))rows=rows.filter(r=>identity(r)===process.argv[3]);
 else if(process.argv[2]==='--identities'&&process.argv.length===3){
  const ids=JSON.parse(fs.readFileSync(0,'utf8'));if(!Array.isArray(ids)||ids.some(v=>typeof v!=='string'||!(/^[a-f0-9]{64}$/).test(v)))throw Error();const allowed=new Set(ids);rows=rows.filter(r=>allowed.has(identity(r)));
 }
 else if(process.argv.length!==2)throw Error();
 const token=fs.readFileSync('/etc/ea-cloud/readonly-relay/relay-token','utf8').trim(),key=crypto.scryptSync(binding.SESSION_SECRET,'ea-cloud-mt5pass-salt-v1',32);
 const result=await collectSnapshot(rows,async(r,timeout)=>{
  const [iv,tag,data]=r.encrypted_password.split(':'),d=crypto.createDecipheriv('aes-256-gcm',key,Buffer.from(iv,'hex'));d.setAuthTag(Buffer.from(tag,'hex'));
  const password=Buffer.concat([d.update(Buffer.from(data,'hex')),d.final()]).toString('utf8');
  const response=await fetch('http://127.0.0.1:8005/observer/account-status',{method:'POST',redirect:'error',headers:{'Content-Type':'application/json',Authorization:'Bearer '+token},body:JSON.stringify({login:Number(r.login),server:r.server,password}),signal:AbortSignal.timeout(timeout)});
  if(!response.ok)throw Error();return response.json();
 },{cursor});
 process.stdout.write(JSON.stringify(snapshot?{...result,ownership_conflicts:conflicts}:result.verified));
}
module.exports={collectSnapshot,identity,mergeOwnershipRows,loadBackendBinding,approvedIdentity};
if(require.main===module)main().catch(()=>{process.stderr.write('ORIGINAL_OWNERSHIP_EXPORT_UNAVAILABLE\n');process.exitCode=1});
