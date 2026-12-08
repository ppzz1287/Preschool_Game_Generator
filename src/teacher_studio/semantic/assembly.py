from pathlib import Path
import json,copy,hashlib,time,re,math
import kiwisolver as kiwi
R=Path(__file__).resolve().parent
def read(n):return json.loads((R/n).read_text(encoding='utf-8'))
def dump(n,v):(R/n).write_text(json.dumps(v,ensure_ascii=False,indent=2),encoding='utf-8')
def syntax(c,p):
 assert p['id']==c['id']
 for field,ids in [('items',[i['id'] for i in c['items']]),('targets',c['target_order'])]:
  assert len(p[field])==len(ids) and {i['id'] for i in p[field]}==set(ids)
  for o in p[field]:assert all(isinstance(o[k],(int,float)) and math.isfinite(o[k]) for k in ['x','y','w','h']) and o['w']>0 and o['h']>0
 m=p['mechanics'];assert all(isinstance(v,list) and len(v)==2 and v[0] in {i['id'] for i in c['items']} and v[1] in c['target_order'] for v in m['allowed_pairs'])
 assert isinstance(m['target_capacity'],int) and m['target_capacity']>0
 assert all(isinstance(m[k],bool) for k in ['single_use','reject_changes_count'])
 assert m['completion']['mode'] in ['all_targets','all_items','count'] and isinstance(m['completion']['count'],int)
 assert m['completion_feedback_when'] in ['condition','any_accept']
def compile_mechanics(c):
 """Handwritten bounded rule translator; never reads oracle or expected_pairs."""
 rule=c['rule'];item_ids=[i['id'] for i in c['items']]
 if c['family']=='sorting':
  assert '高到矮' in rule or '矮到高' in rule
  desired=list(c['height_ascending']);direction='descending' if '高到矮' in rule else 'ascending'
  if direction=='descending':desired.reverse()
  pairs=[[a,b] for a,b in zip(desired,c['target_order'])]
  evidence=['高到矮' if direction=='descending' else '矮到高','放错','才完成']
 else:
  assert '各' in rule and '一份' in rule and '每位只能收一份' in rule
  pairs=[[a,t] for a in item_ids for t in c['target_order']];evidence=['各','一份','每位只能收一份','才完成' if '才完成' in rule else '即完成']
 return {'allowed_pairs':pairs,'target_capacity':1,'single_use':True,'reject_changes_count':False,'completion':{'mode':'all_targets','count':len(c['target_order'])},'completion_feedback_when':'condition'}, {'rule':rule,'evidence':evidence,'translation_scope':'Two fixed rule families, hand-authored translator; not general NLP or gold-oracle correction.'}
def solve(c,p,assets,teaching):
 start=time.perf_counter();s=kiwi.Solver();variables={};constraints=[]
 for kind in ['items','targets']:
  for o in p[kind]:
   key=kind+':'+o['id'];variables[key]={k:kiwi.Variable(key+'.'+k) for k in ['x','y','w','h']}
   for k in variables[key]:s.addConstraint((variables[key][k]==o[k])|kiwi.strength.weak)
 def add(rule,label):s.addConstraint(rule);constraints.append(label)
 def visible(item_id):
  a=assets[next(i['asset'] for i in c['items'] if i['id']==item_id)];bb=a['alpha8_bbox'];W,H=a['size'];v=variables['items:'+item_id]
  return {'x':v['x']+bb[0]/W*v['w'],'y':v['y']+bb[1]/H*v['h'],'w':(bb[2]-bb[0])/W*v['w'],'h':(bb[3]-bb[1])/H*v['h']}
 E=c['engineering']
 for i in c['items']:
  v=variables['items:'+i['id']];a=assets[i['asset']];add(v['w']==a['full_aspect']*v['h'],'aspect:'+i['id']);q=visible(i['id']);x,y,w,h=E['source_region']
  for con in [q['x']>=x,q['y']>=y,q['x']+q['w']<=x+w,q['y']+q['h']<=y+h,q['h']>=60,q['h']<=145]:add(con,'source_bounds_size:'+i['id'])
 for t in c['target_order']:
  v=variables['targets:'+t];x,y,w,h=E['target_region']
  for con in [v['x']>=x,v['y']>=y,v['x']+v['w']<=x+w,v['y']+v['h']<=y+h,v['w']>=180,v['h']>=200]:add(con,'target_bounds_size:'+t)
  for i in c['items']:
   q=visible(i['id']);add(v['w']>=q['w']+24,'fit_w:'+t+':'+i['id']);add(v['h']>=q['h']+24,'fit_h:'+t+':'+i['id'])
 for a,b in zip(c['source_order'],c['source_order'][1:]):
  v,u=visible(a),visible(b);add(v['x']+v['w']+24<=u['x'],'source_gap');add(v['y']+v['h']==u['y']+u['h'],'source_baseline')
 for a,b in zip(c['target_order'],c['target_order'][1:]):
  v,u=variables['targets:'+a],variables['targets:'+b];add(v['x']+v['w']+24<=u['x'],'target_gap');add(v['y']+v['h']==u['y']+u['h'],'target_baseline')
 if teaching:
  for a,b in zip(c['height_ascending'],c['height_ascending'][1:]):add(visible(b)['h']>=visible(a)['h']+18,'teaching_height:'+a+':'+b)
 s.updateVariables();out=copy.deepcopy(p)
 for field in ['items','targets']:
  for o in out[field]:
   for k,v in variables[field+':'+o['id']].items():o[k]=v.value()
 return out,{'constraints':constraints,'milliseconds':(time.perf_counter()-start)*1000}
