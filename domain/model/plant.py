# -*- coding: utf-8 -*-
"""Plant entity model.
Represents an instantiated plant on the lawn or pool grid.
"""

from dataclasses import dataclass
from typing import Optional
from domain.spec.plants import PlantSpec, PLANTS


@dataclass
class Plant:
    spec_id: str
    col: int
    row: int
    x: float
    y: float
    hp: float
    max_hp: float
    carrier: Optional["Plant"] = None  # 例如下方的睡莲载体
    is_carrier: bool = False           # 是否为水面载体平台

    # 行为与动作计时器
    timer: float = 0.0                 # 射击/产阳光/攻击冷却计时
    sub_timer: float = 0.0             # 连发间隔计时器
    burst_remaining: int = 0           # 本轮剩余连发子弹数
    burst_target_row: int = 0          # 连发目标行
    burst_is_backward: bool = False    # 双向射手反向连发标记
    state: str = "idle"                # "idle", "attack", "chewing", "priming", "squash_jump", "cry", "blow", "tall"
    state_timer: float = 0.0           # 当前状态剩余时间或蓄力时间
    attack_anim_timer: float = 0.0     # 攻击动画持续时间
    magnet_cooldown: float = 0.0       # 磁力菇吸铁消化冷却时间
    grave_timer: float = 0.0           # 墓碑吞噬者咀嚼计时器

    # 锁定与位移插值字段
    start_x: float = 0.0               # 跳跃起跳前起始 X
    target_x: float = 0.0              # 落点目标 X（窝瓜 / 玉米加农炮）
    target_y: float = 0.0              # 落点目标 Y
    target_zombie_id: Optional[int] = None
    age: float = 0.0                   # 存活总时长
    scale: float = 1.0                 # 视觉弹跳缩放系数
    is_sleeping: bool = False

    @classmethod
    def create(cls, spec_id: str, col: int, row: int, x: float, y: float, carrier: Optional["Plant"] = None) -> "Plant":
        spec = PLANTS[spec_id]
        b_spec = spec.behavior
        init_timer = b_spec.first_interval if b_spec.first_interval is not None else b_spec.interval

        is_carrier = spec_id in ("lilypad", "flowerpot")
        init_state = "priming" if spec_id == "potatomine" else ("blow" if spec_id == "blover" else "idle")
        init_state_timer = b_spec.delay if spec_id == "potatomine" else 0.0
        init_grave_timer = (b_spec.delay or 3.2) if spec_id == "gravebuster" else 0.0

        return cls(
            spec_id=spec_id,
            col=col,
            row=row,
            x=x,
            y=y,
            hp=spec.max_hp,
            max_hp=spec.max_hp,
            carrier=carrier,
            is_carrier=is_carrier,
            timer=init_timer,
            state=init_state,
            state_timer=init_state_timer,
            grave_timer=init_grave_timer,
            start_x=x,
        )

    @property
    def spec(self) -> PlantSpec:
        return PLANTS[self.spec_id]

    @property
    def is_alive(self) -> bool:
        return self.hp > 0

    def take_damage(self, amount: float) -> bool:
        """扣除植物生命值，返回是否阵亡。"""
        self.hp -= amount
        if self.hp <= 0:
            self.hp = 0
            return True
        return False

    def heal(self, amount: float) -> None:
        self.hp = min(self.max_hp, self.hp + amount)
