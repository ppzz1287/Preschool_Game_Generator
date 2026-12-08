"""Measured GPT sprite, CSS region planning, Cassowary geometry and Phaser adapter."""
import base64,hashlib,io,json,re,threading,math
from PIL import Image
from .catalog import JOBS
from .semantic_pipeline import read,save
LOCK=threading.Lock()

def validate_contract(value):
 assets=value.get('assets',[]);objects=value.get('objects',[]);pairs=value.get('allowed_drops',[]);mode=value.get('drag_mode','none')
 if len(assets)>8 or len(objects)>30 or mode not in ['none','targets','free']:raise ValueError('视觉协议数量或模式无效')
 if any(not isinstance(a.get('id'),str) or not re.fullmatch(r'[a-z][a-z0-9_]{0,30}',a['id']) for a in [*assets,*objects]):raise ValueError('素材或实例ID无效')
 if any(o.get('role') not in ['item','target'] or not isinstance(o.get('capacity',1),int) or not 1<=o.get('capacity',1)<=30 for o in objects):raise ValueError('实例角色或容量无效')
 if len({a['id'] for a in assets})!=len(assets) or len({o['id'] for o in objects})!=len(objects):raise ValueError('素材或实例ID重复')
 ids={a['id'] for a in assets};by={o['id']:o for o in objects}
 if any(o['asset_id'] not in ids for o in objects):raise ValueError('实例引用了不存在的素材')
 if mode=='targets':
  sources={o['id'] for o in objects if o['role']=='item'}
  if not sources or not pairs or {p[0] for p in pairs}!=sources:raise ValueError('拖放规则必须覆盖全部来源实例')
  if len({tuple(p) for p in pairs})!=len(pairs):raise ValueError('重复拖放规则')
  if any(s not in by or t not in by or by[s]['role']!='item' or by[t]['role']!='target' for s,t in pairs):raise ValueError('拖放来源或目标引用无效')
 elif pairs:raise ValueError('非目标拖放模式不能包含匹配规则')
 if mode=='free' and not any(o['role']=='item' for o in objects):raise ValueError('自由拖放需要来源实例')
 return value

def attach(data):
 ident=data.get('id')
 if not isinstance(ident,str) or not re.fullmatch(r'run_[A-Za-z0-9_]+',ident):raise ValueError('任务编号无效')
 root=JOBS/ident
 with LOCK:
  job=read(root/'job.json')
  if job.get('pipeline') not in ['semantic_open_v2','semantic_spatial_v2'] or job['state']!='awaiting_assets':raise ValueError('此任务不能回填开放素材')
  request=read(root/'request.json');catalog=request.get('visual_contract',request.get('spatial_contract',{})).get('assets') or [{'id':'object','description':'教学物品'}]
  asset_id=data.get('asset_id',catalog[0]['id'] if len(catalog)==1 else '')
  if asset_id not in {a['id'] for a in catalog}:raise ValueError('请指定清单中的素材ID')
  receipts=read(root/'open-assets.json') if (root/'open-assets.json').exists() else {}
  if asset_id in receipts:raise ValueError('此素材已收到，不能覆盖')
  note=data.get('source_note','');encoded=data.get('png_base64','')
  if not isinstance(note,str) or not 3<=len(note)<=600 or not isinstance(encoded,str) or len(encoded)>12000000:raise ValueError('请提供素材及来源说明')
  try:
   raw=base64.b64decode(encoded,validate=True);im=Image.open(io.BytesIO(raw))
   if im.format!='PNG' or not 32<=im.width<=4096 or not 32<=im.height<=4096:raise ValueError()
   im=im.convert('RGBA');a=im.getchannel('A');bb=a.point(lambda v:255 if v>=8 else 0).getbbox()
   texture=job['pipeline']=='semantic_spatial_v2' and request.get('spatial_appearance_mode')=='texture'
   if not bb or (a.getextrema()[0]!=255 if texture else a.getextrema()[0]!=0):raise ValueError()
  except Exception:raise ValueError('需要有效PNG，边长32至4096像素；UV纹理必须不透明，其余素材必须有透明背景')
  asset={'size':list(im.size),'alpha8_bbox':list(bb),'sha256':hashlib.sha256(raw).hexdigest(),'source_note':note,'source_verification':'declared, exact model snapshot not authenticated'}
  path='object.png' if len(catalog)==1 else 'assets/'+asset_id+'.png'
  (root/path).parent.mkdir(parents=True,exist_ok=True);(root/path).write_bytes(raw)
  asset['file']=path;receipts[asset_id]=asset;save(root/'open-assets.json',receipts)
  if len(receipts)<len(catalog):
   save(root/'job.json',{**job,'message':f'已收到{len(receipts)}/{len(catalog)}种素材，等待其余透明PNG。'})
   from .semantic_pipeline import public
   return public(root)
  save(root/'open-asset.json',next(iter(receipts.values())))
  files=['request.json','open-assets.json',*[a['file'] for a in receipts.values()]]
  save(root/'visual-input-manifest.json',{n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in files})
  save(root/'job.json',{**job,'owner_pid':__import__('os').getpid(),'state':'planning','message':'素材已接收，正在规划和求解开放游戏布局。'})
  target=prepare
  if job['pipeline']=='semantic_spatial_v2':
   from .spatial_visual import prepare as spatial_prepare
   target=spatial_prepare
  threading.Thread(target=target,args=(root,),daemon=True).start()
 from .semantic_pipeline import public
 return public(root)

