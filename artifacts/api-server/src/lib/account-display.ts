/** Display-only last verified financials. Never supplies connection/execution proof. */
import {createHmac,randomBytes} from 'node:crypto';
import type {ActivitySnapshot} from '../../../../lib/api-zod/src/trading-activity';
const secret=randomBytes(32);
const values=new Map<string,{account:NonNullable<ActivitySnapshot['account']>;at:number}>();
export function accountDisplayKey(owner:number,login:string,server:string,encryptedCredential:string){return createHmac('sha256',secret).update(JSON.stringify([owner,login,server,encryptedCredential])).digest('hex');}
export function rememberAccountDisplay(key:string,account:NonNullable<ActivitySnapshot['account']>,now=Date.now()){
 values.delete(key);values.set(key,{account:{...account},at:now});if(values.size>1000)values.delete(values.keys().next().value!);
}
export function lastAccountDisplay(key:string,now=Date.now()){
 const v=values.get(key);return v&&now>=v.at&&now-v.at<300000?{account:{...v.account},at:v.at}:null;
}
