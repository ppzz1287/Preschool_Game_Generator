"""Translate a teacher's teaching goal into an explicitly system-authored brief."""
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field
from model_gateway.flow import SYSTEMS

ROLE='teacher_goal_interpreter'
from .teaching_progression import TeachingPlan,INSTRUCTION,validate_plan

class Route(BaseModel):
 model_config=ConfigDict(extra='forbid')
 teaching_plan:TeachingPlan|None=None
 family:Literal['platformer','traffic','garden3d','classification','ordering','open','spatial3d','unsupported']
 domain:Literal['health','language','society','science','art']
 reason:str
 learning_goal:str=Field(min_length=2)
 observable_actions:list[str]=Field(min_length=1,max_length=4)
 generated_brief:str
 assumptions:list[str]=Field(max_length=5)
 coverage:Literal['supported','unsupported']
 dimension:Literal['2d','3d']
 dimension_reason:str=Field(min_length=4,max_length=250)
 spatial_benefit:Literal['low','medium','high']
 interaction_load:Literal['low','medium','high']
 alternative_reason:str=Field(min_length=4,max_length=250)

SYSTEMS[ROLE]='''你先理解幼儿园老师的教学目标，再结合知识库设计游戏。老师不熟悉游戏，可能只说“教小孩看红绿灯”“照顾植物”。不要求老师写类别、键盘、人物、胜负或物理参数。只返回schema JSON。
learning_goal保留原始教育含义；observable_actions写儿童在游戏中需要作出的学习相关判断和行动；按键本身不是教育目标。
generated_brief是系统补充的设计，不是老师原话。可以为含糊目标补充温和默认规则，但必须在assumptions列出主要假设。不得把一个局部目标说成完整覆盖，不能把通关当现实技能。
当前能力：
platformer：5-6岁左右移动/空格跳跃/重力落地/缺口/可选星星/两关。能做明确要求的跳跃游戏；尚没有方向辨认的指令、目标位置判断和纠错任务。因此“辨认方向”不能仅因有方向键就映射成平台跳跃。
traffic：5-6岁两个路口、等灯、左右观察、确认车停稳、向前通行、安全岛再观察。适合“看红绿灯/安全过马路”。默认成人陪伴，红灯等、绿灯仍观察车停稳；所有简化设置标为系统假设。
garden3d：5-6岁单盆花、三维移动搬到明亮处、持续浇水松开停、明亮且湿润适量完成。适合“照顾植物”中的观察光照与湿润反馈这一子目标；明确不覆盖施肥、病虫害和真实养护标准。不为老师增加云朵换光、多盆花、战斗等必需机制。
classification：4-5或5-6岁圆形/正方形积木两类归放、温和纠错、重试；仅覆盖对应的形状辨认与分类。
ordering：5-6岁三块同色木板按长短交换排序。仅覆盖长短比较，不能把洗手步骤改成木板长短。
open：通用游戏设计与HTML代码生成，不受上述五类模板限制。支持知识库全部五个学前教育领域、3-4/4-5/5-6年龄。洗手、方向辨认、情绪、语言、艺术等没有专用运行库的目标应进入open，自主设计针对该目标的情境、规则、操作和纠错反馈，禁止换皮成分类题或用按方向键代替方向判断。不因为没有模板而拒绝。优先使用检索到的同龄教学依据，法规与技术规范仅作为约束，不能当幼儿知识目标。条目是未审核候选，不宣称已专家批准。
手动选择只作玩法偏好，不能损害教学目标；需要新交互时用open。专用运行库年龄或机制不匹配时也用open。只有需求实质不属学前教育游戏、存在无法调和条件或浏览器确实无法实现的必要能力时unsupported并解释。supported表示进入生成尝试，不是承诺一定通过验收。supported时generated_brief必须具体可执行，coverage=supported。
对已很详细的游戏需求保留明确规则，不能补写与之冲突的关卡或任务。domain交通health，分类排序与照料science；不声称课程条目已审核。'''

