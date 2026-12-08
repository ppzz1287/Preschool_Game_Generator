"""Persistent, bounded proposal jobs. Refreshing the UI never starts another model call."""
import hashlib,json,os,re,subprocess,sys,threading
from datetime import datetime
from uuid import uuid4
from .catalog import DATA,PROTOTYPE
from .storage import read,save

ROOT=DATA/'teacher-designs'
SESSION=uuid4().hex
LOCK=threading.Lock()
TIMEOUT=600

def public(root):
    job=read(root/'status.json')
    if job['state'] in ('queued','working') and job.get('session')!=SESSION:
        job.update(state='interrupted',message='服务已重启，这次方案未完成；需求和已有记录已保存，可以重新设计。')
        save(root/'status.json',job)
    result={k:v for k,v in job.items() if k not in ('session','owner_pid')}
    if job['state']=='ready':result['proposal']=read(DATA/'v2-proposals'/job['proposal_id']/'proposal.json')
    return result

def get(ident):
    if not isinstance(ident,str) or not re.fullmatch(r'design_[0-9a-f]{32}',ident):raise ValueError('方案任务编号无效。')
    return public(ROOT/ident)

def start(data):
    text=data.get('request');age=data.get('age_range')
    if not isinstance(text,str) or not 4<=len(text.strip())<=2000 or age not in ('3-4','4-5','5-6'):raise ValueError('请输入教学需求并选择年龄。')
    source=data.get('source_text','');preference=data.get('rendering_preference','2d_procedural')
    if not isinstance(source,str) or len(source)>4000 or (source.strip() and len(source.strip())<8):raise ValueError('指定资料原文应为8至4000字。')
    if preference not in ('auto','2d_procedural','3d_procedural'):raise ValueError('素材路径选择无效。')
    request={'request':text.strip(),'age_range':age,'source_text':source.strip(),'rendering_preference':preference}
    key=hashlib.sha256(json.dumps(request,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
    with LOCK:
        for root in ROOT.glob('design_*'):
            try:
                previous=public(root)
                if previous['state'] in ('queued','working'):
                    if previous['request_key']==key:return previous
                    raise RuntimeError('已有方案正在设计，请等待它结束后再提交另一份需求。')
            except (OSError,ValueError,KeyError):continue
        root=ROOT/('design_'+uuid4().hex);root.mkdir(parents=True)
        save(root/'request.json',request)
        save(root/'status.json',{'id':root.name,'state':'queued','stage':'queued','message':'需求已保存，正在准备设计。','request':request,'request_key':key,'session':SESSION,'owner_pid':os.getpid(),'started_at':datetime.now().isoformat(timespec='seconds'),'timeout_seconds':TIMEOUT})
        threading.Thread(target=run,args=(root,),daemon=True).start()
        return public(root)

def run(root):
    process=None
    try:
        with (root/'worker.log').open('w',encoding='utf-8') as log:
            process=subprocess.Popen([sys.executable,'-m',__package__+'.design_worker',str(root)],cwd=PROTOTYPE,stdout=log,stderr=log)
            try:process.wait(timeout=TIMEOUT)
            except subprocess.TimeoutExpired:
                if os.name=='nt':subprocess.run(['taskkill','/PID',str(process.pid),'/T','/F'],capture_output=True,timeout=15)
                else:process.kill()
                process.wait(timeout=15)
                job=read(root/'status.json');job.update(state='failed',stage='timeout',message='方案设计等待超过10分钟，已停止本轮处理。需求和中间记录已保留，请稍后重试。');save(root/'status.json',job);return
        job=read(root/'status.json')
        if job['state'] not in ('ready','failed'):
            job.update(state='failed',message='方案设计进程异常退出，需求和诊断记录已保存。');save(root/'status.json',job)
    except Exception as error:
        save(root/'worker-error.json',{'type':type(error).__name__,'detail':str(error)[:500]})
        job=read(root/'status.json');job.update(state='failed',message='方案服务暂时不可用，需求已保存，请稍后重试。');save(root/'status.json',job)
