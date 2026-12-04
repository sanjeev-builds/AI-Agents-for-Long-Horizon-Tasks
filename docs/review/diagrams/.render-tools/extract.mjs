import fs from 'node:fs';
import {createRequire} from 'node:module';
const require=createRequire(import.meta.url);
const {JSDOM}=require('C:/Users/Sanjeev/AppData/Local/Programs/Antigravity IDE/resources/app/node_modules/jsdom');
const dom=new JSDOM('<html><body></body></html>');globalThis.window=dom.window;globalThis.document=dom.window.document;
const {default:m}=await import('file:///C:/Users/Sanjeev/AppData/Local/Programs/Antigravity%20IDE/resources/app/node_modules/mermaid/dist/mermaid.esm.mjs');
m.initialize({startOnLoad:false,htmlLabels:false});
for(const file of fs.readdirSync('docs/review/diagrams').filter(x=>x.endsWith('.mmd')).sort()){
 const d=await m.mermaidAPI.getDiagramFromText(fs.readFileSync('docs/review/diagrams/'+file,'utf8'));
 const db=d.db; const data={type:d.type};
 for(const k of ['getVertices','getEdges','getSubGraphs','getClasses','getRelations','getActors','getMessages']){
  if(typeof db[k]==='function'){let x=db[k]();data[k]=x instanceof Map?Object.fromEntries(x):x;}
 }
 fs.writeFileSync('docs/review/diagrams/.render-tools/'+file.replace('.mmd','.ast.json'),JSON.stringify(data,null,2));
 console.log(file,Object.keys(data));
}
