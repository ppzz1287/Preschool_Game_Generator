from .catalog import NODE_MODULES
"""Asset-bound GPT appearance palettes and measured initial-view layout constraints."""
import hashlib,json,re,subprocess,math
from collections import defaultdict
from PIL import Image
from .catalog import HERE,NODE
from .semantic_pipeline import save,read

def palette(path):
 im=Image.open(path).convert('RGBA');im.thumbnail((160,160));buckets=defaultdict(list)
 for r,g,b,a in getattr(im,'get_flattened_data',im.getdata)():
  if a>=128:buckets[(r//32,g//32,b//32)].append((r,g,b))
 if not buckets:raise ValueError('REFERENCE_HAS_NO_OPAQUE_PIXELS')
 result=[]
 for values in sorted(buckets.values(),key=len,reverse=True)[:6]:
  rgb=[round(sum(v[k] for v in values)/len(values)) for k in range(3)]
  result.append('#'+''.join(f'{v:02x}' for v in rgb))
 return result

def prepare(root):
 try:
  for n,d in read(root/'visual-input-manifest.json').items():
   if hashlib.sha256((root/n).read_bytes()).hexdigest()!=d:raise ValueError('REFERENCE_INPUT_CHANGED')
  request=read(root/'request.json');receipts=read(root/'open-assets.json')
  references={}
  for ident,meta in receipts.items():
   with Image.open(root/meta['file']) as im:
    alpha=im.convert('RGBA').getchannel('A').getextrema()
    references[ident]={**meta,'palette':palette(root/meta['file']),'pixel_evidence':{'size':list(im.size),'alpha_min':alpha[0],'alpha_max':alpha[1],'fully_opaque':alpha[0]==255}}
  request['reference_appearance']=references
  request['spatial_visual_planning']=True
  save(root/'request.json',request);manifest=read(root/'rules-manifest.json');manifest['request_sha256']=hashlib.sha256((root/'request.json').read_bytes()).hexdigest();save(root/'rules-manifest.json',manifest)
  save(root/'job.json',{**read(root/'job.json'),'state':'generating','message':'参考图配色已绑定资产，正在建模并规划实际初始投影布局。'})
  from .semantic_spatial import run
  run(root)
 except Exception as e:save(root/'job.json',{**read(root/'job.json'),'state':'failed','failure_code':str(e)[:160],'message':'三维参考图准备失败，记录已保留。'})

def apply_appearance(scene,request):
 refs=request.get('reference_appearance',{})
 if not refs:return scene
 value=scene.model_dump();bindings=[]
 for a in value['assets']:
  if a['id'] not in refs:raise ValueError('REFERENCE_ASSET_MISSING')
  indices=a.get('reference_colors',{});parts={p['name']:p for p in a['recipe']['parts']}
  if not indices or not set(indices)<=set(parts):raise ValueError('REFERENCE_PART_BINDING_REQUIRED')
  for name,index in indices.items():
   if not 0<=index<len(refs[a['id']]['palette']):raise ValueError('REFERENCE_PALETTE_INDEX_INVALID')
   parts[name]['color']=refs[a['id']]['palette'][index]
   bindings.append({'asset_id':a['id'],'part':name,'palette_index':index,'color':parts[name]['color'],'reference_sha256':refs[a['id']]['sha256']})
 from .spatial_delivery import Scene
 return Scene.model_validate(value)

def inspect(folder,name):
 path=folder/name
 result=subprocess.run([str(NODE),str(HERE/'spatial-layout-inspect.mjs'),str(folder.resolve()),str(NODE_MODULES),str(path.resolve())],capture_output=True,text=True,encoding='utf-8',timeout=90)
 (folder/(name+'.log')).write_text(result.stdout+'\n'+result.stderr,encoding='utf-8')
 if result.returncode:raise ValueError('SPATIAL_LAYOUT_INSPECTION_FAILED')
 return read(path)

def solve_layout(scene,measured,plan):
 import kiwisolver as k
 rows={o.id:o for o in scene.objects};order=plan.get('order');positions=plan.get('positions',{})
 if not isinstance(order,list) or len(order)!=len(rows) or set(order)!=set(rows) or set(positions)!=set(rows):raise ValueError('SPATIAL_LAYOUT_IDS_CHANGED')
 right=measured['right'];solver=k.Solver();variables={};intervals={};gap=.2
 for ident,obj in rows.items():
  x=k.Variable(ident+'_x');z=k.Variable(ident+'_z');variables[ident]=(x,z)
  proposed=positions[ident]
  if len(proposed)!=2 or any(not isinstance(v,(int,float)) or not math.isfinite(v) for v in proposed):raise ValueError('SPATIAL_LAYOUT_POSITION_INVALID')
  for var,raw,old in [(x,proposed[0],obj.position[0]),(z,proposed[1],obj.position[2])]:
   solver.addConstraint(var>=-5);solver.addConstraint(var<=5);solver.addConstraint((var==raw)|k.strength.strong);solver.addConstraint((var==old)|k.strength.weak)
  b=measured['objects'][ident]['bounds'];base=measured['objects'][ident]['position']
  projections=[sum(right[j]*p[j] for j in range(3)) for p in [(a,c,d) for a in [b['min'][0],b['max'][0]] for c in [b['min'][1],b['max'][1]] for d in [b['min'][2],b['max'][2]]]]
  shift=right[0]*(x-base[0])+right[2]*(z-base[2]);intervals[ident]=(min(projections)+shift,max(projections)+shift)
 for left,right_id in zip(order,order[1:]):solver.addConstraint(intervals[left][1]+gap<=intervals[right_id][0])
 solver.updateVariables();value=scene.model_dump()
 for obj in value['objects']:
  x,z=variables[obj['id']];obj['position']=[x.value(),obj['position'][1],z.value()]
 from .spatial_delivery import Scene
 return Scene.model_validate(value)

def refine(scene,folder,request,repackage):
 before=inspect(folder,'layout-measured-before.json')
 for obj in scene.objects:
  asset=next(a for a in scene.assets if a.id==obj.asset)
  for part,index in asset.reference_colors.items():
   expected=request['reference_appearance'][asset.id]['palette'][index].lower()
   if request.get('spatial_appearance_mode')=='texture':
    values=before['textures'][obj.id].get(part,[])
    if not values or any(not v['mapped'] or not v['uv_count'] or not v['width'] or v['channel']!=0 for v in values):raise ValueError('UV_TEXTURE_RUNTIME_READBACK_FAILED')
   elif before['objects'][obj.id]['part_colors'].get(part)!=[expected]:raise ValueError('REFERENCE_MATERIAL_READBACK_FAILED')
 save(folder/'appearance-readback-check.json',{'passed':True,'mode':request.get('spatial_appearance_mode','palette'),'references':{k:v['sha256'] for k,v in request.get('reference_appearance',{}).items()},'scope':'UV texture runtime map/UV readback plus GLB embedded-pixel validation' if request.get('spatial_appearance_mode')=='texture' else 'initial material RGB correspondence, not UV texture or image-shape fidelity'})
 system='LayoutGPT启发的三维结构化空间规划，不声称原论文复现。基于真实GLB世界边界与初始相机右向量，提出初始摆放，优先让交互对象的初始屏幕水平投影分离。仅返回JSON {"order":[全部实例ID从屏幕左到右],"positions":{"实例ID":[世界X,世界Z]}}。不改Y、尺寸、朝向、资产ID和教学规则。世界X/Z在[-5,5]。示例仅表示格式，不借用游戏内容。'
 payload={'rules':request['teaching_rules'],'measured':before,'objects':[o.model_dump() for o in scene.objects],'representation_example':{'order':['object_a','object_b'],'positions':{'object_a':[-2,0],'object_b':[2,0]}}}
 system+=' 若教学规则要求初始接触、包含或堆叠，或分离会改变教学含义，返回{"unsupported":"具体原因"}，不得为避免遮挡而拆开必要关系。这里只规划初始布局，不限制操作后的接触与放置。'
 save(folder/'spatial-layout-input.json',{'system':system,'payload':payload})
 from model_gateway.codex_backend import run_role
 content,meta=run_role(system,[{'role':'user','content':json.dumps(payload,ensure_ascii=False)}],False);save(folder/'spatial-layout-call.json',meta)
 plan=json.loads(re.sub(r'^```(?:json)?\s*|\s*```$','',content.strip()));save(folder/'spatial-layout-raw.json',plan)
 if plan.get('unsupported'):raise ValueError('SPATIAL_INITIAL_RELATION_UNSUPPORTED: '+str(plan['unsupported']))
 solved=solve_layout(scene,before,plan);save(folder/'layout-design-before.json',scene.model_dump());save(folder/'layout-design-after.json',solved.model_dump());repackage(solved)
 after=inspect(folder,'layout-measured-after.json');intervals={}
 for ident,obj in after['objects'].items():
  b=obj['bounds'];r=after['right'];values=[sum(r[j]*p[j] for j in range(3)) for p in [(a,c,d) for a in [b['min'][0],b['max'][0]] for c in [b['min'][1],b['max'][1]] for d in [b['min'][2],b['max'][2]]]];intervals[ident]=[min(values),max(values)]
 if any(intervals[a][1]+.2>intervals[b][0]+1e-5 for a,b in zip(plan['order'],plan['order'][1:])):raise ValueError('SPATIAL_LAYOUT_READBACK_FAILED')
 save(folder/'spatial-layout-check.json',{'passed':True,'solver':'Cassowary/kiwisolver','initial_view_intervals':intervals,'order':plan['order'],'gap_world_units':.2,'scope':'fixed initial orthographic view, fixed shape/scale/yaw; not arbitrary-view occlusion or collision proof'})
 return solved
