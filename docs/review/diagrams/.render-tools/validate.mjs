import fs from 'node:fs';
import {createRequire} from 'node:module';
const require=createRequire(import.meta.url);
const {JSDOM}=require('C:/Users/Sanjeev/AppData/Local/Programs/Antigravity IDE/resources/app/node_modules/jsdom');
const dom=new JSDOM('<!doctype html><html><body></body></html>',{pretendToBeVisual:true});
globalThis.window=dom.window; globalThis.document=dom.window.document;
const {default:mermaid}=await import('file:///C:/Users/Sanjeev/AppData/Local/Programs/Antigravity%20IDE/resources/app/node_modules/mermaid/dist/mermaid.esm.mjs');
mermaid.initialize({startOnLoad:false});
const dir=process.argv[2] || 'docs/review/diagrams/.render-tools/original-sources';
const results=[];
for(const file of fs.readdirSync(dir).filter(x=>x.endsWith('.mmd')).sort()){
 try{ const r=await mermaid.parse(fs.readFileSync(`${dir}/${file}`,'utf8')); results.push({file,valid:true,type:r.diagramType});}
 catch(e){results.push({file,valid:false,error:e.message});}
}
console.log(JSON.stringify(results,null,2));
fs.writeFileSync('docs/review/diagrams/.render-tools/'+(dir.endsWith('original-sources')?'original':'final')+'-syntax.json',JSON.stringify(results,null,2));
