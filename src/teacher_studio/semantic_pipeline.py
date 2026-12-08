"""Recoverable GPT-image -> LayoutGPT-inspired plan -> Kiwi assembly -> real-input gate."""
import base64,hashlib,io,json,re,shutil,subprocess,sys,threading,importlib.util,os
from pathlib import Path
from datetime import datetime
from uuid import uuid4
from http.server import SimpleHTTPRequestHandler,ThreadingHTTPServer
from PIL import Image
from .catalog import JOBS,HERE

ASSETS=HERE/'semantic'
from .storage import read,save
def root_for(ident):
 if not isinstance(ident,str) or not re.fullmatch(r'run_[A-Za-z0-9_]+',ident):raise ValueError('任务编号无效')
 root=JOBS/ident
 if not (root/'semantic-contract.json').is_file():raise ValueError('规则生成任务不存在')
 return root
def public(root):
 j=read(root/'job.json');out={k:j.get(k) for k in ['id','state','message','pipeline','request','validation','failure_code']}
 if j.get('pipeline') in ['semantic_open_v2','semantic_spatial_v2']:
  out['contract']={'case':{'title':'三维外观参考任务' if j['pipeline']=='semantic_spatial_v2' else '开放规则游戏素材任务','rule':j['request']}};out['asset_request']=read(root/'asset-request.json') if (root/'asset-request.json').exists() else {}
  out['local_comfy']=read(root/'comfy-worker.json') if (root/'comfy-worker.json').exists() else None
  out['asset_provider']=j.get('asset_provider')
  out['received_assets']=list(read(root/'open-assets.json')) if (root/'open-assets.json').exists() else []
  if j['state']=='review':out['play_url']=f'/jobs/{root.name}/artifacts/'+j.get('game_path','output/draft.html')
  return out
 out['contract']=read(root/'semantic-contract.json');out['asset_request']=read(root/'asset-request.json')
 if j['state']=='review':out['play_url']=f'/jobs/{root.name}/artifacts/output/game.html'
 return out
def jobs():return [public(p) for p in sorted(JOBS.glob('run_*'),reverse=True) if (p/'semantic-contract.json').is_file() or (p/'asset-request.json').is_file() and (p/'job.json').is_file()]
def contract(data):
 kind=data.get('mechanism');age=data.get('age_range','5-6');desc=data.get('asset_description','')
 if kind not in ['sorting','sharing'] or age not in ['3-4','4-5','5-6']:raise ValueError('本流程只支持二维高矮排序和一一对应分配')
 if not isinstance(desc,str) or not 4<=len(desc.strip())<=500:raise ValueError('请用4至500字描述要生成的一件物品')
 direction=data.get('direction','ascending');total=data.get('total',3);labels=data.get('recipients',['小兔','小熊','松鼠'])
 if direction not in ['ascending','descending'] or type(total) is not int or total not in [3,4]:raise ValueError('规则参数无效')
 if not isinstance(labels,list) or len(labels)!=3 or any(not isinstance(x,str) or not 1<=len(x.strip())<=8 for x in labels) or len(set(labels))!=3:raise ValueError('请填写三个不同的收件人名称，每个最多8字')
 ids=list('abcd')[:3 if kind=='sorting' else total];targets=['slot1','slot2','slot3'];order=['a','b','c'] if direction=='ascending' else ['c','b','a']
 rule=('按当前画面可见高度从'+('矮到高' if direction=='ascending' else '高到矮')+'放入三个格子，a最矮、b居中、c最高。可以先放任意一件，放错退回且不计进度，三件都放对才完成。') if kind=='sorting' else f'{len(ids)}件同款物品，给三位伙伴各一份，每位只能收一份，每件只能使用一次，重复投递退回不计进度。三位都收到即完成'+('，多余一件留在桌上。' if len(ids)==4 else '。')
 pairs=[[i,t] for i,t in zip(order,targets)] if kind=='sorting' else [[i,t] for i in ids for t in targets]
 c={'id':'TASK','family':kind,'title':'比高矮，排排队' if kind=='sorting' else '每人一份','rule':rule,'items':[{'id':i,'asset':'parcel'} for i in ids],'source_order':list(reversed(ids)),'height_ascending':['a','b','c'] if kind=='sorting' else [],'target_order':targets,'targets':[{'id':t,'asset':None,'label':str(i+1) if kind=='sorting' else labels[i]} for i,t in enumerate(targets)],'expected_pairs':pairs,'oracle':{'allowed_pairs':pairs,'finish_target_ids':targets,'target_capacity':1,'single_use':True,'reject_delta':0,'expected_success_count':3,'expected_leftover_items':len(ids)-3},'engineering':{'canvas':[960,720],'source_region':[40,420,880,180],'target_region':[40,140,880,230],'gap':24,'padding':12,'min_visible_height':60,'max_visible_height':145,'min_adjacent_visible_difference':18,'target_min_size':[180,200]}}
 return {'case':c,'age_range':age,'asset_description':desc.strip(),'scope':'固定二维机制；收件人以姓名标签表示；18px和alpha8为工程参数，非教学辨识标准。'}
