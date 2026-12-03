# -*- coding: utf-8 -*-
"""Zombie entity model.
Encapsulates state, armor/shield health, status effects (freeze, slow, butter, hypno),
and special actions (pole vault, dive, rage, digger, jackbox, balloon, gargantuar).
"""

import random
from dataclasses import dataclass
from typing import Optional, Any
from domain.spec.zombies import ZOMBIES


_ZOMBIE_ID_COUNTER = 0


def next_zombie_id() -> int:
    global _ZOMBIE_ID_COUNTER
    _ZOMBIE_ID_COUNTER += 1
    return _ZOMBIE_ID_COUNTER


@dataclass
class Zombie:
    id: int
    spec_id: str
    name: str
    row: int
    x: float
    y: float
    hp: float
    max_hp: float
    shield_hp: float
    shield_max_hp: float
    shield_type: Optional[str]
    speed: float
    base_speed: float
    damage: float
    is_water: bool = False

    # 状态控制计时器
    freeze_timer: float = 0.0          # 寒冰菇绝对冻结
    slow_timer: float = 0.0            # 50% 寒冰减速
    butter_timer: float = 0.0          # 黄油定身
    hypnotized: bool = False           # 被魅惑倒戈为友军
    flash_timer: float = 0.0           # 受击闪白反馈

    # 战斗与行动状态
    eating: bool = False
    target_plant: Optional[Any] = None
    eat_timer: float = 0.0
    walk_dir: int = -1                 # -1 向左走向房屋，+1 向右（魅惑友军或矿工破土包抄）

    # 特殊僵尸机制状态
    has_vaulted: bool = False
    vaulting: bool = False
    vault_progress: float = 0.0
    vault_start_x: float = 0.0
    vault_target_x: float = 0.0
    submerged: bool = False            # 潜水僵尸水下潜伏状态
    underground: bool = False          # 矿工僵尸地下潜行状态
    digger_stun_timer: float = 0.0     # 矿工破土眩晕计时
    is_enraged: bool = False           # 读报僵尸撕报暴怒模式
    has_imp: bool = True               # 巨人僵尸是否背着小鬼
    balloon_popped: bool = False       # 气球僵尸气球是否被刺破
    jackbox_timer: float = 0.0         # 小丑魔盒倒计时
    jackbox_opening: bool = False      # 小丑开盒预警标记
    summon_timer: float = 0.0          # 舞王僵尸召唤冷却计时
    jalapeno_timer: float = 0.0        # 辣椒僵尸引燃倒计时

    score: int = 10
    total_lifetime: float = 0.0
    phase: float = 0.0

    @classmethod
    def create(cls, spec_id: str, row: int, x: float, y: float) -> "Zombie":
        spec = ZOMBIES[spec_id]
        body_hp = spec.max_hp
        shield_hp = spec.shield_hp

        return cls(
            id=next_zombie_id(),
            spec_id=spec_id,
            name=spec.name,
            row=row,
            x=x,
            y=y,
            hp=body_hp,
            max_hp=body_hp,
            shield_hp=shield_hp,
            shield_max_hp=shield_hp,
            shield_type=spec.shield_type,
            speed=spec.speed,
            base_speed=spec.speed,
            damage=spec.damage,
            is_water=spec.is_water,
            submerged=spec.can_dive,
            underground=spec.can_dig,
            jackbox_timer=random.uniform(8.5, 13.0) if spec_id == "jackbox" else 0.0,
            summon_timer=random.uniform(2.5, 4.5) if spec_id == "dancing" else 0.0,
            jalapeno_timer=random.uniform(7.5, 11.0) if spec_id == "jalapeno_zombie" else 0.0,
            score=spec.score,
            phase=random.uniform(0.0, 3.14),
        )

    @property
    def is_alive(self) -> bool:
        return self.hp > 0

    @property
    def dead(self) -> bool:
        return self.hp <= 0

    @property
    def ztype(self) -> str:
        return self.spec_id

    @property
    def has_newspaper(self) -> bool:
        return self.spec_id == "newspaper" and self.shield_hp > 0

    @property
    def newspaper_hp(self) -> float:
        return self.shield_hp if self.spec_id == "newspaper" else 0.0

    @property
    def flying(self) -> bool:
        return self.spec_id == "balloon" and not self.balloon_popped

    @property
    def total_current_hp(self) -> float:
        return self.hp + max(0.0, self.shield_hp)

    @property
    def total_max_hp(self) -> float:
        return self.max_hp + self.shield_max_hp

    @property
    def health_ratio(self) -> float:
        """计算统一总生命值百分比（护盾+本体），保证血条全程平滑可见。"""
        if self.total_max_hp <= 0:
            return 0.0
        return max(0.0, min(1.0, self.total_current_hp / self.total_max_hp))

    @property
    def effective_speed(self) -> float:
        """计算受控制效果与狂暴影响后的当前移动速度。"""
        if self.freeze_timer > 0 or self.butter_timer > 0 or self.digger_stun_timer > 0 or self.jackbox_opening:
            return 0.0

        current = self.base_speed
        if self.is_enraged:
            current = self.base_speed * 2.6

        if self.slow_timer > 0:
            current *= 0.5

        return current

    def apply_damage(self, amount: float, bypass_shield: bool = False) -> tuple[float, bool]:
        """执行含护盾吸收与溢出的权威伤害结算。返回 (造成总伤害, 是否死亡)。"""
        self.flash_timer = 0.12

        if self.shield_hp > 0 and not bypass_shield:
            if self.shield_hp >= amount:
                self.shield_hp -= amount
                if self.spec_id == "balloon" and self.shield_hp <= 0:
                    self.balloon_popped = True
                return amount, False
            else:
                absorbed = self.shield_hp
                leftover = amount - absorbed
                self.shield_hp = 0.0
                if self.spec_id == "balloon":
                    self.balloon_popped = True
                if self.spec_id == "newspaper" and not self.is_enraged:
                    self.is_enraged = True
                self.hp -= leftover
                is_dead = self.hp <= 0
                if is_dead:
                    self.hp = 0.0
                return amount, is_dead

        self.hp -= amount
        is_dead = self.hp <= 0
        if is_dead:
            self.hp = 0.0
        return amount, is_dead

    def apply_freeze(self, duration: float) -> None:
        self.freeze_timer = max(self.freeze_timer, duration)

    def apply_slow(self, duration: float) -> None:
        self.slow_timer = max(self.slow_timer, duration)

    def apply_butter(self, duration: float) -> None:
        """玉米黄油强制定身。"""
        self.butter_timer = max(self.butter_timer, duration)
        self.eating = False

    def hypnotize(self) -> None:
        """魅惑僵尸叛变倒戈。"""
        self.hypnotized = True
        self.walk_dir = 1
        self.eating = False
        self.target_plant = None
        self.underground = False
        self.jackbox_opening = False
