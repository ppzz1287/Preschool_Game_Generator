from .catalog import NODE_MODULES
"""Shared expressive actions and artifact-bound browser execution."""
import hashlib,json,subprocess
from pathlib import Path
from types import SimpleNamespace
from typing import Literal
from pydantic import BaseModel,Field,model_validator
from model_gateway.flow import save
HERE=Path(__file__).resolve().parent
FILES=('game.html','draft.html','design.json','test-plan.json')

def is_legacy_browser(args):
 return len(args)>3 and str(args[1]).replace('\\','/').endswith('/tests/open-generated.mjs')
def digests(folder):return {name:hashlib.sha256((folder/name).read_bytes()).hexdigest() for name in (*FILES,*(n for n in ('game-source.js','setup-path.json','visual-adapter-template.js','visual-spec.json','supplemental-paths.json') if (folder/n).exists()))}
def play(folder,node,modules):
 binding=digests(folder);save(folder/'test-plan-binding.json',binding)
 save(folder/'browser-report.json',{'status':'RUNNING','artifact_binding':binding})
 completed=subprocess.run([node,str(HERE/'open-browser.mjs'),str(folder),modules],capture_output=True,text=True,encoding='utf-8',timeout=150)
 (folder/'browser-run.log').write_text(completed.stdout+'\n'+completed.stderr,encoding='utf-8')
 report=json.loads((folder/'browser-report.json').read_text(encoding='utf-8'))
 if report.get('artifact_binding')!=binding or digests(folder)!=binding or report.get('status') not in ('PASS','FAIL'):
  report={'status':'FAIL','artifact_binding':binding,'results':[{'name':'Report binding','status':'FAIL','error':'BROWSER_REPORT_MISSING_STALE_OR_INCOMPLETE'}]};save(folder/'browser-report.json',report)
 return report
def install(flow):
 original_plan=flow.plan_tests
 def plan(client,run,request,design,code):
  from .catalog import NODE
  completed=subprocess.run([str(NODE),str(HERE/'open-inspect.mjs'),str(run),str(NODE_MODULES)],capture_output=True,text=True,encoding='utf-8',timeout=45)
  observed=json.loads((run/'control-inspection.json').read_text(encoding='utf-8')) if (run/'control-inspection.json').exists() else {'status':'INSPECTION_FAILED','reason':completed.stderr[-500:]}
  def observed_client(role,payload):return client(role,{**payload,'actual_control_inspection':observed,'mapping_rule':'先依据实际可见控件和当前HTML回调确定动作。center_reaches_target=false提示遮挡，不能通过force点击绕过。这个观察从playing开始，与正式案例状态分开。'})
  original_plan(observed_client,run,request,design,code)
  save(run/'test-plan-binding.json',digests(run))
 flow.plan_tests=plan
 class Point(BaseModel):
  x:float=Field(ge=0,le=1);y:float=Field(ge=0,le=1)
 class Action(flow.Action):
  action:Literal['click','drag','key','click_count','click_wrong_count','hold','stroke','hold_key']
  duration_ms:int|None=Field(default=None,ge=100,le=6000)
  expect_event:str|None=Field(default=None,min_length=1,max_length=40)
  expect_motion:Literal['moved','stayed']|None=None
  points:list[Point]|None=Field(default=None,min_length=2,max_length=30)
  @model_validator(mode='after')
  def continuous(self):
   if self.expect_motion is not None and self.action!='hold_key':raise ValueError('expect_motion is for held directional input')
   if self.action=='hold_key' and (self.selector!='#game canvas' or self.duration_ms is None
       or self.key not in ('ArrowUp','ArrowDown','ArrowLeft','ArrowRight','w','a','s','d')):
    raise ValueError('hold_key needs #game canvas, a directional key, and duration_ms 100–6000')
   if self.action in ('hold','stroke') and self.duration_ms is None:raise ValueError('Continuous action needs bounded duration_ms')
   if self.action=='stroke' and not self.points:raise ValueError('stroke needs normalized points inside selector')
   if self.action=='drag':
    if not self.target:raise ValueError('Drag requires an explicit destination target or a canvas trajectory')
    if self.selector.removeprefix('game:')==self.target.removeprefix('game:') and not self.points:raise ValueError('DRAG_SOURCE_EQUALS_DESTINATION: no movement is specified; fix the test plan, not the game')
   return self
 class Design(flow.Design):
  positive_path:list[Action]=Field(min_length=1,max_length=50)
  mistake_path:list[Action]=Field(min_length=1,max_length=50)
 class ExploredDesign(Design):
  exploration:flow.DesignExploration
 class TestPlan(flow.TestPlan):
  positive_path:list[Action]=Field(min_length=1,max_length=50)
  mistake_path:list[Action]=Field(min_length=1,max_length=50)
 flow.Action=Action;flow.Design=Design;flow.ExploredDesign=ExploredDesign;flow.TestPlan=TestPlan
 original=subprocess.run
 def run(args,**kwargs):
  if is_legacy_browser(args):
   report=play(Path(args[2]),args[0],args[3]);return subprocess.CompletedProcess(args,0 if report['status']=='PASS' else 1)
  return original(args,**kwargs)
 flow.subprocess=SimpleNamespace(run=run)
