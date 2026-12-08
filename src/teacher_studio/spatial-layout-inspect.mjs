import {readFile,writeFile} from 'node:fs/promises';
import path from 'node:path';import {createRequire} from 'node:module';
const [folder,modules,output]=process.argv.slice(2),root=path.resolve(folder);
const {chromium}=createRequire(path.join(modules,'_loader.cjs'))('playwright');
const design=JSON.parse(await readFile(path.join(root,'design.json'),'utf8'));
const browser=await chromium.launch({...(process.env.SHIJIE_BROWSER_CHANNEL?{channel:process.env.SHIJIE_BROWSER_CHANNEL}:{}),headless:true,args:['--enable-unsafe-swiftshader']});
try{const page=await browser.newPage({viewport:{width:1100,height:760}});const errors=[];page.on('pageerror',e=>errors.push(e.message));
 await page.route('**/*',async route=>{const url=new URL(route.request().url());if(url.origin!=='http://spatial-layout.test')return route.abort();if(url.pathname==='/favicon.ico')return route.fulfill({status:204});const file=path.resolve(root,'.'+decodeURIComponent(url.pathname));if(!file.startsWith(root+path.sep))return route.abort();const body=await readFile(file);return route.fulfill({body,contentType:({'.html':'text/html','.js':'text/javascript','.glb':'model/gltf-binary'})[path.extname(file)]||'application/octet-stream'});});
 await page.goto('http://spatial-layout.test/game.html');await page.waitForFunction(()=>window.spatialProbe?.cameraBasis(),null,{timeout:45000});
 const measured=await page.evaluate(design=>{const snap=spatialProbe.snapshot();return {right:spatialProbe.cameraBasis().right,objects:Object.fromEntries(design.objects.map(o=>[o.id,{position:snap.positions[o.id],bounds:spatialProbe.worldBounds(o.id),part_colors:Object.fromEntries(design.assets.find(a=>a.id===o.asset).recipe.parts.map(p=>[p.name,spatialProbe.colors(o.id+'.'+p.name)]))}]))};},design);
 measured.textures=await page.evaluate(design=>Object.fromEntries(design.objects.map(o=>[o.id,Object.fromEntries(design.assets.find(a=>a.id===o.asset).recipe.parts.map(p=>[p.name,spatialProbe.textureInfo(o.id+'.'+p.name)]))])),design);
 if(errors.length)throw Error(errors.join('\n'));await writeFile(output,JSON.stringify(measured,null,2));
}finally{await browser.close();}
