"""All saved teacher generation tasks, independent of the recent-proposal picker."""
import re
from .catalog import JOBS
from .storage import read


def records(jobs):
    result=[]
    for job in jobs:
        ident=job.get('id','')
        if not isinstance(ident,str) or not re.fullmatch(r'run_[A-Za-z0-9_]+',ident):continue
        root=JOBS/ident
        if not str(job.get('pipeline','')).startswith('semantic_'):continue
        snapshot=root/'teaching-proposal.json'
        if not snapshot.is_file():continue
        try:
            proposal=read(snapshot)
            if not isinstance(proposal,dict):continue
            session=proposal.get('session') or {}
            title=None
            try:
                design=read(root/'output/design.json')
                title=design.get('title')
            except (OSError,ValueError,AttributeError):pass
            levels=session.get('levels') or []
            title=title or (levels[0].get('title') if levels else None) or proposal.get('learning_goal') or job.get('request') or '教学小游戏'
            state=job.get('state')
            ready=bool(job.get('play_url') and (job.get('pipeline')!='semantic_open_v2' or job.get('teacher_ready')))
            working=not job.get('recoverable') and (job.get('auto_recovery')=='starting' or state in ('queued','generating','planning','solving','assembling','checking','running'))
            match=re.match(r'run_(\d{4})(\d{2})(\d{2})_(\d{2})(\d{2})(\d{2})_',ident)
            date='{}-{}-{} {}:{}:{}'.format(*match.groups()) if match else ''
            row=dict(job)
            row.pop('play_url',None)
            row.update(title=str(title),request=proposal.get('teacher_request') or job.get('request',''),learning_goal=proposal.get('learning_goal',''),age_range=proposal.get('age_range'),level_count=len(levels) or None,created_at=date,record_status='ready' if ready else 'working' if working else 'unfinished')
            if ready:row['play_url']=job['play_url']
            result.append(row)
        except (OSError,ValueError,TypeError,AttributeError,IndexError):continue
    return sorted(result,key=lambda row:row['id'],reverse=True)
