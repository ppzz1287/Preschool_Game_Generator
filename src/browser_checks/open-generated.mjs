import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import path from 'node:path';
import {pointer,restartControl} from './browser-controls.mjs';
const run=path.resolve(process.argv[2]);const require=createRequire(path.join(process.argv[3],'_loader.cjs'));const {chromium}=require('playwright');
const design=JSON.parse(await readFile(path.join(run,'design.json'),'utf8'));
try{const tests=JSON.parse(await readFile(path.join(run,'test-plan.json'),'utf8'));design.positive_path=tests.positive_path;design.mistake_path=tests.mistake_path}catch(e){if(e.code!=='ENOENT')throw e}
const evidence=path.join(run,'browser');await mkdir(evidence,{recursive:true});
const results=[],errors=[],requests=[],trace=[];
const browser=await chromium.launch({...(process.env.SHIJIE_BROWSER_CHANNEL?{channel:process.env.SHIJIE_BROWSER_CHANNEL}:{}),headless:true});
const context=await browser.newContext({viewport:{width:1280,height:900},offline:true,reducedMotion:'reduce'});
context.setDefaultTimeout(5000);await context.route(/^https?:/,r=>{requests.push(r.request().url());return r.abort()});
const page=await context.newPage();page.on('pageerror',e=>errors.push(e.message));
let frame;
async function load(p=page){await p.goto(pathToFileURL(path.join(run,'draft.html')).href);const f=p.frames().find(f=>f.parentFrame());await f.waitForFunction(()=>window.gameProbe?.snapshot);return f}
async function snap(f=frame){return await f.evaluate(()=>window.gameProbe.snapshot())}
async function settled(f=frame){await f.waitForFunction(()=>window.gameProbe.snapshot().busy===false,{},{timeout:8000})}
async function check(name,fn){await fn();results.push({name,status:'PASS'})}
function expected(a,before,after,negative){
 if(!negative)return;
 if(a.expect_progress==='unchanged')assert.equal(after.progress,before.progress,'Invalid/repeated action must not earn progress');
 else if(a.expect_progress==='increase')assert(after.progress>before.progress,'Expected valid setup action to advance progress');
 else if(a.expect_progress==='nondecreasing')assert(after.progress>=before.progress,'Progress unexpectedly decreased');
 if(typeof a.expect_completed==='boolean')assert.equal(after.completed,a.expect_completed,'Completion differs from requirement');
}
async function action(a,f=frame,p=page,negative=false,waitAfter=true,touch=false){
 await settled(f);
 const before=await snap(f);
 if(a.action==='click_wrong_count'){const count=await f.locator(a.selector).count();const options=f.locator(a.target);let found=false;for(let i=0;i<await options.count();i++){if(Number(await options.nth(i).innerText())!==count){await pointer(options.nth(i),touch);found=true;break}}assert(found,'a wrong numeric option must exist');if(waitAfter)await settled(f);const after=await snap(f);expected(a,before,after,negative);trace.push({action:a,visible_count:count,snapshot:after});return}
 if(a.action==='click_count'){const count=await f.locator(a.selector).count();assert(count>0);assert(a.target.includes('{count}'));await pointer(f.locator(a.target.replace('{count}',String(count))),touch);if(waitAfter)await settled(f);const after=await snap(f);expected(a,before,after,negative);trace.push({action:a,visible_count:count,snapshot:after});return}
 const locator=f.locator(a.selector);assert.equal(await locator.count(),1,'selector must identify one target');
 if(negative&&a.action==='click'&&await locator.isDisabled()){const after=await snap(f);expected(a,before,after,negative);trace.push({action:a,result:'DISABLED_CONTROL_BLOCKS_INPUT; no forced click',snapshot:after});return}
 let adaptation;
 if(a.action==='click')adaptation=await pointer(locator,touch);
 else if(a.action==='key'){await locator.focus();await p.keyboard.press(a.key)}
 else if(a.action==='drag'){await locator.scrollIntoViewIfNeeded();const x=await locator.boundingBox(),y=await f.locator(a.target).boundingBox();await p.mouse.move(x.x+x.width/2,x.y+x.height/2);await p.mouse.down();await p.mouse.move(y.x+y.width/2,y.y+y.height/2,{steps:12});await p.mouse.up()}
 if(waitAfter)await settled(f);const after=await snap(f);expected(a,before,after,negative);trace.push({action:a,adaptation,snapshot:after});
}
async function completed(f=frame){await f.waitForFunction(()=>{const s=window.gameProbe.snapshot();return s.completed===true&&s.phase==='complete'&&s.busy===false},null,{timeout:8000})}
async function reset(f=frame,touch=false){const used=await restartControl(f,touch);trace.push({reset_control:used});await f.waitForFunction(()=>{const s=window.gameProbe.snapshot();return s.phase==='intro'&&!s.completed&&s.progress===0&&s.busy===false},null,{timeout:8000})}
try{
 frame=await load();
 await check('Isolated offline game starts incomplete',async()=>{const s=await snap();assert.equal(s.completed,false);assert.equal(s.phase,'intro');assert.equal(typeof s.busy,'boolean');assert(Number.isFinite(s.progress));assert(Array.isArray(s.events));assert.equal(await page.locator('iframe').getAttribute('sandbox'),'allow-scripts');await page.screenshot({path:path.join(evidence,'01_initial.png'),fullPage:true})});
 await check('Start enters active play',async()=>{await pointer(frame.locator('#start'));await settled();assert.equal((await snap()).phase,'playing');assert.equal((await snap()).completed,false)});
 await check('Invalid actions preserve progress; valid setup follows its own expectation',async()=>{const before=await snap();const explicit=design.mistake_path.every(a=>a.expect_progress&&a.expect_completed===false&&a.requirement);for(const a of design.mistake_path)await action(a,frame,page,true);const after=await snap();assert.equal(after.completed,false);if(!explicit){assert.equal(after.progress,before.progress,'Legacy path retains unchanged-progress expectation');trace.push({warning:'LEGACY_PATH_EXPECTATION; not a fully explicit behavioral plan'})}await page.screenshot({path:path.join(evidence,'02_mistake.png'),fullPage:true})});
 await check('Reset restores initial state after mistake',async()=>{await reset()});
 await check('Actual positive actions reach completion',async()=>{await pointer(frame.locator('#start'));for(const a of design.positive_path)await action(a);await completed();const s=await snap();assert(s.progress>0);assert(s.events.length>0);await page.screenshot({path:path.join(evidence,'03_complete.png'),fullPage:true})});
 await check('Desktop layout fits viewport and reset clears success',async()=>{assert(await frame.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));await reset()});
 await check('Restart during pending completion prevents stale completion',async()=>{await pointer(frame.locator('#start'));for(let i=0;i<design.positive_path.length;i++)await action(design.positive_path[i],frame,page,false,i<design.positive_path.length-1);await reset();await page.waitForTimeout(3200);const s=await snap();assert.equal(s.phase,'intro','Old async work changed reset phase');assert.equal(s.completed,false,'Old async work completed a restarted game');assert.equal(s.progress,0);await page.screenshot({path:path.join(evidence,'05_reset_pending.png'),fullPage:true})});
 await check('Phone positive path is operable',async()=>{const mobile=await browser.newContext({viewport:{width:390,height:844},hasTouch:true,isMobile:true,offline:true,reducedMotion:'reduce'});mobile.setDefaultTimeout(5000);await mobile.route(/^https?:/,r=>{requests.push(r.request().url());return r.abort()});const p=await mobile.newPage();p.on('pageerror',e=>errors.push(e.message));const f=await load(p);await f.locator('#start').tap();
  for(const a of design.positive_path)await action(a,f,p,false,true,true);
  await completed(f);assert(await f.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));await p.screenshot({path:path.join(evidence,'04_phone.png'),fullPage:true});await mobile.close();
 });
 await check('No script errors or attempted external requests',async()=>{assert.deepEqual(errors,[]);assert.deepEqual(requests,[])});
}catch(e){results.push({name:'Failure',status:'FAIL',error:String(e).slice(0,1200)});process.exitCode=1}
finally{
 const hash=createHash('sha256').update(await readFile(path.join(run,'draft.html'))).digest('hex');
 await writeFile(path.join(run,'browser-report.json'),JSON.stringify({status:process.exitCode?'FAIL':'PASS',protocol:'step-expectations-timer-epoch-v1',browser:await browser.version(),draft_sha256:hash,results,page_errors:errors,external_requests:requests,action_trace:trace,limitations:['Model-planned paths are engineering checks, not independent educational validation','Legacy paths without explicit per-step expectations retain old progress assertion','Reset observation bounded to 3200ms; timer runtime does not own promises or animation events','single Chrome engine, emulated phone','screenshots require separate visual review','no teacher or child study']},null,2));await browser.close();console.log(JSON.stringify({status:process.exitCode?'FAIL':'PASS',checks:results.length}));
}
