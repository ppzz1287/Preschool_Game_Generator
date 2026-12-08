from pathlib import Path
import json,os,time
from typing import Literal
from pydantic import BaseModel,ConfigDict,Field
from .credentials import load_model_key
class ReviewIssue(BaseModel):
    model_config=ConfigDict(extra='forbid')
    target:str=Field(min_length=3)
    message:str=Field(min_length=4)
    acceptance_criterion:str=Field(min_length=4)

class Review(BaseModel):
    model_config=ConfigDict(extra='forbid')
    verdict:Literal['PASS_DRAFT','NEEDS_REVISION']
    issues:list[ReviewIssue]
    age_alignment_note:str=Field(min_length=3)
    curriculum_alignment_note:str=Field(min_length=3)
    teacher_review_required:Literal[True]

SYSTEMS={
    'educational_designer':'你是教学设计角色。根据年龄和课程候选原文确定活动与支持。不能引用其他年龄条目、把项目参数当国家标准或宣布候选已审校。不要以增加物品数代替学习活动变化。activity_steps必须依序observe/arrange/explain/extend，evidence依序teacher_observation/(分类placement_trace或排序ordering_trace)/teacher_observation/real_world_followup。mechanism选择classification或ordering；排序当前只支持三块同色木板按长短从短到长，不支持成长过程或自由排序。child_prompt适合孩子听成人读，简短具体；teacher_prompt区分屏幕与实物，不要求屏幕摸材质或滚动。curriculum_scope明确本次子目标及不覆盖的目标。只返回协议要求的JSON。',
    'game_designer':'你是游戏与场景设计角色。组件支持观察提示、两个分类收纳区、解释对话与实物延伸，白名单图像及点击/拖放/键盘放置。步骤由教学方案直接编译进游戏，不要另写或忽略步骤。新增ordering支持三块同色木板从短到长排到三个位置；当前不支持成长过程排序、照料、连续运动或屏幕触摸材质，不得将这些需求偷换成分类。不要更改教育数据。只返回单个场景 JSON。',
    'reviewer':'你是独立设计评审角色。依据本次年龄、课程原文、教学方案和场景规格检查教学行为、年龄支持及真实活动延伸。分类玩具不能冒充几何图形分类。你只看设计规格，尚未做实际画面评价。不能批准发布或代替教师审核。只返回评审 JSON。',
}

def save(path,data):
    temporary=path.with_suffix(path.suffix+'.tmp')
    temporary.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    os.replace(temporary,path)

class ModelClient:
    def __init__(self,run_dir,profile='multi_full',call_budget=6,max_tokens=4096,raw_roles=()):
        self.provider=os.environ.get('SHIJIE_MODEL_PROVIDER','deepseek')
        if self.provider not in ('deepseek','codex'):
            raise ValueError('UNKNOWN_MODEL_PROVIDER')
        if self.provider=='deepseek':
            from langchain.agents import create_agent
            from langchain_deepseek import ChatDeepSeek
            key=load_model_key() or ''
            if not key or not key.isascii() or any(c.isspace() for c in key):raise ValueError('MODEL_NOT_CONFIGURED')
            self.create_agent=create_agent
            model_name=os.environ.get('SHIJIE_DEEPSEEK_MODEL','deepseek-chat')
            thinking=os.environ.get('SHIJIE_DEEPSEEK_THINKING')
            model_options={'extra_body':{'thinking':{'type':thinking}}} if thinking else {}
            self.model=ChatDeepSeek(api_key=key,model=model_name,temperature=0,max_tokens=max_tokens,timeout=120,max_retries=0,**model_options)
        self.call_budget=call_budget
        self.raw_roles=set(raw_roles)
        self.profile=profile;self.agents={};self.history={};self.calls=[];self.run_dir=run_dir

    def __call__(self,role,payload):
        if len(self.calls)>=self.call_budget:raise ValueError('MODEL_CALL_BUDGET_EXCEEDED')
        identity=role if self.profile=='multi_full' else 'generalist'
        prompt=SYSTEMS[role] if identity==role else '你是单身份教育游戏设计者，连续执行教学设计、游戏设计与自检，不模拟其他角色。遵守当前任务协议，只返回 JSON。'
        if self.provider=='deepseek' and identity not in self.agents:
            self.agents[identity]=self.create_agent(model=self.model,tools=[],system_prompt=prompt,name=identity)
        conversation=list(self.history.get(identity,[]))
        conversation.append({'role':'user','content':json.dumps({'task':role,'instructions':SYSTEMS[role],**payload},ensure_ascii=False)})
        call={'role':role,'identity':identity,'provider':self.provider,'status':'STARTED'};self.calls.append(call);save(self.run_dir/'model-calls.json',self.calls)
        start=time.monotonic()
        try:
            if self.provider=='codex':
                from .codex_backend import run_role
                visual_candidates = ('browser/playing.png', 'browser/02_mistake.png', 'browser/03_complete.png', 'browser/failure.png',
                                     'desktop-scene.png', 'desktop-rotated.png', 'desktop-placement.png', 'phone-scene.png')
                browser_report_path = self.run_dir / 'browser-report.json'
                if browser_report_path.is_file():
                    try:
                        browser_passed = json.loads(browser_report_path.read_text(encoding='utf-8')).get('status') == 'PASS'
                    except (OSError, ValueError):
                        browser_passed = False
                    if browser_passed:
                        visual_candidates = tuple(n for n in visual_candidates if n != 'browser/failure.png')
                    else:
                        visual_candidates = ('browser/failure.png',) + tuple(n for n in visual_candidates if n not in ('browser/failure.png', 'browser/03_complete.png'))
                images = [self.run_dir / name for name in visual_candidates
                          if (self.run_dir / name).is_file()] if role.endswith('auditor') or role == 'focused_repair' else []
                content, metadata=run_role(prompt,conversation,role in self.raw_roles,images[:3])
                call.update(metadata)
                call['visual_evidence']=[str(path.relative_to(self.run_dir)) for path in images[:3]]
            else:
                response=self.agents[identity].invoke({'messages':conversation},config={'recursion_limit':4})['messages'][-1]
                content=response.content
                if not isinstance(content,str) or getattr(response,'tool_calls',None):raise ValueError('INVALID_ROLE_OUTPUT')
                call.update(usage=getattr(response,'usage_metadata',None),model=(getattr(response,'response_metadata',{}) or {}).get('model_name','deepseek-chat'),finish_reason=(getattr(response,'response_metadata',{}) or {}).get('finish_reason'))
            content=content.strip()
            (self.run_dir/f'role-response-{len(self.calls):02d}.txt').write_text(content,encoding='utf-8')
            if content.startswith('```'):content=content.split('\n',1)[1].rsplit('```',1)[0].strip()
            result={'html':content} if role in self.raw_roles else json.loads(content)
            self.history[identity]=conversation+[{'role':'assistant','content':content}]
            call.update(status='COMPLETED',seconds=time.monotonic()-start)
            return result
        except Exception as error:
            call.update(status='FAILED',error_type=type(error).__name__,seconds=time.monotonic()-start)
            raise
        finally:save(self.run_dir/'model-calls.json',self.calls)
