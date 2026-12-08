const v2Authored=createGame;
createGame=function(h){
 const s=__SPEC__,contract=s.contract||{},definitions=contract.objects||[],entries=new Map(),owners=new Map(),register=h.__v2Register||h.target.bind(h);
 h.__v2Register=register;
 h.target=(id,object)=>{const e=entries.get(id.replace(/^game:/,''));return register(id,e?(e.frame||e.image):object);};
 const occupants=id=>[...owners].filter(([source,target])=>target===id).map(([source])=>source);
 const snapshot=()=>Object.freeze({owners:Object.freeze(Object.fromEntries(owners)),targets:Object.freeze(Object.fromEntries(definitions.filter(d=>d.role==='target').map(d=>[d.id,Object.freeze({capacity:d.capacity||1,count:occupants(d.id).length,source_ids:Object.freeze(occupants(d.id))})]))),assigned:owners.size});
 const box=e=>{const a=e.asset,b=a.alpha8_bbox,o=e.image,k=o.scaleX;return {x:o.x+(b[0]-a.size[0]/2)*k,y:o.y+(b[1]-a.size[1]/2)*k,w:(b[2]-b[0])*k,h:(b[3]-b[1])*k};};
 const clamp=(v,a,b)=>Math.max(a,Math.min(b,v));
 const freeBounds=s.free_bounds||{x:24,y:60,w:912,h:500};
 const clampFree=e=>{const b=box(e),cx=b.x+b.w/2,cy=b.y+b.h/2;const dx=clamp(cx,freeBounds.x+b.w/2,freeBounds.x+freeBounds.w-b.w/2)-cx,dy=clamp(cy,freeBounds.y+b.h/2,freeBounds.y+freeBounds.h-b.h/2)-cy;e.image.setPosition(e.image.x+dx,e.image.y+dy);};
 function slot(name,i,n){
  if(i===undefined&&n===undefined){const d=definitions.find(o=>o.id===name);if(!d)throw Error('V2_OBJECT_ID');const peers=definitions.filter(o=>o.role===d.role),c=slot(d.role==='target'?'choices':'objects',peers.indexOf(d),peers.length),height=d.role==='target'?64:48,above=d.role==='target'&&contract.target_label_side==='above',upper=Math.max(70,c.y-height/2-20),lower=Math.min(565,c.y+height/2+20);return {...c,left:c.x-c.w/2,top:c.y-c.h/2,right:c.x+c.w/2,bottom:c.y+c.h/2,label_y:above?upper:lower,capacity_y:above?lower:upper};}
  if(!Number.isInteger(n)||n<1||n>30||!Number.isInteger(i)||i<0||i>=n)throw Error('V2_SLOT_COUNT');
  const r=s.regions[name];if(!r)throw Error('V2_REGION');
  const cols=name==='choices'?n:Math.min(n,Math.ceil(Math.sqrt(n*r.w/r.h))),rows=Math.ceil(n/cols);
  return {x:r.x+(i%cols+.5)*r.w/cols,y:r.y+(Math.floor(i/cols)+.5)*r.h/rows,w:r.w/cols,h:r.h/rows};
 }
 function make(scene,id,assetId,role,i,n){
  if(entries.has(id)&&entries.get(id).image.active)throw Error('V2_DUPLICATE_OBJECT');
  const a=s.assets[assetId];if(!a)throw Error('V2_ASSET_ID');
  const region=role==='target'?'choices':'objects',c=slot(region,i,n),b=a.alpha8_bbox,W=a.size[0],H=a.size[1];
  const scale=Math.min((c.w-16)/(b[2]-b[0]),(c.h-16)/(b[3]-b[1]),(role==='target'?64:48)/(b[3]-b[1]));
  if(scale*(b[3]-b[1])<28)throw Error('V2_VISIBLE_SIZE');
  const image=scene.add.image(c.x+(W/2-(b[0]+b[2])/2)*scale,c.y+(H/2-(b[1]+b[3])/2)*scale,'__v2_'+assetId).setScale(scale).setDepth(role==='item'?10:1);
  const def=definitions.find(o=>o.id===id),e={id,image,asset:a,assetId,role,scale,home:{x:image.x,y:image.y},position:{x:image.x,y:image.y},capacity:def?.capacity||1};
  scene.events.on('postupdate',()=>{if(image.active&&!e.dragging&&(Math.abs(image.x-e.position.x)>.5||Math.abs(image.y-e.position.y)>.5||Math.abs(image.scaleX-scale)>.00001||Math.abs(image.scaleY-scale)>.00001||image.rotation!==0))throw Error('V2_EXTERNAL_GEOMETRY_CHANGE:'+id);});
  if(role==='target'){
   e.bounds={x:c.x-c.w/2+4,y:c.y-c.h/2+4,w:c.w-8,h:c.h-8};
   e.frame=scene.add.rectangle(c.x,c.y,c.w-8,c.h-8,0xe8f4f0,.15).setStrokeStyle(2,0x357868).setInteractive().setDepth(0);
   if(contract.drop_placement==='center'){const cols=Math.ceil(Math.sqrt(e.capacity)),rows=Math.ceil(e.capacity/cols);for(let q=0;q<e.capacity;q++){const x=e.bounds.x+(q%cols+.5)*e.bounds.w/cols,y=e.bounds.y+(Math.floor(q/cols)+.5)*e.bounds.h/rows;scene.add.circle(x,y,25,0xffffff,.3).setStrokeStyle(2,0x357868,.7).setDepth(2);}}
  }
  entries.set(id,e);h.target(id,e.frame||image);
  h.log('v2_visual_item',JSON.stringify({id,asset_id:assetId,region,index:i,total:n,x:c.x,y:c.y,visibleW:(b[2]-b[0])*scale,visibleH:(b[3]-b[1])*scale,sha256:a.sha256}));
  return image;
 }
 h.visual={regions:s.regions,freeBounds,slot,occupants,
  addItem(scene,id,i,n,assetId=Object.keys(s.assets)[0]){return make(scene,id,assetId,'item',i,n);},
  addObject(scene,id){const def=definitions.find(o=>o.id===id);if(!def)throw Error('V2_OBJECT_ID');const peers=definitions.filter(o=>o.role===def.role);return make(scene,id,def.asset_id,def.role,peers.indexOf(def),peers.length);},
  state:snapshot,
  complete(){const ids=definitions.filter(o=>o.role==='item').map(o=>o.id);return contract.drag_mode==='targets'&&ids.length>0&&ids.every(id=>owners.has(id));},
  enableDrag(scene,id,onResult=()=>{}){
   const e=entries.get(id);if(!e||e.role!=='item'||!definitions.some(o=>o.id===id)||!['targets','free'].includes(contract.drag_mode))throw Error('V2_DRAG_CONTRACT');
   if(e.dragEnabled)throw Error('V2_DRAG_ALREADY_ENABLED');e.dragEnabled=true;
   const image=e.image;image.setInteractive({useHandCursor:true});scene.input.setDraggable(image);let previous=null;
   image.on('dragstart',()=>{previous={x:image.x,y:image.y};e.dragging=true;});
   image.on('drag',(_pointer,x,y)=>{image.setPosition(x,y);if(contract.drag_mode==='free')clampFree(e);});
   image.on('dragend',()=>{
    if(!previous)return;
    if(image.scaleX!==e.scale||image.scaleY!==e.scale||image.rotation!==0)throw Error('V2_DRAG_GEOMETRY_CHANGED');
    const before=snapshot(),v=box(e),center={x:v.x+v.w/2,y:v.y+v.h/2};let accepted=false,changed=false,reason='outside',target=null;
    if(contract.drag_mode==='free'){
     clampFree(e);accepted=true;changed=image.x!==previous.x||image.y!==previous.y;reason='free_position';
    }else{
     const candidates=[...entries.values()].filter(t=>t.role==='target'&&center.x>=t.bounds.x&&center.x<=t.bounds.x+t.bounds.w&&center.y>=t.bounds.y&&center.y<=t.bounds.y+t.bounds.h);
     candidates.sort((a,b)=>Math.hypot(center.x-a.bounds.x-a.bounds.w/2,center.y-a.bounds.y-a.bounds.h/2)-Math.hypot(center.x-b.bounds.x-b.bounds.w/2,center.y-b.bounds.y-b.bounds.h/2));
     const t=candidates[0];if(t){target=t.id;
      const legal=(contract.allowed_drops||[]).some(([source,dest])=>source===id&&dest===target);
      const occupied=[...owners].filter(([source,dest])=>source!==id&&dest===target).length;
      reason=contract.first_assignment_only&&owners.has(id)?'already_assigned':!legal?'wrong_target':occupied>=t.capacity?'occupied':v.w>t.bounds.w-16||v.h>t.bounds.h-16?'too_large':'accepted';
      if(reason==='accepted'){
       let cx=clamp(center.x,t.bounds.x+8+v.w/2,t.bounds.x+t.bounds.w-8-v.w/2),cy=clamp(center.y,t.bounds.y+8+v.h/2,t.bounds.y+t.bounds.h-8-v.h/2);
       if(contract.drop_placement==='center'){const used=new Set([...entries.values()].filter(o=>o.id!==id&&owners.get(o.id)===target).map(o=>o.dropSlot)),cols=Math.ceil(Math.sqrt(t.capacity)),rows=Math.ceil(t.capacity/cols);e.dropSlot=owners.get(id)===target?e.dropSlot:Array.from({length:t.capacity},(_,i)=>i).find(i=>!used.has(i));cx=t.bounds.x+(e.dropSlot%cols+.5)*t.bounds.w/cols;cy=t.bounds.y+(Math.floor(e.dropSlot/cols)+.5)*t.bounds.h/rows;}
       image.setPosition(image.x+cx-center.x,image.y+cy-center.y);accepted=true;changed=owners.get(id)!==target;owners.set(id,target);
      }
     }
    }
    const finalize=animation=>{
    const after=snapshot();
    const result=Object.freeze({source:id,target,targetId:target,target_id:target,dropTargetId:target,drop_slot:e.dropSlot,accepted,changed,reason,before,after,new_assignment:after.assigned>before.assigned,progress_delta:after.assigned-before.assigned,return_animation:animation,visible:box(e),position:{x:image.x,y:image.y},previous,capacity:target?entries.get(target).capacity:null,target_bounds:target?entries.get(target).bounds:null});
    e.position={x:image.x,y:image.y};e.dragging=false;h.log('v2_drop',result);previous=null;onResult(result);
    };
    if(!accepted){const from={x:image.x,y:image.y},to={...previous};h.busy(true);image.input.enabled=false;scene.tweens.add({targets:image,x:to.x,y:to.y,duration:180,ease:'Sine.easeOut',onComplete:()=>{image.input.enabled=true;h.busy(false);finalize({from,to,duration_ms:180,completed:true});}});}else finalize(null);
   });return image;
  },
  reset(){owners.clear();for(const e of entries.values()){e.dragging=false;e.position={...e.home};e.image.setPosition(e.home.x,e.home.y);if(e.dragEnabled&&e.image.input){e.image.input.enabled=true;e.image.scene.input.setDraggable(e.image,true);}}h.resume?.();h.log('v2_drag_reset',snapshot());}
 };
 const finish=h.finish.bind(h);h.finish=(...args)=>{if(contract.drag_mode==='targets'&&!h.visual.complete())throw Error('V2_INCOMPLETE_FINISH');return finish(...args);};
 const config=v2Authored(h);
 for(const Scene of (Array.isArray(config.scene)?config.scene:[config.scene])){const p=typeof Scene==='function'?Scene.prototype:Scene,old=p.preload;p.preload=function(...args){for(const [id,a] of Object.entries(s.assets))this.load.image('__v2_'+id,a.data_uri);if(old)old.apply(this,args);};}
 return config;
};
