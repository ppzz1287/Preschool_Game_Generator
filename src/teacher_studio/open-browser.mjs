import {readFile,writeFile,mkdir} from 'node:fs/promises';
import {createRequire} from 'node:module';
import {pathToFileURL} from 'node:url';
import {createHash} from 'node:crypto';
import assert from 'node:assert/strict';
import path from 'node:path';
import {pointer,restartControl} from '../browser_checks/browser-controls.mjs';
import {renderedPoint} from './rendered-hit-point.mjs';
const run=path.resolve(process.argv[2]);const require=createRequire(path.join(process.argv[3],'_loader.cjs'));const {chromium}=require('playwright');
const digest=async name=>createHash('sha256').update(await readFile(path.join(run,name))).digest('hex');
const expectedBinding=JSON.parse(await readFile(path.join(run,'test-plan-binding.json'),'utf8'));
const artifactBinding=Object.fromEntries(await Promise.all(Object.keys(expectedBinding).map(async n=>[n,await digest(n)])));
assert.deepEqual(artifactBinding,expectedBinding,'Test plan must be bound to these exact artifacts');
const design=JSON.parse(await readFile(path.join(run,'design.json'),'utf8'));
try{const tests=JSON.parse(await readFile(path.join(run,'test-plan.json'),'utf8'));design.positive_path=tests.positive_path;design.mistake_path=tests.mistake_path}catch(e){if(e.code!=='ENOENT')throw e}
try{const setup=JSON.parse(await readFile(path.join(run,'setup-path.json'),'utf8'));design.positive_path=[...setup,...design.positive_path];design.mistake_path=[...setup,...design.mistake_path]}catch(e){if(e.code!=='ENOENT')throw e}
const evidence=path.join(run,'browser');await mkdir(evidence,{recursive:true});
const results=[],errors=[],requests=[],trace=[];
const visualSpec=await readFile(path.join(run,'visual-spec.json'),'utf8').then(JSON.parse).catch(()=>null);
async function lockedFreePieces(f,p,touch=false){
 if(visualSpec?.contract?.drag_mode!=='free')return;
 for(const item of visualSpec.contract.objects.filter(o=>o.role==='item')){
  const before=await f.evaluate(id=>gameProbe.targetRect(id),item.id);assert(before);
  const canvas=await f.locator('canvas').boundingBox(),host=await (await f.frameElement()).boundingBox();
  const toward=before.x+host.x>canvas.x+canvas.width/2?.1:.9;
  await action({action:'drag',selector:'game:'+item.id,target:'game:'+item.id,points:[{x:.5,y:.5},{x:toward,y:.5}],expect_progress:'unchanged',expect_completed:true,requirement:'完成布置后该素材不能继续移动'},f,p,false,true,touch);
  const after=await f.evaluate(id=>gameProbe.targetRect(id),item.id);assert.deepEqual(after,before,'Completed free-layout pieces must stay locked');trace.at(-1).locked_geometry={id:item.id,before,after};
 }
}
const browser=await chromium.launch({...(process.env.SHIJIE_BROWSER_CHANNEL?{channel:process.env.SHIJIE_BROWSER_CHANNEL}:{}),headless:true});
const context=await browser.newContext({viewport:{width:1280,height:900},offline:true,reducedMotion:'reduce'});
context.setDefaultTimeout(5000);await context.route(/^https?:/,r=>{requests.push(r.request().url());return r.abort()});
const page=await context.newPage();page.on('pageerror',e=>errors.push(e.message));
let frame,currentScenario=null;
async function load(p=page){await p.goto(pathToFileURL(path.join(run,'draft.html')).href);const f=p.frames().find(f=>f.parentFrame());await f.waitForFunction(()=>window.gameProbe?.snapshot);return f}
async function snap(f=frame){return await f.evaluate(()=>window.gameProbe.snapshot())}
async function settled(f=frame){await f.evaluate(()=>window.Phaser?new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(r))):null);await f.waitForFunction(()=>window.gameProbe.snapshot().busy===false,{},{timeout:8000})}
async function check(name,fn){currentScenario=name;try{await fn();results.push({name,status:'PASS'})}finally{currentScenario=null;}}
function expected(a,before,after,checkAction){
 if(!checkAction)return;
 if(a.expect_progress==='unchanged')assert.equal(after.progress,before.progress,'Invalid/repeated action must not earn progress');
 else if(a.expect_progress==='increase')assert(after.progress>before.progress,'Expected action to advance progress');
 else if(a.expect_progress==='nondecreasing')assert(after.progress>=before.progress,'Progress unexpectedly decreased');
 if(a.expect_motion){
  assert(before.player&&after.player,'The game must register the controlled player position');
  const travelled=Math.hypot(after.player.x-before.player.x,after.player.y-before.player.y);
  if(a.expect_motion==='moved')assert(travelled>=12,'Held key must move the player');
  else assert(travelled<1,'Player should remain at its position');
 }
 if(a.expect_event){
  const emitted=after.events.slice(before.events.length);
  assert(emitted.some(event=>event.type===a.expect_event),'Expected game event: '+a.expect_event);
 }
 if(typeof a.expect_completed==='boolean')assert.equal(after.completed,a.expect_completed,'Completion differs from requirement');
}
const touchSessions=new WeakMap();
async function canvasTouch(page,kind,points,duration=0){
 const [start]=points;
 if(kind==='click'){await page.touchscreen.tap(start.x,start.y);return;}
 if(!touchSessions.has(page))touchSessions.set(page,await page.context().newCDPSession(page));
 const session=touchSessions.get(page);
 const send=(type,point)=>session.send('Input.dispatchTouchEvent',{type,touchPoints:point?[point]:[]});
 await send('touchStart',start);
 try{
  if(kind==='hold')await page.waitForTimeout(duration);
  else for(let i=1;i<points.length;i++){
   const from=points[i-1],to=points[i],steps=8;
   for(let n=1;n<=steps;n++){
    await send('touchMove',{x:from.x+(to.x-from.x)*n/steps,y:from.y+(to.y-from.y)*n/steps});
    if(duration)await page.waitForTimeout(duration/((points.length-1)*steps));
   }
  }
 }finally{await send('touchEnd');}
}
async function action(a,f=frame,p=page,negative=false,waitAfter=true,touch=false){
 await settled(f);
 const before=await snap(f);
 const checkAction=negative||(waitAfter&&await f.evaluate(()=>!!window.Phaser));
 const attempt={action:a,negative,before,status:'STARTED',scenario:currentScenario,waited_for_settle:waitAfter,behavior_assertions_checked:checkAction};trace.push(attempt);
 try{
 if(a.action==='hold_key'){
  await f.locator('#game canvas').focus();
  await p.keyboard.down(a.key);
  try{await p.waitForTimeout(a.duration_ms);}finally{await p.keyboard.up(a.key);}
  if(waitAfter)await settled(f);
  const after=await snap(f);
  expected(a,before,after,checkAction);
  attempt.status='PASS';attempt.after=after;attempt.adapter='real_continuous_keyboard';
  return;
 }
 if(a.selector==='#game canvas'&&a.action==='drag'&&a.target?.startsWith('game:')&&a.points?.length>=2){
  const c=await f.locator('#game canvas').boundingBox();assert(c);
  const declared=await f.evaluate(id=>window.gameProbe.targetRect(id),a.target.slice(5));assert(declared,'Intended source is missing');
  const host=await (await f.frameElement()).boundingBox(),sx=c.x+c.width*a.points[0].x,sy=c.y+c.height*a.points[0].y;
  const actual={...declared,x:declared.x+host.x,y:declared.y+host.y};attempt.intended_source_css_bounds=actual;
  assert(sx>=actual.x-.5&&sx<=actual.x+actual.width+.5&&sy>=actual.y-.5&&sy<=actual.y+actual.height+.5,'Canvas trajectory must start inside the declared source; do not count a missed gesture as a successful drag');
  if(touch){
   await canvasTouch(p,'drag',a.points.map(q=>({x:c.x+c.width*q.x,y:c.y+c.height*q.y})),a.duration_ms||300);
   if(waitAfter)await settled(f);
   const after=await snap(f);expected(a,before,after,checkAction);attempt.status='PASS';attempt.after=after;attempt.adapter='real_canvas_touch';return;
  }
  const start=a.points[0];await p.mouse.move(c.x+c.width*start.x,c.y+c.height*start.y);await p.mouse.down();try{for(const q of a.points.slice(1)){await p.mouse.move(c.x+c.width*q.x,c.y+c.height*q.y,{steps:15});await p.waitForTimeout((a.duration_ms||300)/(a.points.length-1))}}finally{await p.mouse.up()}
  if(waitAfter)await settled(f);const after=await snap(f);expected(a,before,after,checkAction);attempt.status='PASS';attempt.after=after;attempt.adapter='real_canvas_drag_points';return;
 }
 const canvasSelector=a.selector.startsWith('game:')?a.selector:(a.selector==='#game canvas'&&a.action!=='drag'&&a.target?.startsWith('game:')?a.target:null);
 if(canvasSelector){
  const rect=async selector=>{const r=await f.evaluate(id=>window.gameProbe.targetRect(id),selector.startsWith('game:')?selector.slice(5):selector);assert(r&&r.width>0&&r.height>0,'Declared Canvas target is missing, hidden, or has no usable input bounds: '+selector);const host=await (await f.frameElement()).boundingBox();return {...r,x:r.x+host.x,y:r.y+host.y}};
  const b=await rect(canvasSelector),at=q=>({x:b.x+b.width*q.x,y:b.y+b.height*q.y}),points=a.points||[{x:.5,y:.5},{x:.5,y:.5}],start=at(points[0]);attempt.target_css_bounds=b;
  if(touch&&['click','drag','hold','stroke'].includes(a.action)){
   let route=a.action==='stroke'?points.map(at):[start];
   if(a.action==='drag'){
    if(a.target===a.selector&&a.points?.length>=2)route=points.map(at);
    else {const t=await rect(a.target);route.push({x:t.x+t.width/2,y:t.y+t.height/2});}
   }
   await canvasTouch(p,a.action,route,a.duration_ms||(a.action==='drag'?200:0));
   if(waitAfter)await settled(f);
   const after=await snap(f);expected(a,before,after,checkAction);attempt.status='PASS';attempt.after=after;attempt.adapter='real_canvas_touch';return;
  }
  await p.mouse.move(start.x,start.y);
  if(a.action==='click')await p.mouse.click(start.x,start.y);
  else if(a.action==='key')await p.keyboard.press(a.key);
  else if(a.action==='drag'){await p.mouse.down();try{if(a.target===a.selector&&a.points?.length>=2){for(const q of a.points.slice(1)){const to=at(q);await p.mouse.move(to.x,to.y,{steps:15});await p.waitForTimeout((a.duration_ms||300)/(a.points.length-1))}}else{const t=await rect(a.target);await p.mouse.move(t.x+t.width/2,t.y+t.height/2,{steps:15})}}finally{await p.mouse.up()}}
  else if(a.action==='hold'||a.action==='stroke'){assert(a.duration_ms>=100&&a.duration_ms<=6000);await p.mouse.down();try{for(const q of points.slice(1)){if(a.action==='stroke'){const to=at(q);await p.mouse.move(to.x,to.y,{steps:8})}await p.waitForTimeout(a.duration_ms/(points.length-1))}}finally{await p.mouse.up()}}
  else throw Error('Unsupported Canvas action');
  if(waitAfter)await settled(f);const after=await snap(f);expected(a,before,after,checkAction);attempt.status='PASS';attempt.after=after;attempt.adapter='real_canvas_pointer';return;
 }
 if(a.action==='click_wrong_count'){const count=await f.locator(a.selector).count();const options=f.locator(a.target);let found=false;for(let i=0;i<await options.count();i++){if(Number(await options.nth(i).innerText())!==count){await pointer(options.nth(i),touch);found=true;break}}assert(found,'a wrong numeric option must exist');if(waitAfter)await settled(f);const after=await snap(f);expected(a,before,after,checkAction);trace.push({action:a,visible_count:count,snapshot:after});return}
 if(a.action==='click_count'){const count=await f.locator(a.selector).count();assert(count>0);assert(a.target.includes('{count}'));await pointer(f.locator(a.target.replace('{count}',String(count))),touch);if(waitAfter)await settled(f);const after=await snap(f);expected(a,before,after,checkAction);trace.push({action:a,visible_count:count,snapshot:after});return}
 const locator=f.locator(a.selector);assert.equal(await locator.count(),1,'selector must identify one target');
 if(negative&&a.action==='click'&&await locator.isDisabled()){const after=await snap(f);expected(a,before,after,checkAction);trace.push({action:a,result:'DISABLED_CONTROL_BLOCKS_INPUT; no forced click',snapshot:after});return}
 let adaptation;
 if(a.action==='click')adaptation=await pointer(locator,touch);
 else if(a.action==='key'){await locator.focus();await p.keyboard.press(a.key)}
 else if(a.action==='drag'){const x=await renderedPoint(locator),y=await renderedPoint(f.locator(a.target));await p.mouse.move(x.x,x.y);await p.mouse.down();try{await p.mouse.move(y.x,y.y,{steps:12})}finally{await p.mouse.up()}}
 else if(a.action==='hold'||a.action==='stroke'){
  assert(a.duration_ms>=100&&a.duration_ms<=6000);await locator.scrollIntoViewIfNeeded();const b=await locator.boundingBox();assert(b&&b.width>0&&b.height>0);
  const points=a.action==='stroke'?a.points:[{x:.5,y:.5},{x:.5,y:.5}];assert(points.length>=2&&points.every(q=>q.x>=0&&q.x<=1&&q.y>=0&&q.y<=1));
  const start=await renderedPoint(locator,points[0]);attempt.actual_start_point=start.normalized;await p.mouse.move(start.x,start.y);await p.mouse.down();try{for(const q of points.slice(1)){if(a.action==='stroke')await p.mouse.move(b.x+b.width*q.x,b.y+b.height*q.y,{steps:8});await p.waitForTimeout(a.duration_ms/(points.length-1))}}finally{await p.mouse.up()}
 }
 if(waitAfter)await settled(f);const after=await snap(f);expected(a,before,after,checkAction);trace.push({action:a,adaptation,snapshot:after});
 attempt.status='PASS';attempt.after=after;
 }catch(error){attempt.status='FAIL';attempt.error=String(error);attempt.after=await snap(f).catch(()=>null);await p.screenshot({path:path.join(evidence,'failure.png'),fullPage:true}).catch(()=>{});throw error}finally{if(attempt.status==='STARTED'){attempt.status='PASS';attempt.after=await snap(f).catch(()=>null)}}
}
async function completed(f=frame){await f.waitForFunction(()=>{const s=window.gameProbe.snapshot();return s.completed===true&&s.phase==='complete'&&s.busy===false},null,{timeout:8000})}
async function reset(f=frame,touch=false){const used=await restartControl(f,touch);trace.push({reset_control:used});await f.waitForFunction(()=>{const s=window.gameProbe.snapshot();return s.phase==='intro'&&!s.completed&&s.progress===0&&s.busy===false},null,{timeout:8000})}
try{
 frame=await load();
 await check('Isolated offline game starts incomplete',async()=>{const s=await snap();assert.equal(s.completed,false);assert.equal(s.phase,'intro');assert.equal(typeof s.busy,'boolean');assert(Number.isFinite(s.progress));assert(Array.isArray(s.events));assert.equal(await page.locator('iframe').getAttribute('sandbox'),'allow-scripts');await page.screenshot({path:path.join(evidence,'01_initial.png'),fullPage:true})});
 await check('Start enters active play',async()=>{await pointer(frame.locator('#start'));await settled();assert.equal((await snap()).phase,'playing');assert.equal((await snap()).completed,false);await page.screenshot({path:path.join(evidence,'playing.png'),fullPage:true})});
 await check('Invalid actions preserve progress; valid setup follows its own expectation',async()=>{const before=await snap();const explicit=design.mistake_path.every(a=>a.expect_progress&&a.expect_completed===false&&a.requirement);for(const a of design.mistake_path)await action(a,frame,page,true);const after=await snap();assert.equal(after.completed,false);if(!explicit){assert.equal(after.progress,before.progress,'Legacy path retains unchanged-progress expectation');trace.push({warning:'LEGACY_PATH_EXPECTATION; not a fully explicit behavioral plan'})}await page.screenshot({path:path.join(evidence,'02_mistake.png'),fullPage:true})});
 await check('Reset restores initial state after mistake',async()=>{await reset()});
 await check('Actual positive actions reach completion',async()=>{await pointer(frame.locator('#start'));for(const a of design.positive_path)await action(a);await completed();const s=await snap();if(design.positive_path.some(a=>!a.expect_progress))assert(s.progress>0);assert(s.events.length>0);await page.screenshot({path:path.join(evidence,'03_complete.png'),fullPage:true})});
 let supplemental=[];
 try{supplemental=JSON.parse(await readFile(path.join(run,'supplemental-paths.json'),'utf8'))}catch(e){if(e.code!=='ENOENT')throw e}
 for(const [index,scenario] of supplemental.entries())await check('Supplemental: '+scenario.name,async()=>{
  await reset();await pointer(frame.locator('#start'));await settled();
  for(const a of scenario.actions)await action(a);
  for(const move of scenario.same_area_moves||[]){
   const before=await snap();const r=await frame.evaluate(id=>gameProbe.targetRect(id),move.id);assert(r);
   const host=await (await frame.frameElement()).boundingBox();const x=host.x+r.x+r.width/2,y=host.y+r.y+r.height/2;
   await page.mouse.move(x,y);await page.mouse.down();await page.mouse.move(x+move.dx,y+move.dy,{steps:12});await page.mouse.up();await settled();
   const after=await snap(),actual=await frame.evaluate(id=>gameProbe.targetRect(id),move.id);
   assert.equal(after.progress,before.progress);assert(Math.abs(actual.x-r.x)>1 || Math.abs(actual.y-r.y)>1,'Same-area movement must actually move');
   trace.push({status:'PASS',action:{action:'same_area_drag',selector:'game:'+move.id},before,after,position_before:r,position_after:actual});
  }
  for(const id of scenario.outside_drags||[]){
   const before=await snap();const r=await frame.evaluate(id=>gameProbe.targetRect(id),id);assert(r,'Outside-drag source must be available');
   const host=await (await frame.frameElement()).boundingBox();const c=await frame.locator('#game canvas').boundingBox();
   await page.mouse.move(host.x+r.x+r.width/2,host.y+r.y+r.height/2);await page.mouse.down();
   await page.mouse.move(c.x+c.width+25,c.y+25,{steps:16});await page.mouse.up();await settled();
   const after=await snap();assert.equal(after.progress,before.progress);assert.equal(after.completed,before.completed);
   assert.deepEqual(await frame.evaluate(id=>gameProbe.targetRect(id),id),r,'Outside release restores object');
   trace.push({status:'PASS',action:{action:'drag_outside_canvas',selector:'game:'+id},before,after});
  }
  for(const id of scenario.unavailable_targets||[])assert.equal(await frame.evaluate(id=>gameProbe.targetRect(id),id),null,'Unavailable action must remain locked: '+id);
  await page.screenshot({path:path.join(evidence,`supplemental-${index+1}.png`),fullPage:true});
 });
 await check('Desktop layout fits viewport and reset clears success',async()=>{await lockedFreePieces(frame,page);assert(await frame.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));await reset()});
 await check('Restart during pending completion prevents stale completion',async()=>{await pointer(frame.locator('#start'));for(let i=0;i<design.positive_path.length;i++)await action(design.positive_path[i],frame,page,false,i<design.positive_path.length-1);await reset();await page.waitForTimeout(3200);const s=await snap();assert.equal(s.phase,'intro','Old async work changed reset phase');assert.equal(s.completed,false,'Old async work completed a restarted game');assert.equal(s.progress,0);await page.screenshot({path:path.join(evidence,'05_reset_pending.png'),fullPage:true})});
 await check('No script errors or attempted external requests',async()=>{assert.deepEqual(errors,[]);assert.deepEqual(requests,[])});
}catch(e){results.push({name:'Failure',status:'FAIL',error:String(e).slice(0,1200)});process.exitCode=1}
finally{
 const hash=createHash('sha256').update(await readFile(path.join(run,'draft.html'))).digest('hex');
 const afterBinding=Object.fromEntries(await Promise.all(Object.keys(artifactBinding).map(async n=>[n,await digest(n)])));if(JSON.stringify(afterBinding)!==JSON.stringify(artifactBinding)){results.push({name:'Artifacts unchanged during play',status:'FAIL'});process.exitCode=1}
 await writeFile(path.join(run,'browser-report.json'),JSON.stringify({status:process.exitCode?'FAIL':'PASS',protocol:'artifact-bound-continuous-input-v2',artifact_binding:artifactBinding,browser:await browser.version(),draft_sha256:hash,results,page_errors:errors,external_requests:requests,action_trace:trace,limitations:['Model-planned paths are engineering checks, not independent educational validation','Legacy paths without explicit per-step expectations retain old progress assertion','Reset observation bounded to 3200ms; timer runtime does not own promises or animation events','desktop web only; single Chrome engine; real mouse input and keyboard when required','screenshots require separate visual review','no teacher or child study']},null,2));await browser.close();console.log(JSON.stringify({status:process.exitCode?'FAIL':'PASS',checks:results.length}));
}
