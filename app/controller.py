# -*- coding: utf-8 -*-
"""Game Controller and State Machine.
Directs semantic events to use cases and manages screen mode transitions.
"""

from typing import Optional

from config.data_loader import t
from domain.model.session import Session
from domain.model.world import World
from domain.model.particle import FloatingText
from domain.spec.levels import LEVELS, CHAPTERS
from domain.spec.rewards import LevelReward, UNLOCK_ORDER
from domain.spec.plants import PLANTS
from domain.ports.sound_port import SoundPort
from domain.ports.save_port import SavePort
from infra.pygame_input import InputEvent
from usecases.start_level import start_level
from usecases.skip_level import skip_to_level, unlock_up_to_level
from usecases.plant_seed import execute_plant_action, execute_shovel_action
from usecases.collect_sun import execute_collect_sun
from usecases.advance_frame import advance_battle_frame
from usecases.toggle_setting import toggle_auto_sun, toggle_game_speed
from app.hud_layout import compute_hud_layout, HudRects


class GameController:
    def __init__(self, session: Session, audio: SoundPort, storage: SavePort):
        self.session = session
        self.audio = audio
        self.storage = storage

        self.mode = "menu"  # "menu", "seed_select", "battle", "pause", "victory", "game_over", "warp"
        self._pre_warp_mode: str = "battle"
        self.world: Optional[World] = None
        self.latest_reward: Optional[LevelReward] = None

        self._hud_rects_cache: Optional[HudRects] = None
        self._hud_rects_slot_count: int = -1

        self.audio.play_music("menu")

    @property
    def hud_rects(self) -> HudRects:
        """动态同步卡槽容量变化的 HUD 点击区域。"""
        slot_count = self.session.max_seed_slots
        if self._hud_rects_cache is None or self._hud_rects_slot_count != slot_count:
            self._hud_rects_cache = compute_hud_layout(slot_count)
            self._hud_rects_slot_count = slot_count
        return self._hud_rects_cache

    def handle_event(self, event: InputEvent, menu_buttons: dict = None, seed_buttons: dict = None, overlay_buttons: dict = None) -> None:
        if event.kind == "fullscreen":
            return

        if self.mode == "menu":
            self._handle_menu_event(event, menu_buttons)
        elif self.mode == "seed_select":
            self._handle_seed_select_event(event, seed_buttons)
        elif self.mode == "battle":
            self._handle_battle_event(event)
        elif self.mode == "warp":
            self._handle_warp_event(event, overlay_buttons)
        elif self.mode in ("pause", "victory", "game_over"):
            self._handle_overlay_event(event, overlay_buttons)

    def _open_warp(self) -> None:
        if self.mode != "warp":
            self._pre_warp_mode = self.mode
        lvl_idx = max(0, min(len(LEVELS) - 1, self.session.current_level_idx))
        self.session.menu_chapter_idx = LEVELS[lvl_idx].chapter
        self.mode = "warp"
        self.audio.play_sound("click")

    def _close_warp(self) -> None:
        if self._pre_warp_mode in ("menu", "seed_select"):
            self.mode = self._pre_warp_mode
        else:
            self.mode = "battle" if self.world is not None else "menu"
        self.audio.play_sound("click")

    def _select_and_unlock_level(self, target_idx: int) -> None:
        """选中主菜单关卡并同步追溯解锁前序所有植物、神器、章节与卡槽。"""
        prev_idx = self.session.current_level_idx
        norm_idx = unlock_up_to_level(target_idx, self.session)
        self.session.menu_chapter_idx = LEVELS[norm_idx].chapter
        if norm_idx != prev_idx:
            # 切换新关卡时清空旧卡组，确保进入选卡后能自由从头挑选新解锁植物
            self.session.selected_seeds = []
        self.storage.save(self.session)

    def _handle_menu_event(self, event: InputEvent, buttons: dict) -> None:
        if event.kind == "key":
            if event.key_name == "toggle_warp":
                self._open_warp()
            elif event.key_name == "skip_next":
                self._step_level(1)
            elif event.key_name == "skip_prev":
                self._step_level(-1)
            return

        if event.kind == "click" and buttons:
            mx, my = event.x, event.y
            for name, rect in buttons.items():
                if rect.collidepoint(mx, my):
                    self.audio.play_sound("click")
                    if name.startswith("chapter_"):
                        try:
                            chap_idx = max(0, min(len(CHAPTERS) - 1, int(name.split("_")[1])))
                        except (IndexError, ValueError):
                            continue
                        self.session.menu_chapter_idx = chap_idx
                        self.storage.save(self.session)
                    elif name.startswith("level_"):
                        try:
                            idx = int(name.split("_")[1])
                        except (IndexError, ValueError):
                            continue
                        self._select_and_unlock_level(idx)
                    elif name == "open_warp":
                        self._open_warp()
                    elif name == "start":
                        unlock_up_to_level(self.session.current_level_idx, self.session)
                        self._enter_seed_select()
                    elif name == "endless":
                        self._select_and_unlock_level(len(LEVELS) - 1)
                        self._enter_seed_select(reset_selection=True)

    def _enter_seed_select(self, reset_selection: bool = False) -> None:
        unlock_up_to_level(self.session.current_level_idx, self.session)
        if reset_selection:
            self.session.selected_seeds = []
        else:
            self.session.selected_seeds = [
                p for p in self.session.selected_seeds if p in self.session.unlocked_plants
            ][: self.session.max_seed_slots]
        self.mode = "seed_select"
        self.audio.play_music("seeds")

    def _smart_recommend_seeds(self) -> None:
        """结合当前关卡地形、环境特征与敌军配表智能推荐出战卡组。"""
        lvl_idx = max(0, min(len(LEVELS) - 1, self.session.current_level_idx))
        lvl_spec = LEVELS[lvl_idx]
        unlocked = [p for p in UNLOCK_ORDER if p in self.session.unlocked_plants and p in PLANTS]
        weights = lvl_spec.zombie_weights

        selected: list[str] = []
        if "night" in lvl_spec.theme:
            if "sunshroom" in unlocked:
                selected.append("sunshroom")
            if "puffshroom" in unlocked and not lvl_spec.is_pool:
                selected.append("puffshroom")
        else:
            if "sunflower" in unlocked:
                selected.append("sunflower")

        if lvl_spec.is_roof and "flowerpot" in unlocked:
            selected.append("flowerpot")
        if lvl_spec.is_pool and "lilypad" in unlocked:
            selected.append("lilypad")

        # 依据关卡特性与敌军阵容配置精确反制位
        counters: list[str] = []
        if lvl_spec.has_fog:
            counters.extend(["plantern", "blover"])
        if lvl_spec.tombstone_count > 0:
            counters.append("gravebuster")
        if "zomboni" in weights:
            counters.extend(["tenmannut", "spikeweed", "spikerock", "jalapeno"])
        if "jalapeno_zombie" in weights:
            counters.extend(["snowrepeater", "iceshroom", "pumpkin"])
        if {"bucket", "bucket_ducky", "screendoor", "football", "black_football", "digger", "jackbox"} & set(weights.keys()):
            counters.append("magnetshroom")
        if "screendoor" in weights or "trash" in weights:
            counters.extend(["lotusroot", "icyfume", "fumeshroom"])
        if "balloon" in weights:
            counters.extend(["cactus", "cattail", "blover"])
        if "digger" in weights:
            counters.extend(["splitpea", "starfruit"])
        if lvl_spec.is_pool:
            counters.extend(["lotusroot", "tanglekelp"])
            if "night" in lvl_spec.theme:
                counters.append("seashroom")
        if lvl_spec.is_roof:
            counters.extend(["melonpult", "wintermelon", "lotusroot", "kernelpult", "cabbagepult"])

        staples = [
            "tenmannut", "bigchomper", "snowrepeater", "lotusroot", "pumpkin", "wallnut",
            "tallnut", "repeater", "threepeater", "kernelpult", "melonpult",
            "icyfume", "squash", "cherrybomb", "peashooter",
        ]
        for c_id in counters + staples:
            if c_id in unlocked and c_id not in selected and len(selected) < self.session.max_seed_slots:
                selected.append(c_id)

        for p in unlocked:
            if p not in selected and len(selected) < self.session.max_seed_slots:
                selected.append(p)

        self.session.selected_seeds = selected

    def _handle_seed_select_event(self, event: InputEvent, buttons: dict) -> None:
        if event.kind == "key":
            if event.key_name == "toggle_warp":
                self._open_warp()
            elif event.key_name == "skip_next":
                self._step_level(1)
            elif event.key_name == "skip_prev":
                self._step_level(-1)
            elif event.key_name == "escape":
                self.mode = "menu"
                self.audio.play_music("menu")
            return

        if event.kind == "click" and buttons:
            mx, my = event.x, event.y
            for name, rect in buttons.items():
                if rect.collidepoint(mx, my):
                    self.audio.play_sound("click")
                    if name.startswith("catalog_"):
                        p_id = name.split("_", 1)[1]
                        if p_id not in PLANTS or p_id not in self.session.unlocked_plants:
                            continue
                        if p_id in self.session.selected_seeds:
                            self.session.selected_seeds.remove(p_id)
                        elif len(self.session.selected_seeds) < self.session.max_seed_slots:
                            self.session.selected_seeds.append(p_id)
                    elif name.startswith("tray_"):
                        try:
                            idx = int(name.split("_")[1])
                        except (IndexError, ValueError):
                            continue
                        if 0 <= idx < len(self.session.selected_seeds):
                            self.session.selected_seeds.pop(idx)
                    elif name == "auto_fill":
                        self._smart_recommend_seeds()
                    elif name == "clear_seeds":
                        self.session.selected_seeds.clear()
                    elif name == "open_warp":
                        self._open_warp()
                    elif name == "start_battle":
                        if self.session.selected_seeds:
                            self._start_battle()
                    elif name == "back":
                        self.mode = "menu"
                        self.audio.play_music("menu")

    def _goto_level(self, target_idx: int) -> None:
        """统一处理跳关、快捷键与传送门选关：解锁奖励并进入选卡界面自由挑选植物。"""
        unlock_up_to_level(target_idx, self.session)
        self.world = None
        self.storage.save(self.session)
        self.audio.play_sound("win")
        self._enter_seed_select(reset_selection=True)

    def _step_level(self, delta: int) -> None:
        self._goto_level((self.session.current_level_idx + delta) % len(LEVELS))

    def _sync_music_for_level(self) -> None:
        idx = self.session.current_level_idx
        if not 0 <= idx < len(LEVELS):
            idx = self.session.current_level_idx = max(0, min(len(LEVELS) - 1, idx))
        lvl_spec = LEVELS[idx]
        music_track = "endless" if lvl_spec.is_endless else "night" if "night" in lvl_spec.theme else "day"
        self.audio.play_music(music_track)

    def _start_battle(self) -> None:
        self.world = start_level(self.session.current_level_idx, self.session)
        self.mode = "battle"
        self._sync_music_for_level()

    def _handle_battle_event(self, event: InputEvent) -> None:
        if not self.world:
            return

        if event.kind == "key":
            if event.key_name == "escape":
                self.session.active_seed_idx = None
                self.session.active_shovel = False
            elif event.key_name == "shovel":
                self.session.active_shovel = not self.session.active_shovel
                self.session.active_seed_idx = None
                self.audio.play_sound("click")
            elif event.key_name == "auto_sun":
                toggle_auto_sun(self.session)
                self.audio.play_sound("click")
            elif event.key_name == "pause":
                self.mode = "pause"
            elif event.key_name == "toggle_warp":
                self._open_warp()
            elif event.key_name == "skip_next":
                self._step_level(1)
            elif event.key_name == "skip_prev":
                self._step_level(-1)
            elif event.seed_slot is not None:
                if event.seed_slot < len(self.session.selected_seeds):
                    self.session.active_seed_idx = event.seed_slot
                    self.session.active_shovel = False
                    self.audio.play_sound("click")
            return

        if event.kind == "right_click":
            self.session.active_seed_idx = None
            self.session.active_shovel = False
            return

        if event.kind == "move":
            execute_collect_sun(event.x, event.y, self.world)
            return

        if event.kind == "click":
            mx, my = event.x, event.y

            if self.hud_rects.shovel_button.collidepoint(mx, my):
                self.session.active_shovel = not self.session.active_shovel
                self.session.active_seed_idx = None
                self.audio.play_sound("click")
                return

            if self.hud_rects.speed_button.collidepoint(mx, my):
                toggle_game_speed(self.session)
                self.audio.play_sound("click")
                return

            if self.hud_rects.pause_button.collidepoint(mx, my):
                self.mode = "pause"
                self.audio.play_sound("click")
                return

            if self.hud_rects.skip_button.collidepoint(mx, my):
                self._open_warp()
                return

            if self.session.has_auto_sun and self.hud_rects.auto_sun_toggle.collidepoint(mx, my):
                toggle_auto_sun(self.session)
                self.audio.play_sound("click")
                return

            for i, slot_rect in enumerate(self.hud_rects.card_slots[: self.session.max_seed_slots]):
                if slot_rect.collidepoint(mx, my):
                    if i < len(self.session.selected_seeds):
                        if self.session.active_seed_idx == i:
                            self.session.active_seed_idx = None
                        else:
                            self.session.active_seed_idx = i
                            self.session.active_shovel = False
                        self.audio.play_sound("click")
                    return

            if self.session.active_shovel:
                col, row = self.world.layout.pos_to_cell(mx, my)
                if col is not None and row is not None:
                    shoveled = execute_shovel_action(col, row, self.world, self.session)
                    if shoveled:
                        self.audio.play_sound("plant")
                    return

            if self.session.active_seed_idx is not None:
                col, row = self.world.layout.pos_to_cell(mx, my)
                if col is not None and row is not None:
                    planted, reason = execute_plant_action(col, row, self.world, self.session)
                    if planted:
                        self.audio.play_sound("plant")
                    else:
                        self.audio.play_sound("click")
                        cx, cy = self.world.layout.get_cell_center(col, row)
                        self.world.floating_texts.append(
                            FloatingText(
                                text=f"⚠ {reason}",
                                x=max(120, min(800, cx - 70)),
                                y=max(70, cy - 25),
                                color=(255, 90, 80),
                                lifetime=2.0,
                                vy=-14.0,
                            )
                        )
                    return
                else:
                    self.world.floating_texts.append(
                        FloatingText(f"⚠ {t('combat.planting.click_lawn_hint')}", max(120, min(800, mx - 70)), max(65, my - 20), (255, 100, 100), lifetime=1.5, vy=-12.0)
                    )
                    return

            collected = execute_collect_sun(mx, my, self.world)
            if collected:
                self.audio.play_sound("collect")
                return

    def _handle_warp_event(self, event: InputEvent, buttons: dict) -> None:
        if event.kind == "key":
            if event.key_name in ("escape", "toggle_warp"):
                self._close_warp()
                return
            elif event.key_name == "skip_next":
                self._step_level(1)
                return
            elif event.key_name == "skip_prev":
                self._step_level(-1)
                return
            return

        if event.kind != "click" or not buttons:
            return

        mx, my = event.x, event.y
        for name, rect in buttons.items():
            if rect.collidepoint(mx, my):
                if name == "warp_close":
                    self._close_warp()
                    return
                elif name == "warp_next":
                    self._step_level(1)
                    return
                elif name.startswith("warp_chap_"):
                    try:
                        chap_idx = max(0, min(len(CHAPTERS) - 1, int(name.split("_")[2])))
                        self.session.menu_chapter_idx = chap_idx
                        self.audio.play_sound("click")
                    except (IndexError, ValueError):
                        pass
                    return
                elif name.startswith("warp_"):
                    try:
                        idx = int(name.split("_")[1])
                        self._goto_level(idx)
                    except (IndexError, ValueError):
                        pass
                    return

    def _handle_overlay_event(self, event: InputEvent, buttons: dict) -> None:
        if event.kind == "key":
            if self.mode == "pause" and event.key_name in ("pause", "escape"):
                self.mode = "battle"
                self.audio.play_sound("click")
            return

        if event.kind != "click" or not buttons:
            return

        mx, my = event.x, event.y
        for name, rect in buttons.items():
            if rect.collidepoint(mx, my):
                self.audio.play_sound("click")
                if name == "resume":
                    self.mode = "battle"
                elif name == "reselect_seeds":
                    self._enter_seed_select(reset_selection=False)
                elif name == "restart" or name == "retry":
                    self._start_battle()
                elif name == "next_level":
                    self.session.current_level_idx = min(
                        len(LEVELS) - 1, self.session.current_level_idx + 1
                    )
                    self.session.menu_chapter_idx = LEVELS[self.session.current_level_idx].chapter
                    self.storage.save(self.session)
                    self._enter_seed_select(reset_selection=True)
                elif name == "menu":
                    self.storage.save(self.session)
                    self.mode = "menu"
                    self.audio.play_music("menu")

    def tick_battle(self, dt: float) -> None:
        if self.mode != "battle" or not self.world:
            return

        reward = advance_battle_frame(self.world, self.session, dt)

        if self.world.is_victory:
            self.mode = "victory"
            self.latest_reward = reward
            self.audio.play_sound("win")
            self.storage.save(self.session)
        elif self.world.is_game_over:
            self.mode = "game_over"
            self.audio.play_sound("lose")