def interpret(client,request):
 from .presentation import dimension_request
 hint=dimension_request(request['request'],request.get('dimension','auto'))
 schema=Route.model_json_schema()
 schema.setdefault('required',[]).append('teaching_plan')
 schema['properties']['teaching_plan']=TeachingPlan.model_json_schema()
 # Keep nested model references at the Route schema root.
 schema['$defs'].update(schema['properties']['teaching_plan'].pop('$defs',{}))
 if hint['requested'] in ('2d','3d'):schema['properties']['dimension']['enum']=[hint['requested']]
 payload={'teacher_request':request['request'],'session_requirements':request.get('session_requirements',{}),'age_range':request['age_range'],'selected_family':request.get('family','auto'),'dimension_preference':hint,'rendering_preference':request.get('rendering_preference','auto'),'knowledge_evidence':request.get('knowledge_evidence',{}),'output_schema':schema}
 for attempt in range(2):
  raw=None
  try:
   raw=client(ROLE,payload)
   route=Route.model_validate(raw)
   if route.teaching_plan is None:raise ValueError('TEACHING_PLAN_MISSING')
   validate_plan(route.teaching_plan,request.get('knowledge_evidence',{}))
   from .child_role import validate as validate_child_role
   validate_child_role(request['request'],route.model_dump())
   break
  except ValueError as error:
   if attempt:raise
   payload={**payload,'previous_invalid_plan':raw,'validation_error':str(error),'correction':'只修订引用或计划中的实际错误，不修改原需求或年龄。source_keys和source_quotes的键必须完整复制给定record_key；只引用给定原文，删除无依据细节；返回完整方案。'}
 if route.teaching_plan.requires_open and route.coverage=='supported':route.family='spatial3d' if route.dimension=='3d' else 'open'
 if (route.family=='unsupported') != (route.coverage=='unsupported'):raise ValueError('GOAL_COVERAGE_INCONSISTENT')
 if route.coverage=='supported' and not route.generated_brief.strip():raise ValueError('SYSTEM_DESIGN_MISSING')
 return route

SYSTEMS[ROLE]+='''\n按顺序分别决定：教学目标learning_goal、儿童判断与玩法observable_actions/generated_brief、最后才是画面dimension。dimension_reason说明二维或三维如何服务具体教学动作；spatial_benefit表示三维空间观察的收益；interaction_load表示操作负担；alternative_reason说明另一维度的得失。不要因为老师不懂游戏就让她指定维度。明确二维/三维偏好必须保留，不得悄悄降维。未指定时比较空间观察收益、遮挡、键鼠操作负担及年龄；颜色、步骤等通常二维更清楚，绕物观察/空间搬运才可能受益于三维，不按主题一律定维度。认识三维图形是教学内容，不等于要求三维画面。教学上适合三维但当前分支做不到时仍如实输出dimension=3d，程序单独报告能力缺口，不偷换目标。garden3d不是所有三维玩法的替代。二维open使用Phaser。教学目标适合三维小场景时使用spatial3d，可拾取对象或网格部位，支持点选、按住、表面移动、拖到另一物体、翻转与依赖规则，并可围绕指定物体自由拖动视角；老师明确要求绕看时按三维空间观察处理。Blender由系统生成模型。需要自由走动、角色骨骼或复杂物理时如实保留必需动作，让生成分支检查可实现性。若明确二维照顾植物，设计二维照料动作并选open；若明确三维洗手，保留目标并选spatial3d/3d供能力检查，不把洗手改成照顾植物。'''

SYSTEMS[ROLE]+='\n保持老师明确指定的操作粒度。老师只要求检查多个位置时，明确哪些子动作确需按部位验证；后续只说完成一个整体动作，就按整体设计，避免自动扩大成每处都必须重复每个步骤。'

from .speech_policy import POLICY
SYSTEMS[ROLE] += POLICY

from .visual_policy import POLICY as VISUAL_POLICY
SYSTEMS[ROLE] += VISUAL_POLICY
SYSTEMS[ROLE]+='\n用户已明确只做电脑网页端。仅按桌面网页、鼠标和必要键盘设计，不自行加入手机、触屏或移动端适配要求。'
SYSTEMS[ROLE]+='\n如果rendering_preference明确为2d_assets、3d_palette或3d_texture，本任务已接入助手生成GPT图后回填的路径，优先于早期通用程序绘图限制。不得再写只能代码绘图或禁止本任务提供的GPT图。保留教师明确来源限制。自由布置只支持冻结的有限实例移动，不是从素材栏无限复制；若教师只说一件就只呈现一个实例，不增加克隆玩法。三维拖放为预览→合法目标几何落位→检查最终状态，不承诺真实物理、拖动过程碰撞或悬空释放保持。'

SYSTEMS[ROLE] += INSTRUCTION
from .child_role import POLICY as CHILD_ROLE_POLICY
SYSTEMS[ROLE] += CHILD_ROLE_POLICY
