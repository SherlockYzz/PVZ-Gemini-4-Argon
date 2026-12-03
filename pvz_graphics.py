# -*- coding: utf-8 -*-
"""PVZ 原版高清素材管理与极致性能平滑渲染引擎。
包含全部 52 种植物、25 种僵尸、52 张卡牌、阳光、子弹、墓碑、冰道与推车的正版纹理加载、
动画帧流转、冰冻色调滤镜与脚底精准锚定。
"""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import pygame

ASSETS_DIR = Path(__file__).parent / "assets"

_PLANT_FRAMES: Dict[str, Dict[str, List[pygame.Surface]]] = {}
_ZOMBIE_FRAMES: Dict[str, Dict[str, List[pygame.Surface]]] = {}
_CARD_SURFACES: Dict[str, pygame.Surface] = {}
_ITEM_SURFACES: Dict[str, pygame.Surface] = {}
_MAP_SURFACES: Dict[str, pygame.Surface] = {}
_SUN_FRAMES: List[pygame.Surface] = []

_SCALED_CACHE: Dict[Tuple[int, int, int], pygame.Surface] = {}
_FROZEN_CACHE: Dict[int, pygame.Surface] = {}
_ALPHA_CACHE: Dict[Tuple[int, int], pygame.Surface] = {}
_SUN_SCALED_CACHE: Dict[Tuple[int, int], pygame.Surface] = {}


def _load_png(path: Path) -> Optional[pygame.Surface]:
    if not path.exists():
        return None
    try:
        surf = pygame.image.load(str(path))
        try:
            return surf.convert_alpha()
        except Exception:
            return surf
    except Exception:
        return None


def init_graphics() -> None:
    """预加载全部核心贴图并按动作类型建立有序索引。"""
    if not ASSETS_DIR.exists():
        return

    _PLANT_FRAMES.clear()
    _ZOMBIE_FRAMES.clear()
    _CARD_SURFACES.clear()
    _ITEM_SURFACES.clear()
    _MAP_SURFACES.clear()
    _SCALED_CACHE.clear()
    _FROZEN_CACHE.clear()
    _ALPHA_CACHE.clear()
    _SUN_SCALED_CACHE.clear()

    # 1. 卡牌
    cards_dir = ASSETS_DIR / "cards"
    if cards_dir.exists():
        for card_file in cards_dir.glob("card_*.png"):
            plant_name = card_file.stem.replace("card_", "")
            surf = _load_png(card_file)
            if surf:
                _CARD_SURFACES[plant_name] = surf

    # 2. 物品与子弹
    items_dir = ASSETS_DIR / "items"
    if items_dir.exists():
        for item_file in items_dir.glob("*.png"):
            surf = _load_png(item_file)
            if surf:
                _ITEM_SURFACES[item_file.stem] = surf

        sun_dir = items_dir / "sun"
        if sun_dir.exists():
            frames = []
            for i in range(30):
                f = sun_dir / f"sun_{i}.png"
                if f.exists():
                    s = _load_png(f)
                    if s:
                        frames.append(s)
            if frames:
                _SUN_FRAMES.clear()
                _SUN_FRAMES.extend(frames)

    # 3. 植物序列帧
    plants_dir = ASSETS_DIR / "plants"
    if plants_dir.exists():
        for p_type_dir in plants_dir.iterdir():
            if not p_type_dir.is_dir():
                continue
            p_type = p_type_dir.name
            _PLANT_FRAMES[p_type] = {}
            for png_file in p_type_dir.glob("*.png"):
                parts = png_file.stem.rsplit("_", 1)
                action = parts[0]
                surf = _load_png(png_file)
                if surf:
                    _PLANT_FRAMES[p_type].setdefault(action, []).append(
                        (int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0, surf)
                    )
            for action in _PLANT_FRAMES[p_type]:
                _PLANT_FRAMES[p_type][action].sort(key=lambda x: x[0])
                _PLANT_FRAMES[p_type][action] = [s for _, s in _PLANT_FRAMES[p_type][action]]

    # 4. 僵尸序列帧
    zombies_dir = ASSETS_DIR / "zombies"
    if zombies_dir.exists():
        for z_type_dir in zombies_dir.iterdir():
            if not z_type_dir.is_dir():
                continue
            z_type = z_type_dir.name
            _ZOMBIE_FRAMES[z_type] = {}
            for png_file in z_type_dir.glob("*.png"):
                parts = png_file.stem.rsplit("_", 1)
                action = parts[0]
                surf = _load_png(png_file)
                if surf:
                    _ZOMBIE_FRAMES[z_type].setdefault(action, []).append(
                        (int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0, surf)
                    )
            for action in _ZOMBIE_FRAMES[z_type]:
                _ZOMBIE_FRAMES[z_type][action].sort(key=lambda x: x[0])
                _ZOMBIE_FRAMES[z_type][action] = [s for _, s in _ZOMBIE_FRAMES[z_type][action]]


