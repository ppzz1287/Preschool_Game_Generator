"""Reject a generated plan that contradicts the confirmed object capacities."""
import re

def validate_capacities(plan,contract):
 expected={o['id']:o.get('capacity',1) for o in contract.get('objects',[]) if o.get('role')=='target'}
 if not expected:return
 bindings=plan.get('capacity_bindings')
 if isinstance(bindings,list):
  # Equivalent representations are accepted only with complete, unique IDs.
  if all(isinstance(row,dict) and set(row)=={'id','capacity'} and isinstance(row['id'],str) and type(row['capacity']) is int for row in bindings):
   normalized={row['id']:row['capacity'] for row in bindings}
   if len(normalized)==len(bindings) and normalized==expected:plan['capacity_bindings']=normalized
 if plan.get('capacity_bindings')!=expected:
  raise ValueError('PLAN_CONTRACT_CONFLICT: capacity_bindings must exactly match '+str(expected))
 cells={k:v for k,v in expected.items() if re.search(r'cell|grid',k)}
 if not cells or len(set(cells.values()))!=1:return
 capacity=next(iter(cells.values()))
 nums={'一':1,'二':2,'两':2,'三':3,'四':4,'五':5,'六':6,'七':7,'八':8,'九':9,'十':10}
 text='\n'.join(str(s) for s in plan.get('rules',[]))
 pattern=r'(?:实摆格|每格|每个格子|各格|格区)[^。；\n]{0,45}?容量(?:统一)?(?:为|是|[:：])?([一二两三四五六七八九十\d]+)(?:件|个)'
 for match in re.finditer(pattern,text):
  if '取物区' in match.group(0):continue
  raw=match.group(1);n=int(raw) if raw.isdigit() else nums.get(raw)
  if n!=capacity:raise ValueError('PLAN_CONTRACT_CONFLICT: generated cell capacity contradicts confirmed '+str(capacity))
