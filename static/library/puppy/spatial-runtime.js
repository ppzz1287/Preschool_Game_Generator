/* Shared Three.js input and rules for Blender-authored miniature scenes. */
async function startSpatialGame() {
  const T = window.THREE;
  const config = window.spatialScene;
  if (!config) throw Error('无法读取场景配置');
  const $ = id => document.getElementById(id);
  document.title = $('title').textContent = config.title;
  const scene = new T.Scene();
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
  camera.position.copy(center).addScaledVector(direction, 30);
  if (Math.abs(direction.y) > .98) camera.up.set(0, 0, -1);
  camera.lookAt(center);
  camera.updateMatrixWorld();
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

  const overview = boundsFor(meshes);
  let focus = null;

  function draw() {
    renderer.render(scene, camera);
  }

  function resize() {
    const {width, height} = $('scene').getBoundingClientRect();
    if (!width || !height) return;
    const aspect = width / height;
    const view = focus ?? overview;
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
    renderer.setSize(width, height, false);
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

  function update() {
    $('start').hidden = phase !== 'intro';
    const current = available()[0];
    $('instruction').textContent = phase === 'intro' ? config.introduction :
      phase === 'complete' ? '任务完成！你可以重玩。' : current?.prompt || '';
    const selected = phase === 'playing' && current?.action === 'stroke' ?
      meshes.filter(mesh => current.source === mesh.userData.owner ||
        current.source === mesh.userData.owner + '.' + mesh.name) : [];
    focus = selected.length ? boundsFor(selected) : null;
    $('progress').max = config.steps.length;
    $('progress').value = completed.size;
    $('feedback').textContent = feedback;
    resize();
  }

  function reset() {
    cancel();
    for (const {root, definition} of objects.values()) {
      root.position.fromArray(definition.position);
      root.rotation.set(0, T.MathUtils.degToRad(definition.yaw_deg), 0);
    }
    for (const mesh of meshes) mesh.material.color.copy(mesh.userData.initialColor);
    completed.clear();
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
    const found = ray.intersectObjects(omit ? meshes.filter(m => m.userData.owner !== omit) : meshes, false)[0];
    if (!found?.object.userData.interactive) return null;
    const object = found.object.userData.owner;
    return {object, part: object + '.' + found.object.name, point: found.point};
  }

  function distance(a, b) {
    const {width, height} = canvas.getBoundingClientRect();
    return Math.hypot((a.x - b.x) * width, (a.y - b.y) * height) / Math.min(width, height);
  }

  function advance(step, landing) {
    const root = objects.get(owner(step.source)).root;
    if (step.move_source) {
      const destination = objects.get(owner(step.target)).root;
      const destinationTop = new T.Box3().setFromObject(destination).max.y;
      const offset = root.position.y - new T.Box3().setFromObject(root).min.y;
      root.position.set(landing.x, destinationTop + offset, landing.z);
    }
    const [rx, ry, rz] = step.rotate_deg.map(T.MathUtils.degToRad);
    root.rotation.set(root.rotation.x + rx, root.rotation.y + ry, root.rotation.z + rz);
    for (const [ref, color] of Object.entries(step.tint ?? {})) {
      for (const mesh of meshes) {
        if (ref === mesh.userData.owner || ref === mesh.userData.owner + '.' + mesh.name) {
          mesh.material.color.set(color);
        }
      }
    }
    completed.add(step.id);
    lastStep = step.id;
    feedback = step.feedback;
    if (completed.size === config.steps.length) phase = 'complete';
  }

  function release(gesture, event) {
    if (canvas.hasPointerCapture(gesture.id)) canvas.releasePointerCapture(gesture.id);
    if (gesture.root) {
      gesture.root.position.copy(gesture.origin);
      gesture.root.updateMatrixWorld(true);
    }
    if (!event) return draw();
    const p = point(event);
    const elapsed = performance.now() - gesture.time;
    const moved = Math.max(gesture.moved, distance(p, gesture.start));
    const hit = pick(p);
    const rules = available().filter(step => matches(gesture.hit, step.source));
    const drop = moved >= .028 && gesture.hit ? pick(p, gesture.hit.object) : null;
    const rule = rules.find(step => {
      if (step.action === 'drag') return matches(drop, step.target);
      if (!matches(hit, step.source)) return false;
      if (step.action === 'click') return moved < .025 && elapsed < 550;
      if (step.action === 'hold') return moved < .035 && elapsed >= step.duration_ms;
      return elapsed >= step.duration_ms && (gesture.strokes.get(step.source)?.distance ?? 0) >= .026;
    });
    if (rule) advance(rule, drop?.point);
    else feedback = (rules[0] || available()[0])?.error_feedback || '再试一次。';
    update();
  }

  function cancel() {
    if (!pending) return;
    const gesture = pending;
    pending = null;
    release(gesture);
  }

  canvas.addEventListener('pointerdown', event => {
    if (phase !== 'playing' || pending || event.button !== 0) return;
    const start = point(event), hit = pick(start);
    const rules = available().filter(step => matches(hit, step.source));
    const strokes = new Map(rules.filter(step => step.action === 'stroke').map(step =>
      [step.source, {previous: start, distance: 0}]));
    const root = rules.some(step => step.action === 'drag') ? objects.get(hit.object).root : null;
    const normal = camera.getWorldDirection(new T.Vector3());
    const plane = root && new T.Plane().setFromNormalAndCoplanarPoint(normal, hit.point);
    pending = {start, hit, strokes, id: event.pointerId, time: performance.now(), moved: 0,
      root, plane, origin: root?.position.clone()};
    canvas.setPointerCapture(event.pointerId);
  });

  canvas.addEventListener('pointermove', event => {
    if (!pending || pending.id !== event.pointerId) return;
    const p = point(event);
    pending.moved = Math.max(pending.moved, distance(p, pending.start));
    const hit = pick(p);
    for (const [ref, stroke] of pending.strokes) {
      if (!matches(hit, ref)) {
        stroke.previous = null;
        stroke.distance = 0;
      } else {
        if (stroke.previous) stroke.distance += distance(stroke.previous, p);
        stroke.previous = p;
      }
    }
    if (pending.root && pending.moved > .025) {
      const world = ray.ray.intersectPlane(pending.plane, new T.Vector3());
      if (world) pending.root.position.copy(pending.origin).add(world.sub(pending.hit.point));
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
    for (const mesh of meshes.filter(m => m.userData.owner === owner(ref) &&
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
    snapshot: () => ({phase, completed: [...completed], lastStep, feedback,
      positions: Object.fromEntries([...objects].map(([id, {root}]) => [id, root.position.toArray()])),
      rotations: Object.fromEntries([...objects].map(([id, {root}]) => [id, [root.rotation.x, root.rotation.y, root.rotation.z]]))}),
    visiblePoints,
    colors: ref => meshes.filter(mesh => ref === mesh.userData.owner ||
      ref === mesh.userData.owner + '.' + mesh.name).map(mesh => '#' + mesh.material.color.getHexString()),
    viewHit: p => { const hit = pick(p); return hit ? {object: hit.object, part: hit.part} : null; },
  })});
  $('start').disabled = $('restart').disabled = false;
  reset();
}

startSpatialGame().catch(error => {
  document.getElementById('instruction').textContent = '场景加载失败，请重新打开游戏。';
  console.error(error);
});
