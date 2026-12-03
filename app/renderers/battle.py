# -*- coding: utf-8 -*-
"""Battlefield Renderer.
Draws lawn/pool/roof maps, ice trails, tombstones, cell hover ghost previews, mowers,
three-layer plant stacks (carrier -> pumpkin back -> main -> pumpkin front),
zombies, projectiles, dynamic fog with plantern spotlights, and wave banners.
"""

import math
import random
from typing import Optional
import pygame
from config.data_loader import get_balance
from domain.model.world import World
from domain.model.session import Session
from domain.spec.levels import LEVELS
from domain.spec.field_layout import FieldLayout, LAND_LAYOUT, POOL_LAYOUT, ROOF_LAYOUT
from domain.rules.planting import can_plant
from infra.sprites import get_sprites
from infra.pygame_fonts import get_font
import pvz_graphics


_BACKGROUND_CACHE: dict[str, pygame.Surface] = {}
_GRID_OVERLAY_CACHE: dict[str, pygame.Surface] = {}
_FOG_LIGHT_MASK_CACHE: dict[int, pygame.Surface] = {}
_FOG_BASE_CACHE: dict[tuple[int, int], pygame.Surface] = {}
_GLOW_SURFACE_CACHE: dict[str, pygame.Surface] = {}


def _get_glow_surface(kind: str) -> pygame.Surface:
    """缓存高频子弹与路灯花静态光晕 Surface，避免 60 FPS 每帧重复分配。"""
    if kind in _GLOW_SURFACE_CACHE:
        return _GLOW_SURFACE_CACHE[kind]
    if kind == "icy_fume":
        s = pygame.Surface((40, 34), pygame.SRCALPHA)
        pygame.draw.ellipse(s, (130, 220, 255, 80), (0, 0, 40, 34))
    elif kind == "magic_card":
        s = pygame.Surface((32, 36), pygame.SRCALPHA)
        pygame.draw.ellipse(s, (190, 80, 240, 75), (0, 0, 32, 36))
    elif kind == "firepea":
        s = pygame.Surface((36, 36), pygame.SRCALPHA)
        pygame.draw.circle(s, (255, 120, 20, 65), (18, 18), 16)
        pygame.draw.circle(s, (255, 200, 50, 110), (18, 18), 10)
    else:  # plantern
        s = pygame.Surface((86, 86), pygame.SRCALPHA)
        pygame.draw.circle(s, (255, 230, 120, 48), (43, 43), 38)
    _GLOW_SURFACE_CACHE[kind] = s
    return s


def _get_fog_base_surface(fog_w: int, fog_h: int) -> pygame.Surface:
    """缓存浓雾渐变底图，每帧仅拷贝后叠加路灯花驱雾扣减。"""
    key = (fog_w, fog_h)
    if key in _FOG_BASE_CACHE:
        return _FOG_BASE_CACHE[key]
    fog_surf = pygame.Surface((fog_w, fog_h), pygame.SRCALPHA)
    fade_w = min(64, fog_w)
    for fx in range(fade_w):
        a = int(214 * (fx / max(1, fade_w)) ** 1.2)
        pygame.draw.line(fog_surf, (206, 221, 230, a), (fx, 0), (fx, fog_h))
    if fog_w > fade_w:
        pygame.draw.rect(fog_surf, (212, 226, 234, 214), (fade_w, 0, fog_w - fade_w, fog_h))
    _FOG_BASE_CACHE[key] = fog_surf
    return fog_surf


def _get_fog_light_mask(radius: int) -> pygame.Surface:
    """预生成路灯花光滑连续径向驱雾遮罩（配合 BLEND_RGBA_SUB 丝滑抠亮视野）。"""
    r = max(32, int(radius))
    if r in _FOG_LIGHT_MASK_CACHE:
        return _FOG_LIGHT_MASK_CACHE[r]
    base_size = 64
    base = pygame.Surface((base_size, base_size), pygame.SRCALPHA)
    half = (base_size - 1) / 2.0
    for py in range(base_size):
        for px in range(base_size):
            dist = math.hypot(px - half, py - half) / half
            if dist < 1.0:
                falloff = (1.0 - dist * dist) ** 1.4
                base.set_at((px, py), (0, 0, 0, int(252 * falloff)))
    mask = pygame.transform.smoothscale(base, (r * 2, r * 2))
    _FOG_LIGHT_MASK_CACHE[r] = mask
    return mask


