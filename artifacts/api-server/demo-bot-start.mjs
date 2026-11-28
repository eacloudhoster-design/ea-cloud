// Explicit demo controller profile; no local SDK or financial queue consumer.
import {pathToFileURL} from 'node:url';
export function validateDemoBotEnvironment(e=process.env){
 const fail=()=>{throw Error('DEMO_BOT_CONFIGURATION_INVALID');};
 for(const [k,v] of Object.entries({EA_MT5_MANAGEMENT_ONLY:'0',EA_SIGNAL_WORKER_MODE:'external',EA_BOT_SESSION_CONTROL:'queue',EA_OBSERVER_READINESS_SOURCE:'controller',MT5_PROVISIONING_CONSUMER:'0'}))if(e[k]!==v)fail();
 if(e.PUBLIC_WEBSITE_ORIGIN!=='https://eacloudhoster.online'||e.EA_RELEASE_MODE!==undefined||e.NODE_TLS_REJECT_UNAUTHORIZED==='0'||!e.DATABASE_URL||!e.SESSION_SECRET||e.SESSION_SECRET.length<16)fail();
 try{const u=new URL(e.MT5_VPS_URL);if(u.protocol!=='https:'||u.username||u.password||u.pathname!=='/'||u.search||u.hash)fail();}catch{fail();}
 if(!e.MT5_VPS_TOKEN||!/^[\x21-\x7e]{32,2048}$/.test(e.MT5_VPS_TOKEN))fail();
 try{if(!['postgres:','postgresql:'].includes(new URL(e.DATABASE_URL).protocol))fail();}catch{fail();}
 const id=e.MT5_ACCESS_CLIENT_ID,secret=e.MT5_ACCESS_CLIENT_SECRET,required=e.MT5_ACCESS_REQUIRED;
 if((required!==undefined&&!['0','1'].includes(required))||(id!==undefined)!==(secret!==undefined)||(required==='1'&&(!id||!secret)))fail();
 if(id!==undefined&&secret!==undefined&&(!/^[\x21-\x7e]{1,1024}$/.test(id)||!/^[\x21-\x7e]{1,1024}$/.test(secret)))fail();
}
if(process.argv[1]&&import.meta.url===pathToFileURL(process.argv[1]).href){validateDemoBotEnvironment();await import('./dist/index.mjs');}
