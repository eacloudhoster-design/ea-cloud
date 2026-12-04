/** Offline fixture: actual application authentication routes + real Python CookieJar; no production credentials. */
import {test} from 'node:test';import assert from 'node:assert/strict';import {join,resolve} from 'node:path';import {pathToFileURL,fileURLToPath} from 'node:url';import {spawn} from 'node:child_process';import {createHash,randomBytes} from 'node:crypto';
const helper=fileURLToPath(new URL('./owner-auth.py',import.meta.url)),appRoot=process.env.EA_APP_CHECKOUT||'/opt/ea-final-integration';process.chdir(appRoot);
test('Python helper matches the real client app login, secure cookies and profile validation',{timeout:120000},async()=>{
 process.env.SESSION_SECRET=randomBytes(32).toString('hex');process.env.PUBLIC_WEBSITE_ORIGIN='https://eacloudhoster.online';
 const {sessionFixture}=await import(pathToFileURL(join(appRoot,'scripts/tests/helpers/browser-session-fixture.mjs'))),express=(await import(pathToFileURL(join(appRoot,'artifacts/api-server/node_modules/express/index.js')))).default;
 const f=await sessionFixture(),app=express();app.use(express.json());app.use((req,res,next)=>{req.log={info(){},warn(){},error(){}};next();});app.use('/api',f.api.browserSessionMiddleware,f.api.authRouter,f.api.clientRouter);
 const password='  Tëst-ß!$&+#\\π-123  ';await f.engine.query('UPDATE app_access SET password=$1 WHERE id=10',[createHash('sha256').update(password+'ea_cloud_salt_2024').digest('hex')]);
 const server=app.listen(0,'127.0.0.1');await new Promise(r=>server.once('listening',r));const port=server.address().port;
 try{
  const browser=await fetch(`http://127.0.0.1:${port}/api/app/login`,{method:'POST',headers:{'Content-Type':'application/json',Origin:'https://eacloudhoster.online'},body:JSON.stringify({email:'  CLIENT@example.invalid '.trim().toLowerCase(),password})});assert.equal(browser.status,200);const body=await browser.json();assert.equal(body.sessionAccess,'app');assert.equal(body.client.id,10);
  const code=String.raw`
import importlib.util,sys,json,http.client,urllib.request,urllib.response,urllib.parse,io
from unittest.mock import Mock
v=json.load(sys.stdin);s=importlib.util.spec_from_file_location('owner_auth',v['helper']);m=importlib.util.module_from_spec(s);s.loader.exec_module(m)
class FixtureHTTPS(urllib.request.HTTPSHandler):
 def https_open(self,req):
  c=http.client.HTTPConnection('127.0.0.1',v['port']);c.request(req.get_method(),urllib.parse.urlsplit(req.full_url).path,body=req.data,headers=dict(req.header_items()));r=c.getresponse();out=urllib.response.addinfourl(io.BytesIO(r.read()),r.headers,req.full_url,r.status);out.msg=r.reason;return out

def transport():
 t=m.HTTPS();t.opener=urllib.request.build_opener(FixtureHTTPS(),m.NoRedirect(),urllib.request.HTTPCookieProcessor(t.jar));return t
pair={'mentor':{'owner_id':1,'cookie_file':'/fixture/mentor'},'client':{'owner_id':10,'cookie_file':'/fixture/client'}}
t=transport();writer=Mock();m.login('client',pair,'  CLIENT@example.invalid ',v['password'],t,writer);assert writer.call_count==1;assert len(t.token('ea_client_session'))==64;assert t.request('GET','/api/app/me')['id']==10
try:m.login('client',pair,'client@example.invalid','wrong-fixture-only',transport(),Mock());raise AssertionError('Wrong password accepted')
except m.Held as e:assert str(e)=='INVALID_CREDENTIALS' and e.diagnostic['http_status']==401 and e.diagnostic['path']=='/api/app/login'
other={'mentor':pair['mentor'],'client':{'owner_id':11,'cookie_file':'/fixture/other'}};writer=Mock()
try:m.login('client',other,'client@example.invalid',v['password'],transport(),writer);raise AssertionError('Another owner accepted')
except m.Held as e:assert str(e)=='WRONG_OWNER'
assert writer.call_count==0
print(json.dumps({'actual_route_login':True,'unicode_and_password_spaces_preserved':True,'secure_cookie_roundtrip':True,'invalid_credentials_precise':True,'wrong_owner_rejected':True,'production_operations':0}))
`;
  const result=await new Promise((resolve,reject)=>{const p=spawn('python3',['-c',code],{stdio:['pipe','pipe','pipe']});let out='',err='';p.stdout.on('data',v=>out+=v);p.stderr.on('data',v=>err+=v);p.on('error',reject);p.on('exit',status=>status===0?resolve(out):reject(Error('Python fixture failed: '+err)));p.stdin.end(JSON.stringify({helper,port,password}));});assert.ok(!result.includes(password));assert.equal(JSON.parse(result).production_operations,0);console.log(result.trim());
 }finally{await new Promise(r=>server.close(r));await f.engine.close();}
});
