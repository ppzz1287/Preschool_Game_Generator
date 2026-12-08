from pathlib import Path
import argparse,json,subprocess,html,re,hashlib
from typing import Literal
from uuid import uuid4
from pydantic import BaseModel,ConfigDict,Field,ValidationError,model_validator
from langgraph.graph import StateGraph,START,END
from model_gateway.flow import ModelClient,SYSTEMS,Review,ReviewIssue,save
from model_gateway.curriculum import ROOT,load_pack,AGES,DOMAINS
from game_engine.design_options import DesignExploration, EXPLORATION_RULE

SYSTEMS.update({
 'open_educator':'你是学前教学设计角色。按用户年龄、教师自然语言需求与候选课程原文设计活动。场景、角色和机制自由，不套小熊分类或木板排序。不把原型参数当国家标准，不宣称候选已审校；只覆盖明确子目标，不要求整条覆盖。以情境认知、学习机制与游戏机制映射(LM-GM)、内在整合为设计原则，具体说明儿童行为如何服务学习目标。仅在需求无法理解、存在实质冲突或不可实现的关键条件时提出澄清。数量、轮数、配色、布局、动画或照片选择、具体路线、默认教师提示属于可逆设计选择，请自主选择适合年龄的方案并写入design_assumptions，不作为澄清问题。既然已给年龄，不能再问年龄；通常clarification_questions应为空。不要偷换核心需求。仅返回协议JSON。',
 'open_designer':'你是游戏设计角色。按教师原始需求和教学方案设计场景、角色、机制、规则与成功条件，机制不限分类排序，可以路线导航、故事因果、照料选择、数量操作、节奏或其他儿童可理解的交互。不要用换皮配对代替用户请求。采用原创SVG/CSS图形，角色不限动物，场景不限房间。不要自行增加教师未要求的多关卡，先设计一个最小但完整的任务。给出完整能通关的正向操作和一次错误操作，选择器必须唯一；多按钮用具体ID或CSS :first-of-type。幼儿主要点选/触控，键盘为补充。只返回JSON。',
 'open_implementer':'你是游戏实现角色。生成完整可离线运行的HTML/CSS/JavaScript游戏，玩法和画面服务本次设计，不复制固定模板。原创内联SVG/CSS场景与人物，不使用外部URL、库、网络、存储、父窗口、权限或外部资源。不输出iframe。必须有#start和#restart按钮，初始intro未完成；#start进入playing；完成目标才进入complete。#restart恢复最初游戏。暴露只读window.gameProbe.snapshot()返回{phase,completed,progress,events,busy}；busy在转场和阻止输入的动画期间为true，转场结束为false，必须真实对应输入锁定状态；progress为数值已正确完成的目标数，events为实际操作事件数组。这些接口用于验收，不能靠任意点击或无条件完成来伪造。实现设计中的稳定选择器及正负路径。触控点击可完成，拖放有点击替代，文字成人可读。源码尽量小于22000字符，保持完整。直接返回以<!doctype html>开始的完整HTML，不包装成JSON，不用Markdown。',
 'open_reviewer':'你是独立设计与试玩评审角色。对照教师原始需求、教学方案、游戏设计和实际浏览器报告检查：需求是否被偷换、机制是否服务教学、年龄支持、角色场景是否符合需求、实际状态与画面操作。不能只因测试通过就认可教学内容。不能批准正式发布，不代替教师。只报告已存在的具体问题，给出字段路径和验收条件；不要要求一个活动覆盖全部课程目标。输出Review协议JSON。'
})
SYSTEMS['open_repairer']='你是局部修复角色。依据原始需求、教学方案、设计、现有HTML和真实浏览器错误，做最小修改。严禁无条件完成、取消目标、减少要求的任务、通过作弊选择器绕过规则。优先解决可复现错误；测试路径错误时可修改positive_path/mistake_path以符合真实规则，但不能改变玩法、角色或成功条件。html_edits每项old必须在现有源码中唯一匹配，new为替换文本，不返回完整HTML。design_patch仅允许positive_path、mistake_path。测试脚本不能修改。只返回严格JSON {"html_edits":[{"old":"源码片段","new":"替换片段"}],"design_patch":{},"explanation":"修复说明"}。'
SYSTEMS['open_tester']='你是独立操作测试规划角色。阅读真实HTML中的规则、事件、方向坐标和完成条件，对照原始需求，输出能实际完成游戏的操作路径和不会错误完成的负向路径。不要照搬设计阶段路径，它可能和代码不一致。必须算清方向向量、转场和所有关卡，观察完成逻辑。不能修改代码或减少目标，不能调用probe写状态、不能点作弊按钮。随机数量必须从可见对象点数(click_count)，不能读取data-correct正确答案标记。开放创作游戏负向路径可以只进行未完成的操作，不把有效探索当错误。所有click选择器唯一且可操作，不点击禁用或pointer-events:none对象。仅返回JSON {"positive_path":[Action],"mistake_path":[Action],"reason":"分析依据"}。'

