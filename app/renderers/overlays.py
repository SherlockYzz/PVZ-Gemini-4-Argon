# -*- coding: utf-8 -*-
"""Modal and overlay renderers (Pause, Victory Award, Game Over, and 6-Chapter 51-Level Time-Warp)."""

from typing import Optional
import pygame
from config.data_loader import t
from domain.model.session import Session
from domain.spec.rewards import LevelReward
from domain.spec.plants import PLANTS
from domain.spec.levels import LEVELS, CHAPTERS
from infra.pygame_fonts import get_font
from infra.sprites import get_sprites


def render_pause(surface: pygame.Surface) -> dict[str, pygame.Rect]:
    dim = pygame.Surface((1200, 760), pygame.SRCALPHA)
    dim.fill((0, 0, 0, 160))
    surface.blit(dim, (0, 0))

    box = pygame.Rect(420, 175, 360, 395)
    pygame.draw.rect(surface, (45, 34, 25), box, border_radius=12)
    pygame.draw.rect(surface, (160, 120, 60), box, 3, border_radius=12)

    font_large = get_font(32, bold=True)
    font_mid = get_font(20, bold=True)

    t_lbl = font_large.render(t("overlays.pause_title"), True, (255, 230, 90))
    surface.blit(t_lbl, (box.x + (box.width - t_lbl.get_width()) // 2, box.y + 26))

    buttons: dict[str, pygame.Rect] = {}

    resume_btn = pygame.Rect(box.x + 60, box.y + 92, 240, 50)
    buttons["resume"] = resume_btn
    pygame.draw.rect(surface, (60, 130, 50), resume_btn, border_radius=8)
    pygame.draw.rect(surface, (140, 220, 100), resume_btn, 2, border_radius=8)
    r_lbl = font_mid.render(t("overlays.btn_resume"), True, (255, 255, 255))
    surface.blit(r_lbl, (resume_btn.x + (resume_btn.width - r_lbl.get_width()) // 2, resume_btn.y + 12))

    reselect_btn = pygame.Rect(box.x + 60, box.y + 157, 240, 50)
    buttons["reselect_seeds"] = reselect_btn
    pygame.draw.rect(surface, (55, 95, 130), reselect_btn, border_radius=8)
    pygame.draw.rect(surface, (140, 200, 245), reselect_btn, 2, border_radius=8)
    re_lbl = font_mid.render(t("overlays.btn_reselect_seeds"), True, (255, 255, 255))
    surface.blit(re_lbl, (reselect_btn.x + (reselect_btn.width - re_lbl.get_width()) // 2, reselect_btn.y + 12))

    restart_btn = pygame.Rect(box.x + 60, box.y + 222, 240, 50)
    buttons["restart"] = restart_btn
    pygame.draw.rect(surface, (120, 80, 40), restart_btn, border_radius=8)
    pygame.draw.rect(surface, (220, 160, 90), restart_btn, 2, border_radius=8)
    rs_lbl = font_mid.render(t("overlays.btn_restart"), True, (255, 255, 255))
    surface.blit(rs_lbl, (restart_btn.x + (restart_btn.width - rs_lbl.get_width()) // 2, restart_btn.y + 12))

    menu_btn = pygame.Rect(box.x + 60, box.y + 287, 240, 50)
    buttons["menu"] = menu_btn
    pygame.draw.rect(surface, (110, 50, 45), menu_btn, border_radius=8)
    pygame.draw.rect(surface, (220, 120, 100), menu_btn, 2, border_radius=8)
    m_lbl = font_mid.render(t("overlays.btn_menu"), True, (255, 255, 255))
    surface.blit(m_lbl, (menu_btn.x + (menu_btn.width - m_lbl.get_width()) // 2, menu_btn.y + 12))

    return buttons


def render_victory(
    surface: pygame.Surface,
    reward: Optional[LevelReward],
    is_final_adventure: bool = False,
) -> dict[str, pygame.Rect]:
    dim = pygame.Surface((1200, 760), pygame.SRCALPHA)
    dim.fill((0, 0, 0, 185))
    surface.blit(dim, (0, 0))

    box_w = 680
    box_h = 530 if is_final_adventure else 510
    box = pygame.Rect((1200 - box_w) // 2, 100 if is_final_adventure else 110, box_w, box_h)
    pygame.draw.rect(surface, (34, 48, 28), box, border_radius=16)
    pygame.draw.rect(surface, (255, 215, 60), box, 4, border_radius=16)

    font_huge = get_font(36, bold=True)
    font_mid = get_font(18, bold=True)
    font_small = get_font(14)
    font_tiny = get_font(12, bold=True)
    sprites = get_sprites()

    t_lbl = font_huge.render(t("overlays.victory_title"), True, (255, 235, 70))
    surface.blit(t_lbl, (box.x + (box.width - t_lbl.get_width()) // 2, box.y + 20))

    y_offset = 0
    if is_final_adventure:
        grand_lbl = font_mid.render(t("overlays.victory_grand_complete"), True, (255, 210, 90))
        surface.blit(grand_lbl, (box.x + (box.width - grand_lbl.get_width()) // 2, box.y + 66))
        y_offset = 28

    has_plants = bool(reward and reward.plants)
    has_artifact = bool(reward and reward.artifact)

    if has_plants:
        plants = reward.plants
        p_title = font_mid.render(t("overlays.victory_plants_title", count=len(plants)), True, (210, 255, 170))
        surface.blit(p_title, (box.x + 40, box.y + 78 + y_offset))

        n_p = len(plants)
        card_w, card_h = 56, 72
        slot_gap = 18
        row_w = n_p * card_w + (n_p - 1) * slot_gap
        row_start_x = box.x + (box.width - row_w) // 2
        cards_y = box.y + 112 + y_offset

        for pi, p_id in enumerate(plants):
            cx = row_start_x + pi * (card_w + slot_gap)
            spec = PLANTS.get(p_id)
            c_surf = sprites.get_card(p_id, (card_w, card_h))
            if c_surf:
                surface.blit(c_surf, (cx, cards_y))
            else:
                pygame.draw.rect(surface, (60, 110, 50), (cx, cards_y, card_w, card_h), border_radius=6)

            pygame.draw.rect(surface, (255, 225, 80), (cx, cards_y, card_w, card_h), 2, border_radius=6)
            name_str = spec.name if spec else p_id
            name_lbl = font_tiny.render(name_str, True, (255, 240, 160))
            surface.blit(name_lbl, (cx + (card_w - name_lbl.get_width()) // 2, cards_y + card_h + 6))

    art_y = (box.y + 245 + y_offset) if has_plants else (box.y + 110 + y_offset)
    if has_artifact:
        art_box = pygame.Rect(box.x + 35, art_y, box.width - 70, 95)
        pygame.draw.rect(surface, (55, 42, 20), art_box, border_radius=10)
        pygame.draw.rect(surface, (255, 215, 60), art_box, 2, border_radius=10)

        art_name = reward.artifact_name or t("overlays.victory_default_artifact")
        a_title = font_mid.render(t("overlays.victory_artifact_title", name=art_name), True, (255, 225, 70))
        surface.blit(a_title, (art_box.x + (art_box.width - a_title.get_width()) // 2, art_box.y + 14))

        desc_str = reward.artifact_desc or ""
        desc_txt = font_small.render(desc_str[:44], True, (255, 235, 180))
        surface.blit(desc_txt, (art_box.x + (art_box.width - desc_txt.get_width()) // 2, art_box.y + 46))

    if not has_plants and not has_artifact:
        congrats_y = box.y + 170
        cg_lbl1 = font_mid.render(t("overlays.victory_line1"), True, (220, 255, 200))
        surface.blit(cg_lbl1, (box.x + (box.width - cg_lbl1.get_width()) // 2, congrats_y))
        cg_lbl2 = font_small.render(t("overlays.victory_line2"), True, (180, 220, 190))
        surface.blit(cg_lbl2, (box.x + (box.width - cg_lbl2.get_width()) // 2, congrats_y + 40))

    buttons: dict[str, pygame.Rect] = {}
    btn_y = box.bottom - 78
    next_btn = pygame.Rect(box.x + 80, btn_y, 220, 50)
    buttons["next_level"] = next_btn
    pygame.draw.rect(surface, (50, 140, 55), next_btn, border_radius=10)
    pygame.draw.rect(surface, (160, 250, 130), next_btn, 2, border_radius=10)
    nxt_lbl = font_mid.render(t("overlays.btn_next_level"), True, (255, 255, 255))
    surface.blit(nxt_lbl, (next_btn.x + (next_btn.width - nxt_lbl.get_width()) // 2, next_btn.y + 14))

    menu_btn = pygame.Rect(box.right - 300, btn_y, 220, 50)
    buttons["menu"] = menu_btn
    pygame.draw.rect(surface, (120, 55, 45), menu_btn, border_radius=10)
    pygame.draw.rect(surface, (230, 140, 120), menu_btn, 2, border_radius=10)
    m_lbl = font_mid.render(t("overlays.btn_menu"), True, (255, 255, 255))
    surface.blit(m_lbl, (menu_btn.x + (menu_btn.width - m_lbl.get_width()) // 2, menu_btn.y + 14))

    return buttons


def render_game_over(surface: pygame.Surface) -> dict[str, pygame.Rect]:
    dim = pygame.Surface((1200, 760), pygame.SRCALPHA)
    dim.fill((0, 0, 0, 200))
    surface.blit(dim, (0, 0))

    box = pygame.Rect(380, 220, 440, 300)
    pygame.draw.rect(surface, (50, 25, 25), box, border_radius=12)
    pygame.draw.rect(surface, (220, 60, 50), box, 3, border_radius=12)

    font_huge = get_font(36, bold=True)
    font_mid = get_font(20, bold=True)

    t_lbl = font_huge.render(t("overlays.gameover_title"), True, (255, 90, 80))
    surface.blit(t_lbl, (box.x + (box.width - t_lbl.get_width()) // 2, box.y + 40))

    buttons: dict[str, pygame.Rect] = {}
    retry_btn = pygame.Rect(box.x + 50, box.y + 150, 160, 50)
    buttons["retry"] = retry_btn
    pygame.draw.rect(surface, (120, 60, 40), retry_btn, border_radius=8)
    pygame.draw.rect(surface, (240, 140, 90), retry_btn, 2, border_radius=8)
    rt_lbl = font_mid.render(t("overlays.btn_retry"), True, (255, 255, 255))
    surface.blit(rt_lbl, (retry_btn.x + (retry_btn.width - rt_lbl.get_width()) // 2, retry_btn.y + 12))

    menu_btn = pygame.Rect(box.right - 210, box.y + 150, 160, 50)
    buttons["menu"] = menu_btn
    pygame.draw.rect(surface, (70, 70, 70), menu_btn, border_radius=8)
    pygame.draw.rect(surface, (160, 160, 160), menu_btn, 2, border_radius=8)
    m_lbl = font_mid.render(t("overlays.btn_menu"), True, (255, 255, 255))
    surface.blit(m_lbl, (menu_btn.x + (menu_btn.width - m_lbl.get_width()) // 2, menu_btn.y + 12))

    return buttons


def render_warp_overlay(surface: pygame.Surface, session: Session, mouse_pos: tuple[float, float]) -> dict[str, pygame.Rect]:
    """渲染支持 6 章节共 51 关即时跳关的时空传送门弹窗。"""
    dim = pygame.Surface((1200, 760), pygame.SRCALPHA)
    dim.fill((17, 28, 23, 180))
    surface.blit(dim, (0, 0))

    box = pygame.Rect(70, 35, 1060, 680)
    pygame.draw.rect(surface, (246, 238, 212), box, border_radius=16)
    pygame.draw.rect(surface, (68, 52, 28), box, 4, border_radius=16)

    font_title = get_font(22, bold=True)
    font_desc = get_font(13)
    font_card_title = get_font(14, bold=True)
    font_tiny = get_font(11, bold=True)
    font_btn = get_font(15, bold=True)

    t_lbl = font_title.render(t("overlays.warp_title"), True, (62, 42, 18))
    surface.blit(t_lbl, (box.x + (box.width - t_lbl.get_width()) // 2, box.y + 14))

    desc_lbl = font_desc.render(t("overlays.warp_desc"), True, (115, 90, 55))
    surface.blit(desc_lbl, (box.x + (box.width - desc_lbl.get_width()) // 2, box.y + 44))

    pygame.draw.line(surface, (185, 160, 120), (box.x + 20, box.y + 68), (box.right - 20, box.y + 68), 2)

    buttons: dict[str, pygame.Rect] = {}
    mx, my = mouse_pos

    # 6 章节页签 (warp_chap_0 .. warp_chap_5)
    chap_idx = max(0, min(len(CHAPTERS) - 1, getattr(session, "menu_chapter_idx", 0)))
    tab_w = 156
    tab_h = 34
    tab_gap = 10
    tx0 = box.x + (box.width - (len(CHAPTERS) * tab_w + max(0, len(CHAPTERS) - 1) * tab_gap)) // 2
    ty = box.y + 80
    for ci, chap in enumerate(CHAPTERS):
        trect = pygame.Rect(tx0 + ci * (tab_w + tab_gap), ty, tab_w, tab_h)
        buttons[f"warp_chap_{ci}"] = trect
        active = (ci == chap_idx)
        hover = trect.collidepoint(mx, my)
        tbg = (82, 128, 60) if active else ((225, 214, 182) if hover else (235, 226, 198))
        tbd = (255, 215, 65) if active else (150, 125, 85)
        tc = (255, 250, 225) if active else (75, 55, 30)
        pygame.draw.rect(surface, tbg, trect, border_radius=7)
        pygame.draw.rect(surface, tbd, trect, 2, border_radius=7)
        clbl = font_tiny.render(chap.name, True, tc)
        surface.blit(clbl, (trect.x + (tab_w - clbl.get_width()) // 2, trect.y + 9))

    cur_chap = CHAPTERS[chap_idx]
    chap_levels = [lvl for lvl in LEVELS if cur_chap.start_idx <= lvl.id <= cur_chap.end_idx]

    if len(chap_levels) == 1:
        lvl = chap_levels[0]
        i = lvl.id
        cw, ch = 520, 220
        wrect = pygame.Rect(box.centerx - cw // 2, box.y + 185, cw, ch)
        buttons[f"warp_{i}"] = wrect
        hover = wrect.collidepoint(mx, my)
        is_cur = (i == session.current_level_idx)
        bg_c = (255, 232, 225) if hover else (246, 220, 212)
        bd_c = (255, 195, 45) if is_cur else (185, 85, 65)
        pygame.draw.rect(surface, bg_c, wrect, border_radius=12)
        pygame.draw.rect(surface, bd_c, wrect, 3 if is_cur or hover else 2, border_radius=12)

        num_lbl = font_title.render(f"{t('overlays.warp_level_num', num=i + 1)} · {lvl.name}", True, (150, 45, 30))
        surface.blit(num_lbl, (wrect.centerx - num_lbl.get_width() // 2, wrect.y + 32))
        sub_lbl = font_card_title.render(lvl.subtitle, True, (90, 55, 45))
        surface.blit(sub_lbl, (wrect.centerx - sub_lbl.get_width() // 2, wrect.y + 92))
        wave_lbl = font_desc.render(t("overlays.warp_wave_endless"), True, (140, 80, 60))
        surface.blit(wave_lbl, (wrect.centerx - wave_lbl.get_width() // 2, wrect.y + 145))
    else:
        cols = 5
        card_w = 188
        card_h = 175
        gap_x = 14
        gap_y = 20
        wx0 = box.x + (box.width - (cols * card_w + (cols - 1) * gap_x)) // 2
        wy0 = box.y + 135

        for pos_i, lvl in enumerate(chap_levels):
            i = lvl.id
            col = pos_i % cols
            row = pos_i // cols
            wrect = pygame.Rect(wx0 + col * (card_w + gap_x), wy0 + row * (card_h + gap_y), card_w, card_h)
            buttons[f"warp_{i}"] = wrect
            hover = wrect.collidepoint(mx, my)
            is_cur = (i == session.current_level_idx)

            theme = lvl.theme
            if lvl.is_roof:
                bg_c = (255, 240, 228) if hover else (248, 228, 212)
                bd_c = (255, 195, 45) if is_cur else (175, 95, 65)
            elif "pool" in theme:
                bg_c = (235, 250, 255) if hover else (220, 242, 255)
                bd_c = (255, 195, 45) if is_cur else (45, 120, 180)
            elif "night" in theme:
                bg_c = (240, 235, 255) if hover else (225, 220, 240)
                bd_c = (255, 195, 45) if is_cur else (110, 85, 160)
            else:
                bg_c = (255, 252, 235) if hover else (240, 245, 220)
                bd_c = (255, 195, 45) if is_cur else (80, 135, 60)

            pygame.draw.rect(surface, bg_c, wrect, border_radius=10)
            border_thickness = 3 if is_cur or hover else 1
            pygame.draw.rect(surface, bd_c, wrect, border_thickness, border_radius=10)

            lvl_num_lbl = font_card_title.render(t("overlays.warp_level_num", num=i + 1), True, (160, 80, 20) if is_cur else (60, 45, 30))
            surface.blit(lvl_num_lbl, (wrect.x + 10, wrect.y + 12))

            tag_text = (
                t("overlays.warp_tag_current") if is_cur else (
                    t("overlays.warp_tag_endless") if lvl.is_endless else (
                        t("overlays.warp_tag_roof") if lvl.is_roof else (
                            t("overlays.warp_tag_fog") if lvl.has_fog else (
                                t("overlays.warp_tag_pool") if "pool" in theme else (
                                    t("overlays.warp_tag_night") if "night" in theme else t("overlays.warp_tag_lawn")
                                )
                            )
                        )
                    )
                )
            )
            tag_col = (200, 120, 20) if is_cur else ((155, 75, 45) if lvl.is_roof else (30, 100, 160) if "pool" in theme else (80, 110, 70))
            tag_lbl = font_tiny.render(tag_text, True, tag_col)
            surface.blit(tag_lbl, (wrect.right - tag_lbl.get_width() - 10, wrect.y + 14))

            name_lbl = font_desc.render(lvl.name[:12], True, (40, 30, 20))
            surface.blit(name_lbl, (wrect.x + 10, wrect.y + 46))

            sub_str = lvl.subtitle
            surface.blit(font_tiny.render(sub_str[:13], True, (95, 80, 60)), (wrect.x + 10, wrect.y + 78))
            if len(sub_str) > 13:
                surface.blit(font_tiny.render(sub_str[13:26], True, (95, 80, 60)), (wrect.x + 10, wrect.y + 98))

            wave_str = t("overlays.warp_wave_endless") if lvl.is_endless else t("overlays.warp_wave_count", count=lvl.zombie_count)
            w_lbl = font_tiny.render(wave_str, True, (110, 95, 75))
            surface.blit(w_lbl, (wrect.x + 10, wrect.bottom - 28))

    next_btn = pygame.Rect(box.centerx - 190, box.bottom - 62, 170, 44)
    buttons["warp_next"] = next_btn
    pygame.draw.rect(surface, (50, 145, 65), next_btn, border_radius=8)
    pygame.draw.rect(surface, (255, 220, 90), next_btn, 2, border_radius=8)
    n_lbl = font_btn.render(t("overlays.warp_btn_next"), True, (255, 255, 255))
    surface.blit(n_lbl, (next_btn.x + (next_btn.width - n_lbl.get_width()) // 2, next_btn.y + 10))

    close_btn = pygame.Rect(box.centerx + 20, box.bottom - 54, 170, 42)
    buttons["warp_close"] = close_btn
    pygame.draw.rect(surface, (140, 60, 50), close_btn, border_radius=8)
    pygame.draw.rect(surface, (240, 180, 160), close_btn, 2, border_radius=8)
    c_lbl = font_btn.render(t("overlays.warp_btn_close"), True, (255, 255, 255))
    surface.blit(c_lbl, (close_btn.x + (close_btn.width - c_lbl.get_width()) // 2, close_btn.y + 10))

    return buttons
