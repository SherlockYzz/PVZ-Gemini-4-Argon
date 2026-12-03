# -*- coding: utf-8 -*-
"""Plant specifications and behavior recipes for all 40 authentic plants.
Data-driven design: loads numerical specs from `config/game_data.json`
and localized names/tips from `config/texts.json`.
"""

from dataclasses import dataclass
from enum import Enum, auto
from typing import Optional
from config.data_loader import load_game_data, load_texts


class PlacementRule(Enum):
    LAND_ONLY = auto()          # 仅限陆地草坪
    WATER_ONLY = auto()         # 仅限泳池水面（如睡莲、缠绕水草、海蘑菇）
    AQUATIC = auto()            # 水陆两栖
    CARRIER = auto()            # 水面承载平台（睡莲）
    ROOF_CARRIER = auto()       # 屋顶栽培器皿（花盆）
    PROTECTOR = auto()          # 外层套壳护甲（南瓜头）
    GRAVE_ONLY = auto()         # 墓碑专用（墓碑吞噬者）
    UPGRADE_SUN = auto()        # 升级自向日葵（双子向日葵）
    UPGRADE_REPEATER = auto()   # 升级自双发射手（机枪射手）
    UPGRADE_LILYPAD = auto()    # 升级自睡莲（猫尾草）
    UPGRADE_SPIKEWEED = auto()  # 升级自地刺（地刺王）
    UPGRADE_FUMESHROOM = auto() # 升级自大喷菇（忧郁菇）


class BehaviorKind(Enum):
    PRODUCER = auto()        # 定时产生阳光
    SHOOTER = auto()         # 水平直射子弹
    LOBBER = auto()          # 抛物线投掷子弹
    MELEE = auto()           # 近战攻击 / 吞食 / 水底拖拽
    EXPLODER = auto()        # 触发或延迟范围爆破
    DEFENDER = auto()        # 高生命值屏障
    AURA = auto()            # 区域穿透持续伤害
    HOMING = auto()          # 全场追踪制导
    SPECIAL = auto()         # 独特机制（火炬、寒冰菇、三叶草、杨桃、魅惑、大蒜）


@dataclass(frozen=True)
class BehaviorSpec:
    kind: BehaviorKind
    interval: float = 1.4
    first_interval: Optional[float] = None
    damage: float = 20.0
    bullet_type: str = "pea"
    freeze: bool = False
    burst_count: int = 1
    rows_spread: int = 0
    area_radius: float = 0.0
    produce_sun: int = 25
    delay: float = 0.0
    butter_chance: float = 0.0
    butter_damage: float = 55.0


@dataclass(frozen=True)
class PlantSpec:
    id: str
    name: str
    cost: int
    cooldown: float
    max_hp: float
    placement: PlacementRule
    behavior: BehaviorSpec
    tip: str
    upgrade_from: Optional[str] = None


def _build_plants() -> dict[str, PlantSpec]:
    raw_plants = load_game_data().get("plants", {})
    text_plants = load_texts().get("plants", {})
    registry: dict[str, PlantSpec] = {}
    for pid, cfg in raw_plants.items():
        b_cfg = cfg["behavior"]
        t_cfg = text_plants.get(pid, {})
        registry[pid] = PlantSpec(
            id=pid,
            name=t_cfg.get("name", pid),
            cost=int(cfg["cost"]),
            cooldown=float(cfg["cooldown"]),
            max_hp=float(cfg["max_hp"]),
            placement=PlacementRule[cfg["placement"]],
            behavior=BehaviorSpec(
                kind=BehaviorKind[b_cfg["kind"]],
                interval=float(b_cfg.get("interval", 1.4)),
                first_interval=float(b_cfg["first_interval"]) if b_cfg.get("first_interval") is not None else None,
                damage=float(b_cfg.get("damage", 20.0)),
                bullet_type=str(b_cfg.get("bullet_type", "pea")),
                freeze=bool(b_cfg.get("freeze", False)),
                burst_count=int(b_cfg.get("burst_count", 1)),
                rows_spread=int(b_cfg.get("rows_spread", 0)),
                area_radius=float(b_cfg.get("area_radius", 0.0)),
                produce_sun=int(b_cfg.get("produce_sun", 25)),
                delay=float(b_cfg.get("delay", 0.0)),
                butter_chance=float(b_cfg.get("butter_chance", 0.0)),
                butter_damage=float(b_cfg.get("butter_damage", 55.0)),
            ),
            tip=t_cfg.get("tip", ""),
            upgrade_from=cfg.get("upgrade_from"),
        )
    return registry


PLANTS: dict[str, PlantSpec] = _build_plants()