SYSTEMS['open_implementer']+=' 公共运行底座会在游戏脚本之前安装gameRuntime，自动在重开点击时取消旧setTimeout/setInterval；重置函数也可调用gameRuntime.reset()。仅使用函数回调计时器；重开必须恢复全部变量、DOM和busy状态，不能仅隐藏界面。busy应覆盖整个异步流程至phase和视觉稳定。可点击SVG需有真实可命中的绘制区域。'
SYSTEMS['open_tester']+=' 每个mistake_path动作必须填写expect_progress（unchanged/increase/nondecreasing）、expect_completed=false、requirement（对应原需求或明确接口要求）。正确铺垫动作可以增加进度，错误/重复动作应单独检查不加进度；至少包含一次unchanged检查。不得把实际错误合理化为预期。'
SYSTEMS['open_tester']+=' 框架已经点击#start，正负路径都从playing开始，禁止在路径开头再次点击#start，正向路径不能包含开始或重开按钮。合法铺垫若原需求未规定进度量化，不要假设每次必然加分，可用nondecreasing；错误或重复动作仍必须unchanged。'

def validated_client(client,schema,record):
 def invoke(role,payload):
  current=payload
  for attempt in range(2):
   result=client(role,current)
   try:
    schema.model_validate(result)
    return result
   except ValidationError as error:
    save(record.with_name(record.name+f'-rejected-{attempt}.json'),{'output':result,'errors':error.errors(include_url=False,include_context=False)})
    if attempt:raise ValueError('ROLE_PROTOCOL_REJECTED') from error
    current={**payload,'previous_invalid_output':result,'validation_errors':error.errors(include_url=False,include_context=False),'correction_rule':'仅纠正输出协议；保留原始需求、活动、规则、对象与完整测试路径，不得为通过格式检查删减任务或放宽标准。'}
 return invoke

def plan_tests(client,run,request,design,code):
 result=validated_client(client,TestPlan,run/'test-plan-validation')('open_tester',{'request':request,'design':design,'html':code,'output_schema':TestPlan.model_json_schema(),'protocol':'正负路径各最多50步。#start由框架先点击。每个负向路径动作都要依据原需求注明预期；正确铺垫允许增加进度，错误或重复动作检查unchanged，不能对整条混合路径要求进度不变。每步expect_completed=false；至少一个unchanged。使用实际可见控件或SVG绘制子图形。正向路径覆盖全部任务，不得降低完成条件。随机计数使用可见对象的click_count，不读答案标签；target必须含字面{count}。不要把重开放进正向通关路径。'})
 save(run/'test-plan.json',TestPlan.model_validate(result).model_dump())

