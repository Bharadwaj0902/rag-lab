// Run via tests/serve.py to start a temporary local server.
const path = require('node:path');
const fs = require('node:fs');

const assert = require('node:assert/strict');
const {chromium} = require('playwright');
const root = path.resolve(__dirname,"..");
const output = path.join(root,"previews");
const base = 'http://127.0.0.1:18794';

(async()=>{
  fs.mkdirSync(output,{recursive:true});
  let browser;
  try {
    browser=await chromium.launch({channel:'msedge',headless:true});
    const page=await browser.newPage({viewport:{width:1320,height:890}});
    const errors=[];
    page.on('response',r=>{if(r.status()>=400)console.error(r.url(),r.status())});
    page.on('pageerror',e=>console.error(e.message));
    page.on('pageerror',e=>errors.push(e.message));
    const ready=()=>page.waitForSelector('#ideas .idea',{timeout:90000});
    const snap=name=>page.screenshot({path:path.join(output,name+'.png'),fullPage:true});
    const checkWidth=async()=>assert(await page.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
    const text=async selector=>page.locator(selector).innerText();
    await page.goto(base+'/gitcontext');
    await ready();
    await snap('GitContext');
    await page.getByText('Why was reserve_seat changed?').click();
    await page.waitForSelector('#source .citation');
    assert.match(await text('#source'),/browser retries/);
    assert.match(await text('#source .citation'),/seats\.py.*[a-f0-9]{8}/);
    await snap('Commit');
    await page.fill('#prompt','What raises "Workshop full"?');
    await page.press('#prompt','Enter');
    await page.waitForSelector('#source pre');
    await page.fill('#prompt','Why was this function changed?');
    await page.press('#prompt','Enter');
    await page.locator('#source').getByText(/browser retries/).waitFor();
    console.log('PASS follow-up uses the previous symbol');
    await page.click('#switch');
    await page.fill('#input',path.join(root,'data','workshop-demo'));
    await page.click('#submit');
    await page.waitForSelector('#demo:visible');
    await page.fill('#prompt','Where is login handled?');
    await page.press('#prompt','Enter');
    await page.waitForSelector('#source pre');
    assert.match(await text('#source'),/sign_in/);
    console.log('PASS GitContext repository switch, history and file citations');
    await page.click('nav a[href="/lecturelens"]');
    await ready();
    await page.locator('.idea').first().click();
    await page.waitForSelector('.jump');
    await page.locator('.jump').first().click();
    await page.waitForFunction(()=>{const v=document.querySelector('video');return v&&v.currentTime>30.35&&!v.seeking&&v.readyState>=3&&v.videoWidth>0},{},{timeout:15000});
    const t=await page.locator('video').evaluate(v=>{v.pause();return v.currentTime});
    assert(t<32);
    console.log('PASS LectureLens video seek',t);
    await page.waitForTimeout(500);
    await snap('LectureLens');
    await page.setViewportSize({width:390,height:844});
    await checkWidth();
    await snap('Phone');
    await page.fill('#prompt','How is precision defined?');
    await page.press('#prompt','Enter');
    await page.waitForSelector('#source a[href*="#page=2"]');
    await checkWidth();
    await page.fill('#prompt','What is the capital of France?');
    await page.press('#prompt','Enter');
    await page.getByText('This wasn’t covered in your material.').waitFor();
    assert.equal(await page.locator('#source .citation').count(),0);
    await page.click('#switch');
    await page.setInputFiles('#input',path.join(root,'examples','Study notes.pdf'));
    await page.click('#submit');
    await page.waitForSelector('#demo:visible');
    await page.check('#writer');
    await page.fill('#prompt','What is dropout?');
    await page.press('#prompt','Enter');
    await page.waitForSelector('#draft p',{timeout:90000});
    assert.match(await text('#source'),/hidden units/);
    await page.waitForSelector('#source a[href*="#page=4"]');
    await checkWidth();
    console.log('PASS PDF upload, citation, abstention, phone layout, local generation:',await text('#draft p'));
    assert.deepEqual(errors,[]);
  } finally {
    if(browser) await browser.close();

  }
})().catch(e=>{console.error(e);process.exitCode=1});
