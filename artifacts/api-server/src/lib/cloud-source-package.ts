import {unzipSync} from 'fflate';
import {createHash,randomBytes,randomUUID} from 'node:crypto';
import {db,robotBuildsTable,easTable} from '@workspace/db';
import {and,eq} from 'drizzle-orm';
import {licensedMentorBot} from './trade-comment';
import {toolkitPackage} from './ea-builder/package';
import {lockMentor} from './ea-builder/routing';

let revision:string|undefined;
export function cloudSourceTemplateRevision(){
 if(!revision){const p=toolkitPackage({id:'00000000-0000-4000-8000-000000000000',token:'eacr_'+'0'.repeat(64),origin:'https://eacloudhoster.online',name:'TemplateRevision',manager:'EA Cloud',existingObserver:true,sourceMagic:'0'});const files=unzipSync(p.bytes);revision=createHash('sha256').update(Object.entries(files).filter(([n])=>/\.(mq5|mqh)$/.test(n)).sort(([a],[b])=>a.localeCompare(b)).map(([n,b])=>n+createHash('sha256').update(b).digest('hex')).join('')).digest('hex');}return revision;
}
/** Private root installer only. Caller proves the original licensed Start first.
 * The token is capture-only and returned solely over the private host pipe.
 */
export async function cloudSourcePackage(owner:any,input:{sourceLogin:string;sourceServer:string;existingToken?:string}){
 const mentor=await licensedMentorBot(owner.owner_id);
 if(mentor.mentorId!==owner.mentor_id||!owner.sources.some((a:any)=>a.login===input.sourceLogin&&a.server===input.sourceServer))throw Error('MENTOR_SOURCE_NOT_READY');
 const token=input.existingToken??'eacr_'+randomBytes(32).toString('hex');
 if(!/^eacr_[a-f0-9]{64}$/.test(token))throw Error('SOURCE_CAPTURE_TOKEN_INVALID');
 const hash=createHash('sha256').update(token).digest('hex');
 const robot=await db.transaction(async tx=>{
  await lockMentor(tx,mentor.mentorId);
  const rows=await tx.select().from(robotBuildsTable).where(and(eq(robotBuildsTable.mentorId,mentor.mentorId),eq(robotBuildsTable.sourceAccount,input.sourceLogin),eq(robotBuildsTable.sourceServer,input.sourceServer))).for('update');
  if(input.existingToken){
   const existing=rows.find(r=>r.tokenHash===hash&&!r.revokedAt&&r.mode==='existing-observer');
   if(!existing)throw Error('SOURCE_CAPTURE_TOKEN_REVOKED_OR_MISMATCHED');
   await tx.update(robotBuildsTable).set({templateVersion:'cloud-master-account-v1'}).where(eq(robotBuildsTable.id,existing.id));
   return existing;
  }
  // Never replace an existing source's unknown/revoked credentials or create a
  // second active broadcaster because its local capture token was lost.
  if(rows.length)throw Error('SOURCE_CAPTURE_CREDENTIAL_RECOVERY_REQUIRED');
  let [ea]=await tx.select().from(easTable).where(and(eq(easTable.mentorId,mentor.mentorId),eq(easTable.name,mentor.botName))).limit(1);
  if(ea&&!ea.isActive)throw Error('MENTOR_SOURCE_DISABLED');
  if(!ea)[ea]=await tx.insert(easTable).values({mentorId:mentor.mentorId,name:mentor.botName,symbol:'*',lotSize:'0',description:'Connected master account source; client settings control execution.'}).returning();
  const [created]=await tx.insert(robotBuildsTable).values({id:randomUUID(),mentorId:mentor.mentorId,eaId:ea.id,displayName:mentor.botName,managerName:'EA Cloud',mode:'existing-observer',sourceMagic:'0',copyEnabled:false,sourceAccount:input.sourceLogin,sourceServer:input.sourceServer,templateVersion:'cloud-master-account-v1',tokenHash:hash}).returning();
  return created;
 });
 const artifact=toolkitPackage({id:robot.id,token,origin:'https://eacloudhoster.online',name:robot.displayName,manager:robot.managerName,existingObserver:true,sourceMagic:robot.sourceMagic});
 return {templateRevision:cloudSourceTemplateRevision(),botName:mentor.botName,robotId:robot.id,token,alreadyHealthy:robot.historyHealthy&&!!robot.lastHeartbeatAt&&Date.now()-new Date(robot.lastHeartbeatAt).getTime()<30000,packageBase64:artifact.bytes.toString('base64'),accountWide:true,financialOrders:0};
}
