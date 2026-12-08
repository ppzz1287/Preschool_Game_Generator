import argparse,json,mimetypes,os
from pathlib import Path
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from urllib.parse import urlsplit,unquote
from .catalog import HERE,ROOT,DATA,JOBS
from .storage import read,save as write
APP_ID='shijie-teacher-generator'
EXTENSIONS={'.html','.css','.js','.mjs','.png','.jpg','.jpeg','.webp','.svg','.glb','.gltf','.bin','.webm','.mp3','.wav','.woff2'}
def safe_file(root,part):
 target=(root/part).resolve()
 if not target.is_relative_to(root.resolve()) or not target.is_file() or (target.suffix.lower() not in EXTENSIONS and part!='scene.json'):return None
 return target

def public_job(root):
 try:
  s=read(root/'job.json')
  result={k:v for k,v in s.items() if k not in ('game_path',)}
  if s.get('pipeline','').startswith('semantic_'):
   from .workflow_recovery import recoverable
   result['recoverable']=bool((root/'teaching-proposal.json').exists() and recoverable(s))
   if result.get('auto_recovery')=='starting':
    from .workflow_recovery import alive
    if not alive(s.get('owner_pid')):result['auto_recovery']='stopped'
  if (root/'output/evidence-use.json').exists() and not result.get('knowledge_usage'):
   a=read(root/'output/evidence-use.json');req=read(root/'request.json');context=req.get('knowledge_evidence',{});bykey={r['record_key']:r for rows in [context.get('hits',[]),*context.get('grouped_hits',{}).values()] for r in rows}
   result.update(knowledge_usage_status=a['status'],knowledge_usage=[{**{k:u.get(k) for k in ('quote','design_decision','child_action','feedback','requirement_ids','support_note')},'source_title':bykey.get(u.get('record_key'),{}).get('title',u.get('record_key'))} for u in a.get('trace',{}).get('uses',[])],knowledge_usage_issues=a.get('trace',{}).get('issues',[]))
  if s.get('state') in ('failed','interrupted'):
   code=s.get('failure_code','') or ''
   if code.startswith('PLAN_CONTRACT_CONFLICT'):
    code='PLAN_CONTRACT_CONFLICT';result['failure_code']=code
   if code.startswith('SIGNAL_SUBJECT_MISMATCH'):
    code='SIGNAL_SUBJECT_MISMATCH';result['failure_code']=code
   result['failure_summary']='制作没有完成，需求和方案已保存。'
   result['failure_details']=[]
   if code in ('TEACHING_SOURCE_REVIEW_REQUIRED','GAME_CONTENT_REVIEW_REQUIRED','NEEDS_EVIDENCE_REVIEW'):
    result['failure_summary']='游戏已生成，但内容检查发现还需修正的问题，暂未开放试玩。'
    if (root/'output/evidence-use.json').exists():
     issues=read(root/'output/evidence-use.json').get('trace',{}).get('issues',[])
     if any(any(w in x for w in ('位置捷径','固定','绕过')) for x in issues):result['failure_details'].append('选项排列可能让孩子记位置过关，需要修正辨认方式。')
     if any(any(w in x for w in ('遮挡','遮住','覆盖','连线')) for x in issues):result['failure_details'].append('部分图示或提示显示不完整，需要调整画面。')
   elif code in ('CODEX_USAGE_LIMIT','CODEX_ROLE_TIMEOUT','CODEX_SERVICE_TIMEOUT'):
    result['failure_summary']='制作服务暂时受限或等待超时，已有内容已保存，请稍后继续。'
   elif any(marker in code for marker in ('LEVEL_INTERACTION_NOT_TESTED','LEVEL_WITHOUT_LEARNING_ACTION','FULL_GAME_COMPLETION_NOT_TESTED')):
    result['failure_summary']='系统没有准备好完整的关卡操作检查，尚未开始编写游戏；教学方案已保存。'
   elif code=='SIGNAL_SUBJECT_MISMATCH':
    result['failure_summary']='交通信号图示与操作对象不一致，已暂停试玩，需先纠正方案。'
   elif code=='TEST_PLAN_REQUIRES_REVIEW':
    result['failure_summary']='游戏的检查结果需要进一步核实，尚未开放试玩。'
    result['failure_details'].append('需求和已有游戏已保存；这不表示您的教学需求有冲突。')
   elif code=='PLAN_CONTRACT_CONFLICT':
    result['failure_summary']='系统生成的方案或检查条件存在冲突，继续重做游戏无法解决；已有游戏已保留，需先修正方案。'
   elif code in ('CODEX_LOGIN_REQUIRED','CODEX_CLI_NOT_FOUND'):
    result['failure_summary']='制作服务目前不可用，需求已保存，请联系现场协助人员后继续。'
   elif code in ('REAL_INPUT_CHECK_FAILED','GAMEPLAY_REPAIR_REAL_INPUT_CHECK_FAILED'):
    result['failure_summary']='游戏已生成，但操作检查尚未通过，需要继续修复。'
  if s.get('pipeline')=='semantic_open_v2' and s.get('state')=='review' and (root/'rule-audit/result.json').exists():
   result['teacher_ready']=read(root/'rule-audit/result.json').get('passed') is True
  if s.get('pipeline')=='semantic_open_v2' and s.get('state')=='review':
   status=read(root/'output/status.json');browser=read(root/'output/browser-report.json');evidence=read(root/'output/evidence-use.json')
   result['teacher_ready']=bool(result.get('teacher_ready') and status.get('status')=='CHECKED_CASES_PASSED' and browser.get('status')=='PASS' and evidence.get('status')=='PASS')
  if s.get('state') in ('ready','review') and s.get('game_path') and (s.get('pipeline')!='semantic_open_v2' or result.get('teacher_ready')):
   result['play_url']=f'/jobs/{root.name}/artifacts/{s["game_path"].replace(chr(92),"/")}'
   if s.get('pipeline')=='semantic_open_v2' and (root/'output/play.html').is_file():result['play_url']=f'/jobs/{root.name}/artifacts/output/play.html'
  if s.get('state')=='generating':
   source=root/'output/progress.json'
   if source.exists():
    p=read(source);stage=p.get('stage','');result['message']={'teaching':'正在设计教学目标','behavior':'正在整理游戏规则','implementation':'正在制作游戏','criteria':'正在准备检查项目','plan':'正在安排实际试玩','play':'正在实际操作并检查','repair':'正在修正问题并重新检查'}.get(stage,result['message'])
   elif (root/'output/acceptance.json').exists():result['message']='游戏已生成，正在真实按键试玩'
  return result
 except (OSError,ValueError,KeyError,TypeError,AttributeError):return None