def create(data):
 c=contract(data);root=JOBS/('run_'+datetime.now().strftime('%Y%m%d_%H%M%S')+'_'+uuid4().hex[:8]);root.mkdir(parents=True)
 save(root/'semantic-contract.json',c);save(root/'submission.json',data)
 save(root/'asset-request.json',{'provider':'GPT built-in image generation','status':'awaiting_asset','description':c['asset_description'],'prompt':'生成一件用于学前教育网页小游戏的独立物品：'+c['asset_description']+'。透明背景，仅一件物体，完整轮廓，适量留白，无文字、数字、标签或场景。物品将复用并按可见高度等比缩放。','integration':'Codex内置生图由助手调用后回填，或上传对应PNG；Python服务不能直接调用该内置工具。未回填前不进入布局规划。'})
 save(root/'job.json',{'id':root.name,'state':'awaiting_assets','pipeline':'semantic_visual_v1','owner_pid':os.getpid(),'request':c['case']['rule'],'message':'规则已保存，等待GPT透明PNG素材。'})
 return public(root)
LOCK=threading.Lock()
def attach(data):
 ident=data.get('id','')
 if isinstance(ident,str) and re.fullmatch(r'run_[A-Za-z0-9_]+',ident) and (JOBS/ident/'job.json').is_file() and read(JOBS/ident/'job.json').get('pipeline') in ['semantic_open_v2','semantic_spatial_v2']:
  from .open_visual import attach as open_attach
  return open_attach(data)
 root=root_for(data.get('id'));encoded=data.get('png_base64','');source=data.get('source_note','')
 if not isinstance(encoded,str) or len(encoded)>12_000_000 or not isinstance(source,str) or not 3<=len(source)<=600:raise ValueError('请提供PNG和本次GPT生图来源说明')
 try:
  raw=base64.b64decode(encoded,validate=True);im=Image.open(io.BytesIO(raw))
  if im.format!='PNG' or not 32<=im.width<=4096 or not 32<=im.height<=4096:raise ValueError()
  im=im.convert('RGBA');alpha=im.getchannel('A');bb=alpha.point(lambda a:255 if a>=8 else 0).getbbox()
  if not bb or alpha.getextrema()[0]!=0:raise ValueError()
 except Exception:raise ValueError('需要有效的透明背景PNG，边长32至4096像素')
 with LOCK:
  j=read(root/'job.json')
  if j['state']!='awaiting_assets':raise ValueError('该任务已收到素材，不能覆盖；请新建任务')
  out=root/'output';(out/'assets').mkdir(parents=True);(out/'assets/parcel.png').write_bytes(raw)
  W,H=im.size;asset={'file':'assets/parcel.png','size':[W,H],'alpha8_bbox':list(bb),'full_aspect':W/H,'sha256':hashlib.sha256(raw).hexdigest(),'source_note':source,'source_verification':'用户或助手提供的生图说明，不自动认证模型快照'}
  save(out/'assets.json',{'parcel':asset});save(root/'asset-receipt.json',asset)
  save(root/'semantic-input-manifest.json',{n:hashlib.sha256((root/n).read_bytes()).hexdigest() for n in ['semantic-contract.json','asset-request.json','asset-receipt.json','output/assets.json','output/assets/parcel.png']})
  save(root/'job.json',{**j,'owner_pid':os.getpid(),'state':'planning','message':'素材已测量，正在生成视觉与操作规划。'})
  threading.Thread(target=process,args=(root,),daemon=True).start()
 return public(root)
