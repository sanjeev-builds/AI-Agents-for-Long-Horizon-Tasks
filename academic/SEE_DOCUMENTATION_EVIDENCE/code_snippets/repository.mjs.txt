import { chromium } from 'playwright-core';
import assert from 'node:assert/strict';
import fs from 'node:fs';
const out = '../artifacts/phase3/'+(process.argv[2]||'browser');
fs.mkdirSync(out);
const browser = await chromium.launch({channel:'chrome'});
const page = await browser.newPage({viewport:{width:1440,height:900},reducedMotion:'reduce'});
const errors=[], screenshots=[];
page.on('pageerror',e=>errors.push(e.message));
page.on('console',msg=>{if(msg.type()==='error')errors.push(msg.text().slice(0,200))});
page.on('response',res=>{if(res.status()>=400)errors.push([res.status(),res.url()])});
page.on('requestfailed',r=>{if(!r.failure()?.errorText.includes('ABORTED'))errors.push(r.url())});
page.setDefaultTimeout(15000);
const button=name=>page.getByRole('button',{name,exact:true});
const nav=async name=>{await page.locator('.side').getByTitle(name,{exact:true}).click()};
const capture=async name=>{
  await page.waitForTimeout(450);
  await page.screenshot({path:out+'/'+name+'.png',animations:'disabled',fullPage:true});
  const dims=await page.evaluate(()=>[document.documentElement.scrollWidth,innerWidth]);
  screenshots.push([name,dims]);
  assert.equal(...dims);
};
try {
  await page.goto('http://127.0.0.1:5188');
  await page.locator('.side').getByText('Available',{exact:true}).waitFor({timeout:45000});
  await page.waitForLoadState('networkidle');
  await nav('Repository Studio');
  await page.locator('.repo').getByText('Verified patch',{exact:true}).or(page.getByText(/Docker . pinned image/)).first().waitFor();
  if(await button('New repair').isVisible()) await button('New repair').click();
  await page.getByText(/Docker . pinned image/).waitFor();
  await capture('launch');
  const [launch]=await Promise.all([
    page.waitForResponse(r=>r.url().endsWith('/repositories')&&r.request().method()==='POST'),
    button('Start repair').click()]);
  const created=await launch.json();
  assert.ok(created.run_id);
  await page.locator('.repoLabel').filter({hasText:/running|queued/}).waitFor();
  await page.getByText('Verified patch',{exact:true}).waitFor({timeout:125000});
  assert.equal(await page.locator('.repoFlow .pass').count(),4);
  assert.equal(await page.locator('.consoleRepo summary').count(),7);
  await capture('patch');
  await button('Imports').click();
  await capture('dependencies');
  await button('Evidence').click();
  await page.locator('.consoleRepo summary').first().click();
  await page.setViewportSize({width:1366,height:768});
  await capture('evidence');
  await page.setViewportSize({width:390,height:844});
  await capture('mobile');
  await page.setViewportSize({width:1440,height:900});
  await nav('Agent World');
  await page.locator('.studio').getByText('Present',{exact:true}).click();
  await page.waitForTimeout(1400);
  await capture('faculty');
  await page.getByTitle('Presentation mode',{exact:true}).click();
  await nav('Research Lab');
  await page.getByText('E-invoice',{exact:true}).waitFor();
  await capture('research');
  await nav('Settings');
  await button('Light').click();
  await nav('Repository Studio');
  await page.getByText('Verified patch',{exact:true}).waitFor();
  await capture('light');
  await nav('Settings');
  await button('Dark').click();
  await page.reload();
  await nav('Repository Studio');
  await page.getByText('Verified patch',{exact:true}).waitFor();
  assert.deepEqual(errors,[]);
} catch(error) {
  await page.screenshot({path:out+'/error.png',fullPage:true});
  console.log((await page.locator('main').innerText()).slice(0,700));
  throw error;
} finally {
  fs.writeFileSync(out+'/qa.json',JSON.stringify({screenshots,errors},null,2));
  await browser.close();
}
