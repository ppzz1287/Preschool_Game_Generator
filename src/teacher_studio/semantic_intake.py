"""Open teaching goal -> evidence-backed proposal -> explicit capability gate."""
import json,re,threading
from uuid import uuid4
from pydantic import BaseModel,ConfigDict,Field,ValidationError
from typing import Literal
from .catalog import DATA
from .semantic_pipeline import save,read,contract,create

class Rule(BaseModel):
 model_config=ConfigDict(extra='forbid')
 objective_ids:list[str]=Field(default_factory=list,max_length=8)
 visual:str=Field(min_length=2)
 action:str=Field(min_length=2)
 feedback:str=Field(min_length=2)

class VisualAsset(BaseModel):
 model_config=ConfigDict(extra='forbid')
 id:str=Field(pattern=r'^[a-z][a-z0-9_]{0,30}$')
 description:str=Field(min_length=4,max_length=500)
 teaching_attributes:dict[str,str]=Field(default_factory=dict)

class VisualObject(BaseModel):
 model_config=ConfigDict(extra='forbid')
 id:str=Field(pattern=r'^[a-z][a-z0-9_]{0,30}$')
 asset_id:str
 role:Literal['item','target']
 capacity:int=Field(default=1,ge=1,le=30)

from .session_design import Session, POLICY as SESSION_POLICY, validate_session, bind_sources

class Proposal(BaseModel):
 model_config=ConfigDict(extra='forbid')
 session:Session
 rules:list[Rule]=Field(min_length=1,max_length=8)
 mechanism:Literal['sorting','sharing','unsupported']
 direction:Literal['ascending','descending']='ascending'
 total:Literal[3,4]=3
 recipients:list[str]=Field(min_length=3,max_length=3)
 asset_description:str=Field(min_length=4,max_length=500)
 capability_reason:str=Field(min_length=4)
 unmet_requirements:list[str]
 assets:list[VisualAsset]=Field(default_factory=list,max_length=8)
 objects:list[VisualObject]=Field(default_factory=list,max_length=30)
 drag_mode:Literal['none','targets','free']='none'
 allowed_drops:list[tuple[str,str]]=Field(default_factory=list,max_length=100)

ROLE='semantic_rule_proposer'
def spatial_capability_errors(proposal):
 errors=[]
 for r in proposal.rules:
  if re.search(r'(悬空|穿入|穿透)[^。；]{0,30}(复位|退回|拒绝|回到原位|返回原位)',r.feedback):errors.append('没有独立自由高度/碰撞判别：合法目标显示真实承托预览后释放确认；未命中合法目标复位。')
  if re.search(r'始终可观察|(?:上表面|底面)[^。；]{0,30}始终可见',r.visual):errors.append('不保证任意角度所有表面同时可见，实体存在正常遮挡；只承诺旋转观察和代表性视角核对。')
  if re.search(r'高亮[^。；]{0,8}持续显示|持续[^。；]{0,8}高亮',r.feedback):errors.append('成功高亮固定持续1.5秒后消退，不是永久显示。')
 return errors