def _lerp_color(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def _draw_house_edge(surface: pygame.Surface, layout: FieldLayout) -> None:
    grid_x = layout.origin_x
    grid_y = layout.origin_y
    total_h = layout.rows * layout.cell_h + 28
    pygame.draw.rect(surface, (78, 59, 44), (0, grid_y - 14, grid_x, total_h))
    pygame.draw.rect(surface, (114, 88, 64), (0, grid_y - 14, grid_x - 12, total_h))
    for row in range(layout.rows):
        y = grid_y + row * layout.cell_h
        pygame.draw.rect(surface, (91, 70, 52), (grid_x - 18, y + 8, 12, layout.cell_h - 16), border_radius=3)
        pygame.draw.line(surface, (54, 40, 30), (0, y), (grid_x, y), 2)


def _draw_right_garden(surface: pygame.Surface, theme: str, layout: FieldLayout) -> None:
    fence_color = (196, 189, 162) if "night" not in theme else (120, 130, 125)
    shadow = (42, 68, 48)
    grid_right = layout.grid_right
    grid_y = layout.origin_y
    grid_bottom = grid_y + layout.rows * layout.cell_h
    for x in range(grid_right + 8, 1200 + 20, 26):
        pygame.draw.polygon(
            surface, shadow,
            [(x - 2, grid_y - 8), (x + 10, grid_y - 18), (x + 22, grid_y - 8), (x + 22, grid_bottom + 8), (x - 2, grid_bottom + 8)],
        )
        pygame.draw.polygon(
            surface, fence_color,
            [(x, grid_y - 10), (x + 10, grid_y - 20), (x + 20, grid_y - 10), (x + 20, grid_bottom + 6), (x, grid_bottom + 6)],
        )
    pygame.draw.line(surface, fence_color, (grid_right + 2, grid_y + 50), (1200, grid_y + 50), 6)
    pygame.draw.line(surface, fence_color, (grid_right + 2, grid_bottom - 60), (1200, grid_bottom - 60), 6)


def get_grid_overlay(layout: FieldLayout, is_pool: bool) -> pygame.Surface:
    key = f"{is_pool}_{layout.is_roof}_{layout.origin_x}_{layout.cell_w}_{layout.cell_h}"
    if key in _GRID_OVERLAY_CACHE:
        return _GRID_OVERLAY_CACHE[key]

    overlay = pygame.Surface((1200, 760), pygame.SRCALPHA)
    for c in range(layout.cols):
        for r in range(layout.rows):
            cx, cy, cw, ch = layout.get_cell_rect(c, r)
            if is_pool and r in layout.pool_rows:
                border_c = (120, 220, 255, 45)
            elif layout.is_roof:
                border_c = (110, 55, 35, 50)
            else:
                border_c = (35, 75, 35, 40)
            pygame.draw.rect(overlay, border_c, (cx, cy, cw, ch), 1)

    _GRID_OVERLAY_CACHE[key] = overlay
    return overlay


def get_procedural_background(theme: str, layout: Optional[FieldLayout] = None, is_pool: bool = False) -> pygame.Surface:
    if layout is None:
        if "roof" in theme:
            layout = ROOF_LAYOUT
        elif is_pool or "pool" in theme:
            layout = POOL_LAYOUT
        else:
            layout = LAND_LAYOUT
    key = f"{theme}_{layout.is_pool}_{layout.is_roof}_{layout.origin_x}_{layout.cell_w}_{layout.cell_h}"
    if key in _BACKGROUND_CACHE:
        return _BACKGROUND_CACHE[key]

    width, height = 1200, 760
    surface = pygame.Surface((width, height))
    grid_x = layout.origin_x
    grid_y = layout.origin_y
    cols = layout.cols
    rows = layout.rows
    cell_w = layout.cell_w
    cell_h = layout.cell_h
    grid_bottom = grid_y + rows * cell_h
    grid_right = layout.grid_right
    is_pool = layout.is_pool
    is_roof = layout.is_roof or ("roof" in theme)

    palettes = {
        "day": ((108, 185, 224), (205, 237, 244), (112, 188, 77), (95, 168, 65)),
        "dusk": ((219, 125, 78), (252, 203, 137), (142, 171, 72), (119, 149, 58)),
        "night": ((18, 32, 44), (43, 67, 85), (63, 122, 69), (48, 102, 57)),
        "pool_day": ((108, 185, 224), (205, 237, 244), (112, 188, 77), (95, 168, 65)),
        "pool_night": ((18, 32, 44), (43, 67, 85), (63, 122, 69), (48, 102, 57)),
        "roof": ((88, 166, 218), (195, 234, 248), (186, 102, 74), (164, 86, 62)),
        "roof_dusk": ((125, 62, 68), (242, 162, 95), (168, 86, 65), (146, 72, 54)),
    }
    sky_top, sky_bottom, grass_light, grass_dark = palettes.get(theme, palettes["day"])

    surface.fill(grass_dark)
    for y in range(0, grid_y):
        ratio = y / max(1, grid_y)
        pygame.draw.line(surface, _lerp_color(sky_top, sky_bottom, ratio), (0, y), (width, y))

    if "night" in theme:
        rng = random.Random(42)
        for _ in range(70):
            sx = rng.randint(0, width)
            sy = rng.randint(0, grid_bottom)
            pygame.draw.circle(surface, (245, 247, 218), (sx, sy), 1.5 if rng.random() > 0.5 else 1.0)
        pygame.draw.circle(surface, (255, 252, 214), (1040, 68), 28)
        pygame.draw.circle(surface, sky_top, (1054, 62), 26)
    elif theme in ("dusk", "roof_dusk"):
        sun_y = 114 if is_roof else 95
        sun_r1, sun_r2 = (26, 20) if is_roof else (38, 32)
        pygame.draw.circle(surface, (255, 172, 85), (960, sun_y), sun_r1)
        pygame.draw.circle(surface, (255, 232, 148), (960, sun_y), sun_r2)
    else:
        sun_y = 114 if is_roof else 58
        sun_r1, sun_r2, sun_r3 = (22, 16, 10) if is_roof else (34, 24, 16)
        pygame.draw.circle(surface, (255, 240, 130), (1080, sun_y), sun_r1)
        pygame.draw.circle(surface, (255, 215, 0), (1080, sun_y), sun_r2)
        pygame.draw.circle(surface, (255, 248, 180), (1080, sun_y), sun_r3)

    for c in range(cols):
        for r in range(rows):
            cx, cy, cw, ch = layout.get_cell_rect(c, r)
            cell_rect = pygame.Rect(cx, cy, cw, ch)
            if is_pool and r in layout.pool_rows:
                water_c = (52, 148, 204) if (c + r) % 2 == 0 else (42, 128, 182)
                pygame.draw.rect(surface, water_c, cell_rect)
                pygame.draw.rect(surface, (80, 180, 230), cell_rect, 1)
            elif is_roof:
                # 屋顶左 5 列为倾斜红瓦斜坡，右 4 列为平顶暖瓦
                slope_tint = (14, 8, 6) if c < 5 else (0, 0, 0)
                base_tile = grass_light if (c + r) % 2 == 0 else grass_dark
                tile_c = (
                    max(0, base_tile[0] - slope_tint[0]),
                    max(0, base_tile[1] - slope_tint[1]),
                    max(0, base_tile[2] - slope_tint[2]),
                )
                pygame.draw.rect(surface, tile_c, cell_rect)
                # 绘红瓦横纹质感
                for row_tile_y in (cy + ch // 3, cy + (2 * ch) // 3):
                    pygame.draw.line(surface, _lerp_color(tile_c, (70, 28, 18), 0.35), (cx + 2, row_tile_y), (cx + cw - 2, row_tile_y), 1)
                pygame.draw.rect(surface, _lerp_color(tile_c, (60, 24, 16), 0.25), cell_rect, 1)
            else:
                base = grass_light if (c + r) % 2 == 0 else grass_dark
                pygame.draw.rect(surface, base, cell_rect)
                pygame.draw.rect(surface, _lerp_color(base, (22, 50, 28), 0.16), cell_rect, 1)

    line_c = (115, 58, 38) if is_roof else (45, 96, 48)
    for r in range(rows + 1):
        y = grid_y + r * cell_h
        pygame.draw.line(surface, line_c, (grid_x - 10, y), (grid_right + 10, y), 2)
    for c in range(cols + 1):
        x = grid_x + c * cell_w
        if is_roof and c == 5:
            pygame.draw.line(surface, (215, 145, 108), (x, grid_y), (x, grid_bottom), 3)
        else:
            pygame.draw.line(surface, line_c, (x, grid_y), (x, grid_bottom), 1)

    _draw_house_edge(surface, layout)
    _draw_right_garden(surface, theme, layout)

    _BACKGROUND_CACHE[key] = surface
    return surface


def render_battle(
    surface: pygame.Surface,
    world: World,
    session: Session,
    mouse_pos: tuple[float, float],
) -> None:
    sprites = get_sprites()
    font_bold = get_font(18, bold=True)

    level_idx = session.current_level_idx
    level_spec = LEVELS[level_idx] if 0 <= level_idx < len(LEVELS) else LEVELS[0]
    theme = level_spec.theme

    ox, oy = world.shake.update(0.0)

    # 1. 背景草坪 / 泳池 / 屋顶地图（屋顶章节始终使用斜瓦屋面程序化背景以保持清晰瓦棱分区）
    map_surf = None if world.layout.is_roof else sprites.get_map(theme)
    if map_surf:
        surface.blit(map_surf, (ox, oy))
        surface.blit(get_grid_overlay(world.layout, level_spec.is_pool), (ox, oy))
    else:
        surface.blit(get_procedural_background(theme, world.layout), (ox, oy))

    # 1.5 冰车冰道与暗夜墓碑障碍
    for (ic, ir) in world.ice_trails:
        ix, iy, iw, ih = world.layout.get_cell_rect(ic, ir)
        ice_h = int(ih * 0.60)
        ice_y = iy + ih - ice_h - 6
        ice_surf = sprites.get_item("ice_trail", (iw + 4, ice_h))
        if ice_surf:
            tinted = ice_surf.copy()
            tinted.set_alpha(205)
            surface.blit(tinted, (ix - 2 + ox, ice_y + oy))
        else:
            ice_rect = pygame.Surface((iw, ice_h), pygame.SRCALPHA)
            ice_rect.fill((180, 235, 255, 155))
            surface.blit(ice_rect, (ix + ox, ice_y + oy))

    for (tc, tr) in world.tombstones:
        tx, ty, tw, th = world.layout.get_cell_rect(tc, tr)
        tomb_w, tomb_h = int(tw * 0.82), int(th * 0.88)
        tomb_surf = sprites.get_item("tombstone", (tomb_w, tomb_h))
        if tomb_surf:
            surface.blit(tomb_surf, (tx + (tw - tomb_w) // 2 + ox, ty + th - tomb_h - 4 + oy))
        else:
            pygame.draw.rect(surface, (110, 115, 120), (tx + 14 + ox, ty + 14 + oy, tw - 28, th - 20), border_radius=8)

    # 2. 网格悬停高亮与半透明幽灵种植预览
    mx, my = mouse_pos
    col, row = world.layout.pos_to_cell(mx, my)
    if col is not None and row is not None:
        cx, cy, cw, ch = world.layout.get_cell_rect(col, row)
        if session.active_shovel:
            hs = pygame.Surface((cw, ch), pygame.SRCALPHA)
            hs.fill((255, 100, 80, 90))
            surface.blit(hs, (cx + ox, cy + oy))
            pygame.draw.rect(surface, (255, 140, 120), (cx + ox, cy + oy, cw, ch), 2)
        elif session.active_seed_idx is not None and session.active_seed_idx < len(session.selected_seeds):
            spec_id = session.selected_seeds[session.active_seed_idx]
            allowed, _ = can_plant(spec_id, col, row, world, session)
            hs = pygame.Surface((cw, ch), pygame.SRCALPHA)
            hs.fill((120, 255, 100, 75) if allowed else (255, 80, 80, 80))
            surface.blit(hs, (cx + ox, cy + oy))
            pygame.draw.rect(surface, (180, 255, 140) if allowed else (255, 110, 100), (cx + ox, cy + oy, cw, ch), 2)
            if allowed:
                pcx, pcy = world.layout.get_cell_center(col, row)
                pvz_graphics.render_plant_sprite(
                    surface, spec_id, (pcx + ox, pcy + oy),
                    scale=1.0, time_value=world.game_time, alpha=135,
                )

    # 3. 割草机与泳池清扫车
    for m in world.mowers:
        if m.active:
            m_surf = sprites.get_mower(is_pool=m.is_pool)
            if m_surf:
                surface.blit(m_surf, (m.x - 32 + ox, m.y - 26 + oy))
            else:
                pygame.draw.rect(surface, (200, 50, 40), (m.x - 25 + ox, m.y - 20 + oy, 50, 40), border_radius=6)

    # 4 & 5. 按行序严格叠加三层植物：底座(睡莲/花盆) -> 南瓜头后壳 -> 主植物(+技能特效) -> 南瓜头前壳
    for r in range(world.layout.rows):
        for c in range(world.layout.cols):
            carrier = world.carriers.get((c, r))
            if carrier and carrier.is_alive:
                sprites.render_plant(
                    surface, carrier.spec_id, (carrier.x + ox, carrier.y + oy),
                    scale=carrier.scale, time_val=world.game_time,
                    hp_ratio=carrier.hp / max(1.0, carrier.max_hp), age=carrier.age, plant=carrier,
                )

            # 处于花盆底座内时微微上抬 8px 使植物与南瓜壳自然坐进花盆口
            carrier_lift = -8.0 if (carrier and carrier.is_alive and carrier.spec_id == "flowerpot") else 0.0

            prot = world.protectors.get((c, r))
            if prot and prot.is_alive:
                sprites.render_plant(
                    surface, prot.spec_id, (prot.x + ox, prot.y + oy + carrier_lift),
                    scale=prot.scale, time_val=world.game_time,
                    hp_ratio=prot.hp / max(1.0, prot.max_hp), age=prot.age, plant=prot,
                    action_override="back",
                )

            plant = world.plants.get((c, r))
            if plant and plant.is_alive:
                py_lift = oy + carrier_lift
                sprites.render_plant(
                    surface, plant.spec_id, (plant.x + ox, plant.y + py_lift),
                    scale=plant.scale, time_val=world.game_time,
                    hp_ratio=plant.hp / max(1.0, plant.max_hp), age=plant.age, plant=plant,
                )

                if plant.spec_id == "laserbean" and getattr(plant, "attack_anim_timer", 0.0) > 0:
                    beam_y = int(plant.y - 10 + py_lift)
                    beam_start_x = int(plant.x + 28 + ox)
                    beam_end_x = int(world.layout.grid_right + 40 + ox)
                    pygame.draw.line(surface, (70, 215, 255), (beam_start_x, beam_y), (beam_end_x, beam_y), 8)
                    pygame.draw.line(surface, (215, 250, 255), (beam_start_x, beam_y), (beam_end_x, beam_y), 3)

                if plant.spec_id == "magnetshroom" and getattr(plant, "magnet_cooldown", 0.0) > 0:
                    cd_max = float(get_balance("combat", "magnet_cooldown", 12.0))
                    cd_ratio = max(0.0, min(1.0, plant.magnet_cooldown / max(1.0, cd_max)))
                    pygame.draw.rect(surface, (45, 50, 65), (plant.x - 20 + ox, plant.y - 54 + py_lift, 40, 5), border_radius=2)
                    pygame.draw.rect(surface, (145, 200, 255), (plant.x - 20 + ox, plant.y - 54 + py_lift, int(40 * (1.0 - cd_ratio)), 5), border_radius=2)

                if plant.hp < plant.max_hp:
                    bar_w, bar_h = 46, 6
                    bx = plant.x - bar_w // 2 + ox
                    by = plant.y - 48 + py_lift
                    ratio = max(0.0, plant.hp / max(1.0, plant.max_hp))
                    pygame.draw.rect(surface, (30, 30, 30), (bx, by, bar_w, bar_h))
                    pygame.draw.rect(surface, (60, 220, 60), (bx, by, int(bar_w * ratio), bar_h))

            if prot and prot.is_alive:
                sprites.render_plant(
                    surface, prot.spec_id, (prot.x + ox, prot.y + oy + carrier_lift),
                    scale=prot.scale, time_val=world.game_time,
                    hp_ratio=prot.hp / max(1.0, prot.max_hp), age=prot.age, plant=prot,
                )
                if prot.hp < prot.max_hp:
                    bar_w, bar_h = 48, 5
                    bx = prot.x - bar_w // 2 + ox
                    by = prot.y + 34 + oy + carrier_lift
                    ratio = max(0.0, prot.hp / max(1.0, prot.max_hp))
                    pygame.draw.rect(surface, (45, 25, 10), (bx, by, bar_w, bar_h))
                    pygame.draw.rect(surface, (255, 165, 45), (bx, by, int(bar_w * ratio), bar_h))

    # 6. 僵尸（按行与 X 排序确保前后遮挡层次正确）
    font_warn = get_font(12, bold=True)
    sorted_zombies = sorted(world.zombies, key=lambda z: (z.row, -z.x))
    for z in sorted_zombies:
        if not z.is_alive:
            continue

        if z.hypnotized:
            pygame.draw.circle(surface, (200, 100, 255), (int(z.x + ox), int(z.y - 40 + oy)), 36, 3)

        sprites.render_zombie(surface, z, time_val=world.game_time, ground_y=z.y + oy)

        # 辣椒僵尸临爆前 3 秒绘制头顶脉冲警戒红环与倒计时
        if z.spec_id == "jalapeno_zombie" and not z.hypnotized:
            j_rem = getattr(z, "jalapeno_timer", 99.0)
            if 0.0 < j_rem <= 3.0:
                pulse_r = int(16 + 5 * math.sin(world.game_time * 16.0))
                wx, wy = int(z.x + ox), int(z.y - 118 + oy)
                pygame.draw.circle(surface, (255, 75, 45), (wx, wy), pulse_r, 3)
                w_lbl = font_warn.render(f"{j_rem:.1f}s", True, (255, 230, 110))
                surface.blit(w_lbl, (wx - w_lbl.get_width() // 2, wy - w_lbl.get_height() // 2))

    # 7. 子弹渲染（全面使用原版纯净贴图）
    for p in world.projectiles:
        if not p.alive:
            continue

        px, py = p.x + ox, p.y + oy

        if p.bullet_type == "star":
            star_surf = sprites.get_bullet("star", size=24)
            if star_surf:
                angle = (world.game_time * 360.0 + p.id * 45) % 360
                rot_star = pygame.transform.rotate(star_surf, -angle)
                surface.blit(rot_star, (px - rot_star.get_width() // 2, py - rot_star.get_height() // 2))
            else:
                pygame.draw.circle(surface, (255, 225, 60), (int(px), int(py)), 9)

        elif p.bullet_type in ("cob", "cob_missile"):
            b_surf = sprites.get_bullet("cob_missile", size=26)
            if b_surf:
                surface.blit(b_surf, (px - b_surf.get_width() // 2, py - b_surf.get_height() // 2))
            else:
                pygame.draw.ellipse(surface, (255, 210, 50), (px - 18, py - 10, 36, 20))

        elif p.bullet_type == "lotus_missile":
            glow_surf = pygame.Surface((46, 30), pygame.SRCALPHA)
            pygame.draw.ellipse(glow_surf, (255, 165, 35, 85), (0, 2, 34, 26))
            surface.blit(glow_surf, (px - 26, py - 15))
            b_surf = sprites.get_bullet("lotus_missile", size=24)
            if b_surf:
                surface.blit(b_surf, (px - b_surf.get_width() // 2, py - b_surf.get_height() // 2))
            else:
                pygame.draw.ellipse(surface, (255, 200, 50), (px - 18, py - 8, 36, 16))

        elif p.bullet_type in ("melon", "wintermelon", "winter_melon"):
            if p.bullet_type in ("wintermelon", "winter_melon"):
                glow = pygame.Surface((42, 42), pygame.SRCALPHA)
                pygame.draw.circle(glow, (120, 220, 255, 70), (21, 21), 18)
                surface.blit(glow, (px - 21, py - 21))
            b_surf = sprites.get_bullet(p.bullet_type, size=26)
            if b_surf:
                surface.blit(b_surf, (px - b_surf.get_width() // 2, py - b_surf.get_height() // 2))
            else:
                col = (140, 230, 255) if "winter" in p.bullet_type else (70, 170, 60)
                pygame.draw.circle(surface, col, (int(px), int(py)), 14)

        elif p.bullet_type in ("cabbage", "kernel", "butter", "fume", "icy_fume", "gloom"):
            if p.bullet_type == "icy_fume":
                surface.blit(_get_glow_surface("icy_fume"), (px - 20, py - 17))
            b_surf = sprites.get_bullet(p.bullet_type, size=28 if p.bullet_type == "icy_fume" else 24)
            if b_surf:
                surface.blit(b_surf, (px - b_surf.get_width() // 2, py - b_surf.get_height() // 2))
            else:
                pygame.draw.circle(surface, (140, 225, 255) if p.bullet_type == "icy_fume" else (180, 220, 120), (int(px), int(py)), 8)

        elif p.bullet_type in ("spike", "cattail_spike", "cactus_spike", "cactus_air"):
            b_surf = sprites.get_bullet("cactus_spike" if "cactus" in p.bullet_type else "spike", size=24)
            if b_surf:
                ang = -math.degrees(math.atan2(p.vy, p.vx)) if (p.vx or p.vy) else 0.0
                rot_sp = pygame.transform.rotate(b_surf, ang)
                surface.blit(rot_sp, (px - rot_sp.get_width() // 2, py - rot_sp.get_height() // 2))
            else:
                pygame.draw.line(surface, (100, 210, 90) if "cactus" in p.bullet_type else (220, 100, 140), (px - 8, py), (px + 8, py), 3)

        elif p.bullet_type in ("magic_card", "card"):
            surface.blit(_get_glow_surface("magic_card"), (px - 16, py - 18))
            b_surf = sprites.get_bullet("magic_card", size=24)
            if b_surf:
                surface.blit(b_surf, (px - b_surf.get_width() // 2, py - b_surf.get_height() // 2))
            else:
                pygame.draw.rect(surface, (250, 245, 235), (px - 9, py - 12, 18, 24), border_radius=3)

        else:
            is_fire = p.bullet_type in ("firepea", "fire_pea")
            is_freeze = p.bullet_type in ("snowpea", "pea_ice")

            if is_fire:
                surface.blit(_get_glow_surface("firepea"), (px - 18, py - 18))

            b_surf = sprites.get_bullet(p.bullet_type, is_freeze=is_freeze, size=24)
            if b_surf:
                surface.blit(b_surf, (px - b_surf.get_width() // 2, py - b_surf.get_height() // 2))
            else:
                col = (120, 220, 255) if is_freeze else (255, 120, 30) if is_fire else (140, 230, 60)
                pygame.draw.circle(surface, col, (int(px), int(py)), 8)

    # 8. 阳光渲染
    for s in world.suns:
        if s.state == "collected":
            continue
        sun_surf = sprites.get_sun(world.game_time + s.id, radius=s.radius)
        if sun_surf:
            surface.blit(sun_surf, (s.x - s.radius + ox, s.y - s.radius + oy))
        else:
            pygame.draw.circle(surface, (255, 235, 60), (int(s.x + ox), int(s.y + oy)), int(s.radius))

    # 8.5 暗夜浓雾遮罩（右半区丝滑渐入浓雾，覆盖到底部并被路灯花平滑圆形照亮）
    if world.has_fog and world.fog_clear_timer <= 0:
        fog_x0 = int(world.layout.grid_x + 4 * world.layout.cell_w)
        fog_y0 = 92
        fog_w = max(64, 1200 - fog_x0)
        fog_h = max(64, 760 - fog_y0)
        fog_surf = _get_fog_base_surface(fog_w, fog_h).copy()

        rad = int(float(get_balance("combat", "plantern_fog_radius", 240.0)))
        light_mask = _get_fog_light_mask(rad)
        for p in world.plants.values():
            if p.is_alive and p.spec_id == "plantern":
                lx = int(p.x - fog_x0 - rad)
                ly = int(p.y - fog_y0 - rad)
                fog_surf.blit(light_mask, (lx, ly), special_flags=pygame.BLEND_RGBA_SUB)

        surface.blit(fog_surf, (fog_x0 + ox, fog_y0 + oy))

        # 路灯花暖金微光光晕
        plantern_glow = _get_glow_surface("plantern")
        for p in world.plants.values():
            if p.is_alive and p.spec_id == "plantern":
                surface.blit(plantern_glow, (int(p.x - 43 + ox), int(p.y - 48 + oy)))

    # 9. 战斗粒子与漂浮文字
    for pt in world.particles:
        if pt.alive:
            if pt.kind == "slash":
                sx, sy = int(pt.x + ox), int(pt.y + oy)
                pygame.draw.line(surface, pt.color, (sx - 8, sy + 8), (sx + 8, sy - 8), 3)
            else:
                pygame.draw.circle(surface, pt.color, (int(pt.x + ox), int(pt.y + oy)), int(pt.size))

    for ft in world.floating_texts:
        if ft.alive:
            txt_surf = font_bold.render(ft.text, True, ft.color)
            txt_surf.set_alpha(ft.alpha)
            if ft.text.startswith("⚠") or "必须" in ft.text or "阳光" in ft.text or "冷却" in ft.text:
                tw, th = txt_surf.get_size()
                bg_rect = pygame.Rect(int(ft.x + ox - 8), int(ft.y + oy - 4), tw + 16, th + 8)
                badge_surf = pygame.Surface((bg_rect.width, bg_rect.height), pygame.SRCALPHA)
                badge_surf.fill((20, 15, 15, int(195 * (ft.alpha / 255.0))))
                surface.blit(badge_surf, bg_rect.topleft)
                pygame.draw.rect(surface, (255, 100, 80, int(220 * (ft.alpha / 255.0))), bg_rect, 1, border_radius=4)
            surface.blit(txt_surf, (ft.x + ox, ft.y + oy))

    # 10. 屏幕中央大波提示横幅
    if world.banner_timer > 0 and world.banner_text:
        banner_font = get_font(32, bold=True)
        b_lbl = banner_font.render(world.banner_text, True, (255, 85, 75))
        shadow_lbl = banner_font.render(world.banner_text, True, (25, 10, 10))
        bx = (1200 - b_lbl.get_width()) // 2
        by = 250
        panel = pygame.Surface((b_lbl.get_width() + 56, b_lbl.get_height() + 20), pygame.SRCALPHA)
        panel.fill((18, 12, 12, 175))
        pygame.draw.rect(panel, (255, 185, 65, 220), panel.get_rect(), 2, border_radius=10)
        surface.blit(panel, (bx - 28, by - 10))
        surface.blit(shadow_lbl, (bx + 2, by + 2))
        surface.blit(b_lbl, (bx, by))
