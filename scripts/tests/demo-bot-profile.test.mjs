import {test} from 'node:test';import assert from 'node:assert/strict';
import {validateDemoBotEnvironment as validate} from '../../artifacts/api-server/demo-bot-start.mjs';
const profile={EA_MT5_MANAGEMENT_ONLY:'0',EA_SIGNAL_WORKER_MODE:'external',EA_BOT_SESSION_CONTROL:'queue',EA_OBSERVER_READINESS_SOURCE:'controller',MT5_PROVISIONING_CONSUMER:'0',PUBLIC_WEBSITE_ORIGIN:'https://eacloudhoster.online',DATABASE_URL:'postgres://fixture:private-secret@db.example.invalid/db',SESSION_SECRET:'fixture-original-key',MT5_VPS_URL:'https://status.example.invalid',MT5_VPS_TOKEN:'x'.repeat(64)};
test('demo producer profile requires external consumption and official production origin',()=>{
 assert.doesNotThrow(()=>validate(profile));
 for(const change of [{EA_MT5_MANAGEMENT_ONLY:'1'},{EA_SIGNAL_WORKER_MODE:'local'},{MT5_PROVISIONING_CONSUMER:'1'},{EA_BOT_SESSION_CONTROL:undefined},{EA_RELEASE_MODE:'nontrading'},{PUBLIC_WEBSITE_ORIGIN:'https://another.example.invalid'},{MT5_VPS_URL:'http://127.0.0.1:8005'},{MT5_ACCESS_REQUIRED:'1'},{NODE_TLS_REJECT_UNAUTHORIZED:'0'}])assert.throws(()=>validate({...profile,...change}),e=>e.message==='DEMO_BOT_CONFIGURATION_INVALID');
});
