"""Frozen, source-bound level design for the teacher trial workflow."""
import hashlib,re
from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class Level(BaseModel):
 model_config=ConfigDict(extra='forbid')
 id:str=Field(pattern=r'^L[1-5]$')
 title:str=Field(min_length=2)
 objective_ids:list[str]=Field(min_length=1)
 child_goal:str=Field(min_length=4)
 action:str=Field(min_length=4)
 challenge:str=Field(min_length=4)
 help:str=Field(min_length=4)
 success:str=Field(min_length=4)
 recovery:str=Field(min_length=4)
 progression:str=Field(min_length=4)
 interaction:Literal['drag','move','hold','stroke','rotate','construct','choice']


class Session(BaseModel):
 model_config=ConfigDict(extra='forbid')
 level_count_reason:str=Field(default="",max_length=600)
 levels:list[Level]=Field(min_length=1,max_length=5)
 story:str=Field(min_length=4)
 age_controls:str=Field(min_length=8)
 learning_through_play:str=Field(min_length=8)


POLICY='''
本次面向教师试用。session是冻结的完整多关卡设计，不是题目列表。
关卡数量由你根据教学目标、任务复杂度、操作负担和年龄自主判断，范围1至5关，不默认3关。单一且可在一个场景练习的目标优先1关；只有出现独立子目标、情境迁移或有意义的挑战变化才拆成多关，示范和一次重试本身不必各占一关。不得为了凑关卡重复相同任务。level_count_reason说明选这个数量的理由、为何不需要更多或更少的关卡。教师在自然语言中明确指定关数时，在不损害目标的前提下尊重，并解释。每关填写L1..Ln、objective_ids、儿童场景目标child_goal、实际操作action、挑战challenge、提示help、可执行成功条件success、错误后恢复recovery、与前关相比的变化progression、interaction。
关卡标题和提示不能提前公布需要儿童判断的答案。反馈必须依据当前实际摆放，分别处理只有空位、只有多份、二者并存的情况；不能用固定句子声称不存在的空位或份数。比较图示、配对线和余量在完成态也必须完整可见，奖励或交付物不能遮住教学内容。同区域位置调整应遵守冻结规则，并保持份数可辨。
教学知识必须参与操作与成功判定，不能只出现在开场说明或结束问答。角色、故事和奖励可创作，知识正误和规范不可超出原文支持；来源不足应报告，不编造。不同关卡应改变情境、组合条件、决策或支持程度，不只换数字/换背景。所有冻结知识点必须被关卡覆盖。
优先物品拖动、角色移动、搭建、持续操作、旋转观察等贴合目标的行动。不堆文字按钮，不设计仅点击下一步播放动画即可完成的游戏；choice仅在学习本身确需选择判断时使用，并说明为什么该选择会改变场景状态。不要为凑操作强迫所有主题使用同一种拖放。
age_controls具体写操作步骤、提示、文字负担与独立判断。3-4岁以直接操作和单一条件为起点；4-5岁可组合步骤、逐渐减少帮助；5-6岁可自主安排与综合判断。这些是可调设计默认值，不是教材年龄标准，不以加速和加题作为唯一难度差异。
实现必须显示关卡进度，关卡切换清除前关交互，错误不计成功、可重试，最后一关完成才全局finish。不得按动画结束或时间到自动完成知识任务。
'''


def validate_session(session,plan,count=None):
 if session is None:raise ValueError('SESSION_DESIGN_REQUIRED')
 s=Session.model_validate(session)
 if count is None:
  if len(s.level_count_reason.strip())<12:raise ValueError('AUTO_LEVEL_REASON_REQUIRED')
  count=len(s.levels)
 if len(s.levels)!=count:raise ValueError('LEVEL_COUNT_MISMATCH')
 if [v.id for v in s.levels]!=[f'L{i+1}' for i in range(count)]:raise ValueError('LEVEL_IDS_INVALID')
 expected={o['id'] for o in (plan or {}).get('objectives',[])}
 covered=set()
 for v in s.levels:
  if not set(v.objective_ids)<=expected:raise ValueError('LEVEL_OBJECTIVE_UNKNOWN')
  covered.update(v.objective_ids)
 if covered!=expected:raise ValueError('LEVEL_OBJECTIVES_NOT_COVERED')
 if count>1 and len({(v.challenge,v.action,v.help) for v in s.levels})==1:raise ValueError('LEVELS_HAVE_NO_PROGRESSION')
 return s.model_dump()


def bind_sources(evidence,text):
 """An explicit teacher excerpt is exclusive, never silently mixed with retrieval."""
 if not text:return evidence
 key=hashlib.sha256(text.encode('utf-8')).hexdigest()
 row={'record_key':key,'id':'TEACHER_SOURCE','kind':'textbook','title':'教师指定资料原文','text':text,'review_status':'TEACHER_PROVIDED_NOT_EXPERT_VERIFIED'}
 return {'hits':[row],'grouped_hits':{'textbook':[row]},'foundation_evidence':[], 'prior_age_plans':[], 'source_policy':'exclusive_teacher_excerpt','note':'只以教师指定原文支持教学判断；未覆盖内容不得从其他检索结果补入。'}


def plan_path_errors(plan,session):
 if not session:return []
 errors=[];path=plan.get('positive_path',[])
 # Markers connect real-input test steps to each frozen level, independently of code.
 ranges=plan.get('level_checks',[])
 if not isinstance(ranges,list) or len(ranges)!=len(session['levels']):return ['LEVEL_CHECKS_REQUIRED']
 previous=-1
 for level,check in zip(session['levels'],ranges):
  a=check.get('first_step');b=check.get('last_step')
  if check.get('level_id')!=level['id'] or type(a)!=int or type(b)!=int or not (previous<a<=b<len(path)):
   errors.append('LEVEL_TEST_RANGE_INVALID');continue
  previous=b
  if not any(step.get('expect_progress')=='increase' for step in path[a:b+1]):errors.append('LEVEL_WITHOUT_LEARNING_ACTION')
  if level['interaction'] in ('drag','move','hold','stroke'):
   allowed={'drag':{'drag'},'move':{'hold_key','key'},'hold':{'hold'},'stroke':{'stroke'}}[level['interaction']]
   if level['interaction']=='move' and re.search(r'拖动|拖行|松开鼠标',level.get('action','')):allowed=allowed|{'drag'}
   if not any(step.get('action') in allowed for step in path[a:b+1]):errors.append('LEVEL_INTERACTION_NOT_TESTED')
 if path and any(step.get('expect_completed') is True for step in path[:-1]):errors.append('PREMATURE_GAME_COMPLETION')
 if not path or path[-1].get('expect_completed') is not True:errors.append('FULL_GAME_COMPLETION_NOT_TESTED')
 return errors

POLICY+='操作示范或教学支架可仅首次出现；安全拦截、观察记录失效、当前缺少哪侧观察等状态反馈必须每次准确显示。不得用首次提示限制屏蔽当前必要状态反馈。age_controls、各关help/recovery和teaching_rules须使用同一提示策略，避免一处要求重复指示而另一处禁止。'