def repair_once(client,run,state,node,modules,index):
 payload={'request':state['request'],'plan':state['plan'],'design':state['design'],'html':state['html'],'browser_report':state['browser'],'previous_review':state.get('review'),'contract':'runtime探针必须含busy布尔，异步转场期间true结束false。#restart所有状态可见可用，恢复intro。随机数路径click_count必须selector真实可见对象、target包含{count}；click_wrong_count按实际数目选不同数字。普通click选择器必须唯一。正向路径要覆盖所有必须任务，不得减少成功条件。补丁按顺序执行，避免重叠或先前修改使后续old失效；old逐字从本次HTML复制，不猜测代码。'}
 for attempt in range(2):
  output=client('open_repairer',payload)
  try:
   code=apply_html_edits(state['html'],output)
   break
  except ValueError as error:
   save(run/f'rejected-patch-{index}-{attempt}.json',{'output':output,'reason':str(error)})
   if attempt:raise
   payload['patch_rejection']={'reason':str(error),'instruction':'上次补丁未写入。仍以给定原HTML为准，只修复真实存在的片段，不重复或重叠修改。'}
 before=hashlib.sha256(state['html'].encode()).hexdigest()
 if not set(output['design_patch'])<= {'positive_path','mistake_path'}:raise ValueError('PATCH_CHANGES_DESIGN_GOAL')
 design=Design.model_validate({**state['design'],**output['design_patch']}).model_dump()
 normalized,wrapper=wrap_game(code,design['title'])
 archive=run/f'patch-before-{index}';archive.mkdir(exist_ok=True)
 for n in ['game.html','draft.html','design.json','browser-report.json']:
  if (run/n).exists():(archive/n).write_bytes((run/n).read_bytes())
 (run/'game.html').write_text(normalized,encoding='utf-8');(run/'draft.html').write_text(wrapper,encoding='utf-8');save(run/'design.json',design)
 save(run/f'patch-{index}.json',{**output,'before_sha256':before,'after_sha256':hashlib.sha256(code.encode()).hexdigest()})
 plan_tests(client,run,state['request'],design,code)
 subprocess.run([node,str(ROOT/'browser_checks/open-generated.mjs'),str(run),modules],capture_output=True,text=True,encoding='utf-8',timeout=100)
 return {**state,'html':code,'design':design,'browser':json.loads((run/'browser-report.json').read_text(encoding='utf-8'))}

def apply_html_edits(original,output):
 if not isinstance(output,dict) or 'html_edits' not in output or not set(output)<= {'html_edits','design_patch','explanation'}:raise ValueError('PATCH_OUTPUT_INVALID')
 output.setdefault('design_patch',{})
 output.setdefault('explanation','Model omitted explanation; source edits retained for inspection.')
 code=original
 for edit in output['html_edits']:
  if not isinstance(edit,dict) or set(edit)!= {'old','new'} or not edit['old'] or code.count(edit['old'])!=1:raise ValueError('PATCH_ANCHOR_NOT_UNIQUE')
  code=code.replace(edit['old'],edit['new'],1)
 return code

class Plan(BaseModel):
 model_config=ConfigDict(extra='forbid')
 title:str
 domain:Literal['health','language','society','science','art']
 curriculum_refs:list[str]=Field(min_length=1,max_length=3)
 curriculum_scope:str
 learning_activity:str
 age_support:str
 theory_mapping:str
 teacher_support:str
 real_world_extension:str
 requirements_covered:list[str]
 design_assumptions:list[str]
 clarification_questions:list[str]

class Action(BaseModel):
 model_config=ConfigDict(extra='forbid')
 action:Literal['click','drag','key','click_count','click_wrong_count']
 selector:str
 target:str|None=None
 key:str|None=None
 expect_progress:Literal['unchanged','increase','nondecreasing']|None=None
 expect_completed:bool|None=None
 requirement:str|None=None

class TestPlan(BaseModel):
 model_config=ConfigDict(extra='forbid')
 positive_path:list[Action]=Field(min_length=1,max_length=50)
 mistake_path:list[Action]=Field(min_length=1,max_length=50)
 reason:str=Field(min_length=1)
 @model_validator(mode='after')
 def explicit_expectations(self):
  if any(a.selector in ('#start','#restart','#restart2','#again','#overlayRestart') for a in self.positive_path):
   raise ValueError('Positive path starts after framework start and must not include start/restart controls')
  if self.mistake_path[0].selector=='#start':
   raise ValueError('Negative path already starts in playing; do not click start twice')
  for action in self.mistake_path:
   if action.expect_progress is None or action.expect_completed is not False or not (action.requirement or '').strip():
    raise ValueError('Each negative-path step needs progress expectation, completed=false and requirement source')
  if not any(a.expect_progress=='unchanged' for a in self.mistake_path):
   raise ValueError('Include an explicit invalid/repeated action with unchanged progress')
  return self

