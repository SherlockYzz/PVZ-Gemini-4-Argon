# -*- coding: utf-8 -*-
"""Planting validation and execution rules.
Controls grid occupancy, upgrades (Twin Sunflower, Gatling Pea, Cattail, Spikerock, Gloom-shroom),
water/land carrier requirements, and shovel refunds.
"""

from typing import Optional
from config.data_loader import t
from domain.spec.plants import PLANTS, PlacementRule
from domain.model.plant import Plant
from domain.model.world import World
from domain.model.session import Session


_UPGRADE_RULES = {
    PlacementRule.UPGRADE_SUN: ("sunflower", "combat.planting.upgrade_sun"),
    PlacementRule.UPGRADE_REPEATER: ("repeater", "combat.planting.upgrade_repeater"),
    PlacementRule.UPGRADE_SPIKEWEED: ("spikeweed", "combat.planting.upgrade_spikeweed"),
    PlacementRule.UPGRADE_FUMESHROOM: ("fumeshroom", "combat.planting.upgrade_fumeshroom"),
}


def can_plant(spec_id: str, col: int, row: int, world: World, session: Session) -> tuple[bool, str]:
    if spec_id not in PLANTS:
        return False, t("combat.planting.unknown_card")

    spec = PLANTS[spec_id]

    # 1. 阳光检查
    if world.sun < spec.cost:
        return False, t("combat.planting.insufficient_sun", cost=spec.cost, sun=world.sun)

    # 2. 冷却检查
    cd = session.seed_cooldowns.get(spec_id, 0.0)
    if cd > 0:
        return False, t("combat.planting.cooldown", cd=cd)

    # 3. 网格边界检查
    if col < 0 or col >= world.layout.cols or row < 0 or row >= world.layout.rows:
        return False, t("combat.planting.out_of_bounds")

    is_water_tile = world.layout.is_water_tile(col, row)
    is_roof = world.layout.is_roof
    has_grave = world.has_tombstone_at(col, row)
    has_ice = (col, row) in world.ice_trails
    existing_plant = world.get_plant_at(col, row)
    existing_carrier = world.get_carrier_at(col, row)
    existing_protector = world.get_protector_at(col, row)
    rule = spec.placement

    # 4. 墓碑吞噬者专用检验
    if rule == PlacementRule.GRAVE_ONLY:
        if not has_grave:
            return False, t("combat.planting.grave_only")
        if existing_plant:
            return False, t("combat.planting.tile_occupied")
        return True, ""

    # 5. 南瓜头外甲护盾检验（允许套在植物/载体/空地上，禁止墓碑/冰道/重甲/缺底座的水面与屋顶）
    if rule == PlacementRule.PROTECTOR:
        if has_grave:
            return False, t("combat.planting.no_protector_on_grave")
        if has_ice:
            return False, t("combat.planting.ice_trail_blocked")
        if existing_protector:
            return False, t("combat.planting.protector_occupied")
        if is_water_tile and not existing_carrier:
            return False, t("combat.planting.water_need_carrier")
        if is_roof and not existing_carrier:
            return False, t("combat.planting.roof_need_pot")
        return True, ""

    # 6. 升级植物判定
    if rule in _UPGRADE_RULES:
        req_base, err_key = _UPGRADE_RULES[rule]
        if existing_plant and existing_plant.spec_id == req_base:
            return True, ""
        return False, t(err_key)

    if rule == PlacementRule.UPGRADE_LILYPAD:
        if existing_carrier and not existing_plant:
            return True, ""
        return False, t("combat.planting.need_lilypad")

    # 7. 墓碑与冰道障碍拦截
    if has_grave:
        return False, t("combat.planting.tombstone_blocked")
    if has_ice:
        return False, t("combat.planting.ice_trail_blocked")

    # 8. 屋顶花盆底座检验
    if rule == PlacementRule.ROOF_CARRIER:
        if not is_roof:
            return False, t("combat.planting.pot_roof_only")
        if existing_carrier or existing_plant:
            return False, t("combat.planting.pot_occupied")
        return True, ""

    # 9. 水面专用植物（睡莲 / 缠绕水草 / 海蘑菇）
    if rule == PlacementRule.CARRIER:
        if not is_water_tile:
            return False, t("combat.planting.lilypad_water_only")
        if existing_carrier or existing_plant:
            return False, t("combat.planting.water_occupied")
        return True, ""

    if rule == PlacementRule.WATER_ONLY:
        if not is_water_tile:
            return False, t("combat.planting.water_only_tile", name=spec.name)
        if existing_carrier:
            return False, t("combat.planting.water_no_lilypad", name=spec.name)
        if existing_plant:
            return False, t("combat.planting.water_occupied")
        return True, ""

    # 10. 泳池格上的普通陆地植物（需睡莲承载）
    if is_water_tile:
        if rule == PlacementRule.AQUATIC:
            if existing_plant:
                return False, t("combat.planting.water_occupied")
            return True, ""
        if not existing_carrier:
            return False, t("combat.planting.water_need_carrier")
        if existing_plant:
            return False, t("combat.planting.lilypad_occupied")
        if spec_id in ("spikeweed", "potatomine", "spikerock"):
            return False, t("combat.planting.no_water_spikes")
        return True, ""

    # 11. 屋顶砖瓦格上的常规植物（需花盆承载）
    if is_roof:
        if not existing_carrier:
            return False, t("combat.planting.roof_need_pot")
        if existing_plant:
            return False, t("combat.planting.tile_occupied")
        return True, ""

    # 12. 普通陆地草坪格
    if existing_plant:
        return False, t("combat.planting.tile_occupied")

    return True, ""


