"""Bounded automatic recovery. Failed artifacts never become playable by retrying."""
LIMIT=2
CONTINUE_CODES={
 'GAME_CONTENT_REVIEW_REQUIRED','TEACHING_SOURCE_REVIEW_REQUIRED',
 'NEEDS_EVIDENCE_REVIEW','RULE_RETENTION_UNVERIFIED','RULE_REPAIR_NO_CHANGE',
 'REAL_INPUT_CHECK_FAILED','GAMEPLAY_REPAIR_REAL_INPUT_CHECK_FAILED',
 'RULE_REPAIR_INPUT_CHECK_FAILED','CODEX_ROLE_TIMEOUT','CODEX_SERVICE_TIMEOUT',
 'GAME_SOURCE_CONTRACT_INVALID','MODEL_CALL_BUDGET_EXCEEDED',
}

def decision(job):
 attempt=job.get('recovery_attempt',0)
 if type(attempt)!=int or not 0<=attempt<LIMIT:return False
 code=job.get('failure_code','')
 if code is None:code=''
 if not isinstance(code,str):return False
 if code.startswith(('PLAN_CONTRACT_CONFLICT','TEST_PLAN_REQUIRES_REVIEW','SIGNAL_SUBJECT_MISMATCH')):return False
 if code in ('CODEX_USAGE_LIMIT','CODEX_LOGIN_REQUIRED','CODEX_CLI_NOT_FOUND') or code.startswith(('FROZEN_','RESUME_BOUND_','RESUME_SOURCE_CHANGED','RESUME_REQUEST_CHANGED','RESUME_KNOWLEDGE_CHANGED')):return False
 return (job.get('pipeline')=='semantic_open_v2' and job.get('state')=='failed'
         and (code in CONTINUE_CODES or job.get('failure_kind') in ('JSONDecodeError','ValidationError')))

def maybe_continue(root):
 from .semantic_pipeline import read,save
 job=read(root/'job.json')
 if not decision(job):return None
 job.update(auto_recovery='starting',message='正在自动继续修复，教学需求和已有内容会保留。')
 save(root/'job.json',job)
 try:
  from .workflow_recovery import retry
  result=retry({'id':root.name,'confirmed':True,'automatic':True})
  job=read(root/'job.json');job.update(auto_recovery='continued',retry_id=result['id'])
  save(root/'job.json',job)
  return result
 except Exception as error:
  job=read(root/'job.json');job.update(auto_recovery='stopped')
  save(root/'auto-recovery-error.json',{'type':type(error).__name__,'detail':str(error)[:500]})
  save(root/'job.json',job)
  return None
