import {T,SpatialKit} from './spatial-kit.js';
import {HAND_ASSET,buildHands} from './hand-asset.js';
const $=id=>document.getElementById(id),kit=new SpatialKit($('world')),asset=buildHands(kit);
const labels={palm:'手心',back:'手背',gaps:'指缝'},events=[];let state,input=null,waterVisible=false;
const sink=new T.Mesh(new T.CylinderGeometry(3.2,2.7,.22,64),new T.MeshStandardMaterial({color:0xc1ded7,roughness:.3}));sink.position.set(0,-1.52,-.25);sink.scale.z=.55;kit.scene.add(sink);
const rim=new T.Mesh(new T.TorusGeometry(2.9,.08,12,70),new T.MeshStandardMaterial({color:0xf9ffff,roughness:.2}));rim.rotation.x=-Math.PI/2;rim.position.set(0,-1.39,-.25);rim.scale.y=.55;kit.scene.add(rim);
const pipe=new T.Mesh(new T.CylinderGeometry(.11,.11,1.25,24),new T.MeshStandardMaterial({color:0x86aca6,metalness:.3,roughness:.35}));pipe.position.set(0,1.65,-.65);kit.scene.add(pipe);
const mouth=new T.Mesh(new T.CylinderGeometry(.12,.12,.7,24),pipe.material);mouth.rotation.x=Math.PI/2;mouth.position.set(0,2.2,-.32);kit.scene.add(mouth);
const water=new T.Group();kit.scene.add(water);const beads=[];for(let i=0;i<20;i++){const b=new T.Mesh(new T.SphereGeometry(.035,8,8),new T.MeshBasicMaterial({color:0x83cbea,transparent:true,opacity:.8}));water.add(b);beads.push(b);}water.visible=false;let waterPoint=new T.Vector3();
kit.resolveSurface=object=>object.userData.surfaceSide&&state&&['water','soap','towel'].includes(state.tool)?object.userData.surfaceSide+'_'+state.view:null;
const steps=['打湿','抹肥皂','分部位搓洗','冲净','擦干'];
function log(type,detail){events.push({type,detail});if(events.length>160)events.shift();}
function hint(text){$('feedback').textContent=text;}
function stage(){return !state.wet?0:!state.soaped?1:!allClean()?2:!state.rinsed?3:4;}
function allClean(){return Object.values(state.regions).every(r=>r.cleaned);}
function missing(){return [...new Set(Object.entries(state.regions).filter(([,r])=>!r.cleaned).map(([id])=>labels[id.split('_')[1]]))].join('、');}
function reset(){kit.cancel();events.length=0;state={phase:'intro',view:'palm',tool:'water',wet:false,soaped:false,rinsed:false,dry:{left:false,right:false},dryTravel:{left:0,right:0},regions:Object.fromEntries(asset.regions.map(r=>[r.id,{travel:0,cleaned:false}]))};input=null;waterVisible=false;water.visible=false;$('intro').hidden=false;setView('palm',false);paint();hint('小手准备好了吗？一起去吃点心前洗洗手。');}
function setView(view,announce=true){kit.cancel();state.view=view;asset.setView(view);kit.setCameraView([0,view==='gaps'?1.25:1.4,view==='gaps'?7:8.7],[0,view==='gaps'?.7:.25,0]);document.querySelectorAll('[data-view]').forEach(b=>b.setAttribute('aria-pressed',String(b.dataset.view===view)));$('view-caption').textContent='同一双小手 · '+{palm:'手心朝向你',back:'手背朝向你，看看小指甲',gaps:'靠近看看手指之间'}[view];if(announce&&state.phase==='playing')hint('现在看看'+labels[view]+'，已经搓过的地方会记住。');asset.paint(state);}
function paint(){
 asset.paint(state);$('steps').innerHTML=steps.map((text,i)=>`<span class="${state.phase==='complete'||i<stage()?'done':i===stage()?'current':''}">${i+1} ${text}</span>`).join('');
 $('coverage').innerHTML=asset.regions.map(r=>`<div class="part ${state.regions[r.id].cleaned?'done':''}">${state.regions[r.id].cleaned?'✓':'○'} ${r.side==='left'?'左侧':'右侧'}小手 · ${labels[r.kind]}</div>`).join('');
 document.querySelectorAll('[data-tool]').forEach(b=>{b.setAttribute('aria-pressed',String(b.dataset.tool===state.tool));b.disabled=state.phase!=='playing';});
 $('status').textContent={water:'在手上按住让水流过，松手就停。',soap:'点到小手上，抹好肥皂。',rub:'在当前部位按住来回搓；光按着不动不算搓洗。',towel:'用毛巾在两只小手上分别来回擦一擦。'}[state.tool];
}
function complete(){state.phase='complete';input=null;kit.cancel();hint('每一处都照顾到了！和大人到洗手池练一练吧。');log('complete','all regions and both hands dried');paint();}
function cleanIfReady(){if(!input||state.tool!=='rub'||performance.now()-input.start<250)return;const r=state.regions[input.id];if(r&&r.travel>=1&&!r.cleaned){r.cleaned=true;log('cleaned',input.id);paint();hint(allClean()?'手心、手背和指缝都搓过了！用水流冲净泡泡吧。':'这一处搓好了！翻一面看看，还有'+missing()+'。');}}
kit.callbacks.down=(hit)=>{
 if(state.phase!=='playing'||!hit)return;
 const start=performance.now();waterPoint.copy(hit.point);
 if(state.tool==='water'){
  if(!state.wet){input={kind:'wet',start,id:hit.id};waterVisible=true;}
  else if(state.soaped&&allClean()&&!state.rinsed){input={kind:'rinse',start,id:hit.id};waterVisible=true;}
  else hint(!state.soaped?'小手已经湿润，接下来抹肥皂。':!allClean()?'还有'+missing()+'没搓到，先补搓，再冲泡泡。':'泡泡冲净啦，选毛巾擦干两只小手。');
 }else if(state.tool==='soap'){
  if(!state.wet)hint('先用流动的水打湿小手，再抹肥皂。');
  else if(state.rinsed)hint('已经冲净啦，接下来用毛巾。');
  else if(!state.soaped){state.soaped=true;log('soap','both hands');paint();hint('抹好肥皂啦！选“搓一搓”，手心、手背、指缝都要照顾。');}
 }else if(state.tool==='rub'){
  if(!state.soaped||state.rinsed)hint(!state.wet?'先把小手打湿。':!state.soaped?'先抹肥皂，再搓洗。':'泡泡已经冲净，接下来擦干。');
  else{input={kind:'rub',id:hit.id,start};hint('在'+labels[hit.id.split('_')[1]]+'上来回搓一搓。');}
 }else if(state.tool==='towel'){
  if(!state.rinsed)hint(!allClean()?'还有部位没搓洗，不能直接擦干哦。':'先用水把泡泡冲净，再擦干。');
  else input={kind:'dry',id:hit.id,start};
 }
};
kit.callbacks.move=(hit,motion)=>{
 if(input&&['wet','rinse'].includes(input.kind)){const wasRunning=waterVisible;waterVisible=!!hit;if(!hit||!wasRunning)input.start=performance.now();}
 if(!input||!motion.down||!hit||state.phase!=='playing')return;
 waterPoint.copy(hit.point);
 if(input.kind==='rub'&&hit.id===input.id){state.regions[hit.id].travel=Math.min(1.1,state.regions[hit.id].travel+motion.distance);cleanIfReady();asset.paint(state);}
 if(input.kind==='dry'&&hit.id.split('_')[0]===input.id.split('_')[0]){
  const side=hit.id.split('_')[0];state.dryTravel[side]+=motion.distance;
  if(!state.dry[side]&&state.dryTravel[side]>=.9&&performance.now()-input.start>=250){state.dry[side]=true;log('dried',side);hint(state.dry.left&&state.dry.right?'两只小手都擦干了！':'这只小手擦干啦，再擦另一只。');if(state.dry.left&&state.dry.right)complete();}
 }
};
function tickAction(){
 if(state.phase!=='playing'||!kit.drag||!input)return;
 if(['wet','rinse'].includes(input.kind)&&!kit.currentHit)return;
 cleanIfReady();const elapsed=performance.now()-input.start;
 if(input.kind==='wet'&&elapsed>=900){state.wet=true;log('wet','both hands');input.kind='spent';paint();hint('小手打湿啦！松开水流，选肥皂。');}
 if(input.kind==='rinse'&&elapsed>=1200){state.rinsed=true;log('rinsed','all foam');input.kind='spent';paint();hint('泡泡冲净啦！松开水流，用毛巾擦干两只小手。');}
}
kit.callbacks.up=()=>{cleanIfReady();input=null;waterVisible=false;water.visible=false;};
document.querySelectorAll('[data-view]').forEach(b=>b.onclick=()=>setView(b.dataset.view));
document.querySelectorAll('[data-tool]').forEach(b=>b.onclick=()=>{kit.cancel();state.tool=b.dataset.tool;paint();hint($('status').textContent);});
$('start').onclick=()=>{state.phase='playing';$('intro').hidden=true;paint();hint('先选水流，在小手上按住，打湿后松手。');log('start','manual authored prototype');};$('restart').onclick=reset;
function snapshot(){return JSON.parse(JSON.stringify({phase:state.phase,completed:state.phase==='complete',progress:Number(state.wet)+Number(state.soaped)+Object.values(state.regions).filter(r=>r.cleaned).length+Number(state.rinsed)+Number(state.dry.left)+Number(state.dry.right),busy:false,view:state.view,tool:state.tool,wet:state.wet,soaped:state.soaped,rinsed:state.rinsed,regions:state.regions,dry:state.dry,water_running:waterVisible,events}));}
window.spatialProbe=Object.freeze({snapshot,inspect:()=>kit.inspect(),asset:()=>JSON.parse(JSON.stringify(HAND_ASSET)),exportAsset:()=>asset.root.toJSON(),surfaces:()=>asset.hands.flatMap(h=>[[-.35,1.22,.18],[-.8,.16,.18]].map((xyz,i)=>{const v=h.body.localToWorld(new T.Vector3(...xyz)).project(kit.camera);return {id:h.side+(i?'_thumb':'_finger'),point:{x:(v.x+1)/2,y:(1-v.y)/2}};})),renderer:()=>({type:'WebGLRenderer',revision:T.REVISION,webgl:kit.renderer.getContext() instanceof WebGL2RenderingContext})});
reset();function frame(time){tickAction();water.visible=waterVisible;beads.forEach((b,i)=>{const t=((time*.001*1.4+i/20)%1);b.position.lerpVectors(new T.Vector3(0,2.15,.1),waterPoint,t);b.position.x+=Math.sin(i*3.7)*.04;});kit.render();requestAnimationFrame(frame);}requestAnimationFrame(frame);
