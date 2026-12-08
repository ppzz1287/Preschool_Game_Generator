import {T,makeSurfacePatch} from './spatial-kit.js';

export const HAND_ASSET={id:'cartoon-hands-v1',origin:'authored procedural mesh; not a scanned/anatomically validated model',parts:['palm','back','gaps'],views:['palm','back','gaps'],scope:'手心、手背与指缝示意；不覆盖全部洗手部位或真实技能评估'};
function silhouette(){const s=new T.Shape();s.moveTo(-.37,-1.12);s.lineTo(-.47,-.4);s.lineTo(-.92,.05);s.quadraticCurveTo(-1.04,.21,-.88,.31);s.quadraticCurveTo(-.77,.37,-.65,.2);s.lineTo(-.48,.03);s.lineTo(-.5,.76);s.lineTo(-.49,1.32);s.quadraticCurveTo(-.48,1.53,-.34,1.53);s.quadraticCurveTo(-.2,1.53,-.2,1.32);s.lineTo(-.2,.78);s.lineTo(-.16,.78);s.lineTo(-.16,1.65);s.quadraticCurveTo(-.15,1.84,0,1.84);s.quadraticCurveTo(.15,1.84,.15,1.65);s.lineTo(.15,.8);s.lineTo(.19,.8);s.lineTo(.19,1.47);s.quadraticCurveTo(.2,1.65,.34,1.65);s.quadraticCurveTo(.48,1.65,.48,1.47);s.lineTo(.48,.73);s.lineTo(.52,.73);s.lineTo(.52,1.14);s.quadraticCurveTo(.53,1.32,.65,1.32);s.quadraticCurveTo(.77,1.32,.78,1.14);s.lineTo(.78,.36);s.quadraticCurveTo(.79,-.15,.52,-.48);s.lineTo(.39,-1.12);s.closePath();return s;}

export function buildHands(kit){
 const root=new T.Group();root.name='hand_asset';kit.scene.add(root);const hands=[],regions=[];
 const geometry=new T.ExtrudeGeometry(silhouette(),{depth:.23,bevelEnabled:true,bevelSegments:4,steps:1,bevelSize:.055,bevelThickness:.055,curveSegments:16});geometry.translate(0,0,-.115);
 for(const [i,side] of ['left','right'].entries()){
  const hand=new T.Group();hand.name=side+'_hand';hand.position.set(i?1.24:-1.24,.05,0);root.add(hand);
  const body=new T.Mesh(geometry,new T.MeshPhysicalMaterial({color:0xf0bc91,roughness:.68,clearcoat:0,clearcoatRoughness:.12}));body.name=side+'_body';body.userData.surfaceSide=side;const model=new T.Group();if(i)model.scale.x=-1;hand.add(model);model.add(body);kit.blockers.push(body);
  // Back-side fingernails make the two surfaces visibly different.
  for(const [x,y] of [[-.35,1.35],[0,1.65],[.34,1.48],[.65,1.16]]){const nail=new T.Mesh(new T.CircleGeometry(.09,24),new T.MeshStandardMaterial({color:0xffe2cf,side:T.DoubleSide}));nail.scale.y=1.4;nail.position.set(x,y,-.18);nail.rotation.y=Math.PI;model.add(nail);}
  for(const kind of ['palm','back','gaps']){
   const group=new T.Group();group.name=side+'_'+kind;model.add(group);const patches=[];
   const locations=kind==='gaps'?[[-.18,.78],[.17,.8],[.5,.74]]:[[.04,.14]];
   for(const [x,y] of locations){const patch=makeSurfacePatch(kind==='gaps'?.14:.44,0x91c9b6);patch.position.set(x,y,kind==='back'?-.185:.185);if(kind==='back')patch.rotation.y=Math.PI;group.add(patch);patches.push(patch);}
   const dots=[];for(let n=0;n<9;n++){const p=patches[n%patches.length];const dot=new T.Mesh(new T.SphereGeometry(kind==='gaps'?.025:.035,10,8),new T.MeshStandardMaterial({color:0x9e7655}));const a=n*2.399,r=kind==='gaps'?.065:.29;dot.position.set(p.position.x+Math.cos(a)*r,p.position.y+Math.sin(a)*r,p.position.z+(kind==='back'?-.025:.025));group.add(dot);dots.push(dot);}
   const foam=[];for(let n=0;n<12;n++){const p=patches[n%patches.length],bubble=new T.Mesh(new T.SphereGeometry(kind==='gaps'?.045:.07,10,8),new T.MeshStandardMaterial({color:0xffffff,transparent:true,opacity:.75,roughness:.15}));const a=n*2.399,r=kind==='gaps'?.07:.3;bubble.position.set(p.position.x+Math.cos(a)*r,p.position.y+Math.sin(a)*r,p.position.z+(kind==='back'?-.06:.06));group.add(bubble);foam.push(bubble);}
   const id=side+'_'+kind;kit.register(id,patches,{label:(i?'右侧小手':'左侧小手')+'的'+{palm:'手心',back:'手背',gaps:'指缝'}[kind],view:kind});regions.push({id,side,kind,group,patches,dots,foam});
  }
  const droplets=[],surfaceFoam=[];
  const wetLocations=[[-.3,-.65],[.18,-.7],[-.32,-.2],[.3,-.18],[.03,.25],[-.32,.48],[.48,.4],[-.35,1.1],[-.35,1.33],[0,1.15],[0,1.62],[.34,1.05],[.34,1.43],[.65,.92],[.65,1.12],[-.8,.16]];
  for(const z of [-.21,.21])for(const [x,y] of wetLocations){const d=new T.Mesh(new T.SphereGeometry(.036,10,10),new T.MeshPhysicalMaterial({color:0x72bfdf,transparent:true,opacity:.75,roughness:.12,clearcoat:1}));d.scale.set(.8,1.4,.5);d.position.set(x,y,z);d.visible=false;model.add(d);droplets.push(d);const bubble=new T.Mesh(new T.SphereGeometry(.058,10,10),new T.MeshStandardMaterial({color:0xffffff,transparent:true,opacity:.82,roughness:.2}));bubble.position.set(x+.025,y+.03,z+(z>0?.045:-.045));bubble.visible=false;model.add(bubble);surfaceFoam.push(bubble);}
  hands.push({side,hand,model,body,droplets,surfaceFoam});
 }
 return {root,hands,regions,setView(view){for(const h of hands)h.hand.rotation.y=view==='back'?Math.PI:0;for(const r of regions)r.group.visible=r.kind===view;},paint(state){for(const h of hands){const wet=state.wet&&!state.dry[h.side];h.body.material.roughness=wet?.2:.68;h.body.material.clearcoat=wet?1:0;h.body.material.color.set(wet?0xe6b78f:0xf0bc91);h.droplets.forEach(d=>d.visible=wet);h.surfaceFoam.forEach(d=>d.visible=state.soaped&&!state.rinsed);}for(const r of regions){const s=state.regions[r.id];for(const p of r.patches)p.material.color.set(s.cleaned?0x6cbc9c:0xa7cfc0);r.dots.forEach((o,i)=>o.visible=!s.cleaned&&i>=Math.floor(s.travel/1.1*9));r.foam.forEach((o,i)=>o.visible=state.soaped&&!state.rinsed&&i<(s.cleaned?12:5));}}};
}