def _get_scaled(surf: pygame.Surface, target_w: int, target_h: int) -> pygame.Surface:
    key = (id(surf), target_w, target_h)
    cached = _SCALED_CACHE.get(key)
    if cached is None:
        try:
            if surf.get_bitsize() not in (24, 32):
                surf = surf.convert_alpha()
            cached = pygame.transform.smoothscale(surf, (target_w, target_h))
        except Exception:
            cached = pygame.transform.scale(surf, (target_w, target_h))
        _SCALED_CACHE[key] = cached
    return cached


def _get_frozen(surf: pygame.Surface) -> pygame.Surface:
    key = id(surf)
    cached = _FROZEN_CACHE.get(key)
    if cached is None:
        cached = surf.copy()
        tint = pygame.Surface(surf.get_size(), pygame.SRCALPHA)
        tint.fill((125, 205, 245, 255))
        cached.blit(tint, (0, 0), special_flags=pygame.BLEND_RGBA_MULT)
        _FROZEN_CACHE[key] = cached
    return cached


def _get_alpha_surf(surf: pygame.Surface, alpha: int) -> pygame.Surface:
    if alpha >= 255:
        return surf
    key = (id(surf), alpha)
    cached = _ALPHA_CACHE.get(key)
    if cached is None:
        cached = surf.copy()
        cached.set_alpha(alpha)
        _ALPHA_CACHE[key] = cached
    return cached


def get_card_surface(plant_type: str, target_size: Optional[Tuple[int, int]] = None) -> Optional[pygame.Surface]:
    surf = _CARD_SURFACES.get(plant_type)
    if surf is None:
        aliases = {
            "repeater": "repeaterpea",
            "threepeater": "threepeashooter",
        }
        alias = aliases.get(plant_type)
        if alias:
            surf = _CARD_SURFACES.get(alias)
    if surf is None:
        return None
    if target_size and surf.get_size() != target_size:
        return _get_scaled(surf, target_size[0], target_size[1])
    return surf


def get_sun_frame(time_value: float, radius: float = 24.0) -> Optional[pygame.Surface]:
    if not _SUN_FRAMES:
        return None
    fps = 12.0
    idx = int(time_value * fps) % len(_SUN_FRAMES)
    surf = _SUN_FRAMES[idx]
    size = int(radius * 2.3)
    key = (idx, size)
    cached = _SUN_SCALED_CACHE.get(key)
    if cached is None:
        cached = pygame.transform.smoothscale(surf, (size, size))
        _SUN_SCALED_CACHE[key] = cached
    return cached


def get_mower_surface(target_size: Tuple[int, int] = (64, 52), is_pool: bool = False) -> Optional[pygame.Surface]:
    key = "pool_cleaner" if is_pool else "car"
    surf = _ITEM_SURFACES.get(key) or _ITEM_SURFACES.get("car")
    if surf:
        return _get_scaled(surf, target_size[0], target_size[1])
    return None


def get_item_surface(name: str, target_size: Optional[Tuple[int, int]] = None) -> Optional[pygame.Surface]:
    """按名称获取场景道具或障碍贴图（如 tombstone 墓碑、ice_trail 冰道）。"""
    surf = _ITEM_SURFACES.get(name)
    if surf is None:
        return None
    if target_size and surf.get_size() != target_size:
        return _get_scaled(surf, target_size[0], target_size[1])
    return surf