def process(root,planner=None):
 """Planner injection is for tests only, not exposed through HTTP."""
 j=read(root/'job.json');out=root/'output';c=read(root/'semantic-contract.json')['case']
 def update(state,message,**extra):j.update(state=state,message=message,**extra);save(root/'job.json',j)
 try:
  if any(hashlib.sha256((root/n).read_bytes()).hexdigest()!=h for n,h in read(root/'semantic-input-manifest.json').items()):raise ValueError('冻结的规则或素材被改变')
  from model_gateway.codex_backend import run_role
  assets=read(out/'assets.json');role='semantic_visual_planner'
  system='你是LayoutGPT式CSS视觉规划者。本实现借用结构化坐标规划，不声称复现原论文检索。根据完整规则及实际PNG alpha几何输出JSON。x/y/w/h是整张PNG矩形，实际可见边界使用alpha8包围盒。保持整图宽高比。源物体按source_order放在source_region，底部对齐、间距24，可见高60至145；排序按height_ascending相邻高差至少18。目标在target_region内按target_order排开，最小180x200，间距24，容纳所有物体并留12边距。仅输出{"id":"TASK","items":[{"id":"a","x":0,"y":0,"w":0,"h":0}],"targets":[同样x/y/w/h字段],"mechanics":{"allowed_pairs":[[物体ID,目标ID]],"target_capacity":1,"single_use":true,"reject_changes_count":false,"completion":{"mode":"all_targets","count":3},"completion_feedback_when":"condition"}}；列全所有物体和目标及合法组合，不故意留错。'
  from .semantic_planning import prompt_payload,normalize
  system,payload=prompt_payload(c,assets)
  save(out/'planner-input.json',{'system':system,'payload':payload})
  if planner:
   plan=planner(payload)
  else:
   content,metadata=run_role(system,[{'role':'user','content':json.dumps(payload,ensure_ascii=False)}],False)
   save(out/'planner-call.json',{'provider':'codex_cli','role':role,**metadata})
   (out/'planner-response.txt').write_text(content,encoding='utf-8')
   plan=json.loads(re.sub(r'^```(?:json)?\s*|\s*```$','',content.strip()))
  save(out/'raw-plan.json',plan)
  if not planner:plan=normalize(plan)
  save(out/'normalized-plan.json',plan);save(out/'cases.json',[c]);update('solving','正在保持可见属性并装配操作和反馈。')
  spec=importlib.util.spec_from_file_location('semantic_assembly',ASSETS/'assembly.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m);m.syntax(c,plan)
  solved,info=m.solve(c,plan,assets,True);solved['mechanics'],info['translation']=m.compile_mechanics(c)
  save(out/'assembly.json',{'planner':'LayoutGPT-inspired structured coordinates; not full reproduction','solver':'Cassowary / kiwisolver','raw_plan':plan,'solved_plan':solved,'trace':info,'limitations':'Only linear geometry constraints solved; ownership and feedback compiled separately.'})
  template=(ASSETS/'runtime.html').read_text(encoding='utf-8')
  for arm,p in [('P0',plan),('P3',solved)]:
   data={'case':{k:v for k,v in c.items() if k not in ['oracle','expected_pairs']},'assets':assets,'arm':arm,'config':p,'blocked':None}
   (out/f'TASK-{arm}.html').write_text(template.replace('__DATA__',json.dumps(data,ensure_ascii=False).replace('</','<\\/')),encoding='utf-8')
  save(out/'builds.json',[{'case_id':'TASK','arm':'P3','file':'TASK-P3.html','blocked':False}]);update('checking','正在实际操作，核对画面、拒绝动作与完成反馈。')
  class Handler(SimpleHTTPRequestHandler):
   def __init__(self,*a,**kw):super().__init__(*a,directory=str(out),**kw)
   def log_message(self,*a):pass
  server=ThreadingHTTPServer(('127.0.0.1',0),Handler);threading.Thread(target=server.serve_forever,daemon=True).start()
  env={**os.environ,'SEMANTIC_TEST_URL':f'http://127.0.0.1:{server.server_port}'}
  try:
   result=subprocess.run([shutil.which('node') or 'node',str(ASSETS/'verify.cjs')],env=env,cwd=out,capture_output=True,timeout=180,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
  finally:server.shutdown();server.server_close()
  if result.returncode or not(out/'browser-summary.json').exists():raise RuntimeError('实际操作检查未完成，已保留生成与装配记录')
  checks=read(out/'browser-summary.json');save(out/'checks.json',checks)
  if checks['passed_runs']!=1 or checks['ui_failures'] or checks['page_errors']:raise RuntimeError('实际视觉或操作检查未通过，不能作为合格草稿交付')
  shutil.copyfile(out/'TASK-P3.html',out/'game.html')
  (out/'index.html').write_text('<!doctype html><meta charset="utf-8"><title>规则装配记录</title><h1>操作核对通过，待教师核看</h1><p>GPT素材回填、LayoutGPT式规划、Cassowary线性装配及规则操作/反馈绑定均已完成。本版是固定二维机制，不能代表儿童学习效果。</p><p><a href="game.html">继续试玩</a></p>',encoding='utf-8')
  update('review','素材、规划与约束装配完成；操作核对通过，待教师核看。',game_path='output/game.html',validation=checks)
 except Exception as e:
  save(out/'pipeline-failure.json',{'type':type(e).__name__,'detail':str(e)[:1200]});update('failed','本次素材规划或装配检查未完成，记录已保留。',failure_code=type(e).__name__)
