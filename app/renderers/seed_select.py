# -*- coding: utf-8 -*-
"""Seed Selection Screen Renderer.
Allows players to customize their plant deck from up to 52 unlocked blueprints (13x4 grid)
with live hover detail tooltips.
"""

from typing import Optional
import pygame
from config.data_loader import t
from domain.model.session import Session
from domain.spec.levels import LEVELS
from domain.spec.plants import PLANTS
from domain.spec.rewards import UNLOCK_ORDER
from infra.pygame_fonts import get_font
from infra.sprites import get_sprites


def render_seed_select(
    surface: pygame.Surface, session: Session, mouse_pos: tuple[float, float]
) -> dict[str, pygame.Rect]:
    surface.fill((30, 22, 16))

    font_large = get_font(25, bold=True)
    font_mid = get_font(18, bold=True)
    font_small = get_font(13, bold=True)
    sprites = get_sprites()

    buttons: dict[str, pygame.Rect] = {}
    mx, my = mouse_pos
    hovered_plant_id: Optional[str] = None

    lvl_idx = max(0, min(len(LEVELS) - 1, session.current_level_idx))
    lvl_spec = LEVELS[lvl_idx]
    lvl_prefix = t("menu.endless_prefix") if lvl_spec.is_endless else t("menu.level_prefix", num=lvl_idx + 1)
    t_surf = font_large.render(
        t("seed_select.title", prefix=lvl_prefix, name=lvl_spec.name, selected=len(session.selected_seeds), max_slots=session.max_seed_slots),
        True,
        (255, 230, 100),
    )
    surface.blit(t_surf, (1200 // 2 - t_surf.get_width() // 2, 14))

    warp_btn = pygame.Rect(1040, 14, 125, 36)
    buttons["open_warp"] = warp_btn
    pygame.draw.rect(surface, (40, 100, 120), warp_btn, border_radius=6)
    pygame.draw.rect(surface, (130, 215, 240), warp_btn, 2, border_radius=6)
    w_lbl = font_small.render(t("seed_select.btn_warp"), True, (255, 255, 255))
    surface.blit(w_lbl, (warp_btn.x + (warp_btn.width - w_lbl.get_width()) // 2, warp_btn.y + 9))

    # 顶部已选出战植物卡槽
    tray_rect = pygame.Rect(60, 56, 1080, 94)
    pygame.draw.rect(surface, (45, 34, 25), tray_rect, border_radius=8)
    pygame.draw.rect(surface, (140, 105, 60), tray_rect, 2, border_radius=8)

    slot_w = 64
    slot_h = 80
    slot_gap = 12
    start_x = tray_rect.x + (tray_rect.width - (session.max_seed_slots * (slot_w + slot_gap) - slot_gap)) // 2

    for i in range(session.max_seed_slots):
        sx = start_x + i * (slot_w + slot_gap)
        sy = tray_rect.y + 7
        s_rect = pygame.Rect(sx, sy, slot_w, slot_h)
        pygame.draw.rect(surface, (30, 20, 15), s_rect, border_radius=6)
        pygame.draw.rect(surface, (80, 60, 40), s_rect, 1, border_radius=6)

        if i < len(session.selected_seeds):
            spec_id = session.selected_seeds[i]
            buttons[f"tray_{i}"] = s_rect
            if s_rect.collidepoint(mx, my):
                hovered_plant_id = spec_id
            card_surf = sprites.get_card(spec_id, (slot_w, slot_h))
            if card_surf:
                surface.blit(card_surf, (sx, sy))
            else:
                pygame.draw.rect(surface, (60, 120, 50), s_rect, border_radius=6)
                name_lbl = font_small.render(spec_id[:4], True, (255, 255, 255))
                surface.blit(name_lbl, (sx + 4, sy + 6))
            if hovered_plant_id == spec_id and s_rect.collidepoint(mx, my):
                pygame.draw.rect(surface, (255, 240, 110), s_rect, 2, border_radius=6)

    if not session.selected_seeds:
        tip = font_mid.render(t("seed_select.empty_tray_hint"), True, (240, 220, 150))
        tip_bg = pygame.Surface((tip.get_width() + 24, tip.get_height() + 10), pygame.SRCALPHA)
        tip_bg.fill((25, 18, 12, 195))
        tx = tray_rect.centerx - tip.get_width() // 2
        ty = tray_rect.centery - tip.get_height() // 2
        surface.blit(tip_bg, (tx - 12, ty - 5))
        surface.blit(tip, (tx, ty))

    # 底部已解锁植物图鉴目录 (13 列 x 4 行，完整容纳全部 52 种植物) + 底部 Tooltip 属性栏
    cat_rect = pygame.Rect(60, 166, 1080, 480)
    pygame.draw.rect(surface, (40, 30, 22), cat_rect, border_radius=8)
    pygame.draw.rect(surface, (120, 90, 50), cat_rect, 2, border_radius=8)

    unlocked_list = [p for p in UNLOCK_ORDER if p in session.unlocked_plants]
    cols = 13
    card_w = 68
    card_h = 80
    gap_x = 12
    gap_y = 14
    cat_start_x = cat_rect.x + (cat_rect.width - (cols * (card_w + gap_x) - gap_x)) // 2
    cat_start_y = cat_rect.y + 18

    for idx, p_id in enumerate(unlocked_list):
        c = idx % cols
        r = idx // cols
        cx = cat_start_x + c * (card_w + gap_x)
        cy = cat_start_y + r * (card_h + gap_y)
        c_rect = pygame.Rect(cx, cy, card_w, card_h)

        is_chosen = p_id in session.selected_seeds
        is_hover = c_rect.collidepoint(mx, my)
        if is_hover:
            hovered_plant_id = p_id
        buttons[f"catalog_{p_id}"] = c_rect

        card_surf = sprites.get_card(p_id, (card_w, card_h))
        if card_surf:
            surface.blit(card_surf, (cx, cy))
        else:
            pygame.draw.rect(surface, (50, 90, 45), c_rect, border_radius=6)
            name_lbl = font_small.render(p_id[:4], True, (255, 255, 255))
            surface.blit(name_lbl, (cx + 4, cy + 6))

        if is_chosen:
            mask = pygame.Surface((card_w, card_h), pygame.SRCALPHA)
            mask.fill((0, 0, 0, 140))
            surface.blit(mask, (cx, cy))
            pygame.draw.rect(surface, (255, 220, 60), c_rect, 2, border_radius=6)
        if is_hover:
            pygame.draw.rect(surface, (255, 245, 130), c_rect, 3, border_radius=6)

    # 植物属性实时详情 Tooltip 栏
    tip_bar = pygame.Rect(cat_rect.x + 24, cat_rect.bottom - 52, cat_rect.width - 48, 38)
    pygame.draw.rect(surface, (28, 21, 15), tip_bar, border_radius=6)
    pygame.draw.rect(surface, (165, 130, 75), tip_bar, 1, border_radius=6)
    if hovered_plant_id and hovered_plant_id in PLANTS:
        p_spec = PLANTS[hovered_plant_id]
        tip_str = t(
            "seed_select.hover_tip",
            name=p_spec.name,
            cost=p_spec.cost,
            cooldown=p_spec.cooldown,
            tip=p_spec.tip,
        )
        tip_col = (255, 238, 150)
    else:
        tip_str = t("seed_select.hover_default")
        tip_col = (195, 180, 150)
    tip_lbl = font_small.render(tip_str, True, tip_col)
    surface.blit(tip_lbl, (tip_bar.x + 14, tip_bar.y + (tip_bar.height - tip_lbl.get_height()) // 2))

    auto_btn = pygame.Rect(195, 668, 165, 54)
    buttons["auto_fill"] = auto_btn
    pygame.draw.rect(surface, (60, 80, 110), auto_btn, border_radius=8)
    pygame.draw.rect(surface, (140, 180, 240), auto_btn, 2, border_radius=8)
    af_lbl = font_mid.render(t("seed_select.btn_auto_fill"), True, (255, 255, 255))
    surface.blit(af_lbl, (auto_btn.x + (auto_btn.width - af_lbl.get_width()) // 2, auto_btn.y + 15))

    clear_btn = pygame.Rect(380, 668, 165, 54)
    buttons["clear_seeds"] = clear_btn
    pygame.draw.rect(surface, (95, 75, 45), clear_btn, border_radius=8)
    pygame.draw.rect(surface, (220, 175, 100), clear_btn, 2, border_radius=8)
    cl_lbl = font_mid.render(t("seed_select.btn_clear"), True, (255, 255, 255))
    surface.blit(cl_lbl, (clear_btn.x + (clear_btn.width - cl_lbl.get_width()) // 2, clear_btn.y + 15))

    start_btn = pygame.Rect(565, 668, 220, 54)
    buttons["start_battle"] = start_btn
    can_start = len(session.selected_seeds) > 0
    bg_col = (60, 140, 50) if can_start else (60, 60, 60)
    pygame.draw.rect(surface, bg_col, start_btn, border_radius=8)
    pygame.draw.rect(surface, (255, 240, 100) if can_start else (100, 100, 100), start_btn, 2, border_radius=8)
    st_lbl = font_mid.render(t("seed_select.btn_start_battle"), True, (255, 255, 255) if can_start else (160, 160, 160))
    surface.blit(st_lbl, (start_btn.x + (start_btn.width - st_lbl.get_width()) // 2, start_btn.y + 15))

    back_btn = pygame.Rect(805, 668, 165, 54)
    buttons["back"] = back_btn
    pygame.draw.rect(surface, (110, 60, 50), back_btn, border_radius=8)
    pygame.draw.rect(surface, (220, 140, 120), back_btn, 2, border_radius=8)
    bk_lbl = font_mid.render(t("seed_select.btn_back"), True, (255, 255, 255))
    surface.blit(bk_lbl, (back_btn.x + (back_btn.width - bk_lbl.get_width()) // 2, back_btn.y + 15))

    return buttons
