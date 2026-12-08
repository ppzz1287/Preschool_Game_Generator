"""The generator delivers visual tasks without spoken audio."""
import re

POLICY = '''产品约束：所有游戏不使用语音、配音、朗读、TTS或语音识别，不设计听订单、听指令、听音辨认、点击喇叭或麦克风操作。禁止 speechSynthesis、SpeechSynthesisUtterance、SpeechRecognition、webkitSpeechRecognition、录音及外部语音服务。任务、订单、规则和反馈必须通过持续可见的图示、实物数量、符号、动作示范和简短中文传达；默认成人伴读，但不能以伴读替代画面上的必要信息。不要把去掉语音变成长篇文字测验。订单可用水果图标与数量/点阵呈现，儿童仍需自行取物、计数、判断和纠错。保留适合原教学目标的多关卡与难度递进。实现和修复都遵守此约束；评审把语音依赖或缺少可见任务信息列为缺陷，不要求补语音。'''


def source_errors(code):
    """Reject speech browser APIs, including bracket access, before play checks."""
    forbidden = r'\b(?:speechSynthesis|SpeechSynthesisUtterance|(?:webkit)?SpeechRecognition|getUserMedia)\b'
    return ['SPEECH_DISABLED: 改为可见图示和简短文字，移除语音API及听音入口。'] if re.search(forbidden, code, re.I) else []


def install_model_policy():
    from model_gateway.flow import ModelClient, SYSTEMS
    from .visual_policy import POLICY as VISUAL_POLICY
    original = ModelClient.__call__
    if getattr(original, '_speech_policy', False):
        return
    def call(self, role, payload):
        if role in SYSTEMS and POLICY not in SYSTEMS[role]:
            SYSTEMS[role] += '\n' + POLICY
        if role in SYSTEMS and VISUAL_POLICY not in SYSTEMS[role]:
            SYSTEMS[role] += '\n' + VISUAL_POLICY
        return original(self, role, {**payload, 'speech_policy': POLICY, 'visual_policy': VISUAL_POLICY})
    call._speech_policy = True
    ModelClient.__call__ = call
