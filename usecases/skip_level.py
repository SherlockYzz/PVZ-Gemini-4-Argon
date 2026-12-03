# -*- coding: utf-8 -*-
"""Skip level use case.
Allows instant level skipping while guaranteeing that all previous level rewards
(plant blueprints, ancient artifacts, pool carriers) are automatically granted!
"""

from config.data_loader import t
from domain.model.world import World
from domain.model.session import Session
from domain.model.particle import FloatingText
from domain.spec.levels import LEVELS
from domain.spec.rewards import LEVEL_REWARDS, UNLOCK_ORDER
from usecases.start_level import start_level


def unlock_up_to_level(target_level_idx: int, session: Session) -> int:
    """追溯解锁目标关卡之前的所有植物图鉴、神器与卡槽，并返回规范化后的关卡索引。"""
    max_idx = len(LEVELS) - 1
    target_level_idx = max(0, min(max_idx, target_level_idx))
    level_spec = LEVELS[target_level_idx]

    # 1. 追溯发放之前所有前置关卡的植物与神器奖励
    for prev_idx in range(target_level_idx):
        reward = LEVEL_REWARDS.get(prev_idx)
        if reward:
            for p in reward.plants:
                session.unlocked_plants.add(p)
            if reward.artifact:
                session.unlocked_artifacts.add(reward.artifact)

    # 2. 满卡槽与无尽关全解锁保底（适配 51 关体系：4-1/31关获9槽，5-6/46关获10槽）
    if target_level_idx >= max_idx:
        session.unlocked_plants.update(UNLOCK_ORDER)
        session.unlocked_artifacts.add("master_belt")
        session.unlocked_artifacts.add("belt_9")
    elif target_level_idx >= 45:
        session.unlocked_artifacts.add("master_belt")
        session.unlocked_artifacts.add("belt_9")
    elif target_level_idx >= 30:
        session.unlocked_artifacts.add("belt_9")

    # 3. 泳池关保底睡莲，屋顶关保底花盆
    if level_spec.is_pool:
        session.unlocked_plants.add("lilypad")
    if level_spec.is_roof:
        session.unlocked_plants.add("flowerpot")

    # 4. 更新生涯最高纪录、当前关卡与主页聚焦章节
    session.highest_level = max(session.highest_level, target_level_idx)
    session.current_level_idx = target_level_idx
    session.menu_chapter_idx = level_spec.chapter
    return target_level_idx


def skip_to_level(target_level_idx: int, session: Session) -> World:
    """Instant level skip with full retroactive reward grants."""
    target_level_idx = unlock_up_to_level(target_level_idx, session)
    level_spec = LEVELS[target_level_idx]

    # 5. 智能刷新当前出战卡组
    unlocked_list = [p for p in UNLOCK_ORDER if p in session.unlocked_plants]
    max_slots = session.max_seed_slots

    current_deck = [p for p in session.selected_seeds if p in session.unlocked_plants]
    if level_spec.is_roof and "flowerpot" in unlocked_list and "flowerpot" not in current_deck:
        current_deck.insert(0, "flowerpot")
    if level_spec.is_pool and "lilypad" in unlocked_list and "lilypad" not in current_deck:
        current_deck.insert(0, "lilypad")

    if len(current_deck) < max_slots:
        sun_producer = "sunshroom" if "night" in level_spec.theme else "sunflower"
        if sun_producer in unlocked_list and sun_producer not in current_deck:
            current_deck.insert(0, sun_producer)

        staples = []
        if level_spec.has_fog and "plantern" in unlocked_list:
            staples.append("plantern")
        if level_spec.tombstone_count > 0 and "gravebuster" in unlocked_list:
            staples.append("gravebuster")
        staples.extend([
            "tenmannut", "bigchomper", "snowrepeater", "lotusroot",
            "wallnut", "pumpkin", "repeater", "threepeater", "kernelpult", "melonpult",
            "cattail", "blover", "fumeshroom", "icyfume", "splitpea", "squash", "cherrybomb",
        ])
        for staple in staples:
            if staple in unlocked_list and staple not in current_deck and len(current_deck) < max_slots:
                current_deck.append(staple)

        for p in unlocked_list:
            if p not in current_deck and len(current_deck) < max_slots:
                current_deck.append(p)

    session.selected_seeds = current_deck[:max_slots]

    # 6. 初始化战场
    world = start_level(target_level_idx, session)

    # 7. 弹出跃迁横幅
    msg = t("combat.floating.warp_banner", num=target_level_idx + 1, name=level_spec.name)
    world.floating_texts.append(
        FloatingText(
            text=msg,
            x=300,
            y=120,
            color=(255, 220, 50),
            lifetime=2.5,
            vy=-18.0,
        )
    )

    return world
