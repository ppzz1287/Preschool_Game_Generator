"""Illustrated game assets; do not promise photographic inputs."""
import json
import re

CAPABILITIES = {
    'visual_mode': 'drawn_illustration',
    'available': ['Phaser Graphics', 'Canvas绘制卡通纹理', '中文文字与符号'],
    'unavailable': ['真实照片', '实拍多视角照片', '外部图片下载', 'ComfyUI生图接入'],
}


def plan_errors(plan):
    errors = []
    from .teaching_semantics import validate
    try:validate(plan)
    except ValueError as error:errors.append(str(error))
    if plan.get('visual_mode') != CAPABILITIES['visual_mode']:
        errors.append('VISUAL_MODE_REQUIRED: visual_mode必须为drawn_illustration')
    # Check positive promises, allowing explicit statements that photos are excluded.
    text = json.dumps(plan, ensure_ascii=False)
    for sentence in re.split(r'[。；\n]', text):
        if re.search(r'照片|实拍|拍摄角度|拍摄视角|照片级', sentence) and not re.search(r'不使用|不用|禁止|无需|不提供|不要求|不采用|不依赖|没有', sentence):
            errors.append('UNAVAILABLE_PHOTO_ASSETS: 改为可绘制的卡通插画及典型形态比较')
            break
    return errors
from .teaching_semantics import POLICY as SEMANTIC_POLICY
POLICY = SEMANTIC_POLICY + '''美术产品约束：不使用真实照片、实拍图片或照片级写实素材；使用轮廓明确、特征可辨的卡通插画。水果等教学对象保留正确的典型形状、颜色和关键结构。不得自行增加真实照片、跨拍摄视角照片辨认等必需目标，也不得在评审或修复中要求换成真实照片。按当前分支实际素材能力设计：Phaser通用二维分支当前由代码绘制图形和纹理，没有接入ComfyUI图片生成，不得承诺会调用生图或取得未提供的外部素材。区分程序绘图和AI生图，不能将平面旋转宣称为真实三维视角变化。保留辨认、比较、纠错及适合目标的多关卡任务。'''


PROCEDURAL_POLICY = """本次全部素材仅由参数化程序绘制。禁止图片模型、ComfyUI、外部图片、base64栅格图和图片加载。使用Phaser Graphics/几何形状与Canvas生成纹理。将颜色、尺寸、视角、道路/横道/角色位置集中为参数，人物、车辆、信号、道路分别使用可复用绘制函数。可见形状、点击区、移动路线和规则判断共享同一几何参数；不要独立猜测坐标。场景采用一致视角，人物穿着明确并有鞋；成人与幼儿身形可分辨。先确认信号控制对象。仅行人信号灯使用站立/迈步人形；车辆使用车辆信号灯或无行人图案的灯牌，禁止用行人绿灯指挥车辆前行。只亮当前信号，其余灯暗；图案和灯态来自同一状态。斑马线、行人位置及过街动画共享路线，错误时角色留在安全区域。用留白、层次、描边、配色和适量装饰形成完整街景，不用大段文字按钮代替游戏。支持多场景和角色动画，不使用固定PNG展示适配器。"""


def procedural_source_errors(code):
    patterns = [r'\b(?:fetch|XMLHttpRequest|Image)\s*\(', r'\.load\s*\.', r'data:image/', r'https?://', r'\bloadTexture\s*\(']
    return ['PROCEDURAL_EXTERNAL_ASSET_FORBIDDEN'] if any(re.search(p, code) for p in patterns) else []