def get_bullet_surface(freeze: bool = False, size: int = 24, bullet_type: str = "pea") -> Optional[pygame.Surface]:
    type_map = {
        "star": ("star", int(size * 1.15), int(size * 1.15)),
        "mushroom": ("bullet_mushroom", size, size),
        "shroom": ("bullet_mushroom", size, size),
        "fume": ("fume_bullet", int(size * 1.6), int(size * 1.2)),
        "icy_fume": ("icy_fume_bullet", int(size * 1.7), int(size * 1.25)),
        "gloom": ("gloom_bullet", int(size * 1.6), int(size * 1.2)),
        "fire_pea": ("fire_pea", int(size * 1.35), int(size * 1.35)),
        "firepea": ("fire_pea", int(size * 1.35), int(size * 1.35)),
        "cabbage": ("cabbage", int(size * 1.25), int(size * 1.2)),
        "kernel": ("kernel", int(size * 0.95), int(size * 1.05)),
        "butter": ("butter", int(size * 1.3), int(size * 1.1)),
        "melon": ("melon", int(size * 1.4), int(size * 1.15)),
        "winter_melon": ("winter_melon", int(size * 1.4), int(size * 1.2)),
        "wintermelon": ("winter_melon", int(size * 1.4), int(size * 1.2)),
        "spike": ("cattail_spike", int(size * 1.3), int(size * 0.8)),
        "cattail_spike": ("cattail_spike", int(size * 1.3), int(size * 0.8)),
        "cactus_spike": ("cactus_spike", int(size * 1.35), int(size * 0.75)),
        "cactus_air": ("cactus_spike", int(size * 1.35), int(size * 0.75)),
        "cob_missile": ("cob_missile", int(size * 2.5), int(size * 1.25)),
        "cob": ("cob_missile", int(size * 2.5), int(size * 1.25)),
        "lotus_missile": ("lotus_missile", int(size * 1.9), int(size * 1.0)),
        "magic_card": ("magic_card", int(size * 0.9), int(size * 1.25)),
        "card": ("magic_card", int(size * 0.9), int(size * 1.25)),
        "pea_ice": ("pea_ice", size, size),
        "snowpea": ("pea_ice", size, size),
        "pea": ("pea_normal", size, size),
        "pea_normal": ("pea_normal", size, size),
    }
    if bullet_type in type_map:
        key, w, h = type_map[bullet_type]
    elif freeze or bullet_type in ("snowpea", "pea_ice"):
        key, w, h = "pea_ice", size, size
    else:
        key, w, h = "pea_normal", size, size
    surf = _ITEM_SURFACES.get(key)
    if surf:
        return _get_scaled(surf, w, h)
    return None


def get_map_surface(theme: str, target_size: Tuple[int, int] = (1200, 760)) -> Optional[pygame.Surface]:
    if theme in _MAP_SURFACES:
        return _MAP_SURFACES[theme]
    path = ASSETS_DIR / "maps" / f"{theme}.png"
    if path.exists():
        surf = _load_png(path)
        if surf:
            scaled = _get_scaled(surf, target_size[0], target_size[1])
            _MAP_SURFACES[theme] = scaled
            return scaled
    return None


# 全部 48 种植物的高度与脚底偏移配置 (target_h, foot_dy)
# 所有贴图均已按 union_bbox 紧致裁切且脚底贴底边，因此 foot_dy 控制脚底在格子中心下的落点
_PLANT_METRICS: Dict[str, Tuple[int, float]] = {
    "sunflower": (84, 34.0),
    "peashooter": (82, 34.0),
    "wallnut": (84, 35.0),
    "snowpea": (82, 34.0),
    "potatomine": (54, 34.0),
    "repeater": (84, 34.0),
    "threepeater": (90, 35.0),
    "squash": (74, 34.0),
    "cherrybomb": (84, 34.0),
    "chomper": (98, 36.0),
    "puffshroom": (56, 34.0),
    "sunshroom": (66, 34.0),
    "fumeshroom": (84, 34.0),
    "scaredyshroom": (76, 34.0),
    "spikeweed": (40, 36.0),
    "hypnoshroom": (78, 34.0),
    "iceshroom": (76, 34.0),
    "doomshroom": (88, 35.0),
    "jalapeno": (86, 35.0),
    "lilypad": (56, 30.0),
    "tanglekelp": (68, 28.0),
    "blover": (82, 34.0),
    "cabbagepult": (86, 34.0),
    "kernelpult": (84, 34.0),
    "melonpult": (92, 35.0),
    "wintermelon": (96, 35.0),
    "torchwood": (88, 35.0),
    "tallnut": (116, 36.0),
    "garlic": (70, 34.0),
    "starfruit": (76, 32.0),
    "twinsunflower": (88, 35.0),
    "gatlingpea": (88, 34.0),
    "cattail": (82, 30.0),
    "spikerock": (48, 36.0),
    "gloomshroom": (86, 34.0),
    "splitpea": (82, 34.0),
    "cobcannon": (98, 35.0),
    "magicshroom": (82, 34.0),
    "agave": (90, 35.0),
    "laserbean": (84, 34.0),
    "pumpkin": (68, 36.0),
    "cactus": (90, 35.0),
    "plantern": (90, 35.0),
    "magnetshroom": (84, 34.0),
    "gravebuster": (86, 36.0),
    "flowerpot": (56, 36.0),
    "seashroom": (56, 30.0),
    "icyfume": (86, 34.0),
    "snowrepeater": (86, 34.0),
    "bigchomper": (106, 36.0),
    "tenmannut": (118, 36.0),
    "lotusroot": (84, 34.0),
}


