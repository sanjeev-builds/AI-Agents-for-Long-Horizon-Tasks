const { chromium } = require('C:/Users/Sanjeev/AppData/Local/npm-cache/_npx/e41f203b7505f1fb/node_modules/playwright-core');
const fs = require('fs');
const path = require('path');
const http = require('http');
const assets = 'C:/Users/Sanjeev/Desktop/STACK/medibuddy-weather-bot/.venv/Lib/site-packages/streamlit/static/static/js';
const server = http.createServer((req,res)=>{
  if(req.url==='/'){res.setHeader('Content-Type','text/html'); return res.end('<html><body><div id="out"></div></body></html>');}
  const name = path.basename(req.url.split('?')[0]);
  try { res.setHeader('Content-Type','text/javascript'); res.end(fs.readFileSync(path.join(assets,name))); }
  catch(e){res.statusCode=404;res.end('missing');}
});
(async()=>{
 await new Promise(r=>server.listen(0,'127.0.0.1',r));
 const browser=await chromium.launch({executablePath:'C:/Users/Sanjeev/.cache/puppeteer/chrome/win64-147.0.7727.57/chrome-win64/chrome.exe',headless:true});
 const page=await browser.newPage();
 page.on('pageerror',e=>console.error(e.message));
 await page.goto(`http://127.0.0.1:${server.address().port}`);
 console.log(await page.evaluate(async()=>{
   const {default: m}=await import('/mermaid.core.DtdvaxDK.js'); window.mermaid=m;
   m.initialize({startOnLoad:false,securityLevel:'strict',theme:'base',htmlLabels:false});
   const result=await m.render('probe','flowchart LR\nA[Hello] --> B[World]');
   return {keys:Object.keys(m),svg:result.svg.slice(0,200)};
 }));
 await browser.close(); server.close();
})().catch(e=>{console.error(e); server.close(); process.exitCode=1;});
