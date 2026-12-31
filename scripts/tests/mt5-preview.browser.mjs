// Actual production-app tests. Only authentication/account/mentor APIs are
// fixtures. Every platform/broker logo is a real bundled production asset.
import assert from 'node:assert/strict';
import { readFileSync, mkdirSync, writeFileSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
const { chromium } = await import(process.env.PLAYWRIGHT_MODULE || 'playwright');
const origin = process.env.MT5_PREVIEW_ORIGIN || 'http://127.0.0.1:5174';
assert.ok(['127.0.0.1', 'localhost'].includes(new URL(origin).hostname), 'Tests require a loopback app');
const screenshots = process.env.MT5_SCREENSHOTS || 'work/mt5-floating';
mkdirSync(screenshots, { recursive: true });
const browser = await chromium.launch({ executablePath: process.env.CHROMIUM_PATH || '/usr/bin/chromium', headless: true, args: ['--no-sandbox'] });
if(process.env.MT5_CUSTOMER_CHECK==="1"){
 try{await customerAcceptance(browser,origin);}finally{await browser.close();}
 process.exit(0);
}
const page = await browser.newPage({ viewport: { width: 390, height: 844 }, deviceScaleFactor: 1 });
const writes = [], errors = [], thirdPartyImages = [], consoleErrors = [];
const fixtureImage = readFileSync(fileURLToPath(new URL('../../artifacts/ea-cloud/public/default-robot.jpg', import.meta.url)));
page.on('pageerror', error => errors.push(error.message));
page.on('console', message => { if (message.type() === 'error' && !/Failed to load resource/.test(message.text())) consoleErrors.push(message.text()); });
page.on('request', request => { if (!['GET','HEAD'].includes(request.method())) writes.push(request.url()); });
// The production app's existing account-update socket is isolated too.
await page.routeWebSocket('**/api/ws?*', socket => { socket.onMessage(() => {}); });
await page.addInitScript(() => localStorage.setItem('appClientToken', 'isolated-browser-fixture'));
await page.route('**/*', async route => {
  const url = new URL(route.request().url());
  if (url.origin !== origin) {
    if (route.request().resourceType() === 'image') thirdPartyImages.push(url.href);
    return route.abort();
  }
  if (url.pathname === '/_fixture/mentor-background.jpg') return route.fulfill({ contentType: 'image/jpeg', body: fixtureImage });
  if (!url.pathname.startsWith('/api/')) return route.continue();
  let data = {};
  if (url.pathname === '/api/app/me') data = { status: 'approved', licenseKey: 'FIXTURE-LICENCE' };
  else if (url.pathname === '/api/app/dashboard') data = { mentor: { robotName: 'Mentor Trading Lab', robotTagline: '@mentor', backgroundImageUrl: '/_fixture/mentor-background.jpg' }, eas: [] };
  else if (url.pathname === '/api/app/trading-controls') data = { mt5Connected: true, mt5Login: '87654321', mt5Server: 'Deriv-Demo', copyingEnabled: false };
  return route.fulfill({ contentType: 'application/json', body: JSON.stringify(data) });
});
try {
  await page.goto(origin + '/ea-app/');
  await page.getByRole('button', { name: 'MetaTrader', exact: true }).click();
  const screen = page.getByRole('region', { name: 'MT5 Connections' });
  await screen.getByRole('heading', { name: 'Your Trading World', exact: true }).waitFor();
  await page.waitForTimeout(400);
  const account = screen.getByLabel('MT5 Account Number', { exact: true });
  const password = screen.getByLabel('Password', { exact: true });
  const server = screen.getByLabel('Server', { exact: true });
  const submit = screen.getByRole('button', { name: 'Connect MT5', exact: true });
  const background = screen.locator('.mt5-mentor-background');
  const platform = screen.getByRole('img', { name: 'MetaTrader 5', exact: true });
  await platform.evaluate(async img => { await img.decode(); });
  assert.equal(await platform.evaluate(img => img.naturalWidth), 512);
  assert.equal(await screen.locator('.lucide-layers3').count(), 0);
  assert.equal(await screen.locator('.mt5-floating-field').count(), 3);
  assert.deepEqual(await screen.locator('.mt5-form').evaluate(el => {
    const s = getComputedStyle(el); return [s.backgroundColor,s.borderTopWidth,s.boxShadow];
  }), ['rgba(0, 0, 0, 0)','0px','none'], 'The form must have no enclosing card');
  assert.equal(await background.getAttribute('src'), '/_fixture/mentor-background.jpg');
  await background.evaluate(async img => { await img.decode(); });
  assert.equal(await background.evaluate(el => getComputedStyle(el).objectFit), 'cover');
  assert.doesNotMatch(await screen.innerText(), /visual preview|demo connection|demo animation|live verification unavailable/i);
  assert.equal((await submit.boundingBox()).y + (await submit.boundingBox()).height <= 844 - 75, true);
  await page.screenshot({ path: screenshots + '/01-login-red.png' });

  await account.fill('1e9'); await password.fill('demo-only-password'); await server.fill('Exness-MT5Real1');
  await screen.getByRole('button', { name: 'Show password' }).click();
  assert.equal(await password.getAttribute('type'), 'text');
  await screen.getByRole('button', { name: 'Hide password' }).click();
  await submit.click();
  await screen.getByRole('alert').getByText('Enter a valid MT5 account number using digits only.').waitFor();
  await account.fill('0012345678'); await submit.click();
  const dialog = page.getByRole('dialog');
  await dialog.getByRole('heading', { name: 'Connecting to Exness...', exact: true }).waitFor();
  assert.equal(await password.inputValue(), '');
  const exnessLogo = dialog.getByRole('img', { name: 'Exness logo', exact: true });
  await exnessLogo.evaluate(async img => { await img.decode(); });
  const logoSource = await exnessLogo.getAttribute('src');
  const reveal = dialog.locator('.mt5-broker-reveal');
  const initial = await reveal.evaluate(el => [Number(getComputedStyle(el).opacity),new DOMMatrix(getComputedStyle(el).transform).a]);
  await page.waitForTimeout(1750);
  const final = await reveal.evaluate(el => [Number(getComputedStyle(el).opacity),new DOMMatrix(getComputedStyle(el).transform).a]);
  assert.ok(final[0] > .99 && final[0] > initial[0]);
  assert.ok(final[1] > .99 && final[1] > initial[1]);
  assert.ok(await background.evaluate(el => parseFloat(getComputedStyle(el).filter.match(/blur\(([^)]+)/)[1]) >= 16));
  assert.equal(await background.getAttribute('src'), '/_fixture/mentor-background.jpg');
  assert.equal(await dialog.locator('.mt5-connection-modal').count(), 0);
  assert.equal(await dialog.locator('.mt5-broker-reveal').count(), 1);
  assert.equal(await dialog.locator('.mt5-small-spinner').evaluate(el => getComputedStyle(el).borderTopColor), 'rgb(239, 68, 68)');
  assert.doesNotMatch(await dialog.innerText(), /%|MT5Real|unavailable|not reachable|server|visual preview|demo animation/i);
  assert.equal(await dialog.locator('.mt5-small-spinner').count(), 1);
  await page.screenshot({ path: screenshots + '/02-connecting-exness-red.png' });
  await dialog.getByRole('heading', { name: 'Backend not reachable right now.', exact: true }).waitFor();
  assert.match(await dialog.innerText(), /account remains unverified/);
  assert.equal(await dialog.locator('.mt5-small-spinner').count(), 0);
  await page.screenshot({ path: screenshots + '/05-backend-unreachable.png' });
  await dialog.getByRole('button', { name: 'Retry', exact: true }).click();
  await dialog.getByRole('heading', { name: 'Connecting to Exness...', exact: true }).waitFor();
  assert.equal(await dialog.getByText('Backend not reachable right now.', { exact: true }).count(), 0);
  await page.keyboard.press('Escape');
  assert.equal(await dialog.count(), 0);
  assert.equal(await submit.evaluate(el => el === document.activeElement), true);

  // Existing Settings UI is the only theme selector. No new theme state or test hook.
  const changeTheme = async (name) => {
    await page.getByRole('button', { name: 'Settings', exact: true }).click();
    const colour = page.getByRole('button', { name: 'Select Colour', exact: true });
    await colour.click();
    await page.getByRole('button', { name, exact: true }).click();
    await page.getByRole('button', { name: 'MetaTrader', exact: true }).click();
    await page.waitForTimeout(400);
    await screen.locator('.mt5-content').evaluate(el => { el.scrollTop = 0; });
  };
  await changeTheme('Electric Blue');
  assert.equal(await screen.evaluate(el => getComputedStyle(el).getPropertyValue('--mt5-accent').trim()), '#3b82f6');
  await account.focus();
  await page.waitForFunction(() => getComputedStyle(document.querySelector('#mt5-login').parentElement).borderTopColor === 'rgb(59, 130, 246)');
  await submit.focus();
  await screen.locator('.mt5-content').evaluate(el => { el.scrollTop = 0; });
  await page.screenshot({ path: screenshots + '/04-login-blue.png' });
  await server.fill('HFMarketsSV-Live'); await password.fill('demo'); await submit.click();
  await dialog.getByRole('heading', { name: 'Connecting to HFM...', exact: true }).waitFor();
  await dialog.getByRole('img', { name: 'HFM logo', exact: true }).evaluate(async img => { await img.decode(); });
  await page.waitForTimeout(1750);
  assert.equal(await dialog.locator('.mt5-small-spinner').evaluate(el => getComputedStyle(el).borderTopColor), 'rgb(59, 130, 246)');
  await page.screenshot({ path: screenshots + '/03-connecting-hfm-blue.png' });
  await page.keyboard.press('Escape');

  const supported = [['Deriv-Demo','Deriv'],['XMGlobal-MT5','XM'],['ICMarketsSC-MT5','IC Markets'],['Pepperstone-MT5-Live01','Pepperstone'],['FBS-Real','FBS'],['Tickmill-Live','Tickmill'],['ForexTimeFXTM-Live01','FXTM'],['OANDA-Live','OANDA'],['AvaTrade-Demo','AvaTrade'],['Exness-MT5Real1','Exness']];
  for (const [value,name] of supported) {
    await server.fill(value); await password.fill('demo'); await submit.click();
    const logo = dialog.getByRole('img', { name: name + ' logo', exact: true });
    await logo.evaluate(async img => { await img.decode(); });
    assert.ok(await logo.evaluate(img => img.naturalWidth > 0 && img.naturalHeight > 0));
    const src = await logo.getAttribute('src');
    assert.ok(src.startsWith('data:') || new URL(src,origin).origin === origin);
    if (name === 'Exness') assert.equal(src,logoSource, 'Theme must not recolour broker artwork');
    assert.equal(await dialog.getByLabel('Unknown broker', { exact: true }).count(), 0);
    await dialog.getByRole('button', { name: 'Cancel connection' }).click();
  }
  await server.fill('UnrelatedTrading-Real'); await password.fill('demo'); await submit.click();
  await dialog.getByRole('heading', { name: 'Connecting to broker...', exact: true }).waitFor();
  await dialog.getByLabel('Unknown broker', { exact: true }).waitFor();
  await page.keyboard.press('Escape'); await page.waitForTimeout(3400);
  assert.equal(await dialog.count(), 0);

  await page.emulateMedia({ reducedMotion: 'reduce' });
  await page.setViewportSize({ width: 320, height: 568 });
  await screen.locator('.mt5-content').evaluate(el => { el.scrollTop = 0; });
  assert.ok((await submit.boundingBox()).y + (await submit.boundingBox()).height <= 568 - 75, 'Small-phone Connect button must not be cut off');
  await page.screenshot({ path: screenshots + '/06-small-phone-login.png' });
  await password.fill('demo'); await submit.click();
  assert.equal(await dialog.locator('.mt5-small-spinner').evaluate(el => getComputedStyle(el).animationName), 'none');
  assert.equal(await dialog.locator('.mt5-broker-reveal').evaluate(el => getComputedStyle(el).animationName), 'none');
  const box = await dialog.locator('.mt5-connection-content').boundingBox();
  assert.ok(box.x >= 0 && box.x + box.width <= 320 && box.y >= 0 && box.y + box.height <= 493);
  await page.keyboard.press('Tab');
  assert.equal(await dialog.getByRole('button', { name: 'Cancel connection' }).evaluate(el => el === document.activeElement), true);
  await page.getByRole('button', { name: 'Home', exact: true }).click();
  await page.getByRole('button', { name: 'MetaTrader', exact: true }).click();
  assert.equal(await dialog.count(), 0);
  // A keyboard-height viewport must scroll fields above navigation rather than clipping.
  await page.setViewportSize({ width: 390, height: 420 });
  await password.click();
  const pwBox = await password.boundingBox();
  assert.ok(pwBox.y >= 0 && pwBox.y + pwBox.height <= 420 - 75);
  await page.setViewportSize({ width: 1280, height: 900 });
  await screen.locator('.mt5-content').evaluate(el => { el.scrollTop = 0; });
  await page.screenshot({ path: screenshots + '/07-desktop.png' });
  assert.equal(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth), true);
  assert.deepEqual(writes, []); assert.deepEqual(errors, []); assert.deepEqual(consoleErrors, []); assert.deepEqual(thirdPartyImages, []);
  const storage = await page.evaluate(() => JSON.stringify(localStorage));
  assert.equal(storage.includes('demo-only-password'),false);
  assert.equal(storage.includes('0012345678'),false);
  console.log('PASS: authentic MT5 + 11 broker assets, independent glass fields/no outer panels, real theme switch/focus/spinner, same mentor background/blur, fade/scale, exact failure text/retry, unknown fallback, mobile/keyboard-height/desktop, reduced motion/focus/cancellation, no external images/writes/runtime or console errors');
} finally { await browser.close(); }

