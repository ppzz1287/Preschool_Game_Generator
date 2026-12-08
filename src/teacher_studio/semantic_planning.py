"""LayoutGPT-inspired CSS demonstrations, normalized coordinates, measured asset handoff."""
import json,re
from .catalog import HERE
def prompt_payload(case,assets):
 bank=json.loads((HERE/'semantic/exemplars.json').read_text(encoding='utf-8'));examples=[x for x in bank if x['family']==case['family']][:2]
 system='''你是LayoutGPT式视觉规划者，使用CSS式布局示例和归一化坐标，根据真实PNG可见边界规划。本实现借鉴该表示和示例构造，不声称完整复现论文。画布960x720，所有CSS数值按256/960归一化（y和height也同尺度，画布归一化为256x192）。left/top/width/height指整张PNG矩形，透明留白不裁掉；教学高度与间距按实际alpha8包围盒计算。源物体按source_order排在source_region内、底边对齐、间距24实际像素，可见高60至145，整图等比缩放。排序按height_ascending相邻可见高差至少18。三个目标按target_order在target_region内排开，最小180x200、间距24，能容纳任意物体并留12边距。
仅输出JSON {"id":"TASK","layout_css":"item_a {left:...px;top:...px;width:...px;height:...px;} target_slot1 {...} ...","mechanics":{"allowed_pairs":[[物体ID,目标ID]],"target_capacity":1,"single_use":true,"reject_changes_count":false,"completion":{"mode":"all_targets","count":3},"completion_feedback_when":"condition"}}。每个item_ID及target_ID仅一次。输出全部允许动作，分享有剩余物品时三位收齐即可完成。示例仅供表示参考，当前素材和规则优先。'''
 return system,{'rule':{k:v for k,v in case.items() if k not in ['oracle','expected_pairs']},'assets':assets,'css_demonstrations':examples,'normalization':{'scale':256/960,'canvas':[256,192],'box':'full image, preserve aspect; visible geometry from alpha8'}}
def normalize(plan):
 css=plan.get('layout_css');items=[];targets=[];seen=set()
 if not isinstance(css,str):raise ValueError('规划缺少CSS布局')
 for selector,body in re.findall(r'([\w-]+)\s*\{([^}]+)\}',css):
  if selector in seen:raise ValueError('重复布局对象')
  seen.add(selector);properties=dict(re.findall(r'(left|top|width|height)\s*:\s*(-?[\d.]+)px',body))
  if len(properties)!=4:raise ValueError('CSS尺寸字段不完整')
  entry={'id':selector.split('_',1)[1],**{k:float(properties[p])*960/256 for k,p in [('x','left'),('y','top'),('w','width'),('h','height')]}}
  if selector.startswith('item_'):items.append(entry)
  elif selector.startswith('target_'):targets.append(entry)
  else:raise ValueError('未知布局选择器')
 return {'id':plan.get('id'),'items':items,'targets':targets,'mechanics':plan.get('mechanics')}