PROMPT='''依据教师原需求、教学目标、检索依据和系统补充设计，提出贯穿视觉、操作、反馈的规则。只返回schema JSON。不得把系统假设当教师原话，不得声称已证明教学效果。
当前编译器严格只支持两个二维固定机制：sorting为3件同款物品等比缩放后的可见高矮排序，方向ascending或descending；sharing为3或4件同款物品给恰好三位伙伴各一份，多余一件留下。sharing只检查每人一份，不能教学点数、选择数字、比较多少或加减。sorting不支持长短、颜色或形状分类。不能新增计时、关卡、角色移动、数量问答或三维需求。只要教师必要目标或提出的rules无法被这些机制完整表达，mechanism必须unsupported，并列出unmet_requirements。不得为了匹配模板缩小或更换目标。开放目标仍应提出合理的visual/action/feedback规则，即使暂不能编译。recipients始终填写三个不同的中文姓名；asset_description描述单件透明物品。capability_reason如实说明匹配或缺口。'''
PROMPT+='\n开放视觉分支另外支持最多8种透明PNG素材。assets为完整素材清单，稳定英文id、单件物品description、teaching_attributes记录语义属性（仅声明，未自动识别认证）。objects列当前单场景所需实例及asset_id，role为item或target，目标capacity明确。拖放任务drag_mode=targets，allowed_drops列完整合法(source_id,target_id)，错误匹配拒绝并复位，满容量拒绝，同源重复放置不加进度。仅自由布置时drag_mode=free，不冒充分类判断。无需拖放填none。不要自动增加教师未要求的素材和玩法。高矮排序等固定机制能力仍按前文严格判断，开放拖放支持不等于固定模板已支持。'
PROMPT+='\n若interpretation.dimension=3d，开放分支使用已有Blender/Three.js。assets.description改为三维形体、材质与部位说明，objects仍保持同一ID/asset_id协议。拖放配对照常明确。保留三维观察、旋转视角和空间落位规则，不因二维固定编译器不支持而降维，不把PNG声明为已生成的三维模型。当前三维支持点选、按住、表面移动、翻面、拖放和观察视角，不承诺自由行走或任意物理。'
PROMPT+='\n重要：素材路径以rendering_preference为准。auto时不要自行承诺只能程序绘图或禁止已提供的GPT素材；教师明确的来源限制必须保留并指出不兼容。不要把早期系统设计中的工程假设当成教师要求。仅写教学需要的可见属性、动作与反馈，不无故增加地面、发光、计时、精确文案等要求。三维拖放是拾取预览，命中合法目标后由系统按明确承托面几何放置；约束的是最终接触与不穿入，不承诺拖动中真实碰撞或自由松手位置保持。教师明确要求轨迹碰撞或禁止吸附时如实指出能力缺口。'
PROMPT+='\n二维targets适配器只保证合法目标框内保持当前落点和素材边界、容量与唯一归属，不识别图片内部的门口/手心等语义锚点。教师未要求时，不从旧generated_brief继承门口停放、局部对齐、特定装饰发光或精确文案等额外要求。教师明确要求图片内语义锚点时保留要求并报告缺口，不假装已有语义分割。'
PROMPT+='\n本研究与工作台仅面向电脑网页端，按桌面浏览器和鼠标/必要键盘提出规则。不加入触屏、手机适配或移动端控件尺寸要求。'

PROMPT+='\n当前全局素材策略：仅参数化程序绘制，不使用ComfyUI、图像生成模型、外部图片或上传PNG。二维由Phaser Graphics/Canvas/SVG式矢量形状绘制全部角色、车辆、道路和教学符号；assets描述可复用的程序绘图组件与颜色/形状/视角参数，不是待生图文件。视角在同一场景一致。先区分信号控制的是车辆还是行人，仅行人信号使用站立与行走人形；车辆不得由行人绿灯指挥通行。禁止多灯同时亮。保留教学目标和全部动作，不因没有图片而缩减关卡。'

def proposal_value(client,payload):
 previous=None
 for attempt in range(2):
  try:
   previous=client(ROLE,payload)
   return Proposal.model_validate(previous)
  except (ValidationError,json.JSONDecodeError) as error:
   if attempt:raise
   payload={**payload,'previous_invalid_proposal':previous,'schema_error':str(error)[:2500],'correction':'仅修正输出JSON和schema格式，返回完整方案，保留原需求、全部教学目标、来源和关卡；不要改变正确内容来迎合格式。'}

