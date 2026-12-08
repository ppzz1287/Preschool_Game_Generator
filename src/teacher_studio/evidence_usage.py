"""Source -> design decision -> learner action -> code/feedback trace, with hard ID checks."""
import json
from pathlib import Path
from model_gateway.flow import ModelClient,SYSTEMS,save

ROLE='evidence_use_auditor'
SYSTEMS[ROLE]='核对知识是否真正用于当前游戏。仅使用给定冻结资料及实际教学方案、设计、源码。不要把来源存在当作支持成立。只返回JSON {"verdict":"PASS或NEEDS_REVISION","uses":[{"record_key":"冻结资料真实key","quote":"该条原文连续摘录","design_decision":"具体受支持的设计决定","child_action":"儿童实际做的动作或判断","feedback":"游戏可观察结果","code_anchor":"源码逐字连续片段","support_note":"原文支持哪部分，哪些只是数字化改编"}],"issues":["缺陷"],"limits":["无法据代码判断的内容"]}。PASS至少一条教学目标/教材依据，且没有实质问题。不得要求所有检索资料都使用；无关项可不采用。对代码缺少的教学动作标NEEDS_REVISION，不能靠引用补全。'
SYSTEMS[ROLE]+=' 核对的是当前必需学习动作与证据的关系，不替代儿童研究。成人陪伴、教师引导、线下口头表达是外部支持，除非教师明确要求程序检测，不能因没有录音/成人确认开关而阻断。程序已经强制停住再观察时，不能额外要求“确认停步”按钮。不要凭源码无法推断的儿童心理提出确定缺陷，将其列入limits。界面如实说明未测口语理解时，成人口头引导不等于声称程序测得口语。code_anchor应选一个完整且唯一的函数分支，避免选在HTML和JSON重复出现的宣传文字。'
SYSTEMS[ROLE]+=' 同时核对工具实际操作记录。看到某个中间状态还不能操作时，要继续检查后续移动和条件分支，不能假定角色永远停在那个坐标。若报告已实测后续状态与完成动作，应依据实际转移链判断；发现报告有漏洞时具体指出，不能仅凭未跟完源码就宣称功能缺失。'
def sources(context):
 result={}
 for r in context.get('hits',[])+context.get('foundation_evidence',[]):result[r['record_key']]=r
 for rows in context.get('grouped_hits',{}).values():
  for r in rows:result[r['record_key']]=r
 return result
def validate(audit,context,code,targets=None):
 allowed=sources(context);errors=[]
 if audit.get('verdict') not in ('PASS','NEEDS_REVISION'):errors.append('INVALID_VERDICT')
 if not audit.get('uses'):errors.append('NO_MACHINE_CHECKABLE_SOURCE_TRACE')
 if audit.get('verdict')=='PASS' and (not audit.get('uses') or audit.get('issues')):errors.append('PASS_WITHOUT_SUPPORTED_USES')
 for use in audit.get('uses',[]):
  row=allowed.get(use.get('record_key'))
  if row is None:errors.append('UNKNOWN_SOURCE_KEY');continue
  if not use.get('quote') or use['quote'] not in row['text']:errors.append('QUOTE_NOT_IN_FROZEN_SOURCE')
  if not use.get('code_anchor') or code.count(use['code_anchor'])!=1:errors.append('CODE_ANCHOR_NOT_UNIQUE_IN_GAME')
  if any(not use.get(k) for k in ('design_decision','child_action','feedback','support_note')):errors.append('INCOMPLETE_EVIDENCE_ACTION_TRACE')
  if targets is not None and (not use.get('requirement_ids') or not set(use['requirement_ids'])<=set(targets)):errors.append('INVALID_LEARNING_TARGET_REFERENCE')
  if targets is not None:
   for target_id in use.get('requirement_ids',[]):
    target=targets.get(target_id)
    if isinstance(target,dict) and target.get('source_keys') and use.get('record_key') not in target['source_keys']:errors.append('OBJECTIVE_FROZEN_SOURCE_CHANGED')
 if not any(allowed.get(u.get('record_key'),{}).get('kind') in ('curriculum','textbook') for u in audit.get('uses',[])):errors.append('NO_TEACHING_SOURCE_USED')
 if targets is not None and set(targets)-{k for u in audit.get('uses',[]) for k in u.get('requirement_ids',[])}:errors.append('LEARNING_TARGET_WITHOUT_EVIDENCE_TRACE')
 return errors
def run(folder,request,final,client=None):
 context=request.get('knowledge_evidence',{});game=Path(final.get('final_game_folder',folder))
 selected=next((p for p in [game/'model-game.html',game/'game.html'] if p.exists()),None)
 if selected is None:return {'status':'NO_GAME_TO_AUDIT'}
 code=selected.read_text(encoding='utf-8');artifacts={}
 for base in (folder,game):
  for name in ('learning-plan.json','design.json','teaching-handoff.json','behavior-handoff.json'):
   if (base/name).exists():artifacts[name]=json.loads((base/name).read_text(encoding='utf-8'))
 plan=artifacts.get('learning-plan.json',{});design=artifacts.get('design.json',{})
 browser={}
 for path in [folder/'report.json',folder/'browser-report.json',game/'play/play-report.json']:
  if path.exists():
   observed=json.loads(path.read_text(encoding='utf-8'));browser[str(path.name)]={k:v for k,v in observed.items() if k not in ('input_evidence','navigation')}
 targets={r['id']:r for r in plan.get('learning_contract',{}).get('requirements',[]) if r.get('required_for_completion',True)}
 if request.get('teaching_plan'):targets={o['id']:o for o in request['teaching_plan']['objectives']}
 if not targets:targets={f'TARGET_{i+1:02d}':s for i,s in enumerate(design.get('learning_actions',[]) or [plan.get('learning_activity') or design.get('learning_scope') or request.get('learning_goal') or request['request']])}
 auditdir=folder/'evidence-use';auditdir.mkdir(exist_ok=True)
 client=client or ModelClient(auditdir,call_budget=2,max_tokens=3800)
 for attempt in range(2):
  anchor_counts=[{'anchor':u.get('code_anchor'),'actual_occurrences':code.count(u.get('code_anchor',''))} for u in audit.get('uses',[])] if attempt else []
  audit=client(ROLE,{'teacher_request':request['request'],'knowledge_context':context,'required_learning_targets':targets,'output_extension':'每条uses必须包含requirement_ids数组，引用给定TARGET/EDU编号，PASS时全部必需目标均有资料—设计—动作—反馈—代码映射。code_anchor必须在源码唯一出现。','artifacts':artifacts,'actual_browser_evidence':browser,'html':code,'protocol_errors':errors if attempt else [],'actual_previous_anchor_counts':anchor_counts})
  errors=validate(audit,context,code,targets);save(auditdir/f'audit-{attempt}.json',{'model_output':audit,'protocol_errors':errors})
  if not errors:break
 result={'status':'NEEDS_REVISION' if errors else 'PASS' if audit['verdict']=='PASS' else 'NEEDS_TEACHER_REVIEW','protocol_status':'PASS' if not errors else 'FAIL','semantic_verdict':audit['verdict'],'required_learning_targets':targets,'trace':audit,'protocol_errors':errors,'limits':['引用存在与代码片段存在不等于教育解释正确；模型判断仍需教师复核','操作路径另由浏览器验收，本记录不证明儿童学习效果']};save(folder/'evidence-use.json',result);return result

from .teaching_semantics import POLICY as SEMANTIC_POLICY
SYSTEMS[ROLE]+='\n'+SEMANTIC_POLICY