class Studio:
 def jobs(self):return [s for p in sorted(JOBS.glob('run_*'),reverse=True) if (s:=public_job(p))]

def make_handler(studio):
 class Handler(BaseHTTPRequestHandler):
  def log_message(self,*args):pass
  def valid_host(self):return self.headers.get('Host') in (f'127.0.0.1:{self.server.server_port}',f'localhost:{self.server.server_port}')
  def send(self,status,data,content_type='application/json; charset=utf-8'):
   body=json.dumps(data,ensure_ascii=False).encode() if not isinstance(data,bytes) else data
   self.send_response(status);self.send_header('Content-Type',content_type);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(body)
  def file(self,p):
   if p is None or not p.is_file():return self.send(404,{'error':'文件不存在'})
   return self.send(200,p.read_bytes(),mimetypes.guess_type(str(p))[0] or 'application/octet-stream')
  def do_GET(self):
   if not self.valid_host():return self.send(403,{'error':'仅支持本机访问'})
   parts=unquote(urlsplit(self.path).path).strip('/').split('/')
   if parts in ([''],['teacher'],['teacher.html']):return self.file(HERE/'teacher.html')
   if parts==['teacher.js']:return self.file(HERE/'teacher.js')
   if parts==['api','health']:return self.send(200,{'app':APP_ID,'model_provider':os.environ.get('SHIJIE_MODEL_PROVIDER','codex'),'semantic_pipeline':{'version':'teacher_evidence_v7','images':'procedural_drawing_no_image_models'}})
   if parts==['api','teacher','games']:
    from .teacher_games import records
    return self.send(200,records(studio.jobs()))
   if parts==['api','teacher','library']:
    from .teacher_library import cards
    return self.send(200,cards())
   if len(parts)>=3 and parts[0]=='library':
    from .teacher_library import asset
    return self.file(asset(parts[1],'/'.join(parts[2:])))
   if parts==['api','semantic','proposals']:
    from .workflow_recovery import proposals
    return self.send(200,proposals())
   if len(parts)==4 and parts[:3]==['api','teacher','design']:
    from .design_tasks import get
    try:return self.send(200,get(parts[3]))
    except (OSError,ValueError,KeyError):return self.send(404,{'error':'方案任务不存在'})
   if len(parts)==5 and parts[:3]==['api','semantic','proposals'] and parts[4]=='sources':
    import re
    if not re.fullmatch(r'proposal_[0-9a-f]{32}',parts[3]):return self.send(404,{'error':'方案不存在'})
    root=DATA/'v2-proposals'/parts[3]
    try:
     value=read(root/'proposal.json');evidence=read(root/'knowledge-evidence.json');rows=evidence.get('hits',[])+evidence.get('foundation_evidence',[])+[r for group in evidence.get('grouped_hits',{}).values() for r in group];bykey={r.get('record_key'):r for r in rows}
     return self.send(200,[{'knowledge':o['knowledge'],'quotes':[{'title':bykey.get(k,{}).get('title','资料摘录'),'text':q,'review_status':bykey.get(k,{}).get('review_status')} for k,q in o.get('source_quotes',{}).items()]} for o in (value.get('teaching_plan') or {}).get('objectives',[])])
    except (OSError,ValueError,KeyError):return self.send(404,{'error':'暂时无法读取教学依据'})
   if len(parts)>=4 and parts[0]=='jobs' and parts[2]=='artifacts':
    root=(JOBS/parts[1]).resolve()
    if root.parent!=JOBS.resolve():return self.send(404,{'error':'任务不存在'})
    state=public_job(root)
    if not state or state.get('state') not in ('ready','review') or (state.get('pipeline')=='semantic_open_v2' and not state.get('teacher_ready')):return self.send(403,{'error':'游戏尚未通过检查'})
    relative='/'.join(parts[3:])
    return self.file(safe_file(root/'output',relative[7:]) if relative.startswith('output/') else None)
   if parts==['examples','traffic.html']:return self.file(ROOT/'examples/traffic.html')
   return self.send(404,{'error':'入口不存在'})
  def do_POST(self):
   if not self.valid_host() or self.headers.get('Origin') not in (f'http://127.0.0.1:{self.server.server_port}',f'http://localhost:{self.server.server_port}'):return self.send(403,{'error':'请在本机提交需求'})
   route=urlsplit(self.path).path
   if route not in ('/api/teacher/design','/api/semantic/propose','/api/semantic/confirm','/api/semantic/retry'):return self.send(404,{'error':'入口不存在'})
   try:
    length=int(self.headers.get('Content-Length','0'))
    if not 1<=length<=32768 or self.headers.get('Content-Type','').split(';')[0]!='application/json':raise ValueError('请通过页面提交需求')
    data=json.loads(self.rfile.read(length))
    if not isinstance(data,dict):raise ValueError('提交内容格式不正确')
    if route=='/api/teacher/design':
     from .design_tasks import start
     return self.send(202,start(data))
    if route=='/api/semantic/retry':
     from .workflow_recovery import retry
     return self.send(202,retry(data))
    from .semantic_intake import propose,confirm
    return self.send(200,confirm(data) if route.endswith('/confirm') else propose(data))
   except (ValueError,TypeError) as error:return self.send(400,{'error':str(error)})
   except RuntimeError as error:return self.send(409,{'error':str(error)})
   except OSError:return self.send(500,{'error':'暂时无法创建任务'})
 return Handler

def main():
 p=argparse.ArgumentParser();p.add_argument('--port',type=int,default=8772);args=p.parse_args()
 JOBS.mkdir(parents=True,exist_ok=True);DATA.mkdir(parents=True,exist_ok=True)
 server=ThreadingHTTPServer(('127.0.0.1',args.port),make_handler(Studio()))
 print(f'Teacher generator: http://127.0.0.1:{args.port}/teacher',flush=True);server.serve_forever()
if __name__=='__main__':main()
