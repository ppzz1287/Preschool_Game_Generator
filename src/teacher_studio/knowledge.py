"""Current retrieval entry point."""
from .knowledge_search import retrieve as _retrieve,for_model as _for_model

def retrieve(text,age,limit=12,**kwargs):
 from .child_role import query
 text=query(text)
 evidence=_retrieve(text,age,limit,**kwargs)
 foundation=[];seen=set()
 for earlier in ('3-4','4-5','5-6'):
  if earlier==age:break
  prior=_retrieve(text,earlier,limit=6,domain=kwargs.get('domain'),queries=kwargs.get('queries'))
  for kind in ('curriculum','textbook'):
   for row in prior.get('grouped_hits',{}).get(kind,[])[:2]:
    if row['record_key'] not in seen:
     seen.add(row['record_key']);foundation.append({**row,'retrieval_role':'prerequisite_review','retrieved_for_age':earlier})
 from .teaching_progression import confirmed_foundations
 prior,prior_rows=confirmed_foundations(text,age)
 for row in prior_rows:
  if row['record_key'] not in seen:foundation.append(row);seen.add(row['record_key'])
 evidence['prior_age_plans']=prior
 evidence['foundation_evidence']=foundation
 evidence['progression_note']='同龄目标与低龄相关基础分别提供；不把低龄标准冒充同龄要求，不自动增加无关目标。'
 return evidence

def for_model(evidence):
 if evidence.get('source_policy')=='exclusive_teacher_excerpt':return evidence
 result=_for_model(evidence)
 result['prior_age_plans']=evidence.get('prior_age_plans',[])
 result['foundation_evidence']=evidence.get('foundation_evidence',[])
 result['progression_note']=evidence.get('progression_note','历史检索未提供前置知识')
 return result