def propose(data,client_factory=None,retriever=None,interpreter=None,progress=None):
 text=data.get('request');age=data.get('age_range','5-6')
 count=None  # The planner owns level count; no UI default or supplied numeric override.
 source_text=data.get('source_text','')
 if not isinstance(source_text,str) or len(source_text)>4000:raise ValueError('指定资料原文最多4000字。')
 source_text=source_text.strip()
 if source_text and len(source_text)<8:raise ValueError('请提供至少8字的完整资料原文。')
 preference=data.get('rendering_preference','2d_procedural')
 if preference not in ['auto','2d_procedural','3d_procedural']:raise ValueError('素材路径选择无效')
 if not isinstance(text,str) or not 4<=len(text.strip())<=2000 or age not in ('3-4','4-5','5-6'):raise ValueError('请输入4至2000字教学需求，并选择有效年龄。')
 if client_factory is None:
  from model_gateway.flow import ModelClient
  client_factory=ModelClient
 if retriever is None:
  from .knowledge import retrieve
  retriever=retrieve
 if interpreter is None:
  from .intent import interpret
  interpreter=interpret
 from model_gateway.flow import SYSTEMS
 from .knowledge import for_model
 from .focused_context import select
 ident='proposal_'+uuid4().hex;root=DATA/'v2-proposals'/ident;root.mkdir(parents=True)
 request={'request':text.strip(),'age_range':age,'family':'auto','dimension':'3d' if preference.startswith('3d_') else '2d' if preference=='2d_procedural' else 'auto','rendering_preference':preference}
 request['session_requirements']={'level_policy':'auto','min_levels':1,'max_levels':5}
 request['source_text']=source_text
 save(root/'request.json',request)
 def stage(name):
  if progress:progress(name,ident)
 try:
  stage('retrieval')
  evidence=bind_sources({} if source_text else retriever(text.strip(),age),source_text);save(root/'knowledge-evidence.json',evidence)
  request['knowledge_evidence']=select(evidence if source_text else for_model(evidence))
  client=client_factory(root,call_budget=4,max_tokens=6500)
  from model_gateway.flow import SYSTEMS as INTERPRETER_SYSTEMS
  from .intent import ROLE as INTENT_ROLE
  if SESSION_POLICY not in INTERPRETER_SYSTEMS[INTENT_ROLE]:INTERPRETER_SYSTEMS[INTENT_ROLE]+=SESSION_POLICY
  stage('interpretation')
  route=interpreter(client,request);save(root/'interpretation.json',route.model_dump())
  stage('proposal')
  SYSTEMS[ROLE]=PROMPT+SESSION_POLICY
  proposal=proposal_value(client,{'teacher_request':text.strip(),'session_requirements':request['session_requirements'],'age_range':age,'rendering_preference':preference,'runtime_capabilities':{'3d_texture':'本工作台生成的不透明GPT纹理→UV/GLB，不是照片或网络下载','3d_palette':'本工作台GPT外观参考的配色→Blender材质','3d_procedural':'仅Blender程序形体与纯色材质','2d_assets':'本工作台GPT透明素材与约束拖放','drag_semantics':'预览期间不计进度；释放命中合法目标才几何放置并检查最终状态'},'interpretation':route.model_dump(),'knowledge_evidence':request['knowledge_evidence'],'output_schema':Proposal.model_json_schema()})
  if route.dimension=='3d' and spatial_capability_errors(proposal):
   save(root/'capability-rejected-proposal.json',proposal.model_dump())
   from model_gateway.codex_backend import run_role
   correction={'teacher_request':text.strip(),'session_requirements':request['session_requirements'],'age_range':age,'rendering_preference':preference,'previous_proposal':proposal.model_dump(),'capability_errors':spatial_capability_errors(proposal),'correction':'完整重新提出与真实能力一致的规则。最终状态必须底面接触且不穿入；合法目标先显示真实承托预览，松手确认；失败条件只写未命中合法目标，不添加或穿入/悬空即复位等无法独立触发的条件。不保证所有角度所有表面都无遮挡；成功高亮1.5秒消退。只返回完整schema JSON。','output_schema':Proposal.model_json_schema()}
   save(root/'capability-repair-input.json',correction)
   content,metadata=run_role(PROMPT,[{'role':'user','content':json.dumps(correction,ensure_ascii=False)}],False)
   save(root/'capability-repair-call.json',metadata);save(root/'capability-repair-response.json',json.loads(re.sub(r'^```(?:json)?\s*|\s*```$','',content.strip())))
   proposal=Proposal.model_validate(read(root/'capability-repair-response.json'))
   if spatial_capability_errors(proposal):raise ValueError('SPATIAL_PROMISE_OUTSIDE_RUNTIME')
  from .teaching_progression import validate_rule_coverage
  stage('validation')
  teaching_plan=route.teaching_plan.model_dump() if getattr(route,'teaching_plan',None) else None
  from .open_visual import validate_contract
  from .child_role import validate as validate_child_role
  try:
   validate_session(proposal.model_dump().get('session'),teaching_plan,count)
   validate_rule_coverage(teaching_plan,proposal.model_dump()['rules'])
   validate_contract(proposal.model_dump())
   from .teaching_semantics import validate as validate_semantics
   validate_semantics(proposal.model_dump())
   validate_child_role(text.strip(),proposal.model_dump())
  except ValueError as error:
   save(root/'protocol-rejected-proposal.json',{'proposal':proposal.model_dump(),'error':str(error)})
   proposal=proposal_value(client,{'teacher_request':text.strip(),'session_requirements':request['session_requirements'],'age_range':age,'rendering_preference':preference,'interpretation':route.model_dump(),'knowledge_evidence':request['knowledge_evidence'],'previous_invalid_proposal':proposal.model_dump(),'protocol_error':str(error),'correction':'仅修正未确认方案的协议错误，保留全部教学知识点和年龄要求。targets表示统一拖放适配器会管理所有item，不能把灯、角色或点击物品列为未配对item。混合点击与拖放无法用该单一适配器完整表达时使用drag_mode=none、allowed_drops=[]，由开放代码实现原教学动作；不要添加无意义配对或删除教学目标。每条规则仍绑定objective_ids。','output_schema':Proposal.model_json_schema()})
   validate_session(proposal.model_dump().get('session'),teaching_plan,count)
   validate_rule_coverage(teaching_plan,proposal.model_dump()['rules'])
   validate_contract(proposal.model_dump())
   from .teaching_semantics import validate as validate_semantics
   validate_semantics(proposal.model_dump())
   validate_child_role(text.strip(),proposal.model_dump())
  eligible=preference not in ['auto','2d_procedural'] and not (teaching_plan and teaching_plan['requires_open']) and proposal.mechanism!='unsupported' and not proposal.unmet_requirements and route.coverage=='supported' and route.dimension=='2d'
  parameters={'mechanism':proposal.mechanism,'direction':proposal.direction,'total':proposal.total,'recipients':proposal.recipients,'asset_description':proposal.asset_description,'age_range':age}
  compiled=contract(parameters) if eligible else None
  value={'id':ident,'teacher_request':text.strip(),'age_range':age,'learning_goal':route.learning_goal,'assumptions':route.assumptions,'generated_brief':route.generated_brief,'proposal':proposal.model_dump(),'can_compile':eligible,'compiled_contract':compiled,'parameters':parameters,'status':'awaiting_confirmation' if eligible else 'capability_gap','teacher_review':'pending','evidence_status':'retrieved_candidates_not_expert_approved','open_available':route.dimension=='2d' and route.coverage=='supported','spatial_available':route.dimension=='3d' and route.coverage=='supported'}
  value['session_requirements']=request['session_requirements']
  value['source_text']=source_text
  value['source_policy']='exclusive_teacher_excerpt' if source_text else 'retrieved_evidence'
  value['session']=proposal.session.model_dump()
  value['teaching_plan']=teaching_plan
  value['rendering_preference']=preference
  value['generated_brief']='；'.join(r.visual+' '+r.action+' '+r.feedback for r in proposal.rules)
  save(root/'proposal.json',value);return value
 except Exception as error:
  save(root/'failure.json',{'type':type(error).__name__,'detail':str(error)[:1000]})
  raise ValueError('教学规则方案未能完成，诊断记录已保存；未创建素材或游戏任务。') from error

