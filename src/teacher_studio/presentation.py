"""Separate teaching/interaction decisions from rendering and available backends."""
import re

def dimension_request(text,preference='auto'):
 positive=set();negative=set()
 for m in re.finditer(r'(?<![a-z0-9])([23]d)|二维|三维',text,re.I):
  token=m.group();dim='3d' if token.lower()=='3d' or token=='三维' else '2d'
  # A teaching subject is not a rendering request.
  if re.match(r'(图形|形状|物体|几何)',text[m.end():]):continue
  prefix=re.split(r'[，,。；;！!？?]',text[:m.start()])[-1][-16:]
  if re.search(r'二维|三维|[23]d',prefix,re.I) and re.search(r'而是|改成|换成|做成',prefix):prefix=re.split(r'而是|改成|换成|做成',prefix)[-1]
  if re.search(r'(不要|不想要|不需要|不用|别用|别做|不做|避免|无需)[^，,。；;]{0,8}$',prefix):negative.add(dim)
  else:positive.add(dim)
 if positive=={'2d','3d'} and not negative and re.search(r'都行|都可以|均可|都可|都能接受|你来决定|你决定|系统决定',text):positive.clear()
 if preference!='auto':positive.add(preference)
 if len(positive)>1 or positive&negative or len(negative)>1:return {'requested':'conflict','forbidden':sorted(negative),'explicit':True}
 if positive:return {'requested':next(iter(positive)),'forbidden':sorted(negative),'explicit':True}
 if negative:return {'requested':({'2d','3d'}-negative).pop(),'forbidden':sorted(negative),'explicit':True}
 return {'requested':'auto','forbidden':[],'explicit':False}

def choose(route,request):
 hint=dimension_request(request['request'],request.get('dimension','auto'))
 selected=route.dimension;family=route.family
 result={'requested_dimension':hint['requested'],'selected_dimension':selected,'dimension_reason':route.dimension_reason,'spatial_benefit':route.spatial_benefit,'interaction_load':route.interaction_load,'alternative_reason':route.alternative_reason,'explicit_preference':hint['explicit'],'family':family,'engine':None,'status':'selected'}
 def stop(code,message):return {**result,'status':'blocked','code':code,'message':message}
 if hint['requested']=='conflict':return stop('DIMENSION_REQUEST_CONFLICT','需求中的二维、三维要求互相冲突，请明确采用哪种画面。')
 if hint['requested']!='auto' and selected!=hint['requested']:return stop('DIMENSION_PLAN_MISMATCH','系统方案没有遵守指定的画面维度，已停止生成，没有替换你的要求。')
 if family=='unsupported':return stop('GOAL_UNSUPPORTED',route.reason)
 if selected=='3d':
  backend='garden3d' if family=='garden3d' and request['age_range']=='5-6' else 'spatial3d'
  result.update(family=backend,engine='threejs')
 else:
  if family in ('garden3d','spatial3d') or family in ('platformer','traffic','ordering') and request['age_range']!='5-6':family='open'
  result.update(family=family,engine='phaser' if family=='open' else 'canvas' if family in ('platformer','traffic') else 'staged_html')
 return result
