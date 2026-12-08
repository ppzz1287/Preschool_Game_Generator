import assert from 'node:assert/strict';
import {createHash} from 'node:crypto';
import {readFile, writeFile} from 'node:fs/promises';
import {createRequire} from 'node:module';
import path from 'node:path';

const [folder, modules, dataFile = 'scene.json'] = process.argv.slice(2);
const {chromium} = createRequire(path.join(modules, '_loader.cjs'))('playwright');
const binding = JSON.parse(await readFile(path.join(folder, 'browser-binding.json'), 'utf8'));
const files = new Map();
for (const [name, hash] of Object.entries(binding)) {
  const bytes = await readFile(path.join(folder, name));
  assert.equal(createHash('sha256').update(bytes).digest('hex'), hash);
  files.set('/' + name, bytes);
}
const source = files.get('/' + dataFile).toString('utf8');
const scene = JSON.parse(dataFile === 'scene.json' ? source : source.slice('window.spatialScene = '.length).trimEnd().slice(0, -1));
const browser = await chromium.launch({...(process.env.SHIJIE_BROWSER_CHANNEL?{channel:process.env.SHIJIE_BROWSER_CHANNEL}:{}), headless: true, args: ['--enable-unsafe-swiftshader']});
const cases = [];
const mime = {'.html': 'text/html', '.js': 'text/javascript', '.json': 'application/json', '.glb': 'model/gltf-binary'};
try {
  for (const [label, viewport] of [['desktop', {width: 1100, height: 760}]]) {
    const page = await browser.newPage({viewport, hasTouch: label === 'phone', isMobile: label === 'phone'});
    let cdp;
    let errors = [];
    page.on('pageerror', error => errors.push(error.message));
    page.on('console', message => { if (message.type() === 'error') errors.push(message.text()); });
    await page.route('**/*', async route => {
      const url = new URL(route.request().url());
      const body = url.origin === 'http://spatial.test' && files.get(url.pathname);
      if (url.origin === 'http://spatial.test' && url.pathname === '/favicon.ico') return route.fulfill({status: 204});
      if (!body) {
        errors.push('Unexpected request ' + url.href);
        return route.abort();
      }
      await route.fulfill({body, contentType: mime[path.extname(url.pathname)]});
    });
    const snap = () => page.evaluate(() => spatialProbe.snapshot());
    const canvas = page.locator('canvas');
    const inspect = ref => page.evaluate(id => spatialProbe.visiblePoints(id), ref);

    let gestureEvidence=[];
    async function gesture(points, duration = 0, samples = 1) {
      gestureEvidence=[];
      const sample=async stage=>{await page.evaluate(()=>new Promise(resolve=>requestAnimationFrame(()=>requestAnimationFrame(resolve))));const snapshot=await snap();const bounds=await page.evaluate(ids=>Object.fromEntries(ids.map(id=>[id,spatialProbe.worldBounds(id)])),scene.objects.map(o=>o.id));gestureEvidence.push({stage,snapshot,bounds});if(snapshot.visual_feedback?.outlines?.length)await page.screenshot({path:path.join(folder,label+'-drag-feedback.png')});};
      const rect = await canvas.boundingBox();
      const [start] = points;
      const screen = p => ({x: rect.x + rect.width * p.x, y: rect.y + rect.height * p.y});
      const first = screen(start);
      if (label === 'desktop') {
        await page.mouse.move(first.x, first.y);
        await page.mouse.down();await sample('pressed');
        try {
          if (points.length === 1 && duration) await page.waitForTimeout(duration);
          for (const p of points.slice(1)) {
            const next = screen(p);
            await page.mouse.move(next.x, next.y, {steps: samples});
            if (duration) await page.waitForTimeout(duration / (points.length - 1));
          }
          await sample('before_release');
        } finally { await page.mouse.up();await sample('released'); }
      } else {
        cdp ??= await page.context().newCDPSession(page);
        const send = (type, p) => cdp.send('Input.dispatchTouchEvent', {type, touchPoints: p ? [{...screen(p), id: 1}] : []});
        await send('touchStart', start);await sample('pressed');
        try {
          if (points.length === 1 && duration) await page.waitForTimeout(duration);
          for (let i = 1; i < points.length; i++) {
            for (let j = 1; j <= samples; j++) {
              const a = points[i-1], b = points[i], t = j / samples;
              await send('touchMove', {x: a.x + (b.x-a.x)*t, y: a.y + (b.y-a.y)*t});
            }
            if (duration) await page.waitForTimeout(duration / (points.length - 1));
          }
          await sample('before_release');
        } finally { await send('touchEnd');await sample('released'); }
      }
    }

    async function press(selector){
      const control=page.locator(selector);
      if(label==='desktop'){await control.click();return;}
      await control.scrollIntoViewIfNeeded();
      const bounds=await control.boundingBox();
      assert(bounds,selector+' not visible');
      cdp ??= await page.context().newCDPSession(page);
      const point={x:bounds.x+bounds.width/2,y:bounds.y+bounds.height/2,id:1};
      await page.waitForTimeout(100);
      await cdp.send('Input.dispatchTouchEvent',{type:'touchStart',touchPoints:[point]});
      await page.waitForTimeout(45);
      await cdp.send('Input.dispatchTouchEvent',{type:'touchEnd',touchPoints:[]});
    }

    async function setView(angle, tilt) {
      const before=await snap();
      let horizontal=(angle-before.view.yaw)%(Math.PI*2);
      if(horizontal>Math.PI)horizontal-=Math.PI*2;
      if(horizontal<-Math.PI)horizontal+=Math.PI*2;
      const vertical=tilt-before.view.pitch;
      const count=Math.max(1,Math.ceil(Math.abs(vertical)/2.5));
      if(!before.view.observing)await press('#orbit');
      await page.waitForFunction(()=>spatialProbe.snapshot().view.observing,null,{timeout:3500});
      for(let i=0;i<count;i++){
        const dx=-horizontal/(count*Math.PI*2),dy=vertical/(count*Math.PI);
        await gesture([{x:.5-dx/2,y:.5-dy/2},{x:.5+dx/2,y:.5+dy/2}],0,5);
      }
      if((await snap()).view.observing)await press('#orbit');
      await page.waitForFunction(()=>!spatialProbe.snapshot().view.observing,null,{timeout:3500});
      assert.deepEqual((await snap()).completed,before.completed,'Orbit cannot complete learning actions');
    }

    async function navigate(ref, stroke=false) {
      if (!scene.orbit_target) return {points:await inspect(ref), route:null};
      const zoom = stroke && ref.split('.')[0]===scene.orbit_target;
      if((await snap()).view.zoomed!==zoom)await press('#view-zoom');
      const first=await snap();
      async function sample() {
        const points=await inspect(ref);
        return {points,route:stroke&&points.length?await strokePath(points,ref):null};
      }
      let sampleNow=await sample();
      if(stroke?sampleNow.route:sampleNow.points.length)return sampleNow;
      for(const tilt of [...new Set([first.view.pitch,.65,-.65,1.22,-1.22,0])]){
        for(let i=0;i<8;i++){
          await setView(first.view.yaw+i*Math.PI/4,tilt);
          sampleNow=await sample();
          if(stroke?sampleNow.route:sampleNow.points.length)return sampleNow;
        }
      }
      return sampleNow;
    }

    async function apply(step) {
      const {points,route}=await navigate(step.source,step.action==='stroke');
      assert(points.length, 'No visible mesh for ' + step.source);
      let [start] = points;
      let trail = [start];
      if (step.action === 'drag') {
        let dest = await inspect(step.target);
        if(step.move_source&&step.drop_placement==='above')dest=await page.evaluate(points=>points.filter(p=>spatialProbe.viewHit(p)?.normal?.y>.5),dest);
        assert(dest.length, 'No visible drag target ' + step.target);
        trail.push(dest[0]);
      }
      if (step.action === 'stroke') {
        trail=route||await strokePath(points,step.source);
        assert(trail, 'No continuous visible stroke path for ' + step.source);
      }
      await gesture(trail, step.duration_ms ? step.duration_ms + 130 : 0, step.action === 'drag' ? 12 : 5);
      return trail;
    }

    async function strokePath(points,ref){
      return page.evaluate(({points, ref}) => {
          const {width, height} = document.querySelector('canvas').getBoundingClientRect();
          for (const a of points.slice(0, 45)) {
            for (const b of points) {
              if (Math.hypot((a.x-b.x)*width, (a.y-b.y)*height) < 12) continue;
              const onSurface = [.15, .3, .5, .7, .85].every(t => {
                const h = spatialProbe.viewHit({x: a.x + (b.x-a.x)*t, y: a.y + (b.y-a.y)*t});
                return h && (h.object === ref || h.part === ref);
              });
              if (onSurface) return [a,b,a,b,a];
            }
          }
      }, {points, ref});
    }

    async function check(name, fn) {
      try { gestureEvidence=[];const result=await fn();if(name==='wrong_input'||name.startsWith('incomplete_'))await page.screenshot({path:path.join(folder,label+'-rejected.png')});cases.push({view:label,name,status:'PASS',...result,interaction_samples:gestureEvidence}); }
      catch (error) {
        cases.push({view: label, name, status: 'FAIL', error: error.message, browserErrors: errors});
        throw error;
      }
    }

    try {
      await check('load', async () => {
        await page.goto('http://spatial.test/game.html');
        await page.waitForFunction(() => window.spatialProbe, {}, {timeout: 12000});
        assert.equal((await snap()).phase, 'intro');
        await page.locator('#start').click();
        assert.equal((await snap()).phase, 'playing');
        const textures={};
        for(const [id,parts] of Object.entries(scene.texture_requirements||{})){
          textures[id]={};
          for(const part of parts){const rows=await page.evaluate(ref=>spatialProbe.textureInfo(ref),id+'.'+part);assert(rows.length&&rows.every(r=>r.mapped&&r.uv_count>0&&r.width>0&&r.height>0),'Declared UV texture must actually load');textures[id][part]=rows;}
        }
        await page.screenshot({path: path.join(folder, label + '-scene.png')});
        return {textures};
      });
      if(scene.orbit_target)await check('free_orbit_and_reset',async()=>{
        const before=await snap();
        await setView(before.view.yaw+Math.PI*.75,before.view.pitch>.43?.08:.9);
        const after=await snap();
        assert(Math.abs(after.view.yaw-before.view.yaw)>.8);
        assert(Math.abs(after.view.pitch-before.view.pitch)>.35);
        assert.deepEqual(after.positions,before.positions);
        // Preserve the whole-scene camera distance so both teaching objects remain observable.
        await page.screenshot({path:path.join(folder,label+'-rotated.png')});
        let bottom_view=null;
        const placementStep=scene.steps.find(s=>s.move_source&&s.drop_placement==='above');
        if(placementStep){await setView(after.view.yaw,-.7);const points=await inspect(placementStep.source.split('.')[0]);const bottom=await page.evaluate(points=>points.filter(p=>spatialProbe.viewHit(p)?.normal?.y<-.5),points);assert(bottom.length,'Cube underside must be observable from below');bottom_view={view:(await snap()).view,visible_bottom_points:bottom};await page.screenshot({path:path.join(folder,label+'-bottom-view.png')});assert.deepEqual((await snap()).positions,before.positions);}
        await press('#view-home');
        assert.deepEqual((await snap()).view,before.view);
        return {before:before.view,after:after.view,bottom_view};
      });
      await check('wrong_input', async () => {
        const noHit = await page.evaluate(() => {
          for (const p of [{x:.04,y:.04},{x:.96,y:.04},{x:.04,y:.8},{x:.96,y:.8}]) {
            if (!spatialProbe.viewHit(p)) return p;
          }
        });
        assert(noHit, 'No empty space found for wrong-input check');
        await gesture([noHit]);
        const s = await snap();
        assert.deepEqual(s.completed, []);
        assert(s.feedback);
        return {actual: s};
      });
      const initialColors = await page.evaluate(refs => Object.fromEntries(refs.map(
        ref => [ref, spatialProbe.colors(ref)])), [...new Set(scene.steps.flatMap(step => Object.keys(step.tint ?? {})))]);
      const locked = scene.steps.find(step => step.requires.length &&
        !scene.steps.some(other => !other.requires.length && other.source.split('.')[0] === step.source.split('.')[0]));
      if (locked && locked.action === 'click' && (await inspect(locked.source)).length) {
        await check('out_of_order_' + locked.id, async () => {
          await apply(locked);
          assert.deepEqual((await snap()).completed, []);
        });
      }
      for (const step of scene.steps) {
        if(step.action==='drag'&&step.move_source&&step.drop_placement==='above')await check('side_face_rejected_'+step.id,async()=>{
          const before=await snap(),starts=await inspect(step.source);assert(starts.length);
          const side=await page.evaluate(target=>{for(let y=.04;y<.96;y+=.012)for(let x=.04;x<.96;x+=.012){const p={x,y},h=spatialProbe.viewHit(p);if(h&&(h.object===target||h.part===target)&&h.normal&&h.normal.y<.5)return p;}return null;},step.target);
          assert(side,'A visible side surface is needed to check upper-face-only placement');await gesture([starts[0],side],0,12);const after=await snap();assert.deepEqual(after.positions,before.positions);assert.deepEqual(after.completed,before.completed);
          await page.screenshot({path:path.join(folder,label+'-side-rejected.png')});return {input_side:side,before,actual:after};
        });
        if(step.action==='drag')await check('missed_drop_'+step.id,async()=>{
          const before=await snap(),points=await inspect(step.source);assert(points.length);
          const empty=await page.evaluate(()=>[{x:.04,y:.8},{x:.96,y:.8},{x:.04,y:.04},{x:.96,y:.04}].find(p=>!spatialProbe.viewHit(p)));
          assert(empty);await gesture([points[0],empty],0,8);const after=await snap();
          assert.deepEqual(after.positions,before.positions);assert.deepEqual(after.completed,before.completed);
          await page.screenshot({path:path.join(folder,label+'-missed-drop.png')});
          return {before,actual:after};
        });
        if (step.action === 'drag') {
          const sibling = scene.steps.find(other => other.action === 'drag' &&
            other.source.split('.')[0] !== step.source.split('.')[0] &&
            other.target.split('.')[0] !== step.target.split('.')[0] &&
            !scene.steps.some(rule => rule.action === 'drag' && rule.source.split('.')[0] === step.source.split('.')[0] &&
              rule.target.split('.')[0] === other.target.split('.')[0]));
          const wrong = sibling ? (await inspect(sibling.target))[0] : null;
          if (wrong) await check('wrong_destination_' + step.id, async () => {
            const before = await snap();
            const [start] = await inspect(step.source);
            assert(start, 'No visible mesh for ' + step.source);
            await gesture([start, wrong], 0, 12);
            const after = await snap();
            assert.deepEqual(after.completed, before.completed);
            assert.deepEqual(after.positions, before.positions);
            assert.equal(after.feedback, step.error_feedback);
          });
        }
        if (step.action === 'stroke' || step.action === 'hold' || step.action === 'drag') {
          // A click or stationary press must not complete a movement or hold task.
          const done = (await snap()).completed;
          const competing = scene.steps.filter(other => other.id !== step.id && !done.includes(other.id) &&
            other.requires.every(id => done.includes(id)) && other.source.split('.')[0] === step.source.split('.')[0]);
          const couldClick = competing.some(other => other.action === 'click');
          const couldHold = step.action === 'stroke' && competing.some(other => other.action === 'hold');
          if (!couldClick && !couldHold) {
            await check('incomplete_' + step.id, async () => {
              const before = await snap();
              const view = await navigate(step.source,step.action==='stroke');
              const p = view.route?.[0] ?? view.points[0];
              assert(p, 'No visible mesh for ' + step.source);
              await gesture([p], step.action === 'stroke' ? step.duration_ms + 130 : 0);
              const after = await snap();
              assert.deepEqual(after.completed, before.completed);
              assert(after.feedback);
            });
          }
        }
        if(scene.orbit_target&&step.action==='stroke')await check('one_way_rejected_'+step.id,async()=>{
          const before=await snap();
          const {route}=await navigate(step.source,true);
          assert(route,'No continuous visible stroke path for '+step.source);
          await gesture(route.slice(0,2),step.duration_ms+150,8);
          assert.deepEqual((await snap()).completed,before.completed);
        });
        await check(step.id, async () => {
          const before = await snap();
          const visibleBefore = await inspect(step.source);
        const input = await apply(step);
          const after = await snap();
          assert.deepEqual(after.completed, [...before.completed, step.id], 'Gesture must complete exactly the expected step');
          assert.equal(after.feedback, step.feedback);
          const id = step.source.split('.')[0];
          if (step.move_source) assert.notDeepEqual(after.positions[id], before.positions[id]);
          let placement;
          if(step.move_source&&step.drop_placement==='above'){
            placement=await page.evaluate(({source,target})=>({source:spatialProbe.worldBounds(source.split('.')[0]),support:spatialProbe.worldBounds(target)}),step);
            assert(placement.source&&placement.support,'Actual source and support bounds required');
            const a=placement.source,b=placement.support;
            placement.vertical_gap=a.min[1]-b.max[1];
            assert(Math.abs(placement.vertical_gap)<1e-6,'Source bottom must contact declared support top');
            for(const axis of [0,2])assert(a.min[axis]>=b.min[axis]-1e-6&&a.max[axis]<=b.max[axis]+1e-6,'Source footprint must fit support');
            await page.screenshot({path:path.join(folder,label+'-above-placement.png')});
          }
          if(step.move_source&&step.drop_placement==='center'){
            placement=await page.evaluate(({source,target})=>({
              source:spatialProbe.boundsCenter(source.split('.')[0]), target:spatialProbe.boundsCenter(target),
            }),step);
            assert(placement.source.every((v,i)=>Math.abs(v-placement.target[i])<1e-6));
            await page.screenshot({path:path.join(folder,label+'-placement.png')});
          }
          if (step.rotate_deg) {
            for (const [axis, degrees] of step.rotate_deg.entries()) {
              assert(Math.abs(after.rotations[id][axis] - before.rotations[id][axis] - degrees * Math.PI / 180) < 1e-8);
            }
          } else if (step.rotate_y_deg) {
            assert(Math.abs(after.rotations[id] - before.rotations[id] - step.rotate_y_deg * Math.PI / 180) < 1e-8);
          }
          const tint = {};
          for (const [ref, expected] of Object.entries(step.tint ?? {})) {
            const colors = await page.evaluate(ref => spatialProbe.colors(ref), ref);
            assert(colors.length && colors.every(color => color === expected.toLowerCase()));
            tint[ref] = colors;
          }
          let transient_glow;
          if(step.target&&after.visual_feedback.success_glows.some(g=>g.ref===step.target)){
            const pulseStart=performance.now();await page.waitForFunction(ref=>!spatialProbe.snapshot().visual_feedback.success_glows.some(g=>g.ref===ref),step.target,{timeout:1500,polling:20});const elapsed=performance.now()-pulseStart;const settled=await snap();
            assert(!settled.visual_feedback.success_glows.some(g=>g.ref===step.target));assert.deepEqual(settled.completed,after.completed);assert.deepEqual(settled.positions,after.positions);
            transient_glow={visible_on_success:true,hidden_after_ms:elapsed,observation_limit_ms:1500,state_unchanged:true};
          }
          return {action: step.action, input, actual: after, tint, placement,transient_glow,
            was_visible_before: visibleBefore.length>0, initial_view: before.view};
        });
      }
      await check('finish_and_restart', async () => {
        assert.equal((await snap()).phase, 'complete');
        const first = await inspect(scene.steps[0].source);
        if (first.length) await gesture([first[0]]);
        assert.equal((await snap()).completed.length, scene.steps.length);
        await page.locator('#restart').click();
        const after = await snap();
        assert.equal(after.phase, 'intro');
        assert.deepEqual(after.completed, []);
        for (const item of scene.objects) {
          assert.deepEqual(after.positions[item.id], item.position);
          const rotation = after.rotations[item.id];
          if (Array.isArray(rotation)) assert(rotation[0] === 0 && rotation[2] === 0);
          assert(Math.abs((Array.isArray(rotation) ? rotation[1] : rotation) - item.yaw_deg * Math.PI / 180) < 1e-8);
        }
        assert.equal((await page.locator('#progress').getAttribute('value')), '0');
        for(const [id,parts] of Object.entries(scene.texture_requirements||{}))for(const part of parts){const rows=await page.evaluate(ref=>spatialProbe.textureInfo(ref),id+'.'+part);assert(rows.length&&rows.every(r=>r.mapped&&r.uv_count>0&&r.width>0),'Restart must preserve actual UV maps');}
        for (const [ref, expected] of Object.entries(initialColors)) {
          assert.deepEqual(await page.evaluate(ref => spatialProbe.colors(ref), ref), expected);
        }
        assert.deepEqual(errors, []);
      });
    } catch {
      await page.screenshot({path: path.join(folder, label + '-failed.png')}).catch(() => {});
    } finally {
      await page.close();
    }
  }
} finally {
  await browser.close();
  const passed = cases.filter(c => c.status === 'PASS').length;
  await writeFile(path.join(folder, 'browser-report.json'), JSON.stringify({passed, total: cases.length, binding, cases}, null, 2));
  if (!cases.length || passed !== cases.length) process.exitCode = 1;
}