PROMPT+='\ninterpretation.teaching_plan是本次教学覆盖计划。每条规则填写objective_ids对应K编号，每个知识点必须至少被一条规则覆盖，不能只在标题或背景提及。规则必须落实计划中的实际判断、行动和反馈。多机制/分关任务不可被简化成单场景拖放，assets/objects只列需要的素材实例，不代表只能单场景。固定模板不能完整覆盖时mechanism=unsupported，交由开放生成；不能丢弃基础知识来匹配模板。'

from .teaching_semantics import POLICY as SEMANTIC_POLICY
PROMPT+='\n'+SEMANTIC_POLICY
from .child_role import POLICY as CHILD_ROLE_POLICY
PROMPT+='\n'+CHILD_ROLE_POLICY
CONFIRM_LOCK=threading.Lock()

def confirm(data):
 with CONFIRM_LOCK:return _confirm(data)

def _confirm(data):
 ident=data.get('proposal_id')
 if not isinstance(ident,str) or not re.fullmatch(r'proposal_[0-9a-f]{32}',ident):raise ValueError('方案编号无效')
 root=DATA/'v2-proposals'/ident
 if not (root/'proposal.json').is_file():raise ValueError('方案不存在')
 value=read(root/'proposal.json')
 preference=value.get('rendering_preference','auto')
 if preference not in ['auto','2d_procedural','3d_procedural']:raise ValueError('该历史方案使用图片素材；当前已切换参数化绘制，请重新提交需求。')
 selected='2d_procedural' if preference in ['auto','2d_procedural'] and read(root/'interpretation.json')['dimension']=='2d' else '3d_texture' if data.get('spatial_texture_pipeline') is True else '3d_palette' if data.get('spatial_visual_pipeline') is True else '2d_assets' if data.get('visual_pipeline') is True or value['can_compile'] else '3d_procedural' if read(root/'interpretation.json')['dimension']=='3d' else 'auto'
 if preference!='auto' and selected!=preference:raise ValueError('该方案按指定素材路径提出，请选择对应生成入口，或重新提出方案。')
 if data.get('confirmed') is not True:raise ValueError('请先核对并确认规则方案。')
 if (root/'confirmed-job.json').exists():return read(root/'confirmed-job.json')
 from .teaching_semantics import validate as validate_semantics
 validate_semantics(value['proposal'])
 from .child_role import validate as validate_child_role
 validate_child_role(value['teacher_request'],value['proposal'])
 if not value['can_compile'] and read(root/'interpretation.json')['dimension']=='3d':
  from .semantic_spatial import start
  job=start(value,root,visual=data.get('spatial_visual_pipeline') is True,texture=data.get('spatial_texture_pipeline') is True);save(root/'confirmed-job.json',job);return job
 if not value['can_compile']:
  from .semantic_open import start
  job=start(value,root,visual=False)
  save(root/'confirmed-job.json',job);return job
 job=create(value['parameters'])
 from .catalog import JOBS
 task=JOBS/job['id'];save(task/'teaching-proposal.json',value)
 status=read(task/'job.json');status['request']=value['teacher_request'];status['proposal_id']=ident;save(task/'job.json',status)
 save(root/'confirmed-job.json',job);return job

PROMPT+="\nvisual只约束教学可观察的颜色、数量、相对位置、份数可辨认和交互状态，不额外锁死Phaser Graphics或Canvas等内部API。外观可使用一致的卡通图示；除非教学目标或教师明确要求，不新增所有动物必须俯视等镜头约束。操作协议中的不可达容量分支不承诺为可触发教学规则。"

PROMPT+="\n辨认与匹配任务中，题序和候选位置必须独立，不得形成固定左中右答案捷径。回货架关系用水果等对象身份命名的稳定目标ID，不要把对象身份与固定左右坐标绑定；如需每轮重排，必须在方案和合法投放表中一致表达。只承诺教学必要的观察和反馈，不添加无关的精确图示布线要求。"
