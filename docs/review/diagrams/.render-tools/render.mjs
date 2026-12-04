// Documentation-only renderer. Uses installed Mermaid, jsdom and sharp; no app imports.
import fs from 'node:fs';
import path from 'node:path';
import {createRequire} from 'node:module';
const require=createRequire(import.meta.url);
const modules='C:/Users/Sanjeev/AppData/Local/Programs/Antigravity IDE/resources/app/node_modules';
const {JSDOM}=require(modules+'/jsdom');
const {parsePath,absolutize,normalize}=require(modules+'/path-data-parser');
const sharp=require('C:/Users/Sanjeev/Desktop/STACK/ClariCart/frontend/node_modules/sharp');
const dom=new JSDOM('<!doctype html><html><body></body></html>',{pretendToBeVisual:true});
globalThis.window=dom.window; globalThis.document=dom.window.document;
globalThis.SVGElement=dom.window.SVGElement;
const metrics=JSON.parse(fs.readFileSync(new URL('./font-metrics.json',import.meta.url),'utf8'));
function fontSize(el){
 for(let p=el;p?.getAttribute;p=p.parentElement){
  const match=(p.getAttribute('style')||'').match(/font-size:\s*([\d.]+)/);
  const v=match?.[1] || p.getAttribute('font-size'); if(v)return parseFloat(v);
 }
 return 24;
}
function measure(text,size){return [...text].reduce((a,c)=>a+(metrics[c]??0.65),0)*size*1.025;}
const n=(el,key,f=0)=>parseFloat(el.getAttribute(key))||f;
const empty=()=>({x:0,y:0,width:0,height:0});
function union(boxes){
 if(!boxes.length)return empty(); const x=Math.min(...boxes.map(b=>b.x)),y=Math.min(...boxes.map(b=>b.y));
 return {x,y,width:Math.max(...boxes.map(b=>b.x+b.width))-x,height:Math.max(...boxes.map(b=>b.y+b.height))-y};
}
function transform(b,t){
 let x=b.x,y=b.y,w=b.width,h=b.height;
 for(const m of (t||'').matchAll(/(translate|scale)\(([^)]*)\)/g)){
  const [a,c]=m[2].split(/[ ,]+/).map(Number);if(m[1]==='translate'){x+=a;y+=c||0;}else{x*=a;y*=c??a;w*=a;h*=c??a;}
 }return{x,y,width:w,height:h};
}
function bbox(el){
 const tag=el.tagName.toLowerCase();
 if(['defs','style','title','desc','marker'].includes(tag))return empty();
 if(tag==='text'||tag==='tspan'){
  const size=fontSize(el),spans=[...el.children].filter(c=>c.tagName.toLowerCase()==='tspan');
  if(spans.length){
   let y=n(el,'y'),x=n(el,'x'); const boxes=[];
   for(const s of spans){if(s.hasAttribute('y')){const v=s.getAttribute('y');y=parseFloat(v)*(v.includes('em')?size:1);} const dy=s.getAttribute('dy')||'0';y+=parseFloat(dy)*(dy.includes('em')?size:1)||0;
    const w=measure(s.textContent,size);let sx=s.hasAttribute('x')?n(s,'x'):x;
    const anchor=s.getAttribute('text-anchor')||el.getAttribute('text-anchor');if(anchor==='middle')sx-=w/2;if(anchor==='end')sx-=w;
    boxes.push({x:sx,y:y-size*0.82,width:w,height:size*1.18});}
   return union(boxes);
  }
  const width=measure(el.textContent,size),anchor=el.getAttribute('text-anchor');
  return{x:n(el,'x')-(anchor==='middle'?width/2:anchor==='end'?width:0),y:n(el,'y')-size*.82,width,height:size*1.18};
 }
 if(tag==='rect'||tag==='foreignobject'||tag==='image')return{x:n(el,'x'),y:n(el,'y'),width:n(el,'width'),height:n(el,'height')};
 if(tag==='circle'||tag==='ellipse'){const rx=n(el,'rx',n(el,'r')),ry=n(el,'ry',n(el,'r'));return{x:n(el,'cx')-rx,y:n(el,'cy')-ry,width:rx*2,height:ry*2};}
 if(tag==='line')return union([{x:n(el,'x1'),y:n(el,'y1'),width:0,height:0},{x:n(el,'x2'),y:n(el,'y2'),width:0,height:0}]);
 if(tag==='polygon'||tag==='polyline'){
  const nums=(el.getAttribute('points')||'').match(/-?\d*\.?\d+(?:e[-+]?\d+)?/gi)?.map(Number)||[];
  return union(Array.from({length:Math.floor(nums.length/2)},(_,i)=>({x:nums[2*i],y:nums[2*i+1],width:0,height:0})));
 }
 if(tag==='path'){
  try {const segs=normalize(absolutize(parsePath(el.getAttribute('d')||'')));const pts=[];for(const s of segs){for(let i=0;i+1<s.data.length;i+=2)pts.push({x:s.data[i],y:s.data[i+1],width:0,height:0});}return union(pts);}catch{return empty();}
 }
 return union([...el.children].filter(c=>!['defs','style','title','desc'].includes(c.tagName.toLowerCase())).map(c=>transform(bbox(c),c.getAttribute('transform'))));
}
dom.window.SVGElement.prototype.getBBox=function(){return bbox(this);};
dom.window.SVGElement.prototype.getComputedTextLength=function(){return measure(this.textContent,fontSize(this));};
dom.window.SVGElement.prototype.getBoundingClientRect=function(){const b=bbox(this);return{...b,top:b.y,left:b.x,right:b.x+b.width,bottom:b.y+b.height};};
const {default:mermaid}=await import('file:///'+modules.replaceAll(' ','%20')+'/mermaid/dist/mermaid.esm.mjs');
const config={startOnLoad:false,securityLevel:'strict',theme:'base',fontFamily:'Arial',fontSize:24,htmlLabels:false,
 deterministicIds:true,deterministicIDSeed:'aaflht-review',
 themeVariables:{fontFamily:'Arial',fontSize:'24px',primaryColor:'#eaf1fa',primaryTextColor:'#14243b',primaryBorderColor:'#45658b',lineColor:'#334e6e',secondaryColor:'#eef5f5',tertiaryColor:'#f4f6fa',edgeLabelBackground:'#ffffff',clusterBkg:'#f5f8fc',clusterBorder:'#9aacc3',noteBkgColor:'#fff7dd',noteTextColor:'#172b45'},
 flowchart:{htmlLabels:false,useMaxWidth:false,nodeSpacing:32,rankSpacing:66,curve:'linear',padding:18,wrappingWidth:270},
 class:{htmlLabels:false,useMaxWidth:false,nodeSpacing:36,rankSpacing:90},
 sequence:{useMaxWidth:false,diagramMarginX:30,diagramMarginY:18,actorMargin:42,width:180,height:54,boxMargin:10,boxTextMargin:9,noteMargin:16,messageMargin:24,mirrorActors:false,fontFamily:'Arial',actorFontFamily:'Arial',actorFontSize:24,noteFontFamily:'Arial',noteFontSize:22,messageFontFamily:'Arial',messageFontSize:24}
};
const root=path.resolve('docs/review/diagrams'),out=path.join(root,'exports');fs.mkdirSync(out,{recursive:true});
const titles=['System architecture','Execution and recovery','Core UML classes','Retry sequence','Data flow / context overview','Data flow / level 1','RIO focus and roadmap'];
const stats=[];
for(const [index,file] of fs.readdirSync(root).filter(x=>x.endsWith('.mmd')).sort().entries()){
 try{
  mermaid.initialize(config);
  const source=fs.readFileSync(path.join(root,file),'utf8'); const parsed=await mermaid.parse(source);
  const {svg}=await mermaid.render('diagram'+index,source);
  const xml=new JSDOM(svg,{contentType:'image/svg+xml'}); const el=xml.window.document.documentElement;
  let vb=el.getAttribute('viewBox').split(/[ ,]+/).map(Number);
  if(!vb.every(Number.isFinite)||vb[2]<=0||vb[3]<=0)throw Error('Invalid viewBox: '+vb);
  fs.writeFileSync(path.join(out,file.replace('.mmd','.raw.svg')),svg);
  const scale=Math.min(1792/vb[2],864/vb[3]);
  const tx=64+(1792-vb[2]*scale)/2-vb[0]*scale,ty=136+(864-vb[3]*scale)/2-vb[1]*scale;
  const minFont=Math.min(...[...el.querySelectorAll('text')].filter(t=>t.textContent.trim()).map(t=>fontSize(t)))*scale;
  el.removeAttribute('style');el.setAttribute('x','0');el.setAttribute('y','0');el.setAttribute('width',vb[2]);el.setAttribute('height',vb[3]);
  // Keep nested SVG viewBox in its original coordinate system; outer transform is in slide units.
  // Preserve inter-word spaces across nested SVG tspans in Office and librsvg.
  for(const s of el.querySelectorAll('tspan.text-outer-tspan')){s.textContent=s.textContent;s.setAttributeNS('http://www.w3.org/XML/1998/namespace','xml:space','preserve');}
  const inner=el.innerHTML;
  const frame=`<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink" width="3840" height="2160" viewBox="0 0 1920 1080" role="img" aria-labelledby="slide-title"><title id="slide-title">AAFLHT - ${titles[index]}</title><rect width="1920" height="1080" fill="white"/><rect x="64" y="54" width="7" height="46" rx="3" fill="#2563a6"/><text x="91" y="89" font-family="Arial" font-size="38" font-weight="700" fill="#14243b">${titles[index]}</text><text x="1856" y="85" text-anchor="end" font-family="Arial" font-size="21" fill="#53667e">AAFLHT / ${String(index+1).padStart(2,'0')}</text><svg x="${tx+vb[0]*scale}" y="${ty+vb[1]*scale}" width="${vb[2]*scale}" height="${vb[3]*scale}" viewBox="${vb.join(' ')}" id="diagram${index}" style="overflow:visible;font-family:Arial;font-size:24px">${inner}</svg><path d="M64 1028H1856" stroke="#d6dfeb"/><text x="64" y="1059" font-family="Arial" font-size="18" fill="#53667e">Phase I implementation review / See README for evidence and scope</text><text x="1856" y="1059" text-anchor="end" font-family="Arial" font-size="18" fill="#53667e">16:9 / SVG + 3840 x 2160 PNG</text></svg>`;
  const stem=file.replace('.mmd','');fs.writeFileSync(path.join(out,stem+'.svg'),frame);
  await sharp(Buffer.from(frame)).png().withMetadata({density:288}).toFile(path.join(out,stem+'.png'));
  stats.push({file,valid:true,type:parsed.diagramType,viewBox:vb,scale,minTextAt1920:Math.round(minFont*10)/10,png:[3840,2160],svgBytes:Buffer.byteLength(frame)});
  console.log(stem,JSON.stringify(stats.at(-1)));
 }catch(e){stats.push({file,valid:false,error:e.stack});console.error(file,e.stack);}
 document.body.innerHTML='';
}
fs.writeFileSync(path.join(out,'render-validation.json'),JSON.stringify({mermaidVersion:'11.12.0',renderer:'Mermaid + jsdom measured-text SVG, sharp/librsvg PNG',config,diagrams:stats},null,2));
if(stats.some(s=>!s.valid))process.exitCode=1;
