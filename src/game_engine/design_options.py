"""Planning contracts: distinguish gameplay choices from cosmetic variation."""
from pydantic import BaseModel, ConfigDict, Field, model_validator
from typing import Literal


class GameplayOption(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: str = Field(min_length=1)
    player_actions: str = Field(min_length=1)
    rules_and_consequences: str = Field(min_length=1)
    feedback: str = Field(min_length=1)
    learning_connection: str = Field(min_length=1)
    experience: str = Field(min_length=1)
    difference_from_others: str = Field(min_length=1)


class VisualAsset(BaseModel):
    model_config = ConfigDict(extra='forbid')
    id: str = Field(min_length=1)
    purpose: Literal['background', 'character', 'prop', 'state_overlay']
    description: str = Field(min_length=1)
    interaction_role: str = Field(min_length=1)
    render_method: Literal['generated_bitmap', 'procedural']
    transparent: bool
    states: list[str] = Field(min_length=1)
    gameplay_constraints: list[str] = Field(min_length=1)
    fallback: str = Field(min_length=1)


class DesignExploration(BaseModel):
    model_config = ConfigDict(extra='forbid')
    options: list[GameplayOption] = Field(min_length=3, max_length=3)
    selected_id: str
    selection_reason: str = Field(min_length=1)
    assets: list[VisualAsset] = Field(min_length=1, max_length=12)

    @model_validator(mode='after')
    def check_choices(self):
        ids = [option.id for option in self.options]
        if len(set(ids)) != len(ids) or self.selected_id not in ids:
            raise ValueError('Select one of three uniquely identified options')
        signatures = {(x.player_actions.strip(), x.rules_and_consequences.strip(),
                       x.feedback.strip()) for x in self.options}
        if len(signatures) != 3:
            raise ValueError('Options must differ in actions, rules or feedback')
        if len({asset.id for asset in self.assets}) != len(self.assets):
            raise ValueError('Asset IDs must be unique')
        return self


EXPLORATION_RULE = '''先在exploration中提出三种适合原始需求的候选玩法，再选一个细化为本次design。
候选必须保留教师明确要求，在操作、规则后果或反馈上有实际差别，不得仅换角色、题材、颜色或多加积分。
若教师限定了核心机制，则比较该机制内的不同交互组织，不为追求差异偷换目标。
说明儿童能自主决定什么、会观察到什么，以及为什么选中该方案；机械字符串检查不代表玩法真正多样。
assets只描述选中方案的素材需求，当前阶段尚未调用图像模型。可将背景、角色、道具计划为generated_bitmap，
数量、长度、碰撞边界、放置槽和实时状态尽量procedural；写明透明背景、状态变化、交互用途与几何/数量等约束。
不要把可操作物体或教学关键属性烘焙进背景。每个素材提供程序绘制的fallback；当前实现必须使用fallback，
不能编造图片路径或声称已生成图片。不要因素材未生成改变玩法。'''
