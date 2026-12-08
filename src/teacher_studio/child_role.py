"""Keep broad traffic requests grounded in the child's pedestrian experience."""
import re

POLICY='''幼儿交通教学先确定儿童的真实生活角色。教师笼统说认识交通规则、红绿灯或交通安全时，默认儿童是有成人陪同的行人，优先选择同龄资料中的人行道行走、过街前等候、看行人信号、观察车流与安全通行等有来源支持的内容。不得因为检索命中“小司机”就把目标改为驾驶车辆、跟车距离、车辆转向选道或给前车让路。只有教师明确要求小司机、玩具车或车辆驾驶模拟时才采用司机角色。历史已生成方案不能覆盖当前需求。4—5岁先安排一个清楚的情境和少量判断，以角色走到何处、停下来、观察和再尝试体现学习，避免只点答案播放动画；绿灯不等于可不观察直接进入车道。目标和动作仍必须有给定来源依据，缺少依据时如实缩小范围，不编造引文。关卡数按实际目标决定，不为凑关卡增加驾驶内容。'''

def pedestrian_default(text):
    positive=re.sub(r'(?:不要|不用|不做|不涉及|不练习|不要求)[^，。；]{0,12}(?:小司机|驾驶|开车|玩具车|推车|操纵车辆|驾驶员)','',text)
    return bool(re.search(r'交通|红绿灯|过马路|人行道|信号灯',text) and not re.search(r'小司机|驾驶|开车|玩具车|推车|操纵车辆|驾驶员',positive))

def query(text):
    return text+' 儿童作为行人 成人陪同 人行道 行人信号灯 过街等候 观察车辆 安全过马路' if pedestrian_default(text) else text

def validate(text,design):
    if not pedestrian_default(text):return
    parts=[design.get('learning_goal',''),design.get('generated_brief',''),*design.get('observable_actions',[])]
    for objective in (design.get('teaching_plan') or {}).get('objectives',[]):
        parts.extend(objective.get(k,'') for k in ('knowledge','child_action','mechanism'))
    for rule in design.get('rules',[]):
        if isinstance(rule,dict):parts.append(rule.get('action',''))
    for level in (design.get('session') or {}).get('levels',[]):parts.append(level.get('action',''))
    clauses=re.split(r'[。；\n]', '。'.join(str(p) for p in parts))
    positive='。'.join(c for c in clauses if not re.search(r'不(?:涉及|采用|安排|练习|要求|教授|需要|包含)|无需|禁止|不得|不能|不用|不教',c))
    if re.search(r'驾驶|小司机|给前车|前车占用|跟车|车距|车辆之间|选[择中]?车道|(?:拖|抓|操纵)[^。；]{0,12}(?:玩具车|小车)|把[^。；]{0,8}(?:小车|玩具车)[^。；]{0,12}拖', positive):
        raise ValueError('CHILD_ROLE_MISMATCH: 笼统交通需求应以儿童行人经验设计，不能默认改成司机操控车辆。保留来源支持的步行、等候、观察与过街目标。')