class Design(BaseModel):
 model_config=ConfigDict(extra='forbid')
 title:str
 scene_description:str
 characters:list[str]
 mechanics:list[str]=Field(min_length=1)
 rules:list[str]
 success_condition:str
 learning_actions:list[str]
 positive_path:list[Action]=Field(min_length=1,max_length=50)
 mistake_path:list[Action]=Field(min_length=1,max_length=50)
 limitations:list[str]
 exploration:DesignExploration|None=None

class ExploredDesign(Design):
 exploration:DesignExploration

def prepare_request(request):
 if not isinstance(request,dict):raise ValueError('REQUEST_REQUIRED_OR_TOO_LONG')
 if request.get('age_range') not in AGES:raise ValueError('AGE_REQUIRED')
 if not isinstance(request.get('request'),str) or not 3<=len(request['request'].strip())<=2000:raise ValueError('REQUEST_REQUIRED_OR_TOO_LONG')
 domain=request.get('domain')
 if domain and domain not in DOMAINS:raise ValueError('DOMAIN_INVALID')
 pack=load_pack()
 candidates=[x for x in pack['items'] if x['id'].startswith('ELDG_') and request['age_range'] in x['age_range'] and (not domain or domain in x['domain'])]
 return {'age_range':request['age_range'],'curriculum_candidates':candidates,'age_parameters':pack['age_profiles'][request['age_range']], 'source_status':'UNREVIEWED_CANDIDATE','pack_sha256':hashlib.sha256((ROOT/'curriculum/reference-pack.json').read_bytes()).hexdigest()}

def wrap_game(code,title):
 from html.parser import HTMLParser
 class Check(HTMLParser):
  def handle_starttag(self,tag,attrs):
   if tag in ('iframe','object','embed','base','form'):raise ValueError('EMBED_OR_FORM_NOT_SUPPORTED')
   for k,v in attrs:
    if k in ('src','href','xlink:href','action','srcset') and v and not v.startswith(('#','data:')):raise ValueError('EXTERNAL_RESOURCE_NOT_SUPPORTED')
 start=re.search(r'<!doctype html\b|<html\b',code,re.I)
 end=list(re.finditer(r'</html\s*>',code,re.I))
 if not start or not end:raise ValueError('HTML_TRUNCATED_OR_INCOMPLETE')
 code=code[start.start():end[-1].end()]
 code=re.sub(r'<script id="edu-game-runtime"[^>]*>.*?</script>','',code,flags=re.S)
 Check().feed(code)
 if len(code)>100000 or not re.search(r'<head\b',code,re.I) or not re.search(r'<script\b',code,re.I):raise ValueError('HTML_CONTRACT_INVALID')
 csp="default-src 'none'; script-src 'unsafe-inline'; style-src 'unsafe-inline'; img-src data: blob:; connect-src 'none'; object-src 'none'; base-uri 'none'; form-action 'none'"
 runtime=(ROOT/'game_engine/runtime.js').read_text(encoding='utf-8')
 code=re.sub(r'(<head\b[^>]*>)',lambda m:m[1]+'<meta http-equiv="Content-Security-Policy" content="'+html.escape(csp,quote=True)+'"><script id="edu-game-runtime" data-version="timer-epoch-v1">'+runtime+'</script>',code,count=1,flags=re.I)
 wrapper='<!doctype html><html lang="zh-CN"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>'+html.escape(title)+'</title><style>body{margin:0;background:#f4f1e8;font-family:Microsoft YaHei,sans-serif}header{padding:10px 18px;font-size:14px}iframe{border:0;width:100%;height:calc(100vh - 60px);background:white}</style><header>生成草稿 · 待教师审核 · 游戏在独立沙箱中运行</header><iframe title="'+html.escape(title,quote=True)+'" sandbox="allow-scripts" srcdoc="'+html.escape(code,quote=True)+'"></iframe></html>'
 return code,wrapper