def render_plant_sprite(
    surface: pygame.Surface,
    plant_type: str,
    center: Tuple[float, float],
    scale: float,
    time_value: float,
    hp_ratio: float = 1.0,
    age: float = 10.0,
    plant: Any = None,
    alpha: int = 255,
    action_override: Optional[str] = None,
) -> bool:
    """使用原版纯净透明序列帧渲染植物，脚底与阴影精确贴齐格子中心。"""
    actions = _PLANT_FRAMES.get(plant_type)
    if not actions:
        return False

    action_key = "idle"
    fps = 10.0
    p_state = getattr(plant, "state", "idle") if plant else "idle"
    jump_lift = 0.0
    size_mult = 1.0

    if action_override and action_override in actions:
        action_key = action_override
    elif plant_type in ("wallnut", "tallnut", "pumpkin"):
        if hp_ratio <= 0.33 and "cracked2" in actions:
            action_key = "cracked2"
        elif hp_ratio <= 0.66 and "cracked1" in actions:
            action_key = "cracked1"
    elif plant_type == "cactus":
        if p_state == "tall" and "tall" in actions:
            action_key = "tall"
            size_mult = 1.28
        elif plant and getattr(plant, "attack_anim_timer", 0.0) > 0 and "attack" in actions:
            action_key = "attack"
            fps = 14.0
    elif plant_type == "potatomine":
        if p_state == "priming" and "init" in actions:
            action_key = "init"
            size_mult = 0.68
        elif "armed" in actions:
            action_key = "armed"
            fps = 12.0
    elif plant_type in ("chomper", "bigchomper"):
        if p_state == "chewing" and "digest" in actions:
            action_key = "digest"
            fps = 8.0
        elif p_state == "attack" and "attack" in actions:
            action_key = "attack"
            fps = 14.0
    elif plant_type == "squash":
        if p_state == "squash_jump":
            if "attack" in actions:
                action_key = "attack"
                fps = 14.0
                size_mult = 1.25
            rem = getattr(plant, "state_timer", 0.0)
            prog = min(1.0, max(0.0, 1.0 - rem / 0.45))
            jump_lift = math.sin(prog * math.pi) * 68.0
    elif plant_type == "sunshroom":
        if age < 30.0:
            if "small" in actions:
                action_key = "small"
            size_mult = 0.78
    elif plant_type == "scaredyshroom":
        if p_state == "cry" and "cry" in actions:
            action_key = "cry"
    elif plant_type == "blover":
        if p_state == "blow" and "blow" in actions:
            action_key = "blow"
            fps = 15.0
    elif plant_type == "garlic":
        if hp_ratio <= 0.65 and "bite" in actions:
            action_key = "bite"
    elif plant_type == "doomshroom":
        if plant and getattr(plant, "state_timer", 0.0) > 0.3 and "explode" in actions:
            action_key = "explode"
            fps = 16.0
    elif plant_type in ("cattail", "fumeshroom", "icyfume", "gloomshroom", "laserbean"):
        if plant and getattr(plant, "attack_anim_timer", 0.0) > 0 and "attack" in actions:
            action_key = "attack"
            fps = 14.0

    frames = actions.get(action_key) or actions.get("idle") or (list(actions.values())[0] if actions else None)
    if not frames:
        return False

    idx = int(time_value * fps) % len(frames)
    frame = frames[idx]

    base_w, base_h = frame.get_size()
    base_h_target, foot_dy = _PLANT_METRICS.get(plant_type, (84, 34.0))
    target_h = max(12, int(base_h_target * scale * size_mult))
    target_w = max(12, int(base_w * (target_h / max(1, base_h))))
    # 针对过宽植物（如玉米加农炮、睡莲）限制最大宽度防止过度跨格
    if plant_type == "cobcannon":
        target_w = min(target_w, int(136 * scale))
    elif plant_type == "lilypad":
        target_w = max(target_w, int(92 * scale))
        target_h = int(52 * scale)

    scaled_frame = _get_scaled(frame, target_w, target_h)
    if alpha < 255:
        scaled_frame = _get_alpha_surf(scaled_frame, alpha)

    cx, cy = center
    foot_y = cy + foot_dy * scale

    # 脚底软阴影（水草与幽灵预览不绘深影）
    if alpha >= 200 and plant_type not in ("tanglekelp",):
        shadow_w = min(94, max(36, int(target_w * 0.72)))
        shadow_h = max(8, int(13 * scale))
        shadow = pygame.Surface((shadow_w, shadow_h), pygame.SRCALPHA)
        pygame.draw.ellipse(shadow, (20, 38, 24, 85), shadow.get_rect())
        surface.blit(shadow, (int(cx - shadow_w // 2), int(foot_y - shadow_h // 2)))

    draw_x = int(cx - target_w // 2)
    draw_y = int(foot_y - target_h - jump_lift)
    surface.blit(scaled_frame, (draw_x, draw_y))
    return True


def render_zombie_sprite(
    surface: pygame.Surface,
    zombie: Any,
    time_value: float,
    ground_y: float,
    alpha: int = 255,
    dy_offset: float = 0.0,
) -> bool:
    """使用原版纯净透明序列帧渲染全部 25 种僵尸及战损/异常状态。"""
    ztype = getattr(zombie, "ztype", "basic")
    type_map = {
        "basic": "basic",
        "flag": "flag",
        "cone": "cone",
        "bucket": "bucket",
        "runner": "runner",
        "newspaper": "newspaper",
        "pole": "pole",
        "ducky": "ducky",
        "cone_ducky": "cone_ducky",
        "bucket_ducky": "bucket_ducky",
        "snorkel": "snorkel",
        "dolphin": "dolphin",
        "gargantuar": "gargantuar",
        "imp": "imp",
        "balloon": "balloon",
        "jackbox": "jackbox",
        "digger": "digger",
        "screendoor": "screendoor",
        "trash": "trash",
        "football": "football",
        "black_football": "black_football",
        "backup": "backup",
        "dancing": "dancing",
        "zomboni": "zomboni",
        "jalapeno_zombie": "jalapeno_zombie",
    }
    dir_name = type_map.get(ztype, "basic")

    # 路障、铁桶、铁栅门、垃圾桶僵尸护具被打碎/被磁力吸走后降级为普通外观；泳圈僵尸降级为纯泳圈
    shield_hp = getattr(zombie, "shield_hp", 0.0)
    if ztype in ("cone", "bucket", "screendoor", "trash") and shield_hp <= 0:
        dir_name = "basic"
    elif ztype in ("cone_ducky", "bucket_ducky") and shield_hp <= 0:
        dir_name = "ducky"

    actions = _ZOMBIE_FRAMES.get(dir_name) or _ZOMBIE_FRAMES.get("basic")
    if not actions:
        return False

    is_eating = bool(getattr(zombie, "eating", False))
    enraged = getattr(zombie, "is_enraged", False)
    is_jumping = getattr(zombie, "vaulting", False)
    z_hp_ratio = getattr(zombie, "hp", 1.0) / max(1.0, getattr(zombie, "max_hp", 1.0))

    action_key = "walk"
    fps = 10.0

    if dir_name == "zomboni":
        if z_hp_ratio <= 0.33 and "damaged2" in actions:
            action_key = "damaged2"
        elif z_hp_ratio <= 0.66 and "damaged1" in actions:
            action_key = "damaged1"
        else:
            action_key = "walk"
        fps = 10.0
    elif dir_name == "dancing":
        if 0.0 < getattr(zombie, "summon_timer", 99.0) <= 0.6 and "summon" in actions:
            action_key = "summon"
            fps = 12.0
        elif is_eating and "attack" in actions:
            action_key = "attack"
            fps = 11.0
        else:
            action_key = "walk"
            fps = 10.0
    elif dir_name in ("pole", "dolphin"):
        if is_jumping and "jump" in actions:
            action_key = "jump"
            fps = 14.0
        elif is_eating and "attack" in actions:
            action_key = "attack"
            fps = 11.0
        else:
            action_key = "walk"
            fps = 12.0 if not getattr(zombie, "has_vaulted", False) else 9.0
    elif dir_name == "newspaper":
        if enraged:
            action_key = "enraged_attack" if is_eating and "enraged_attack" in actions else "enraged_walk"
            fps = 14.0
        else:
            action_key = "attack" if is_eating and "attack" in actions else "walk"
            fps = 9.0
    elif dir_name in ("football", "black_football"):
        if shield_hp <= 0:
            action_key = "attacknohelmet" if is_eating and "attacknohelmet" in actions else "walknohelmet"
            fps = 12.0
        else:
            action_key = "attack" if is_eating and "attack" in actions else "walk"
            fps = 12.0
    elif dir_name == "gargantuar":
        if not getattr(zombie, "has_imp", True):
            action_key = "attacknoimp" if is_eating and "attacknoimp" in actions else "walknoimp"
        else:
            action_key = "attack" if is_eating and "attack" in actions else "walk"
        fps = 10.0
    elif dir_name == "balloon":
        if getattr(zombie, "flying", False) and "fly" in actions:
            action_key = "fly"
            fps = 10.0
        elif is_eating and "attack" in actions:
            action_key = "attack"
            fps = 11.0
        else:
            action_key = "walk"
            fps = 9.0
    elif dir_name == "jackbox":
        if getattr(zombie, "jackbox_opening", False) and "open" in actions:
            action_key = "open"
            fps = 14.0
        elif is_eating and "attack" in actions:
            action_key = "attack"
            fps = 11.0
        else:
            action_key = "walk"
            fps = 11.0
    elif dir_name == "digger":
        if getattr(zombie, "underground", False) and "dig" in actions:
            action_key = "dig"
            fps = 14.0
        elif is_eating and "attack" in actions:
            action_key = "attack"
            fps = 11.0
        else:
            action_key = "walk"
            fps = 10.0
    elif dir_name == "snorkel":
        submerged = getattr(zombie, "submerged", True)
        if is_eating and "attack" in actions:
            action_key = "attack"
            fps = 11.0
        elif submerged and "swim" in actions:
            action_key = "swim"
            fps = 9.0
        else:
            action_key = "walk"
            fps = 9.0
    else:
        if is_eating and "attack" in actions:
            action_key = "attack"
            fps = 11.0
        else:
            action_key = "walk"
            fps = 9.0

    frames = actions.get(action_key) or actions.get("walk") or list(actions.values())[0]
    if not frames:
        return False

    phase = getattr(zombie, "phase", 0.0)
    idx = int((time_value * fps) + phase * 2.0) % len(frames)
    frame = frames[idx]

    if getattr(zombie, "slow_timer", 0.0) > 0 or getattr(zombie, "freeze_timer", 0.0) > 0:
        frame = _get_frozen(frame)

    # 魅惑僵尸或破土掉头向右走的矿工需水平翻转朝右
    is_hypno = getattr(zombie, "hypnotized", False)
    walk_dir = getattr(zombie, "walk_dir", -1)
    if is_hypno or walk_dir > 0:
        frame = pygame.transform.flip(frame, True, False)

    bw, bh = frame.get_size()
    if ztype == "gargantuar":
        target_h = 168
    elif ztype == "zomboni":
        target_h = 136
    elif ztype == "imp":
        target_h = 68
    elif ztype == "balloon" and getattr(zombie, "flying", False):
        target_h = 148
    elif ztype == "balloon":
        target_h = 114
    else:
        target_h = 116
    target_w = max(20, int(bw * (target_h / max(1, bh))))
    scaled = _get_scaled(frame, target_w, target_h)

    if alpha < 255:
        scaled = _get_alpha_surf(scaled, alpha)

    vault_y = 0.0
    if ztype in ("pole", "dolphin") and is_jumping:
        prog = min(1.0, max(0.0, getattr(zombie, "vault_progress", 0.0)))
        vault_y = -math.sin(prog * math.pi) * (65.0 if ztype == "pole" else 75.0)

    if ztype == "snorkel" and getattr(zombie, "submerged", True) and not is_eating:
        dy_offset += 20.0

    balloon_y = 0.0
    if ztype == "balloon" and getattr(zombie, "flying", False):
        balloon_y = -10.0 + math.sin(time_value * 3.5 + phase) * 3.5

    # 地表阴影或水面水波
    is_in_water = getattr(zombie, "is_water", False)
    if alpha >= 200 and not getattr(zombie, "underground", False):
        if is_in_water:
            ripple_w = int(54 + math.sin(time_value * 5.0 + phase) * 4)
            ripple = pygame.Surface((ripple_w, 12), pygame.SRCALPHA)
            pygame.draw.ellipse(ripple, (170, 225, 255, 115), ripple.get_rect(), width=2)
            surface.blit(ripple, (int(zombie.x - ripple_w // 2), int(ground_y - 6)))
        else:
            shadow_w = 104 if ztype == "zomboni" else 82 if ztype == "gargantuar" else 38 if ztype == "imp" else 56
            shadow = pygame.Surface((shadow_w, 14), pygame.SRCALPHA)
            pygame.draw.ellipse(shadow, (20, 36, 24, 90), shadow.get_rect())
            surface.blit(shadow, (int(zombie.x - shadow_w // 2), int(ground_y - 5)))

    draw_x = int(zombie.x - target_w // 2)
    draw_y = int(ground_y - target_h + 4 + vault_y + balloon_y + dy_offset)

    # 矿工遁地：绘制泥土翻滚与半截挖掘露头
    if ztype == "digger" and getattr(zombie, "underground", False):
        for di in range(5):
            dx = zombie.x - 22 + di * 11 + math.sin(time_value * 14 + di) * 3
            dy = ground_y - 5 + math.cos(time_value * 11 + di) * 3
            pygame.draw.circle(surface, (118, 76, 36), (int(dx), int(dy)), 7)
            pygame.draw.circle(surface, (165, 110, 52), (int(dx - 2), int(dy - 2)), 4)
    else:
        surface.blit(scaled, (draw_x, draw_y))
        if is_hypno and alpha >= 180:
            glow_surf = pygame.Surface((target_w, target_h), pygame.SRCALPHA)
            glow_a = int(50 + 22 * math.sin(time_value * 7.0))
            pygame.draw.ellipse(glow_surf, (255, 120, 240, glow_a), glow_surf.get_rect())
            surface.blit(glow_surf, (draw_x, draw_y), special_flags=pygame.BLEND_RGBA_ADD)

    # 黄油糊脸特写
    if getattr(zombie, "butter_timer", 0.0) > 0:
        butter_surf = _ITEM_SURFACES.get("butter")
        if butter_surf:
            b_scaled = _get_scaled(butter_surf, 34, 28)
            surface.blit(b_scaled, (int(zombie.x - 17), int(ground_y - target_h * 0.72 + vault_y)))

    # 统一生命值血条（含护盾）
    total_curr = getattr(zombie, "total_current_hp", 0.0)
    total_max = getattr(zombie, "total_max_hp", 0.0)
    damaged = total_curr < (total_max - 0.5)
    ratio = max(0.0, min(1.0, total_curr / max(1.0, total_max)))

    if not getattr(zombie, "dead", False) and damaged and alpha >= 100 and not getattr(zombie, "underground", False):
        if ztype == "gargantuar":
            bar_y = int(ground_y - 165 + vault_y)
            bar_w = 68
        elif ztype == "zomboni":
            bar_y = int(ground_y - 134)
            bar_w = 80
        elif ztype == "imp":
            bar_y = int(ground_y - 68)
            bar_w = 34
        elif ztype == "balloon" and getattr(zombie, "flying", False):
            bar_y = int(ground_y - 134 + balloon_y)
            bar_w = 48
        else:
            bar_y = int(ground_y - 104 + vault_y)
            bar_w = 48

        bar = pygame.Rect(int(zombie.x - bar_w // 2), bar_y, bar_w, 6)
        pygame.draw.rect(surface, (45, 30, 30), bar, border_radius=3)
        fill = bar.inflate(-2, -2)
        fill.width = int(fill.width * ratio)
        col = (97, 198, 92) if ratio > 0.55 else (241, 186, 58) if ratio > 0.25 else (226, 73, 59)
        if fill.width > 0:
            pygame.draw.rect(surface, col, fill, border_radius=2)

    return True
