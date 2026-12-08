import sys
from pathlib import Path
from .storage import read,save
from .semantic_intake import propose

def run(root):
    def progress(stage,proposal_id=None):
        job=read(root/'status.json')
        job.update(state='working',stage=stage,message={'retrieval':'正在查找教学依据。','interpretation':'正在确定教学目标和儿童角色。','proposal':'正在设计关卡和操作方式。','validation':'正在核对来源、年龄和关卡规则。'}.get(stage,'正在设计方案。'))
        if proposal_id:job['proposal_id']=proposal_id
        save(root/'status.json',job)
    try:
        result=propose(read(root/'request.json'),progress=progress)
        job=read(root/'status.json');job.update(state='ready',stage='ready',proposal_id=result['id'],message='方案已完成，请核看教学内容与玩法。');save(root/'status.json',job)
    except Exception as error:
        cause=error.__cause__ or error
        detail=str(cause)
        message='系统未能完成方案校验，需求与诊断记录已保存。可以打开已有方案，或稍后重新设计。'
        if any(x in detail for x in ('TIMEOUT','Timeout','超时')):message='模型服务等待超时，需求已保存，请稍后重试。'
        elif any(x in detail for x in ('USAGE_LIMIT','LOGIN_REQUIRED','CLI_NOT_FOUND')):message='模型服务目前不可用或额度受限，需求已保存，请联系现场协助人员。'
        elif type(cause).__name__ in ('ValidationError','JSONDecodeError'):message='模型返回的方案格式未能通过校验，需求已保存，请稍后重新设计。'
        save(root/'failure.json',{'type':type(cause).__name__,'detail':detail[:1000]})
        job=read(root/'status.json');job.update(state='failed',stage='failed',message=message);save(root/'status.json',job)

if __name__=='__main__':run(Path(sys.argv[1]))