// Focused customer connection checks reuse this browser harness and bundled assets.
async function customerAcceptance(browser,origin){
 const results=[];
 for(const viewport of [{width:390,height:844},{width:320,height:740},{width:1280,height:900}]){
  const context=await browser.newContext({viewport,hasTouch:viewport.width<500,isMobile:viewport.width<500}),page=await context.newPage(),errors=[],writes=[];
  page.on('pageerror',e=>errors.push(e.message));
  let outcome='error',verified=false,mode='demo',job=null,review=null;
  const jobId='12345678-1234-1234-1234-123456789abc';
  await context.routeWebSocket('**/api/ws?*',()=>{});
  await context.route('**/*',async route=>{
   const req=route.request(),url=new URL(req.url()),p=url.pathname;
   if(url.origin!==origin)return route.abort();
   if(p==='/_fixture/mentor.jpg')return route.fulfill({path:'artifacts/ea-cloud/public/default-robot.jpg',contentType:'image/jpeg'});
   if(!p.startsWith('/api/'))return route.continue();
   if(req.method()!=='GET'){
    writes.push({path:p,body:req.postDataJSON()});
    if(p==='/api/app/mt5-disconnect'){verified=false;return route.fulfill({json:{connected:false,copyingEnabled:false}});}
    if(p==='/api/app/manual-mt5'){
      const body=req.postDataJSON();
      assert.deepEqual(body,{broker:'puprime',login:'12345',server:'PUPrime-Demo'});
      review={...body,id:jobId,status:'pending'};
      return route.fulfill({status:201,json:review});
    }
    assert.equal(p,'/api/app/mt5-connect');
    const body=req.postDataJSON();assert.equal(body.password,'customer-fixture-secret');assert.equal(body.ownershipConfirmed,undefined);assert.equal(body.accountMode,undefined);
    if(body.broker==='puprime'){
      assert.equal(body.requestAssignment,false);
      assert.equal(body.server,'PUPrime-Demo');
      assert.equal(body.login,'12345');
      return route.fulfill({status:422,json:{code:'ACCOUNT_PROOF_REJECTED'}});
    }
    if(outcome==='error')return route.fulfill({status:503,json:{code:'MT5_GATEWAY_NOT_CONFIGURED',error:'PRIVATE_GATEWAY_SECRET'}});
    if(outcome==='pending'){
     job={id:jobId,login:'00091',server:'FixtureDemo',broker:'justmarkets',accountRole:'follower',accountMode:'demo',state:'queued',connected:false,executionEnabled:false};
     return route.fulfill({status:202,json:{connected:false,status:'provisioning',executionEnabled:false,provisioning:job}});
    }
    mode=outcome==='live'?'live':'demo';verified=outcome!=='mismatch';
    return route.fulfill({json:{connected:outcome!=='mismatch',status:outcome==='mismatch'?'unverified':'connected',login:'00091',server:'FixtureDemo',broker:'justmarkets',accountMode:mode}});
   }
   if(p==='/api/app/manual-mt5')return route.fulfill({json:review?[review]:[]});
   let data=[];
   if(p==='/api/app/me')data={status:'approved',licenseKey:'fixture',token:btoa('7:client:cookie')};
   if(p==='/api/app/dashboard')data={mentor:{id:5,robotName:'SMC Blueprint EA V3+',backgroundImageUrl:'/_fixture/mentor.jpg'},eas:[]};
   if(p==='/api/app/trading-controls')data={copyingEnabled:false,botRunning:false};
   if(p==='/api/app/mt5-provisioning')data={connectionMode:'provisioned-account-only',selfServiceProvisioning:false,executionEnabled:false,accountModes:['demo','live'],accountAssignmentAvailable:true};
   if(p==='/api/app/mt5-provisioning/requests')data={requests:job?[job]:[]};
   if(p==='/api/app/engine/status')data={account:verified?{login:'00091',server:'FixtureDemo',broker:'justmarkets'}:null,connection:{verified,mode},copier:{state:'paused',emergencyStopActive:true}};
   if(p==='/api/app/activity')data={events:[]};
   if(p==='/api/app/activity/snapshot')data={observedAt:Date.now(),connected:false,engine:false,robotEnabled:false,tradeAllowed:false,account:null,symbols:[]};
   return route.fulfill({json:data});
  });
  async function open(){await page.goto(origin+'/ea-app/');await page.getByRole('button',{name:'MetaTrader',exact:true}).click();await page.getByRole('heading',{name:'Your Trading World',exact:true}).waitFor();await page.waitForTimeout(250);}
  await open();
  const screen=page.getByRole('region',{name:'MT5 Connections'}),dialog=page.getByRole('dialog');
  assert.equal(await screen.locator('form').count(),1,'One existing connection form, no extra engineering panels');
  assert.equal(await screen.locator('.mt5-floating-field').count(),4);
  assert.equal(await screen.getByRole('checkbox').count(),0);assert.equal(await screen.getByLabel('Account type',{exact:true}).count(),0);
  assert.doesNotMatch(await screen.innerText(),/provision|worker|gateway|deployment|testing mode|terminal compatibility/i);
  const selectBroker=async name=>{const picker=screen.getByRole('combobox',{name:'Broker',exact:true}),tap=viewport.width<500;if(tap)await picker.tap();else await picker.click();const option=screen.getByRole('option',{name,exact:true});if(tap)await option.tap();else await option.click();};
  if(process.env.MT5_REVIEW_ONLY==='1') {
    await selectBroker('PU Prime');
  } else {
  await selectBroker('JustMarkets');
  await screen.getByRole('heading',{name:'Your Trading World',exact:true}).click();await page.waitForTimeout(350);
  const brokerStyle=await screen.locator('.mt5-broker-picker .mt5-input-wrap').evaluate(e=>{const s=getComputedStyle(e);return [s.height,s.borderRadius,s.borderColor,s.backgroundImage,s.paddingLeft,s.paddingRight];});
  const inputStyle=await screen.locator('#mt5-login').evaluate(e=>{const s=getComputedStyle(e.parentElement);return [s.height,s.borderRadius,s.borderColor,s.backgroundImage,s.paddingLeft,s.paddingRight];});assert.deepEqual(brokerStyle,inputStyle,'Broker selector matches existing input surfaces');
  const picker=screen.getByRole('combobox',{name:'Broker',exact:true});await picker.click();assert.deepEqual(await screen.getByRole('option').allTextContents(), ['JustMarkets','Exness','Deriv','XM Global','RCG Markets','PU Prime']);await page.screenshot({path:`${screenshots}/brokers-${viewport.width}.png`});await page.keyboard.press('Escape');await picker.focus();await page.keyboard.press('ArrowDown');await page.keyboard.press('End');await page.keyboard.press('Enter');assert((await picker.innerText()).includes('PU Prime'));
  }
  const primePassword = screen.locator('#mt5-password');
  assert(await primePassword.isVisible());
  assert(await primePassword.isEnabled());
  assert.equal(await primePassword.getAttribute("type"),"password");
  await screen.locator('#mt5-login').fill('12345');
  await screen.locator('#mt5-server').fill('PUPrime-Demo');
  await primePassword.fill('customer-fixture-secret');
  await screen.getByRole('button',{name:'Connect MT5',exact:true}).click();
  await dialog.getByText('Account #12345 saved').waitFor();
  await dialog.getByRole('heading',{name:'Awaiting mentor verification'}).waitFor();
  assert.equal(await primePassword.inputValue(),'');
  assert.equal(writes.length,1);
  assert.equal(writes[0].path,'/api/app/manual-mt5');
  await open();
  await screen.getByText(/Awaiting mentor verification/).waitFor();
  assert.equal(writes.length,1);
  review.status='verified';
  await open();
  await screen.getByText(/Manually verified/).waitFor();
  await selectBroker('PU Prime');
  await screen.locator('#mt5-login').fill('12345');
  await screen.locator('#mt5-server').fill('PUPrime-Demo');
  await primePassword.fill('customer-fixture-secret');
  await screen.getByRole('button',{name:'Connect MT5',exact:true}).click();
  await dialog.getByRole('heading',{name:'Unable to connect',exact:true}).waitFor();
  assert.equal(writes.length,2);
  assert.equal(writes[1].path,'/api/app/mt5-connect');
  await dialog.getByRole('button',{name:'Close connection details',exact:true}).click();
  if(process.env.MT5_REVIEW_ONLY==='1'){
    assert.deepEqual(errors,[]);results.push({viewport,submission:true,reload:true});
    console.log('PASS submission and reload',viewport.width);
    await context.close();
    continue;
  }
  const submit=async()=>{await screen.getByLabel('Password',{exact:true}).fill('customer-fixture-secret');await screen.getByRole('button',{name:'Connect MT5',exact:true}).click();};
  const close=()=>dialog.getByRole('button',{name:'Close connection details',exact:true}).click();
  job={id:jobId,login:'00091',server:'FixtureDemo',broker:'justmarkets',accountRole:'follower',accountMode:'demo',state:'queued',connected:false,executionEnabled:false};
  const writesBefore=writes.length;await open();await screen.getByRole('button',{name:'Check connection',exact:true}).waitFor();
  assert.equal(writes.length,writesBefore,'Reopening restores the pending request without resubmitting credentials');
  job.state='awaiting_verification';await screen.getByRole('button',{name:'Check connection',exact:true}).click();
  await dialog.getByRole('heading',{name:'Unable to connect',exact:true}).waitFor();await close();
  assert.equal(await screen.getByLabel('MT5 Account Number',{exact:true}).inputValue(),'00091');
  assert.equal(await screen.getByLabel('Server',{exact:true}).inputValue(),'FixtureDemo');
  job.state='connected';await screen.getByRole('button',{name:'Check connection',exact:true}).click();await page.waitForTimeout(200);
  assert.equal(await dialog.getByRole('heading',{name:'Connected Successfully',exact:true}).count(),0,'A completed request alone cannot claim connection');
  await close();verified=true;
  await screen.getByRole('button',{name:'Check connection',exact:true}).click();await dialog.getByRole('heading',{name:'Connected Successfully',exact:true}).waitFor();
  await close();job=null;
  await screen.getByRole('button',{name:'Disconnect',exact:true}).click();await page.waitForTimeout(200);assert.equal(verified,false);
  await selectBroker('JustMarkets');await screen.getByLabel('MT5 Account Number',{exact:true}).fill('00091');await screen.getByLabel('Server',{exact:true}).fill('FixtureDemo');
  outcome='mismatch';await submit();await dialog.getByRole('heading',{name:'Unable to connect',exact:true}).waitFor();await close();
  outcome='live';await submit();await dialog.getByRole('heading',{name:'Connected Successfully',exact:true}).waitFor();await close();
  assert.equal(writes.at(-1).body.accountMode,undefined);assert.equal(mode,'live');
  assert.doesNotMatch(await screen.innerText(),/provision|worker|gateway|deployment|testing mode/i);
  const visual=await screen.evaluate(el=>({classes:el.className,background:getComputedStyle(el).backgroundColor,fields:[...el.querySelectorAll('.mt5-floating-field')].map(f=>({borderRadius:getComputedStyle(f).borderRadius,font:getComputedStyle(f).fontFamily})),button:{radius:getComputedStyle(el.querySelector('.mt5-connect-button')).borderRadius,background:getComputedStyle(el.querySelector('.mt5-connect-button')).backgroundImage},navigation:document.querySelector('nav')?.className}));
  await page.waitForTimeout(400);await page.screenshot({path:`${screenshots}/customer-${viewport.width}.png`});
  assert.deepEqual(errors,[]);results.push({viewport,oneForm:true,customerCopy:true,resumedWithoutResubmission:true,freshProofRequired:true,demoAndRealContract:true,disconnect:true,visual,errors});await context.close();
 }
 writeFileSync(screenshots+'/customer-results.json',JSON.stringify(results,null,2)+'\n');
 console.log(JSON.stringify({scenarios:results.length,passed:true,scope:'Offline customer workflow fixtures; no real account connection claimed'}));
}
