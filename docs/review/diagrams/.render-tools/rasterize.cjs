const fs=require('fs');const path=require('path');
const sharp=require('C:/Users/Sanjeev/Desktop/STACK/ClariCart/frontend/node_modules/sharp');
const root=path.resolve('docs/review/diagrams/exports');
(async()=>{for(const file of fs.readdirSync(root).filter(x=>x.endsWith('.svg')&&!x.endsWith('.raw.svg'))){await sharp(fs.readFileSync(path.join(root,file))).png().withMetadata({density:288}).toFile(path.join(root,file.replace('.svg','.png')));console.log(file);}})().catch(e=>{console.error(e);process.exitCode=1;});
