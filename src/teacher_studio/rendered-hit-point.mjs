// Observe painted, unoccluded points within the declared control; never force input.
export async function renderedPoint(locator,preferred={x:.5,y:.5}){
 await locator.scrollIntoViewIfNeeded();const b=await locator.boundingBox();if(!b||!b.width||!b.height)throw Error('TARGET_HAS_NO_VISIBLE_AREA');
 const q=await locator.evaluate((e,first)=>{
  const r=e.getBoundingClientRect(),points=[first];
  for(const child of [...e.querySelectorAll('rect,circle,ellipse,path,polygon,text')].slice(0,50)){const c=child.getBoundingClientRect();if(c.width&&c.height)points.push({x:(c.x+c.width/2-r.x)/r.width,y:(c.y+c.height/2-r.y)/r.height})}
  for(const y of [.15,.3,.5,.7,.85])for(const x of [.15,.3,.5,.7,.85])points.push({x,y});
  return points.find(p=>{if(p.x<0||p.x>1||p.y<0||p.y>1)return false;const hit=document.elementFromPoint(r.x+r.width*p.x,r.y+r.height*p.y);return hit&&(hit===e||e.contains(hit))})||null;
 },preferred);
 if(!q)throw Error('NO_PAINTED_UNOCCLUDED_POINT_ON_DECLARED_CONTROL');return {x:b.x+b.width*q.x,y:b.y+b.height*q.y,normalized:q};
}
