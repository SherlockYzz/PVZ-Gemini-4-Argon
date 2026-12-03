# -*- coding: utf-8 -*-
"""Main Menu and Level Selection Renderer."""

import pygame
from config.data_loader import t
from domain.model.session import Session
from domain.spec.levels import LEVELS, CHAPTERS
from infra.pygame_fonts import get_font


def render_menu(surface: pygame.Surface, session: Session, mouse_pos: tuple[float, float]) -> dict[str, pygame.Rect]:
    """渲染支持 6 大章节页签切换与 5x2 关卡方阵的 51 关主菜单。"""
    surface.fill((28, 42, 24))

    font_huge = get_font(38, bold=True)
    font_large = get_font(24, bold=True)
    font_mid = get_font(16, bold=True)
    font_small = get_font(12, bold=True)
    font_tiny = get_font(11)

    title_surf = font_huge.render(t("app.menu_title"), True, (245, 220, 100))
    surface.blit(title_surf, (1200 // 2 - title_surf.get_width() // 2, 28))

    sub_surf = font_small.render(t("app.menu_subtitle"), True, (180, 200, 160))
    surface.blit(sub_surf, (1200 // 2 - sub_surf.get_width() // 2, 78))

    buttons: dict[str, pygame.Rect] = {}
    mx, my = mouse_pos

    # 1. 6 大章节页签栏 (前院 / 黑夜 / 泳池 / 迷雾 / 屋顶 / 无尽)
    chap_idx = max(0, min(len(CHAPTERS) - 1, getattr(session, "menu_chapter_idx", 0)))
    tab_w = 168
    tab_h = 38
    tab_gap = 10
    total_tab_w = len(CHAPTERS) * tab_w + max(0, len(CHAPTERS) - 1) * tab_gap
    tab_x0 = (1200 - total_tab_w) // 2
    tab_y = 116

    for ci, chap in enumerate(CHAPTERS):
        tx = tab_x0 + ci * (tab_w + tab_gap)
        trect = pygame.Rect(tx, tab_y, tab_w, tab_h)
        buttons[f"chapter_{ci}"] = trect
        is_active = (ci == chap_idx)
        is_hover = trect.collidepoint(mx, my)

        bg_c = (72, 138, 62) if is_active else ((52, 82, 54) if is_hover else (34, 52, 38))
        bd_c = (255, 230, 80) if is_active else (90, 135, 95)
        txt_c = (255, 248, 200) if is_active else (190, 215, 190)

        pygame.draw.rect(surface, bg_c, trect, border_radius=8)
        pygame.draw.rect(surface, bd_c, trect, 3 if is_active else 1, border_radius=8)
        c_lbl = font_small.render(chap.name, True, txt_c)
        surface.blit(c_lbl, (tx + (tab_w - c_lbl.get_width()) // 2, tab_y + 10))

    # 2. 当前章节下属关卡方阵
    cur_chap = CHAPTERS[chap_idx]
    chap_levels = [lvl for lvl in LEVELS if cur_chap.start_idx <= lvl.id <= cur_chap.end_idx]

    if len(chap_levels) == 1:
        # 第 6 章无尽生存：居中大卡片
        lvl = chap_levels[0]
        bw, bh = 540, 210
        bx, by = (1200 - bw) // 2, 205
        rect = pygame.Rect(bx, by, bw, bh)
        buttons[f"level_{lvl.id}"] = rect
        is_selected = (lvl.id == session.current_level_idx)
        bg_col = (108, 48, 38) if is_selected else (76, 36, 32)
        border_col = (255, 230, 80) if is_selected else (215, 135, 85)
        pygame.draw.rect(surface, bg_col, rect, border_radius=12)
        pygame.draw.rect(surface, border_col, rect, 3 if is_selected else 2, border_radius=12)

        name_lbl = font_large.render(f"{t('menu.endless_prefix')}{lvl.name}", True, (255, 240, 190))
        surface.blit(name_lbl, (bx + (bw - name_lbl.get_width()) // 2, by + 28))

        sub_lbl = font_mid.render(lvl.subtitle, True, (240, 200, 170))
        surface.blit(sub_lbl, (bx + (bw - sub_lbl.get_width()) // 2, by + 80))

        rec_lbl = font_small.render(
            f"{t('overlays.warp_wave_endless')}  |  Best: {session.endless_best_wave}",
            True, (255, 220, 120),
        )
        surface.blit(rec_lbl, (bx + (bw - rec_lbl.get_width()) // 2, by + 135))
    else:
        cols = 5
        btn_w = 204
        btn_h = 136
        gap_x = 16
        gap_y = 20
        grid_start_x = (1200 - (cols * btn_w + (cols - 1) * gap_x)) // 2
        grid_start_y = 186

        for pos_idx, lvl in enumerate(chap_levels):
            col = pos_idx % cols
            row = pos_idx // cols
            bx = grid_start_x + col * (btn_w + gap_x)
            by = grid_start_y + row * (btn_h + gap_y)
            rect = pygame.Rect(bx, by, btn_w, btn_h)
            buttons[f"level_{lvl.id}"] = rect

            idx = lvl.id
            is_progressed = idx <= session.highest_level
            is_selected = idx == session.current_level_idx
            is_hover = rect.collidepoint(mx, my)

            if is_progressed:
                bg_col = (56, 122, 50) if is_selected else ((46, 94, 42) if is_hover else (35, 75, 32))
                border_col = (255, 230, 80) if is_selected else (85, 170, 75)
                text_col = (255, 245, 200)
                sub_col = (185, 205, 175)
            else:
                bg_col = (48, 104, 86) if is_selected else ((38, 78, 66) if is_hover else (28, 58, 52))
                border_col = (255, 230, 80) if is_selected else (72, 145, 128)
                text_col = (225, 250, 235)
                sub_col = (145, 195, 180)

            pygame.draw.rect(surface, bg_col, rect, border_radius=9)
            pygame.draw.rect(surface, border_col, rect, 3 if is_selected else 2, border_radius=9)

            prefix = t("menu.level_prefix", num=idx + 1)
            name_txt = font_mid.render(f"{prefix}{lvl.name}", True, text_col)
            surface.blit(name_txt, (bx + 10, by + 12))

            tag_key = (
                "overlays.warp_tag_fog" if lvl.has_fog else
                "overlays.warp_tag_roof" if lvl.is_roof else
                "overlays.warp_tag_pool" if lvl.is_pool else
                "overlays.warp_tag_night" if "night" in lvl.theme else
                "overlays.warp_tag_lawn"
            )
            tag_surf = font_tiny.render(t(tag_key), True, (255, 225, 130))
            surface.blit(tag_surf, (bx + 10, by + 40))

            wave_lbl = font_tiny.render(t("overlays.warp_wave_count", count=lvl.zombie_count), True, sub_col)
            surface.blit(wave_lbl, (rect.right - wave_lbl.get_width() - 10, by + 40))

            sub_text = lvl.subtitle
            sub_rendered = font_tiny.render(sub_text, True, sub_col)
            if sub_rendered.get_width() <= btn_w - 20:
                surface.blit(sub_rendered, (bx + 10, by + 72))
            else:
                line1 = sub_text[:14]
                line2 = sub_text[14:28]
                surface.blit(font_tiny.render(line1, True, sub_col), (bx + 10, by + 68))
                surface.blit(font_tiny.render(line2, True, sub_col), (bx + 10, by + 88))

    # 3. 底部操作按钮：进入战斗 / 时空跳关 / 无尽模式
    start_btn = pygame.Rect(255, 535, 200, 60)
    buttons["start"] = start_btn
    pygame.draw.rect(surface, (70, 150, 50), start_btn, border_radius=10)
    pygame.draw.rect(surface, (255, 240, 120), start_btn, 3, border_radius=10)
    st_lbl = font_large.render(t("menu.btn_start"), True, (255, 255, 255))
    surface.blit(st_lbl, (start_btn.x + (start_btn.width - st_lbl.get_width()) // 2, start_btn.y + 15))

    warp_btn = pygame.Rect(500, 535, 200, 60)
    buttons["open_warp"] = warp_btn
    pygame.draw.rect(surface, (45, 110, 130), warp_btn, border_radius=10)
    pygame.draw.rect(surface, (140, 225, 245), warp_btn, 3, border_radius=10)
    wp_lbl = font_large.render(t("menu.btn_warp"), True, (255, 255, 255))
    surface.blit(wp_lbl, (warp_btn.x + (warp_btn.width - wp_lbl.get_width()) // 2, warp_btn.y + 15))

    endless_btn = pygame.Rect(745, 535, 200, 60)
    buttons["endless"] = endless_btn
    pygame.draw.rect(surface, (150, 70, 50), endless_btn, border_radius=10)
    pygame.draw.rect(surface, (255, 180, 100), endless_btn, 3, border_radius=10)
    ed_lbl = font_large.render(t("menu.btn_endless"), True, (255, 255, 255))
    surface.blit(ed_lbl, (endless_btn.x + (endless_btn.width - ed_lbl.get_width()) // 2, endless_btn.y + 15))

    hint_txt = font_small.render(t("app.menu_hint"), True, (160, 180, 150))
    surface.blit(hint_txt, (1200 // 2 - hint_txt.get_width() // 2, 660))

    return buttons