def solve(plan):
 import kiwisolver as k
 names=['objects','choices','feedback'];rows=plan.get('regions',[])
 if len(rows)!=3 or {r['id'] for r in rows}!=set(names):raise ValueError('必须规划objects/choices/feedback三个区域')
 solver=k.Solver();vars={};raw={r['id']:r for r in rows};axis=plan.get('axis','vertical');order=plan.get('order',['objects','choices'])
 if len(order)!=2 or set(order)!={'objects','choices'}:raise ValueError('布局角色顺序无效')
 if axis not in ['horizontal','vertical']:raise ValueError('未知布局方向')
 for name in names:
  r=raw[name];v={key:k.Variable(name+'_'+key) for key in ['x','y','w','h']};vars[name]=v
  for key in v:
   if not isinstance(r.get(key),(int,float)) or not math.isfinite(r[key]):raise ValueError('布局坐标必须有限')
   solver.addConstraint((v[key]==r[key])|k.strength.strong)
  for c in [v['x']>=24,v['y']>=60,v['x']+v['w']<=936,v['y']+v['h']<=560,v['w']>=(180 if axis=='horizontal' and name!='feedback' else 500),v['h']>=({'objects':180,'choices':180 if axis=='horizontal' else 85,'feedback':45}[name])]:solver.addConstraint(c)
 if axis=='horizontal':
  solver.addConstraint(vars[order[0]]['x']+vars[order[0]]['w']+20<=vars[order[1]]['x'])
  for name in ['objects','choices']:solver.addConstraint(vars[name]['y']+vars[name]['h']+20<=vars['feedback']['y'])
 else:
  sequence=[*order,'feedback']
  for a,b in zip(sequence,sequence[1:]):solver.addConstraint(vars[a]['y']+vars[a]['h']+20<=vars[b]['y'])
 solver.updateVariables()
 return {name:{key:var.value() for key,var in v.items()} for name,v in vars.items()}

