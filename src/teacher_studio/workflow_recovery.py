"""Public proposal restoration and retry without changing frozen rules."""
import os,re,threading,base64
from .catalog import DATA,JOBS
from .semantic_pipeline import read,save
LOCK=threading.Lock()
def alive(pid):
 if not isinstance(pid,int) or pid<=0:return True
 if os.name!='nt':return __import__('pathlib').Path('/proc',str(pid)).exists()
 import ctypes
 from ctypes import wintypes
 kernel=ctypes.WinDLL('kernel32',use_last_error=True);kernel.OpenProcess.argtypes=[wintypes.DWORD,wintypes.BOOL,wintypes.DWORD];kernel.OpenProcess.restype=wintypes.HANDLE
 handle=kernel.OpenProcess(0x1000,False,pid)
 if not handle:return ctypes.get_last_error()!=87
 try:
  code=wintypes.DWORD();kernel.GetExitCodeProcess.argtypes=[wintypes.HANDLE,ctypes.POINTER(wintypes.DWORD)]
  return not kernel.GetExitCodeProcess(handle,ctypes.byref(code)) or code.value==259
 finally:
  kernel.CloseHandle.argtypes=[wintypes.HANDLE];kernel.CloseHandle(handle)
def recoverable(job):
 return str(job.get('pipeline') or '').startswith('semantic_') and (job.get('state') in ['failed','interrupted'] or job.get('state') in ['generating','planning','solving','assembling','checking'] and job.get('owner_pid') and not alive(job['owner_pid']))
def proposals():
 result=[]
 for root in sorted((DATA/'v2-proposals').glob('proposal_*'),key=lambda p:p.stat().st_mtime,reverse=True):
  if not (root/'proposal.json').is_file():continue
  try:
   value=read(root/'proposal.json');route=read(root/'interpretation.json');value['spatial_available']=route['dimension']=='3d' and route['coverage']=='supported';value['open_available']=route['dimension']=='2d' and route['coverage']=='supported'
   if value.get('source_policy')=='exclusive_teacher_excerpt' and not value.get('source_text'):
    evidence=read(root/'knowledge-evidence.json');value['source_text']='\n'.join(r['text'] for r in evidence.get('hits',[]) if r.get('id')=='TEACHER_SOURCE')
   if (root/'confirmed-job.json').exists():
    ident=read(root/'confirmed-job.json')['id']
    for _ in range(20):
     if not isinstance(ident,str) or not re.fullmatch(r'run_[A-Za-z0-9_]+',ident) or not (JOBS/ident/'job.json').is_file():break
     next_id=read(JOBS/ident/'job.json').get('retry_id')
     if not next_id:break
     ident=next_id
    value['existing_task_id']=ident
   result.append(value)
  except (OSError,ValueError,KeyError):continue
  if len(result)>=30:break
 return result
def retry(data):
 ident=data.get('id')
 if not isinstance(ident,str) or not re.fullmatch(r'run_[A-Za-z0-9_]+',ident) or data.get('confirmed') is not True:raise ValueError('请确认按原规则重试有效任务。')
 with LOCK:
  root=JOBS/ident
  if not (root/'job.json').is_file():raise ValueError('任务不存在')
  old=read(root/'job.json')
  if not recoverable(old):raise ValueError('任务仍在运行或已通过；等待素材的任务可直接继续上传。')
  last=old.get('retry_id')
  if isinstance(last,str) and re.fullmatch(r'run_[A-Za-z0-9_]+',last) and (JOBS/last/'job.json').is_file():
   latest=read(JOBS/last/'job.json')
   # Replaying a request for an ancestor must never create another recovery branch.
   from .server import public_job
   return public_job(JOBS/last) or latest
  if data.get('automatic') is True:
   from .recovery_policy import decision
   if not decision(old):raise ValueError('此任务不适合自动重试，请先核对失败原因。')
  if not (root/'teaching-proposal.json').is_file():raise ValueError('此历史任务没有完整冻结方案，请重新提出规则方案。')
  value=read(root/'teaching-proposal.json');proposal_root=DATA/'v2-proposals'/value['id']
  if old['pipeline']=='semantic_spatial_v2':
   from .semantic_spatial import start
   request=read(root/'request.json');new=start(value,proposal_root,visual=(root/'asset-request.json').exists(),texture=request.get('spatial_appearance_mode')=='texture')
  elif old['pipeline']=='semantic_open_v2':
   from .teaching_semantics import validate as validate_semantics
   validate_semantics(value.get('proposal',{}))
   from .semantic_open import start
   native=read(root/'output/browser-report.json') if (root/'output/browser-report.json').exists() else {}
   reuse=root/'output' if native.get('status')=='PASS' and old.get('failure_code') in ['RULE_RETENTION_UNVERIFIED','RULE_REPAIR_NO_CHANGE','NEEDS_EVIDENCE_REVIEW','TEACHING_SOURCE_REVIEW_REQUIRED','GAME_CONTENT_REVIEW_REQUIRED'] else None
   if reuse is None and old.get('failure_code')=='CODEX_USAGE_LIMIT' and (root/'request.json').exists():
    saved=read(root/'request.json').get('resume_authored_from')
    if saved:
     candidate=__import__('pathlib').Path(saved).resolve()
     if candidate.is_relative_to(JOBS.resolve()) and candidate.name=='output' and (candidate/'game-source.js').is_file():reuse=candidate
   new=start(value,proposal_root,visual=(root/'asset-request.json').exists(),resume_from=reuse,recovery_attempt=old.get('recovery_attempt',0)+1 if data.get('automatic') is True else 0,recovery_parent=ident)
  elif old['pipeline']=='semantic_visual_v1':
   from .semantic_pipeline import create
   new=create(value['parameters'])
  else:raise ValueError('此版本不支持冻结规则重试')
  fresh=JOBS/new['id'];save(fresh/'retry-provenance.json',{'from':ident,'proposal_id':value['id'],'rules_reinterpreted':False,'prior_failure_preserved':True});save(fresh/'teaching-proposal.json',value)
  old['retry_id']=new['id'];old['retry_ids']=old.get('retry_ids',[])+[new['id']];save(root/'job.json',old)
  if (root/'open-assets.json').exists() and new['state']=='awaiting_assets':
   from .open_visual import attach
   for asset_id,meta in read(root/'open-assets.json').items():
    source=(root/meta['file']).resolve()
    if not source.is_relative_to(root.resolve()):raise ValueError('历史素材路径无效')
    attach({'id':new['id'],'asset_id':asset_id,'png_base64':base64.b64encode(source.read_bytes()).decode(),'source_note':'按原规则重试，复用原任务素材。原说明：'+meta.get('source_note','')[:450]})
  from .server import public_job
  return public_job(fresh)