def create_open_flow(client,run,node,modules):
 original_client=client
 design_client=validated_client(original_client,ExploredDesign,run/'design-validation')
 client=lambda role,payload:design_client(role,payload) if role=='open_designer' else original_client(role,payload)
 def prepare(s):
  ctx=prepare_request(s['request']);save(run/'curriculum-context.json',ctx);return {'context':ctx}
 def educate(s):
  schema=Plan.model_json_schema();schema['properties']['curriculum_refs']['items']={'type':'string','enum':[x['id'] for x in s['context']['curriculum_candidates']]}
  p=Plan.model_validate(client('open_educator',{'request':s['request'],'context':s['context'],'previous_plan':s.get('plan'),'previous_review':s.get('review'),'reference_rule':'curriculum_refs必须是候选ID原样字符串，不添加括号、候选状态或解释。状态在其他字段说明。教师指定领域时保持该领域。','output_schema':schema}))
  if p.clarification_questions:
   save(run/'clarification.json',p.model_dump());raise ValueError('CLARIFICATION_REQUIRED')
  refs=[x for x in s['context']['curriculum_candidates'] if x['id'] in p.curriculum_refs]
  if len(refs)!=len(set(p.curriculum_refs)) or any(p.domain not in x['domain'] for x in refs) or (s['request'].get('domain') and s['request']['domain']!=p.domain):raise ValueError('CURRICULUM_DOMAIN_MISMATCH')
  save(run/'learning-plan.json',p.model_dump());return {'plan':p.model_dump()}
 def design(s):
  designer_schema=ExploredDesign.model_json_schema()
  designer_schema['description']=EXPLORATION_RULE
  d=Design.model_validate(client('open_designer',{'request':s['request'],'plan':s['plan'],'previous_review':s.get('review'),'previous_design':s.get('design'),'output_schema':designer_schema,'exploration_rule':EXPLORATION_RULE,'test_contract':'路径不含#start，框架会启动；正向路径应通过实际规则完成，错误路径不能增加progress或完成。不安排依赖语音识别或外部资源的必要操作。选择器必须具体稳定，拖动有点击替代。若随机数量，用click_count动作，selector选择所有当前可见可数对象，target必须含字面量{count}占位的答案按钮选择器如button[data-value="{count}"]，禁止使用data-correct正确答案属性。错误数量操作用click_wrong_count，selector是可数对象，target是所有数字选项的选择器，框架根据可见对象数量选择不同数值。测试按真实画面对象数量点击，不能写固定答案路径。其他随机游戏可采用可复现的序列而不是不可复现的测试。'}))
  save(run/'design.json',d.model_dump());save(run/'design-exploration.json',d.exploration.model_dump());return {'design':d.model_dump()}
 def implement(s):
  payload={'request':s['request'],'plan':s['plan'],'design':s['design'],'browser_report':s.get('browser'),'previous_review':s.get('review'),'previous_html':s.get('html'),'age_parameters':s['context']['age_parameters'],'runtime_contract':'#restart在intro/playing/complete均可见可用；gameProbe.snapshot必须包含busy布尔值，转场或输入锁定时busy=true，解锁后busy=false；点击后回intro且progress归零，不能藏在完成覆盖层。#start初始可见。点击无关背景不得完成。click_count验收按selector找到当前可见对象数，再点target的{count}替换后的按钮。不要提前无条件完成，不要把数值参数当作课程标准。'}
  output=client('open_implementer',payload)
  if not isinstance(output,dict) or set(output)!= {'html'} or not isinstance(output['html'],str):raise ValueError('HTML_OUTPUT_INVALID')
  code,wrapper=wrap_game(output['html'],s['design']['title'])
  (run/'game.html').write_text(code,encoding='utf-8');(run/'draft.html').write_text(wrapper,encoding='utf-8')
  plan_tests(client,run,s['request'],s['design'],code)
  result=subprocess.run([node,str(ROOT/'browser_checks/open-generated.mjs'),str(run),modules],capture_output=True,text=True,encoding='utf-8',timeout=100)
  report=json.loads((run/'browser-report.json').read_text(encoding='utf-8'))
  return {'html':code,'browser':report}
 def review(s):
  r=Review.model_validate(client('open_reviewer',{'request':s['request'],'plan':s['plan'],'design':s['design'],'browser':s['browser'],'html':s['html'],'review_scope':'教师和儿童评价尚未开展是待审草稿的固有边界，不作为已存在代码缺陷。口语表达可由教师线下引导，不要求录音或自动评估。age_parameters数值是原型默认建议，可以根据目标调整并说明，不是强制国家标准。只提出当前具体矛盾或可复现缺陷。','output_schema':Review.model_json_schema()}))
  if s['browser']['status']!='PASS':
   r.verdict='NEEDS_REVISION';r.issues.append(ReviewIssue(target='runtime',message='浏览器验收未通过',acceptance_criterion='正向通关、错误路径、重开及布局检查通过'))
  if r.verdict=='PASS_DRAFT' and r.issues:raise ValueError('REVIEW_CONTRADICTION')
  save(run/'design-review.json',r.model_dump());return {'review':r.model_dump(),'status':'DRAFT_BLOCKED' if r.verdict=='PASS_DRAFT' else 'NEEDS_REVISION'}
 def revise(s):
  original=run/f'attempt-{s.get("revision_count",0)+1}';original.mkdir(exist_ok=True)
  for n in ['learning-plan.json','design.json','game.html','draft.html','browser-report.json','design-review.json']:(original/n).write_bytes((run/n).read_bytes())
  return {'revision_count':s.get('revision_count',0)+1}
 def repair(s):
  result=repair_once(client,run,s,node,modules,s['revision_count']);return {'html':result['html'],'design':result['design'],'browser':result['browser']}
 # Every node returns partial updates; typed state retains previous stages.
 from typing import TypedDict
 class OpenState(TypedDict,total=False):
  request:dict;context:dict;plan:dict;design:dict;html:str;browser:dict;review:dict;status:str;revision_count:int
 graph=StateGraph(OpenState)
 for name,fn in [('prepare',prepare),('educate',educate),('design',design),('implement',implement),('review',review),('revise',revise),('repair',repair)]:graph.add_node(name,fn)
 for a,b in [(START,'prepare'),('prepare','educate'),('educate','design'),('design','implement'),('implement','review'),('revise','repair'),('repair','review')]:graph.add_edge(a,b)
 graph.add_conditional_edges('review',lambda s:'revise' if s['status']=='NEEDS_REVISION' and s.get('revision_count',0)<2 else END)
 return graph.compile()

