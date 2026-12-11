// Keep the accepted management application; add private read-only provisioning.
// The supervised provisioning-intent consumer is the sole queue owner.
// A compatibility API must never race it using an older bundled consumer.
// No new app entry, migration, source financial ingestion or signal worker.
import {readFileSync} from 'node:fs';import {join} from 'node:path';
const root=process.env.CREDENTIALS_DIRECTORY;if(!root)throw Error('PRIVATE_MANAGEMENT_CREDENTIALS_REQUIRED');
const token=readFileSync(join(root,'provisioner-token'),'utf8').trim();
if(!/^[\x21-\x7e]{32,2048}$/.test(token))throw Error('PRIVATE_PROVISIONER_TOKEN_REQUIRED');
process.env.MT5_PROVISIONER_TOKEN=token;process.env.MT5_PROVISIONER_URL='http://127.0.0.1:10040';
process.env.MT5_SELF_SERVICE_PROVISIONING='1';process.env.MT5_PROVISIONING_CONSUMER='0';process.env.MT5_LIVE_READONLY_ACCOUNTS='1';
process.env.EA_MT5_MANAGEMENT_ONLY='1';process.env.EA_RELEASE_MODE='nontrading';
process.env.OBSERVER_MT5_VPS_TOKEN=readFileSync(join(root,'engine-router-token'),'utf8').trim();
process.env.OBSERVER_MT5_VPS_URL='http://127.0.0.1:8004';
process.env.OBSERVER_MT5_ACCOUNT_ASSIGNMENTS_FILE='/run/ea-engine-assignments/assignments.json';
process.env.COPY_ENGINE_MULTI_ACCOUNT='1';
await import('./management-api-launch.mjs');
