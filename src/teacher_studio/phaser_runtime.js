/* Fixed lifecycle only. All task rules and visuals live in generated game-source.js. */
(()=>{'use strict';let game=null,run=0,phase='intro',progress=0,completed=false,busy=false,events=[],targets=new Map(),trackedPlayer=null;
const levels=window.__teachingSession?.levels||[];let levelIndex=-1,levelStartProgress=0,finishedLevels=[];
const clone=x=>JSON.parse(JSON.stringify(x));const h={
 levelStart(id){if(!levels.length)return;if(phase!=='playing'||finishedLevels.length!==levels.findIndex(x=>x.id===id))throw Error('LEVEL_ORDER_INVALID');levelIndex=finishedLevels.length;levelStartProgress=progress;h.log('level_start',{id});},
 levelComplete(id){if(!levels.length)return;if(levels[levelIndex]?.id!==id||finishedLevels.includes(id)||progress<=levelStartProgress)throw Error('LEVEL_COMPLETION_INVALID');finishedLevels.push(id);h.log('level_complete',{id});},
 ready(){busy=false;h.message('请按画面中的任务提示操作。');const canvas=document.querySelector('#game canvas');if(canvas)canvas.tabIndex=0;},advance(n=1){if(phase==='playing')progress+=n;},
 finish(){if(levels.length&&finishedLevels.length!==levels.length)throw Error('ALL_LEVELS_REQUIRED');if(phase==='playing'){completed=true;phase='complete';busy=false;h.message('已完成本轮练习，可以重新开始。');h.log('complete');}},
 resume(){levelIndex=-1;levelStartProgress=0;finishedLevels=[];phase='playing';completed=false;progress=0;busy=false;h.log('resume');},
 trackPlayer(position){trackedPlayer=position;},
 busy(value){busy=!!value;},log(type,detail={}){events.push({type,detail});if(events.length>200)events.shift();},
 target(id,object){
  const key=id.replace(/^game:/,'');
  const previous=targets.get(key)||[];
  targets.set(key,[...previous.filter(item=>item!==object),object]);
 },message(text){document.querySelector('#message').textContent=text;},
 drag(scene,object,onDrop){if(!object.input)object.setInteractive();scene.input.setDraggable(object);object.on('drag',(_p,x,y)=>{object.setPosition(x,y)});object.on('dragend',p=>onDrop(object,p));},
 hold(scene,object,milliseconds,onComplete){if(!object.input)object.setInteractive();let start=0,active=false,fired=false;const finish=()=>{if(active&&!fired&&performance.now()-start>=milliseconds){fired=true;onComplete();}};object.on('pointerdown',()=>{start=performance.now();active=true;fired=false;});scene.events.on('update',finish);scene.input.on('pointerup',()=>{finish();active=false;});},
 stroke(scene,object,options){if(!object.input)object.setInteractive();let start=0,last=null,distance=0,active=false;object.on('pointerdown',p=>{start=performance.now();last={x:p.x,y:p.y};distance=0;active=true;});scene.input.on('pointermove',p=>{if(!active||!p.isDown)return;distance+=Math.hypot(p.x-last.x,p.y-last.y);last={x:p.x,y:p.y};});scene.input.on('pointerup',()=>{if(active&&performance.now()-start>=(options.duration||100)&&distance>=(options.distance||30))options.onComplete();active=false;});}
};
function engineBusy(){if(!game||phase!=='playing')return false;return game.scene.getScenes(true).some(s=>s.tweens.getTweens().some(t=>t.isPlaying()&&t.loop!==-1&&t.totalDuration<=1500)||[...(s.time._active||[]),...(s.time._pendingInsertion||[])].some(t=>t.callback&&!t.hasDispatched&&!t.paused&&t.repeat===0&&t.delay<=1500));}
function reset(){run++;if(game){game.destroy(true);game=null;}targets.clear();trackedPlayer=null;levelIndex=-1;levelStartProgress=0;finishedLevels=[];phase='intro';progress=0;completed=false;busy=false;events=[];document.querySelector('#game').replaceChildren();document.querySelector('#start').disabled=false;h.message('点击开始，按画面提示操作。');}
document.querySelector('#start').onclick=()=>{if(phase!=='intro')return;phase='playing';busy=true;document.querySelector('#start').disabled=true;try{const config=createGame(h);game=new Phaser.Game({...config,scene:compatibleScenes(config.scene),type:Phaser.CANVAS,parent:'game',width:960,height:580,scale:{mode:Phaser.Scale.FIT,autoCenter:Phaser.Scale.CENTER_BOTH},audio:{noAudio:true}});}catch(e){busy=false;h.log('runtime-error',{message:String(e)});throw e;}};
document.querySelector('#restart').onclick=reset;

// Phaser copies lifecycle callbacks and entries in extend from a scene config.
const sceneCallbacks=new Set(['init','preload','create','update','render','sys']);
function compatibleScenes(scene){
 if(Array.isArray(scene))return scene.map(compatibleScenes);
 if(!scene||Object.getPrototypeOf(scene)!==Object.prototype)return scene;
 const methods=Object.fromEntries(Object.entries(scene).filter(([name,value])=>
  typeof value==='function'&&!sceneCallbacks.has(name)));
 return Object.keys(methods).length?{...scene,extend:{...methods,...scene.extend}}:scene;
}

function extent(points){
 const xs=points.map(p=>p.x),ys=points.map(p=>p.y);
 return {x:Math.min(...xs),y:Math.min(...ys),right:Math.max(...xs),bottom:Math.max(...ys)};
}

function corners(x,y,right,bottom){return [[x,y],[right,y],[x,bottom],[right,bottom]];}

function objectBounds(object){
 if(!object?.active||!object.visible)return null;
 for(let parent=object.parentContainer;parent;parent=parent.parentContainer){
  if(!parent.visible||!parent.active)return null;
 }
 const shape=object.input?.enabled&&object.input.hitArea;
 const area=shape&&Number.isFinite(shape.radius)
  ?{x:shape.x-shape.radius,y:shape.y-shape.radius,width:shape.radius*2,height:shape.radius*2}
  :shape;
 if(area&&Number.isFinite(area.width)&&Number.isFinite(area.height)&&object.getWorldTransformMatrix){
  const matrix=object.getWorldTransformMatrix();
  const x=area.x-(object.displayOriginX||0),y=area.y-(object.displayOriginY||0);
  return extent(corners(x,y,x+area.width,y+area.height).map(([px,py])=>matrix.transformPoint(px,py)));
 }
 if(typeof object.getBounds==='function')return object.getBounds();
 return null;
}

function targetRect(id){
 const objects=(targets.get(id)||[]).slice().reverse();
 // Prefer the object that receives input when a visual and its hit area share a name.
 const candidates=[...objects.filter(o=>o?.input?.enabled),...objects.filter(o=>!o?.input?.enabled)];
 const canvas=document.querySelector('#game canvas');
 if(!canvas)return null;
 const frame=canvas.getBoundingClientRect();
 for(const object of candidates){
  const bounds=objectBounds(object);
  if(!bounds||!object.scene?.cameras?.main)continue;
  const camera=object.scene.cameras.main;
  const {x,y,right,bottom}=bounds;
  const sx=camera.scrollX*(object.scrollFactorX??1),sy=camera.scrollY*(object.scrollFactorY??1);
  const view=extent(corners(x,y,right,bottom).map(([px,py])=>camera.matrix.transformPoint(px-sx,py-sy)));
  if(!Number.isFinite(view.x+view.y+view.right+view.bottom)||view.right<=view.x||view.bottom<=view.y)continue;
  return {x:frame.x+view.x*frame.width/960,y:frame.y+view.y*frame.height/580,
   width:(view.right-view.x)*frame.width/960,height:(view.bottom-view.y)*frame.height/580};
 }
 return null;
}

window.gameProbe=Object.freeze({snapshot:()=>clone({phase,progress,completed,busy:busy||engineBusy(),events,player:trackedPlayer&&{x:trackedPlayer.x,y:trackedPlayer.y}}),
 targetRect});
reset();})();
