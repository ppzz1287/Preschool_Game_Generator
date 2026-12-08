"""Evidence-bound curriculum progression, planned before choosing a runtime."""
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field

class Objective(BaseModel):
 model_config=ConfigDict(extra='forbid')
 id:str=Field(pattern=r'^K[1-8]$')
 knowledge:str=Field(min_length=2)
 level:Literal['foundation','current']
 source_keys:list[str]=Field(min_length=1,max_length=3)
 source_quotes:dict[str,str]
 inherited_from:list[str]=Field(default_factory=list)
 child_action:str=Field(min_length=4)
 feedback:str=Field(min_length=4)
 mechanism:str=Field(min_length=2)

class TeachingPlan(BaseModel):
 model_config=ConfigDict(extra='forbid')
 scope:Literal['focused','topic']
 objectives:list[Objective]=Field(min_length=1,max_length=8)
 age_adaptation:str=Field(min_length=8)
 foundation_review:str=Field(min_length=8)
 progression:str=Field(min_length=8)
 deferred_topics:list[str]
 requires_open:bool
 routing_reason:str=Field(min_length=8)

INSTRUCTION="""
先规划教学内容与年龄递进，再选择执行分支。必须返回teaching_plan。
宽泛主题（例如认识交通规则）scope=topic：先综合资料列出主要知识维度，不能自动缩成红绿灯/单个熟悉模板；明确指定只练某个知识才focused。主题较大可设计多个关联小任务，不要求同屏堆积所有内容；deferred_topics明确本次未覆盖内容及原因，不冒充全覆盖。
source_keys必须逐字复制资料record_key（完整哈希，不是id）；source_quotes以相同record_key为键，逐字摘录支持该知识的原文。每个来源都需原文摘录，原文未提及的细节不得借普通规则条目或运行器能力说明冒充教材依据；可以省略无来源细节。不得断言某知识对某年龄过于抽象，除非有明确依据。objectives包含本次实际要覆盖的知识，稳定ID K1..K8、冻结资料record_key、儿童判断/行动、反馈与机制。课程标准描述目标，教材活动启发交互，不机械复制户外动作或把司机规则当行人规则。不得编造年龄标准。
foundation_evidence是较低年龄的相关前置知识，供巩固，不表示当前年龄只学低龄目标。topic要检查并承接这些基础；foundation_review解释已纳入哪些知识或为什么不相关。年龄越大应巩固前置、增加适龄知识与综合应用，并从提醒下行动走向主动判断；不是只加题数、加速或增加按键。age_adaptation具体写提示、文字负担、操作步骤和反馈差异；progression具体写与较低年龄相比保留和新增什么。单次任务可以分关巩固，年龄不等于每个儿童的实际能力。
prior_age_plans是同一需求已确认的较低年龄方案，必须保留其中所有教学知识，可合并复习但不能删除；objectives.inherited_from填写原方案中的inheritance_key，完整覆盖所有给定键。没有历史方案时不声称已覆盖全部旧游戏。比较所需知识和机制后决定requires_open。多个学习机制、组合任务或超出固定机制的知识必须true并选open（二维）/spatial3d（三维）；不得为套固定运行器删知识。固定模板只有完整覆盖目标时才能选。教学动作不是按键本身。
"""

def source_keys(context):
 rows=list(context.get('hits',[]))+list(context.get('foundation_evidence',[]))
 for group in context.get('grouped_hits',{}).values():rows.extend(group)
 return {r.get('record_key') for r in rows if r.get('record_key')}

def validate_plan(plan,context):
 required={o['inheritance_key'] for p in context.get('prior_age_plans',[]) for o in p['objectives']}
 inherited={key for o in plan.objectives for key in o.inherited_from}
 if inherited!=required:raise ValueError('PRIOR_AGE_KNOWLEDGE_NOT_PRESERVED')
 ids=[o.id for o in plan.objectives]
 if len(ids)!=len(set(ids)):raise ValueError('TEACHING_OBJECTIVE_ID_DUPLICATE')
 allowed=source_keys(context)
 if any(not set(o.source_keys)<=allowed for o in plan.objectives):raise ValueError('TEACHING_SOURCE_NOT_RETRIEVED')
 rows=list(context.get('hits',[]))+list(context.get('foundation_evidence',[]))
 for group in context.get('grouped_hits',{}).values():rows.extend(group)
 bykey={r.get('record_key'):r for r in rows}
 for o in plan.objectives:
  if set(o.source_quotes)!=set(o.source_keys):raise ValueError('TEACHING_SOURCE_QUOTES_MISSING')
  for key,quote in o.source_quotes.items():
   if len(quote)<4 or quote not in bykey[key].get('text',''):raise ValueError('TEACHING_QUOTE_NOT_IN_SOURCE')
 if len({o.mechanism for o in plan.objectives})>1 and not plan.requires_open:raise ValueError('TEACHING_MECHANISMS_REQUIRE_OPEN')

def validate_rule_coverage(plan,rules):
 if not plan:return
 expected={o['id'] for o in plan['objectives']};covered=set()
 for r in rules:
  linked=set(r.get('objective_ids',[]))
  if not linked or not linked<=expected:raise ValueError('RULE_OBJECTIVE_BINDING_INVALID')
  covered.update(linked)
 if covered!=expected:raise ValueError('TEACHING_OBJECTIVES_NOT_COVERED')


def confirmed_foundations(text,age):
 """Only confirmed plans for the exact same teacher request; never guess topic equivalence."""
 import json,re
 from .catalog import DATA
 def identity(s):return re.sub(r'[\s，。！？,.!?]','',s)
 stages=[];rows=[]
 for earlier in ('3-4','4-5','5-6'):
  if earlier==age:break
  candidates=[]
  for p in (DATA/'v2-proposals').glob('*/proposal.json'):
   if not (p.parent/'confirmed-job.json').exists():continue
   try:
    v=json.loads(p.read_text(encoding='utf-8'))
    if v.get('age_range')==earlier and identity(v.get('teacher_request',''))==identity(text) and v.get('teaching_plan'):candidates.append((p,v))
   except (OSError,ValueError):continue
  if not candidates:continue
  p,v=max(candidates,key=lambda x:x[0].stat().st_mtime)
  objectives=[{**o,'inheritance_key':v['id']+':'+o['id']} for o in v['teaching_plan']['objectives']]
  stages.append({'age_range':earlier,'proposal_id':v['id'],'objectives':objectives,'status':'teacher_confirmed_plan_not_learning_effect_evidence'})
  e=json.loads((p.parent/'knowledge-evidence.json').read_text(encoding='utf-8'))
  wanted={k for o in objectives for k in o['source_keys']}
  rows.extend(r for r in e.get('hits',[])+e.get('foundation_evidence',[]) if r['record_key'] in wanted)
 return stages,rows