def perform_plant(spec_id: str, col: int, row: int, world: World, session: Session) -> Optional[Plant]:
    allowed, _ = can_plant(spec_id, col, row, world, session)
    if not allowed:
        return None

    spec = PLANTS[spec_id]
    world.sun -= spec.cost
    session.seed_cooldowns[spec_id] = spec.cooldown

    cx, cy = world.layout.get_cell_center(col, row)

    # 升级植物统一替换当前格子植物并继承睡莲载体
    if spec.placement in _UPGRADE_RULES:
        existing = world.get_plant_at(col, row)
        carrier = existing.carrier if existing else None
        new_plant = Plant.create(spec_id, col, row, cx, cy, carrier=carrier)
        world.plants[(col, row)] = new_plant
        return new_plant

    if spec.placement == PlacementRule.UPGRADE_LILYPAD:
        existing_carrier = world.get_carrier_at(col, row)
        new_plant = Plant.create(spec_id, col, row, cx, cy, carrier=existing_carrier)
        world.plants[(col, row)] = new_plant
        return new_plant

    if spec.placement == PlacementRule.PROTECTOR:
        carrier = world.get_carrier_at(col, row)
        protector = Plant.create(spec_id, col, row, cx, cy, carrier=carrier)
        world.protectors[(col, row)] = protector
        return protector

    if spec.placement in (PlacementRule.CARRIER, PlacementRule.ROOF_CARRIER):
        carrier = Plant.create(spec_id, col, row, cx, cy)
        world.carriers[(col, row)] = carrier
        return carrier

    carrier = world.get_carrier_at(col, row)
    plant = Plant.create(spec_id, col, row, cx, cy, carrier=carrier)
    world.plants[(col, row)] = plant
    return plant


def shovel_plant(col: int, row: int, world: World, session: Session) -> bool:
    plant = world.get_plant_at(col, row)
    protector = world.get_protector_at(col, row)
    carrier = world.get_carrier_at(col, row)

    if not plant and not protector and not carrier:
        return False

    # 黄金阳光铲全额返还阳光（按 主植物 -> 外层南瓜头 -> 底层底座 顺序铲除）
    if "golden_shovel" in session.unlocked_artifacts:
        target = plant or protector or carrier
        cost = PLANTS[target.spec_id].cost
        world.sun += cost

    if plant:
        del world.plants[(col, row)]
    elif protector:
        del world.protectors[(col, row)]
    elif carrier:
        del world.carriers[(col, row)]

    return True