def prepare(root,planner=None):
 try:
  for n,d in read(root/'visual-input-manifest.json').items():
   if hashlib.sha256((root/n).read_bytes()).hexdigest()!=d:raise ValueError('VISUAL_INPUT_CHANGED')
  request=read(root/'request.json');asset=read(root/'open-asset.json');assets=read(root/'open-assets.json') if (root/'open-assets.json').exists() else {'object':asset}
  system='LayoutGPT启发的CSS式区域规划，不声称原论文完整复现。画布960x580。按教学规则与真实素材alpha几何，提出从上到下objects物体区、choices选项区、feedback反馈区，互不重叠，20间隔。输出JSON {"layout_css":"region_objects {left:24px;top:70px;width:912px;height:220px;} region_choices {...} region_feedback {...}"}。CSS单位为实际像素。对象区至少180高，选项85，反馈45；边界x24..936,y60..560。示例仅为表示示范，按规则规划。不要更改教学规则。'
  visual_text='。'.join(r['visual'] for r in request['teaching_rules'])
  horizontal=request.get('visual_contract',{}).get('drag_mode')=='targets' and '左侧' in visual_text and '右侧' in visual_text
  axis='horizontal' if horizontal else 'vertical'
  if horizontal:system='LayoutGPT启发的CSS式区域规划。依据冻结规则，objects来源区在左、choices目标区在右，feedback在两区下方，画布960×580，区域互不重叠并留20间隔，边界x24..936/y60..560。左右两区宽至少180、高至少180；反馈宽至少500、高至少45。输出JSON {"layout_css":"region_objects {left:24px;top:100px;width:300px;height:340px;} region_choices {left:350px;top:100px;width:580px;height:340px;} region_feedback {left:24px;top:480px;width:912px;height:70px;}"}。不能改规则、素材或实例。'
  payload={'rules':request['teaching_rules'],'asset':asset,'all_assets':assets,'visual_contract':request.get('visual_contract',{}),'layout_axis':axis,'representation_example':'region_objects {left:24px;top:70px;width:912px;height:220px;} region_choices {left:24px;top:320px;width:912px;height:100px;} region_feedback {left:24px;top:460px;width:912px;height:70px;}'}
  system='LayoutGPT启发的CSS式区域规划。先区分objects来源实例与choices目标实例，再依据冻结规则确定二者左右或上下关系，不得把两座目标房子之间的左右误解成来源与目标之间的左右。输出JSON {"axis":"horizontal或vertical","order":["objects","choices"],"rule_evidence":[{"rule_id":"R1","quote":"该visual中的连续原文","relation":"说明角色间关系"}],"layout_css":"region_objects {left:24px;top:70px;width:912px;height:180px;} region_choices {...} region_feedback {...}"}。order的两个角色按左到右或上到下排列，可以反序。反馈在两区下方。画布960×580，区域边界x24..936/y60..560，间隔20。horizontal两区宽至少180、高至少180；vertical两区宽至少500，objects至少180高、choices至少85高；feedback宽至少500、高至少45。如果规则没有指定角色间位置，优先给儿童清晰的布置并说明是系统默认。保留全部教学规则、素材ID和实例ID。'
  payload['layout_axis']='由角色关系证据决定；忽略前面仅为格式示例的坐标'
  save(root/'open-planner-input.json',{'system':system,'payload':payload})
  if planner:plan=planner(payload)
  else:
   from model_gateway.codex_backend import run_role
   content,metadata=run_role(system,[{'role':'user','content':json.dumps(payload,ensure_ascii=False)}],False)
   save(root/'open-planner-call.json',metadata);plan=json.loads(re.sub(r'^```(?:json)?\s*|\s*```$','',content.strip()))
  save(root/'open-raw-plan.json',plan);regions=[]
  for name,body in re.findall(r'region_(objects|choices|feedback)\s*\{([^}]+)\}',plan['layout_css']):
   p=dict(re.findall(r'(left|top|width|height)\s*:\s*(-?[\d.]+)px',body))
   regions.append({'id':name,**{k:float(p[t]) for k,t in [('x','left'),('y','top'),('w','width'),('h','height')]}})
  axis=plan.get('axis','vertical');order=plan.get('order',['objects','choices']);evidence=plan.get('rule_evidence',[]);by_rule={r['id']:r for r in request['teaching_rules']}
  for e in evidence:
   if e.get('rule_id') not in by_rule or not e.get('quote') or e['quote'] not in by_rule[e['rule_id']]['visual']:raise ValueError('LAYOUT_RULE_EVIDENCE_INVALID')
  solved=solve({'regions':regions,'axis':axis,'order':order});save(root/'layout-rule-binding.json',{'axis':axis,'order':order,'evidence':evidence,'scope':'model interpretation with literal rule reference validation; solver enforces the compiled relation, visual audit checks semantic correspondence'});spec={'asset':asset,'regions':solved,'data_uri':'data:image/png;base64,'+base64.b64encode((root/asset.get('file','object.png')).read_bytes()).decode(),'scope':'multi-sprite geometry; frozen drag policy; Cassowary regions; analytic runtime containment'}
  spec['assets']={ident:{**a,'data_uri':'data:image/png;base64,'+base64.b64encode((root/a['file']).read_bytes()).decode()} for ident,a in assets.items()}
  spec['contract']=request.get('visual_contract',{})
  if spec['contract'].get('drag_mode')=='free':spec['free_bounds']=dict(solved['objects'])
  slots={};definitions=spec['contract'].get('objects',[])
  for d in definitions:
   peers=[o for o in definitions if o['role']==d['role']];i=peers.index(d);n=len(peers);region='choices' if d['role']=='target' else 'objects';r=solved[region]
   cols=n if region=='choices' else min(n,math.ceil(math.sqrt(n*r['w']/r['h'])));rows=math.ceil(n/cols)
   x=r['x']+(i%cols+.5)*r['w']/cols;y=r['y']+(i//cols+.5)*r['h']/rows
   slots[d['id']]={'x':x,'y':y,'w':r['w']/cols,'h':r['h']/rows,'normalized_center':{'x':x/960,'y':y/580}}
  spec['initial_instance_slots']=slots
  save(root/'open-assembly.json',{'raw_regions':regions,'solved_regions':solved,'solver':'Cassowary/kiwisolver','planner':'LayoutGPT-inspired CSS regions, not full reproduction'})
  request['visual_spec']=spec;save(root/'request.json',request)
  manifest=read(root/'rules-manifest.json');manifest['request_sha256']=hashlib.sha256((root/'request.json').read_bytes()).hexdigest();save(root/'rules-manifest.json',manifest)
  save(root/'job.json',{**read(root/'job.json'),'state':'generating','message':'布局已求解，正在使用已接收素材和求解结果生成开放游戏。'})
  from .semantic_open import run
  run(root)
 except Exception as e:save(root/'job.json',{**read(root/'job.json'),'state':'failed','failure_code':str(e)[:120],'message':'模型服务额度暂时受限，任务与已有素材已保留；额度恢复后可按原规则继续。' if str(e)=='CODEX_USAGE_LIMIT' else '开放素材规划或装配未完成，记录已保留。'})

def adapter(spec):
 if spec.get('assets'):
  from .catalog import HERE
  return (HERE/'open_visual_runtime.js').read_text(encoding='utf-8').replace('__SPEC__',json.dumps(spec,ensure_ascii=False))
 return '''const v2Authored=createGame;createGame=function(h){const s=SPEC;h.visual={regions:s.regions,slot(name,i,n){if(!Number.isInteger(n)||n<1||n>30||i<0||i>=n)throw Error('V2_SLOT_COUNT');const r=s.regions[name],cols=Math.ceil(Math.sqrt(n*r.w/r.h)),rows=Math.ceil(n/cols);return {x:r.x+(i%cols+.5)*r.w/cols,y:r.y+(Math.floor(i/cols)+.5)*r.h/rows,w:r.w/cols,h:r.h/rows};},addItem(scene,id,i,n){const c=this.slot('objects',i,n),a=s.asset,b=a.alpha8_bbox,W=a.size[0],H=a.size[1],scale=Math.min((c.w-16)/(b[2]-b[0]),(c.h-16)/(b[3]-b[1]),80/(b[3]-b[1]));if(scale*(b[3]-b[1])<28)throw Error('V2_VISIBLE_SIZE');const o=scene.add.image(c.x+(W/2-(b[0]+b[2])/2)*scale,c.y+(H/2-(b[1]+b[3])/2)*scale,'__v2_object').setScale(scale);h.target(id,o);h.log('v2_visual_item',JSON.stringify({id,index:i,total:n,x:c.x,y:c.y,visibleW:(b[2]-b[0])*scale,visibleH:(b[3]-b[1])*scale,sha256:a.sha256}));return o;}};const config=v2Authored(h);for(const Scene of (Array.isArray(config.scene)?config.scene:[config.scene])){const p=typeof Scene==='function'?Scene.prototype:Scene,old=p.preload;p.preload=function(...args){this.load.image('__v2_object',s.data_uri);if(old)old.apply(this,args);};}return config;};'''.replace('SPEC',json.dumps(spec,ensure_ascii=False))

def check_trace(report,spec):
 records={}
 for step in report.get('action_trace',[]):
  for side in ['before','after']:
   for event in (step.get(side) or {}).get('events',[]):
    if event.get('type')=='v2_visual_item':
     value=event.get('detail');value=json.loads(value) if isinstance(value,str) else value
     records[json.dumps(value,sort_keys=True)]=value
 if not records:raise ValueError('GPT_ASSET_RUNTIME_USE_UNVERIFIED')
 r=spec['regions']['objects']
 for v in records.values():
  r=spec['regions'].get(v.get('region','objects'),r)
  asset=spec.get('assets',{}).get(v.get('asset_id'),spec['asset'])
  if v['sha256']!=asset['sha256'] or v['visibleH']<28 or v['x']-v['visibleW']/2<r['x']-.01 or v['x']+v['visibleW']/2>r['x']+r['w']+.01 or v['y']-v['visibleH']/2<r['y']-.01 or v['y']+v['visibleH']/2>r['y']+r['h']+.01:raise ValueError('VISUAL_REGION_VIOLATION')
 for region,total in {(v.get('region','objects'),v['total']) for v in records.values()}:
  if not isinstance(total,int) or not 1<=total<=30 or {v['index'] for v in records.values() if v['total']==total and v.get('region','objects')==region}!=set(range(total)):raise ValueError('INCOMPLETE_VISUAL_ITEM_SET')
 expected={o['id'] for o in spec.get('contract',{}).get('objects',[])}
 if expected and expected!={v['id'] for v in records.values()}:raise ValueError('VISUAL_CONTRACT_OBJECT_SET_MISMATCH')
 return {'passed':True,'records':list(records.values()),'scope':'runtime creation telemetry and alpha geometry, not independent pixel or later movement verification'}

def public_spec(spec):
 return {k:({i:{p:q for p,q in a.items() if p!='data_uri'} for i,a in v.items()} if k=='assets' else v) for k,v in spec.items() if k!='data_uri'}

def check_drag_trace(report,spec):
 contract=spec.get('contract',{});mode=contract.get('drag_mode','none')
 if mode=='none':return {'applicable':False}
 events={};created={}
 for step in report.get('action_trace',[]):
  for side in ['before','after']:
   for event in (step.get(side) or {}).get('events',[]):
    if event.get('type')=='v2_visual_item':
     v=event['detail'];v=json.loads(v) if isinstance(v,str) else v;created[v['id']]=v
    if event.get('type')=='v2_drop':events[json.dumps(event['detail'],sort_keys=True)]=event['detail']
 if not events:raise ValueError('DRAG_EXECUTION_UNVERIFIED')
 by={o['id']:o for o in contract['objects']};allowed={tuple(p) for p in contract.get('allowed_drops',[])}
 for e in events.values():
  before=e['before']['owners'];after=e['after']['owners'];source=e['source'];v=e['visible']
  original=created.get(source)
  if not original or abs(v['w']-original['visibleW'])>.01 or abs(v['h']-original['visibleH'])>.01:raise ValueError('DRAG_VISIBLE_SIZE_CHANGED')
  if e['before']['assigned']!=len(before) or e['after']['assigned']!=len(after):raise ValueError('DRAG_COUNT_INCONSISTENT')
  if source not in by or by[source]['role']!='item':raise ValueError('DRAG_SOURCE_INVALID')
  if not e['accepted']:
   if before!=after or e['changed'] or any(abs(e['position'][k]-e['previous'][k])>.01 for k in ['x','y']):raise ValueError('DRAG_REJECTION_CHANGED_STATE')
  elif mode=='targets':
   target=e['target'];expected={**before,source:target}
   if contract.get('first_assignment_only') and source in before:raise ValueError('REASSIGNMENT_FORBIDDEN_BY_RULE')
   if (source,target) not in allowed or after!=expected or e['changed']!=(before.get(source)!=target):raise ValueError('DRAG_OWNERSHIP_INVALID')
   if sum(t==target for t in after.values())>by[target]['capacity']:raise ValueError('DRAG_CAPACITY_EXCEEDED')
   b=e['target_bounds']
   if v['x']<b['x']+7.99 or v['y']<b['y']+7.99 or v['x']+v['w']>b['x']+b['w']-7.99 or v['y']+v['h']>b['y']+b['h']-7.99:raise ValueError('DROP_VISIBLE_BOUNDS_INVALID')
   if contract.get('drop_placement')=='center':
    slot=e.get('drop_slot');capacity=by[target]['capacity'];cols=math.ceil(math.sqrt(capacity));rows=math.ceil(capacity/cols)
    if not isinstance(slot,int) or not 0<=slot<capacity:raise ValueError('DROP_SLOT_INVALID')
    cx=b['x']+(slot%cols+.5)*b['w']/cols;cy=b['y']+(slot//cols+.5)*b['h']/rows
    if abs(v['x']+v['w']/2-cx)>.01 or abs(v['y']+v['h']/2-cy)>.01:raise ValueError('DROP_SLOT_ALIGNMENT_INVALID')
  else:
   b=spec.get('free_bounds',{'x':24,'y':60,'w':912,'h':500})
   if before!=after or v['x']<b['x']-.01 or v['y']<b['y']-.01 or v['x']+v['w']>b['x']+b['w']+.01 or v['y']+v['h']>b['y']+b['h']+.01:raise ValueError('FREE_DRAG_BOUNDS_INVALID')
 return {'applicable':True,'passed':True,'records':list(events.values()),'scope':'runtime snapshots validated against frozen pairing/capacity; not pixel recognition'}