def execute(request,node,modules,run=None):
 run=run or ROOT/'game_engine/runs'/('open_'+uuid4().hex[:12]);run.mkdir(parents=True,exist_ok=True);save(run/'request.json',request)
 save(run/'status.json',{'status':'RUNNING','formal_release':False})
 try:
  result=create_open_flow(ModelClient(run,call_budget=13,max_tokens=16000,raw_roles=('open_implementer',)),run,node,modules).invoke({'request':request})
  status={'status':result['status'],'formal_release':False,'teacher_review':'PENDING','browser_review':result['browser']['status'],'pipeline':'open_html_v1'}
  save(run/'status.json',status)
 except Exception as error:
  reason=str(error) if isinstance(error,ValueError) and re.fullmatch('[A-Z_]+',str(error)) else 'GENERATION_OR_VALIDATION_FAILED'
  status={'status':'NEEDS_CLARIFICATION' if reason=='CLARIFICATION_REQUIRED' else 'BLOCKED','error_type':type(error).__name__,'reason':reason,'formal_release':False};save(run/'status.json',status)
 return run,status

if __name__=='__main__':
 p=argparse.ArgumentParser();p.add_argument('request_file',type=Path);p.add_argument('--node',required=True);p.add_argument('--modules',required=True);args=p.parse_args()
 run,status=execute(json.loads(args.request_file.read_text(encoding='utf-8')),args.node,args.modules);print(json.dumps({'run':str(run),**status},ensure_ascii=True))
