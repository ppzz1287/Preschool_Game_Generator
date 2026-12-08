"""Catch explicit mismatches between a teaching symbol and its controlled actor."""
import re

POLICY='''教学概念必须正确，不能只核对是否照着方案实现。交通信号必须先区分控制对象：车辆使用车辆信号灯或不含行人图案的红绿灯牌；站立/迈步人形仅用于行人信号，不得把行人绿灯解释成车辆可行。不得靠“玩具车指挥牌”等标签重新定义真实符号的含义。涉及人车同场景时，明确各自看的信号及冲突通行状态，不能混用。冻结方案本身有知识性错误也须指出并停止放行，不能以实现符合错误方案判PASS。教材未提供的规则不得自行声称已获得来源支持。'''


def validate(value):
    rules=list(value.get('teaching_rules',value.get('rules',[])))
    if value.get('scene_description'):
        rules.append({'visual':value['scene_description'],'action':value.get('mechanics',''),'feedback':value.get('success_condition','')})
    for rule in rules:
        if isinstance(rule,str):rule={'visual':rule,'action':rule}
        if not isinstance(rule,dict):continue
        visual=str(rule.get('visual',''))
        if not re.search(r'站立人形|行走人形|迈步人形|行人(?:信号|红绿)灯',visual):
            continue
        behavior=str(rule.get('action',''))+'。'+str(rule.get('feedback',''))
        explicit=re.search(r'(?:人形|图示)[^。]{0,60}(?:玩具车|车辆|小车)停走',visual)
        green_drives=re.search(r'绿灯[^。]{0,45}(?:拖|抓)[^。]{0,8}(?:玩具车|车辆|小车|车)',behavior)
        if explicit or green_drives:
            raise ValueError('SIGNAL_SUBJECT_MISMATCH: 行人图示不能作为车辆红停绿行的信号；请改为车辆信号灯，或按来源改为行人任务。')
