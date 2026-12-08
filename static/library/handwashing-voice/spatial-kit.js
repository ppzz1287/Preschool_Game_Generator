import * as T from './vendor/three.module.js';
export {T};

// Reusable scene, named parts, real surface picking, fixed views and input lifecycle.
// This module knows nothing about washing, plants or completion rules.
export class SpatialKit {
 constructor(host){
  this.host=host;this.scene=new T.Scene();this.scene.background=new T.Color('#e8f4f0');
  this.camera=new T.PerspectiveCamera(36,1,.1,80);this.camera.position.set(0,1.4,8.7);this.camera.lookAt(0,.25,0);
  this.renderer=new T.WebGLRenderer({antialias:true,preserveDrawingBuffer:true});this.renderer.setPixelRatio(Math.min(devicePixelRatio,2));this.renderer.outputColorSpace=T.SRGBColorSpace;host.append(this.renderer.domElement);
  this.scene.add(new T.HemisphereLight(0xffffff,0x88a5a0,2.8));const sun=new T.DirectionalLight(0xfff1da,3);sun.position.set(-3,5,6);this.scene.add(sun);
  this.ray=new T.Raycaster();this.pointer=new T.Vector2();this.parts=new Map();this.blockers=[];this.active=null;this.drag=false;this.last=null;this.callbacks={};
  const canvas=this.renderer.domElement;canvas.style.touchAction='none';
  canvas.addEventListener('pointerdown',e=>{if(e.button!==0)return;canvas.setPointerCapture(e.pointerId);this.drag=true;this.last=null;const hit=this.pick(e);this.currentHit=hit;this.active=hit?.id||null;this.callbacks.down?.(hit,e);});
  canvas.addEventListener('pointermove',e=>{const hit=this.pick(e);this.currentHit=hit;let distance=0;if(this.drag&&hit&&this.last?.id===hit.id)distance=hit.point.distanceTo(this.last.point);this.callbacks.move?.(hit,{down:this.drag,distance},e);if(this.drag)this.last=hit;});
  const end=e=>{if(!this.drag)return;this.drag=false;this.last=null;this.callbacks.up?.(e);};
  canvas.addEventListener('pointerup',end);canvas.addEventListener('pointercancel',end);canvas.addEventListener('lostpointercapture',end);
  window.addEventListener('blur',()=>this.cancel());document.addEventListener('visibilitychange',()=>{if(document.hidden)this.cancel();});
  this.resizeObserver=new ResizeObserver(()=>this.resize());this.resizeObserver.observe(host);this.resize();
 }
 register(id,meshes,{label='',view='front',sample=null}={}){for(const mesh of meshes)mesh.userData.partId=id;this.parts.set(id,{id,meshes,label,view,sample});}
 visible(o){for(let n=o;n;n=n.parent)if(!n.visible)return false;return true;}
 pick(event){const r=this.renderer.domElement.getBoundingClientRect();this.pointer.set((event.clientX-r.left)/r.width*2-1,-(event.clientY-r.top)/r.height*2+1);this.ray.setFromCamera(this.pointer,this.camera);this.scene.updateMatrixWorld(true);const meshes=[...this.parts.values()].flatMap(p=>p.meshes).filter(o=>this.visible(o));const hits=this.ray.intersectObjects([...meshes,...this.blockers],false);const first=hits[0];if(!first)return null;const id=first.object.userData.partId||this.resolveSurface?.(first.object);return id?{id,point:first.point.clone(),object:first.object}:null;}
 cancel(){this.drag=false;this.active=null;this.last=null;this.currentHit=null;this.callbacks.up?.();}
 setCameraView(position,target){this.cancel();this.camera.position.fromArray(position);this.camera.lookAt(new T.Vector3().fromArray(target));this.camera.updateMatrixWorld(true);}
 resize(){const {width,height}=this.host.getBoundingClientRect();this.camera.aspect=width/Math.max(height,1);this.camera.updateProjectionMatrix();this.renderer.setSize(width,height,false);}
 render(){this.renderer.render(this.scene,this.camera);}
 // Read-only geometry for observation/testing. It cannot change game state.
 inspect(){this.scene.updateMatrixWorld(true);this.camera.updateMatrixWorld(true);return [...this.parts.values()].map(p=>{const mesh=p.meshes.find(o=>this.visible(o));if(!mesh)return {id:p.id,label:p.label,visible:false};const local=p.sample||new T.Vector3();const world=mesh.localToWorld(local.clone());const v=world.clone().project(this.camera);const radius=mesh.geometry.parameters.radius||.1;const stroke=[-.55,.55].map(k=>{const v=mesh.localToWorld(new T.Vector3(radius*k,0,0)).project(this.camera);return {x:(v.x+1)/2,y:(1-v.y)/2};});return {id:p.id,label:p.label,view:p.view,visible:Math.abs(v.x)<1&&Math.abs(v.y)<1&&v.z>-1&&v.z<1,point:{x:(v.x+1)/2,y:(1-v.y)/2},stroke,world:{x:world.x,y:world.y,z:world.z}};});}
}

export function makeSurfacePatch(radius,color){return new T.Mesh(new T.CircleGeometry(radius,40),new T.MeshStandardMaterial({color,transparent:true,opacity:.32,roughness:.7,side:T.DoubleSide,depthWrite:false}));}
