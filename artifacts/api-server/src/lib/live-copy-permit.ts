import {readFileSync,lstatSync} from 'node:fs';
import {dirname} from 'node:path';
export const LIVE_COPY_PERMIT='/run/ea-cloud-execution-gate/receiving-permit.json';
export function validateReceivingPermit(value:any,now=Date.now()/1000){
 if(value?.protocol==='ea-copy-session-idle-v1'&&value.confirmed===true&&Number.isFinite(value.issued_at)&&value.issued_at<=now&&Array.isArray(value.accounts)&&value.accounts.length===0)return {...value,idle:true};
 if(value?.protocol!=='ea-copy-session-v1'||value.confirmed!==true||!Number.isFinite(value.issued_at)||!Number.isFinite(value.expires_at)||value.issued_at>now||value.expires_at<=now||value.expires_at-value.issued_at>3600||!Array.isArray(value.accounts)||!value.accounts.length)throw Error('RECEIVING_PERMIT_UNAVAILABLE');
 const seen=new Set();for(const a of value.accounts){const k=JSON.stringify([a.login,a.server]);if(!Number.isSafeInteger(a.login)||a.login<1||typeof a.server!=='string'||!a.server||!Number.isSafeInteger(a.owner_id)||a.owner_id<1||seen.has(k))throw Error('RECEIVING_PERMIT_INVALID');seen.add(k);}
 return {...value,idle:false};
}
export function readLiveReceivingPermit(path=LIVE_COPY_PERMIT){
 const parent=lstatSync(dirname(path)),file=lstatSync(path);
 if(!parent.isDirectory()||parent.isSymbolicLink()||parent.uid!==0||(parent.mode&0o022)||!file.isFile()||file.isSymbolicLink()||file.uid!==0||(file.mode&0o022)||file.size>1024*1024)throw Error('PRIVATE_RECEIVING_PERMIT_REQUIRED');
 return validateReceivingPermit(JSON.parse(readFileSync(path,'utf8')));
}
