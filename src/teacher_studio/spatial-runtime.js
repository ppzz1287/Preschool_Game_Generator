/* Shared Three.js input and rules for Blender-authored miniature scenes. */
async function startSpatialGame() {
  const T = window.THREE;
  const config = window.spatialScene;
  if (!config) throw Error('无法读取场景配置');
  const $ = id => document.getElementById(id);
  document.title = $('title').textContent = config.title;
  const scene = new T.Scene();
  let visualHints=[],dragPreview=[],successEdges=[];const successRefs=new Set(),savedEmissive=new Map(),glowTimers=new Map();let retryVisible=false;
  const retryNode=$('retry-hint')||document.createElement('span');retryNode.id='retry-hint';retryNode.textContent='↻ 再试一次';retryNode.hidden=true;if(!retryNode.parentNode)$('feedback').after(retryNode);
  scene.background = new T.Color(config.background);
  const camera = new T.OrthographicCamera();
  const renderer = new T.WebGLRenderer({antialias: true});
  renderer.setPixelRatio(Math.min(devicePixelRatio, 1.6));
  const canvas = renderer.domElement;
  canvas.setAttribute('aria-label', '三维游戏场景');
  $('scene').prepend(canvas);
  scene.add(new T.HemisphereLight(0xfff7ec, 0xa1b6c4, 2));
  const light = new T.DirectionalLight(0xfff2dc, 2.6);
  light.position.set(-4, 7, 5);
  scene.add(light);

  const loader = new window.GLTFLoader();
  const models = new Map(await Promise.all(Object.entries(config.models).map(
    async ([id, file]) => [id, (await loader.loadAsync(file)).scene]
  )));
  const objects = new Map();
  const meshes = [];
  for (const definition of config.objects) {
    const root = new T.Group();
    root.add(models.get(definition.asset).clone(true));
    root.position.fromArray(definition.position);
    root.rotation.set(0, T.MathUtils.degToRad(definition.yaw_deg), 0);
    root.scale.setScalar(definition.scale);
    root.traverse(mesh => {
      if (!mesh.isMesh) return;
      mesh.material = mesh.material.clone();
      mesh.userData.initialColor = mesh.material.color.clone();
      mesh.userData.owner = definition.id;
      mesh.userData.interactive = definition.interactive;
      meshes.push(mesh);
    });
    objects.set(definition.id, {root, definition});
    scene.add(root);
  }

  const ray = new T.Raycaster();
  const center = new T.Box3().setFromObject(scene).getCenter(new T.Vector3());
  const direction = new T.Vector3().fromArray(config.camera).normalize();
  const orbitObject = objects.get(config.orbit_target)?.root;
  const startYaw = Math.atan2(direction.x, direction.z);
  const startPitch = Math.asin(direction.y);
  let yaw = startYaw, pitch = startPitch, observing = false, zoomed = false;

  function aimCamera() {
    const pivot=orbitObject ? new T.Box3().setFromObject(orbitObject).getCenter(new T.Vector3()) : center;
    const horizon = Math.cos(pitch);
    const facing = new T.Vector3(Math.sin(yaw)*horizon, Math.sin(pitch), Math.cos(yaw)*horizon);
    camera.position.copy(pivot).addScaledVector(facing, 30);
    camera.up.set(0, Math.abs(pitch) > 1.55 ? 0 : 1, Math.abs(pitch) > 1.55 ? -1 : 0);
    camera.lookAt(pivot);
    camera.updateMatrixWorld();
  }
  aimCamera();
  for (const mesh of meshes) mesh.geometry.computeBoundingBox();

  function boundsFor(selection) {
    const bounds = new T.Box3();
    for (const mesh of selection) {
      const {min, max} = mesh.geometry.boundingBox;
      for (const x of [min.x, max.x]) for (const y of [min.y, max.y]) for (const z of [min.z, max.z]) {
        bounds.expandByPoint(mesh.localToWorld(new T.Vector3(x, y, z)).applyMatrix4(camera.matrixWorldInverse));
      }
    }
    return bounds;
  }

  let overview = boundsFor(meshes);
  let focus = null;

  function displayedMeshes() {
    return zoomed && orbitObject ? meshes.filter(m=>m.userData.owner===config.orbit_target) : meshes;
  }

  function draw() {
    for(const [id,{root}] of objects){
      root.visible=!zoomed||!orbitObject||id===config.orbit_target;
    }
    renderer.render(scene, camera);
  }

  let canvasWidth=0, canvasHeight=0;
  function resize() {
    const {width, height} = $('scene').getBoundingClientRect();
    if (!width || !height) return;
    const aspect = width / height;
    const view = zoomed && orbitObject ? boundsFor(displayedMeshes())
      : focus ?? overview;
    const viewCenter = view.getCenter(new T.Vector3());
    const viewSize = view.getSize(new T.Vector3());
    const h = Math.max(viewSize.y, viewSize.x / aspect, .1) * (focus ? 1.65 : .61);
    camera.left = viewCenter.x - h * aspect;
    camera.right = viewCenter.x + h * aspect;
    camera.top = viewCenter.y + h;
    camera.bottom = viewCenter.y - h;
    camera.near = .1;
    camera.far = 100;
    camera.updateProjectionMatrix();
    if(width!==canvasWidth||height!==canvasHeight){
      renderer.setSize(width,height,false);
      canvasWidth=width;canvasHeight=height;
    }
    draw();
  }

  const observer = new ResizeObserver(resize);
  observer.observe($('scene'));
  resize();
  const completed = new Set();
  let phase = 'intro';
  let pending = null;
  let feedback = '';
  let lastStep = null;
  const available = () => config.steps.filter(step =>
    !completed.has(step.id) && step.requires.every(id => completed.has(id)));
  const owner = ref => ref.split('.')[0];
  const matches = (hit, ref) => !!hit && (hit.object === ref || hit.part === ref);

  function selectionFor(ref){return meshes.filter(m=>ref===m.userData.owner||ref===m.userData.owner+'.'+m.name);}
  function clearPreview(){for(const p of dragPreview){p.mesh.material.depthTest=p.depthTest;p.mesh.renderOrder=p.order;}dragPreview=[];}
  function startPreview(ref){clearPreview();for(const mesh of selectionFor(ref)){dragPreview.push({mesh,depthTest:mesh.material.depthTest,order:mesh.renderOrder});}}
  function clearHints(){for(const h of visualHints){scene.remove(h.helper);h.helper.geometry.dispose();h.helper.material.dispose();}visualHints=[];}
  function showHints(source,target){clearHints();for(const [ref,color] of [[source,0xffe45c],[target,0x65e99a]]){if(!ref)continue;const selected=selectionFor(ref);if(!selected.length)continue;const group=ref.includes('.')?selected[0]:objects.get(owner(ref)).root;const helper=new T.BoxHelper(group,color);helper.material.depthTest=false;helper.renderOrder=20;scene.add(helper);visualHints.push({ref,helper});}draw();}
  function glow(ref){for(const mesh of selectionFor(ref)){if(!mesh.material.emissive)continue;if(!savedEmissive.has(mesh))savedEmissive.set(mesh,{color:mesh.material.emissive.clone(),intensity:mesh.material.emissiveIntensity});mesh.material.emissive.setHex(0x226633);mesh.material.emissiveIntensity=.35;}successRefs.add(ref);if(!successEdges.some(h=>h.ref===ref)){const target=ref.includes('.')?selectionFor(ref)[0]:objects.get(owner(ref))?.root;if(target){const helper=new T.BoxHelper(target,0x65e99a);helper.material.depthTest=true;helper.renderOrder=21;scene.add(helper);successEdges.push({ref,helper});}}for(const e of successEdges.filter(e=>e.ref===ref))e.helper.visible=true;clearTimeout(glowTimers.get(ref));glowTimers.set(ref,setTimeout(()=>{successRefs.delete(ref);for(const mesh of selectionFor(ref)){const prior=savedEmissive.get(mesh);if(prior){mesh.material.emissive.copy(prior.color);mesh.material.emissiveIntensity=prior.intensity;savedEmissive.delete(mesh);}}for(const e of successEdges.filter(e=>e.ref===ref))e.helper.visible=false;glowTimers.delete(ref);draw();},1200));}
  function feedbackEvidence(){return {drag_preview:dragPreview.map(p=>({ref:p.mesh.userData.owner+'.'+p.mesh.name,depth_test:p.mesh.material.depthTest,render_order:p.mesh.renderOrder})),outlines:visualHints.filter(h=>h.helper.visible).map(h=>({ref:h.ref,color:h.helper.material.color.getHexString(),vertices:h.helper.geometry.attributes.position.count})),success_glows:[...successRefs].map(ref=>({ref,edges:successEdges.filter(e=>e.ref===ref).map(e=>({visible:e.helper.visible,vertices:e.helper.geometry.attributes.position.count,color:e.helper.material.color.getHexString()})),materials:selectionFor(ref).map(m=>({emissive:m.material.emissive?.getHexString(),intensity:m.material.emissiveIntensity}))})),retry_text:retryNode.hidden?'':retryNode.textContent,orbit_label:$('orbit').textContent,orbit_control_visible:!$('view-tools').hidden};}
  function update() {
    $('start').hidden = phase !== 'intro';
    $('view-tools').hidden = !orbitObject || phase === 'intro';
    $('view-zoom').setAttribute('aria-pressed', String(zoomed));
    $('view-zoom').textContent = zoomed ? '查看全景' : '放大观察';
    $('orbit').setAttribute('aria-pressed', String(observing));
    $('orbit').textContent = observing ? '回到操作' : '↔ 拖动视角观察';
    canvas.style.cursor = observing ? 'grab' : '';
    const current = available()[0];
    $('instruction').textContent = phase === 'intro' ? config.introduction :
      observing ? '拖动看不同角度。看好后，点「回到操作」。' : phase === 'complete' ? '任务完成！你可以重玩。' : current?.prompt || '';
    const selected = phase === 'playing' && current?.action === 'stroke' ?
      meshes.filter(mesh => current.source === mesh.userData.owner ||
        current.source === mesh.userData.owner + '.' + mesh.name) : [];
    focus = !orbitObject && selected.length ? boundsFor(selected) : null;
    $('progress').max = config.steps.length;
    $('progress').value = completed.size;
    $('feedback').textContent = feedback;
    retryNode.hidden=!retryVisible;
    resize();
  }

  function reset() {
    cancel();clearHints();for(const timer of glowTimers.values())clearTimeout(timer);glowTimers.clear();for(const e of successEdges){scene.remove(e.helper);e.helper.geometry.dispose();e.helper.material.dispose();}successEdges=[];retryVisible=false;successRefs.clear();for(const [mesh,prior] of savedEmissive){mesh.material.emissive.copy(prior.color);mesh.material.emissiveIntensity=prior.intensity;}savedEmissive.clear();
    for (const {root, definition} of objects.values()) {
      root.position.fromArray(definition.position);
      root.rotation.set(0, T.MathUtils.degToRad(definition.yaw_deg), 0);
    }
    for (const mesh of meshes) mesh.material.color.copy(mesh.userData.initialColor);
    completed.clear();
    observing = false;
    resetView();
    feedback = '';
    lastStep = null;
    phase = 'intro';
    update();
  }

  function point(event) {
    const rect = canvas.getBoundingClientRect();
    return {x: (event.clientX - rect.left) / rect.width, y: (event.clientY - rect.top) / rect.height};
  }

  function aim(p) {
    ray.setFromCamera(new T.Vector2(p.x * 2 - 1, 1 - p.y * 2), camera);
  }

  function pick(p, omit) {
    aim(p);
    const found = ray.intersectObjects(displayedMeshes().filter(m=>m.userData.owner!==omit), false)[0];
    if (!found?.object.userData.interactive) return null;
    const object = found.object.userData.owner;
    return {object, part: object + '.' + found.object.name, point: found.point,normal:found.face?.normal.clone().transformDirection(found.object.matrixWorld)};
  }

  function distance(a, b) {
    const {width, height} = canvas.getBoundingClientRect();
    return Math.hypot((a.x - b.x) * width, (a.y - b.y) * height) / Math.min(width, height);
  }

  function placeSource(step, landing) {
    const root = objects.get(owner(step.source)).root;
    if (step.move_source) {
      const destination = objects.get(owner(step.target)).root;
      const part=step.target.includes('.')?meshes.find(mesh=>step.target===mesh.userData.owner+'.'+mesh.name):null;
      const destinationBox=new T.Box3().setFromObject(part||destination);
      const sourceBox=new T.Box3().setFromObject(root);
      if(step.drop_placement==='center'){
        root.position.add(destinationBox.getCenter(new T.Vector3()).sub(sourceBox.getCenter(new T.Vector3())));
      }else{
        const offset=root.position.y-sourceBox.min.y;
        const size=sourceBox.getSize(new T.Vector3()),center=sourceBox.getCenter(new T.Vector3()),delta=root.position.clone().sub(center);
        if(size.x>destinationBox.max.x-destinationBox.min.x+1e-6||size.z>destinationBox.max.z-destinationBox.min.z+1e-6)return false;
        const x=T.MathUtils.clamp(landing.x,destinationBox.min.x+size.x/2,destinationBox.max.x-size.x/2);
        const z=T.MathUtils.clamp(landing.z,destinationBox.min.z+size.z/2,destinationBox.max.z-size.z/2);
        root.position.set(x+delta.x,destinationBox.max.y+offset,z+delta.z);
      }
    }
    root.updateMatrixWorld(true);return true;
  }

  function advance(step, landing) {
    const root = objects.get(owner(step.source)).root;
    if(!placeSource(step,landing)){feedback=step.error_feedback;retryVisible=true;return;}
    const [rx, ry, rz] = step.rotate_deg.map(T.MathUtils.degToRad);
    root.rotation.set(root.rotation.x + rx, root.rotation.y + ry, root.rotation.z + rz);
    for (const [ref, color] of Object.entries(step.tint ?? {})) {
      for (const mesh of meshes) {
        if (ref === mesh.userData.owner || ref === mesh.userData.owner + '.' + mesh.name) {
          mesh.material.color.set(color);
        }
      }
    }
    if(orbitObject&&root===orbitObject&&(step.move_source||rx||ry||rz)){
      aimCamera();
      overview=boundsFor(meshes);
    }
    retryVisible=false;if(step.target)glow(step.target);
    if(step.move_source&&step.drop_placement==='above'){
      const b=new T.Box3().setFromObject(root),y=b.min.y+.002;
      const geometry=new T.BufferGeometry().setFromPoints([new T.Vector3(b.min.x,y,b.min.z),new T.Vector3(b.max.x,y,b.min.z),new T.Vector3(b.max.x,y,b.max.z),new T.Vector3(b.min.x,y,b.max.z)]);
      const helper=new T.LineLoop(geometry,new T.LineBasicMaterial({color:0x65e99a,depthTest:true}));scene.add(helper);successEdges.push({ref:step.target,helper,type:'contact_boundary'});
    }
    completed.add(step.id);
    lastStep = step.id;
    feedback = step.feedback;
    if (completed.size === config.steps.length) phase = 'complete';
  }

  function release(gesture, event) {
    clearHints();clearPreview();
    if (canvas.hasPointerCapture(gesture.id)) canvas.releasePointerCapture(gesture.id);
    if (gesture.root) {
      gesture.root.position.copy(gesture.origin);
      gesture.root.updateMatrixWorld(true);
    }
    if (!event || gesture.orbit) return draw();
    const p = point(event);
    const elapsed = performance.now() - gesture.time;
    const moved = Math.max(gesture.moved, distance(p, gesture.start));
    const hit = pick(p);
    const rules = available().filter(step => matches(gesture.hit, step.source));
    const drop = moved >= .028 && gesture.hit ? pick(p, gesture.hit.object) : null;
    const rule = rules.find(step => {
      if (step.action === 'drag') return matches(drop, step.target)&&(!(step.move_source&&step.drop_placement==='above')||(drop.normal?.y>.5&&gesture.preview?.ruleId===step.id));
      if (!matches(hit, step.source)) return false;
      if (step.action === 'click') return moved < .025 && elapsed < 550;
      if (step.action === 'hold') return moved < .035 && elapsed >= step.duration_ms;
      const stroke=gesture.strokes.get(step.source);
      if (!stroke || elapsed<step.duration_ms || stroke.distance<.026) return false;
      const [left,right,up,down]=stroke.directions;
      return !orbitObject || Math.min(left,right)>=.009 || Math.min(up,down)>=.009;
    });
    if (rule) advance(rule, gesture.preview?.ruleId===rule.id?gesture.preview.landing:drop?.point);
    else {feedback = (rules[0] || available()[0])?.error_feedback || '再试一次。';retryVisible=true;const target=(rules[0]||available()[0])?.target;if(target){showHints(null,target);const selected=selectionFor(target),b=new T.Box3().setFromObject(target.includes('.')?selected[0]:objects.get(owner(target)).root),c=b.getCenter(new T.Vector3()),y=b.max.y+.04;const points=[new T.Vector3(c.x,y,c.z),new T.Vector3(c.x,y+.65,c.z),new T.Vector3(c.x,y,c.z),new T.Vector3(c.x-.16,y+.22,c.z),new T.Vector3(c.x,y,c.z),new T.Vector3(c.x+.16,y+.22,c.z)];const helper=new T.LineSegments(new T.BufferGeometry().setFromPoints(points),new T.LineBasicMaterial({color:0x65e99a,depthTest:true}));scene.add(helper);visualHints.push({ref:target,helper});}}
    update();
  }

  function cancel() {
    if (!pending) return;
    const gesture = pending;
    pending = null;
    release(gesture);
  }

  function resetView() {
    yaw = startYaw;
    pitch = startPitch;
    zoomed = false;
    aimCamera();
    overview = boundsFor(meshes);
  }

  // Commit short touch taps on release. Some mobile browsers suppress the
  // synthetic click after a captured touch drag elsewhere on the canvas.
  function viewControl(id, onPress) {
    const button=$(id);
    let tap=null, lastTouch=-Infinity;
    button.addEventListener('pointerdown',event=>{
      if(event.pointerType==='touch')tap={id:event.pointerId,x:event.clientX,y:event.clientY};
    });
    button.addEventListener('pointercancel',()=>{tap=null;});
    button.addEventListener('pointerup',event=>{
      if(!tap||tap.id!==event.pointerId)return;
      const start=tap;
      tap=null;
      if(Math.hypot(event.clientX-start.x,event.clientY-start.y)>12)return;
      lastTouch=performance.now();
      onPress();
    });
    button.addEventListener('click',event=>{
      if(event.detail!==0&&performance.now()-lastTouch<450)return;
      onPress();
    });
  }
  viewControl('orbit',()=>{cancel(); observing=!observing; update();});
  viewControl('view-zoom',()=>{cancel(); zoomed=!zoomed; update();});
  viewControl('view-home',()=>{cancel(); observing=false; resetView(); update();});

  canvas.addEventListener('pointerdown', event => {
    if ((!observing && phase !== 'playing') || pending || event.button !== 0) return;
    if (observing) {
      pending = {id: event.pointerId, orbit: true, last: point(event)};
      canvas.setPointerCapture(event.pointerId);
      return;
    }
    const start = point(event), hit = pick(start);
    const rules = available().filter(step => matches(hit, step.source));
    const strokes = new Map(rules.filter(step => step.action === 'stroke').map(step =>
      [step.source, {previous: start, distance: 0, directions: [0,0,0,0]}]));
    const root = rules.some(step => step.action === 'drag') ? objects.get(hit.object).root : null;
    const normal = camera.getWorldDirection(new T.Vector3());
    const plane = root && new T.Plane().setFromNormalAndCoplanarPoint(normal, hit.point);
    pending = {start, hit, strokes, id: event.pointerId, time: performance.now(), moved: 0,
      root, plane, origin: root?.position.clone()};
    canvas.setPointerCapture(event.pointerId);
    if(hit&&rules.length){retryVisible=false;feedback=rules[0].prompt;update();showHints(rules[0].source,null);if(rules.some(s=>s.action==='drag'))startPreview(rules[0].source);draw();}
  });

  canvas.addEventListener('pointermove', event => {
    if (!pending || pending.id !== event.pointerId) return;
    const p = point(event);
    if (pending.orbit) {
      yaw -= (p.x-pending.last.x)*Math.PI*2;
      pitch = T.MathUtils.clamp(pitch+(p.y-pending.last.y)*Math.PI, -1.48, 1.48);
      pending.last=p;
      aimCamera();
      overview=boundsFor(meshes);
      resize();
      return;
    }
    pending.moved = Math.max(pending.moved, distance(p, pending.start));
    const hit = pick(p);
    for (const [ref, stroke] of pending.strokes) {
      if (!matches(hit, ref)) {
        stroke.previous = null;
        stroke.distance = 0;
        stroke.directions.fill(0);
      } else {
        if (stroke.previous) {
          const dx=p.x-stroke.previous.x,dy=p.y-stroke.previous.y;
          stroke.distance += distance(stroke.previous,p);
          stroke.directions[dx<0?0:1]+=Math.abs(dx);
          stroke.directions[dy<0?2:3]+=Math.abs(dy);
        }
        stroke.previous = p;
      }
    }
    if (pending.root && pending.moved > .025) {
      const world = ray.ray.intersectPlane(pending.plane, new T.Vector3());
      if (world) pending.root.position.copy(pending.origin).add(world.sub(pending.hit.point));
      const dropHit=pick(p,pending.hit.object),active=available().find(step=>step.action==='drag'&&matches(pending.hit,step.source));
      // Show the actual proposed contact pose before release, without changing progress.
      pending.preview=null;
      if(active?.move_source&&active.drop_placement==='above'&&matches(dropHit,active.target)&&dropHit.normal?.y>.5&&placeSource(active,dropHit.point))pending.preview={ruleId:active.id,landing:dropHit.point.clone(),position:pending.root.position.clone()};
      showHints(active?.source,active&&matches(dropHit,active.target)?active.target:null);
      draw();
    }
  });

  canvas.addEventListener('pointerup', event => {
    if (!pending || pending.id !== event.pointerId) return;
    const gesture = pending;
    pending = null;
    release(gesture, event);
  });
  canvas.addEventListener('pointercancel', cancel);
  canvas.addEventListener('lostpointercapture', cancel);
  window.addEventListener('blur', cancel);
  $('start').addEventListener('click', () => { phase = 'playing'; update(); });
  $('restart').addEventListener('click', reset);

  function visiblePoints(ref) {
    // Sample actual projected mesh bounds, then keep only visible ray hits.
    const points = [];
    const seen = new Set();
    for (const mesh of displayedMeshes().filter(m => m.userData.owner === owner(ref) &&
        (!ref.includes('.') || m.userData.owner + '.' + m.name === ref))) {
      const {min, max} = mesh.geometry.boundingBox;
      const corners = [];
      for (const x of [min.x, max.x]) for (const y of [min.y, max.y]) for (const z of [min.z, max.z]) {
        const q = mesh.localToWorld(new T.Vector3(x, y, z)).project(camera);
        corners.push({x: (q.x + 1) / 2, y: (1 - q.y) / 2});
      }
      const box = ['x', 'y'].map(axis => [
        Math.min(...corners.map(p => p[axis])), Math.max(...corners.map(p => p[axis])),
      ]);
      for (const u of [.5, .35, .65, .2, .8, .1, .9]) for (const v of [.5, .35, .65, .2, .8, .1, .9]) {
        const p = {x: T.MathUtils.lerp(...box[0], u), y: T.MathUtils.lerp(...box[1], v)};
        const key = Math.round(p.x * 500) + ':' + Math.round(p.y * 500);
        if (p.x > .02 && p.x < .98 && p.y > .02 && p.y < .98 && !seen.has(key) && matches(pick(p), ref)) {
          points.push(p);
          seen.add(key);
        }
      }
    }
    return points.slice(0, 300);
  }

  Object.defineProperty(window, 'spatialProbe', {value: Object.freeze({
    snapshot: () => ({visual_feedback:feedbackEvidence(),contact_boundaries:successEdges.filter(e=>e.type==='contact_boundary').map(e=>({ref:e.ref,visible:e.helper.visible,vertices:Array.from(e.helper.geometry.attributes.position.array)})),phase, completed: [...completed], lastStep, feedback, view:{yaw,pitch,observing,zoomed},
      positions: Object.fromEntries([...objects].map(([id, {root}]) => [id, root.position.toArray()])),
      rotations: Object.fromEntries([...objects].map(([id, {root}]) => [id, [root.rotation.x, root.rotation.y, root.rotation.z]]))}),
    visiblePoints,
    boundsCenter: ref => {
      const target=ref.includes('.')?meshes.find(m=>ref===m.userData.owner+'.'+m.name):objects.get(ref)?.root;
      return target?new T.Box3().setFromObject(target).getCenter(new T.Vector3()).toArray():null;
    },
    worldBounds: ref => {
      const target=ref.includes('.')?meshes.find(m=>ref===m.userData.owner+'.'+m.name):objects.get(ref)?.root;
      if(!target)return null;
      const box=new T.Box3().setFromObject(target);
      return {min:box.min.toArray(),max:box.max.toArray(),center:box.getCenter(new T.Vector3()).toArray()};
    },
    cameraBasis:()=>({right:camera.matrixWorld.elements.slice(0,3),up:camera.matrixWorld.elements.slice(4,7)}),
    textureInfo:ref=>selectionFor(ref).map(mesh=>({ref:mesh.userData.owner+'.'+mesh.name,mapped:!!mesh.material.map,uv_count:mesh.geometry.attributes.uv?.count||0,width:mesh.material.map?.image?.width||0,height:mesh.material.map?.image?.height||0,channel:mesh.material.map?.channel,color_space:mesh.material.map?.colorSpace})),
    colors: ref => meshes.filter(mesh => ref === mesh.userData.owner ||
      ref === mesh.userData.owner + '.' + mesh.name).map(mesh => '#' + mesh.material.color.getHexString()),
    viewHit: p => { const hit = pick(p); return hit ? {object: hit.object, part: hit.part,normal:hit.normal,point:hit.point} : null; },
  })});
  $('start').disabled = $('restart').disabled = false;
  reset();
}

startSpatialGame().catch(error => {
  document.getElementById('instruction').textContent = '场景加载失败，请重新打开游戏。';
  console.error(error);
});
