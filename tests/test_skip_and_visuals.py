# -*- coding: utf-8 -*-
"""Unit tests for Skip Level mechanics, Retroactive Reward Grants, and Visual Rendering."""

import sys
import os
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame
pygame.init()

from domain.model.session import Session
from domain.model.world import World
from domain.model.zombie import Zombie
from domain.model.plant import Plant
from domain.spec.field_layout import LAND_LAYOUT
from domain.spec.levels import LEVELS, CHAPTERS
from domain.spec.zombies import ZOMBIES
from domain.spec.rewards import UNLOCK_ORDER
from usecases.skip_level import skip_to_level
from app.renderers.battle import render_battle, get_procedural_background
from app.renderers.menu import render_menu
from app.renderers.overlays import render_warp_overlay
from app.controller import GameController
from infra.pygame_input import InputEvent
from infra.pygame_audio import PygameAudioAdapter
from infra.json_save import JsonSaveAdapter


class TestSkipAndVisuals(unittest.TestCase):
    def setUp(self):
        self.canvas = pygame.Surface((1200, 760))

    def test_procedural_lawn_checkerboard(self):
        """Test procedural lawn generator produces checkerboard pattern and distinct cell pixels."""
        c0x, c0y = LAND_LAYOUT.center(0, 0)
        c1x, c1y = LAND_LAYOUT.center(1, 0)
        for theme in ["day", "dusk", "night"]:
            bg = get_procedural_background(theme, is_pool=False)
            self.assertEqual(bg.get_size(), (1200, 760))
            col0_color = bg.get_at((c0x, c0y))
            col1_color = bg.get_at((c1x, c1y))
            self.assertNotEqual(col0_color[:3], col1_color[:3], f"Theme {theme} cells should have checkerboard alternation")

    def test_zombie_single_health_bar_properties(self):
        """Test zombie model compatibility properties and rendering for all 25 zombie types."""
        z = Zombie.create("basic", row=1, x=600.0, y=200.0)
        self.assertEqual(z.ztype, "basic")
        self.assertFalse(z.dead)
        self.assertFalse(z.has_newspaper)
        self.assertEqual(z.newspaper_hp, 0.0)

        z.apply_damage(50.0)
        self.assertLess(z.health_ratio, 1.0)
        self.assertGreater(z.health_ratio, 0.0)

        np_z = Zombie.create("newspaper", row=2, x=600.0, y=300.0)
        self.assertTrue(np_z.has_newspaper)
        self.assertGreater(np_z.newspaper_hp, 0.0)

        session = Session(current_level_idx=0)
        world = World()
        world.zombies = [Zombie.create(zid, row=i % 5, x=520.0 + (i % 4) * 90.0, y=world.layout.get_row_ground_y(i % 5)) for i, zid in enumerate(ZOMBIES)]
        world.zombies.extend([z, np_z])
        world.rebuild_spatial_index()
        render_battle(self.canvas, world, session, (400.0, 300.0))

    def test_chomper_all_states_render_zero_crashes(self):
        """Validates Chomper in idle, attack, and chewing states renders cleanly without AttributeError."""
        session = Session(current_level_idx=0)
        world = World()
        cx, cy = world.layout.get_cell_center(2, 1)
        for state in ("idle", "attack", "chewing"):
            chomper = Plant.create("chomper", col=2, row=1, x=cx, y=cy)
            chomper.state = state
            chomper.state_timer = 10.0
            world.plants[(2, 1)] = chomper
            render_battle(self.canvas, world, session, (300.0, 300.0))

    def test_skip_to_level_rewards_retroactive(self):
        """Test jumping to level 6 (idx 5) grants all prior rewards (0..4) and golden shovel."""
        session = Session(current_level_idx=0)
        world = skip_to_level(5, session)

        for p_id in ("wallnut", "potatomine", "snowpea", "cherrybomb", "repeater"):
            self.assertIn(p_id, session.unlocked_plants)

        self.assertIn("golden_shovel", session.unlocked_artifacts)
        self.assertTrue(any("时空穿梭" in ft.text for ft in world.floating_texts))

    def test_skip_to_pool_guarantees_lilypad(self):
        """Test jumping to pool (idx 20) guarantees Lilypad and roof (idx 40) guarantees Flowerpot."""
        session = Session(current_level_idx=0)
        skip_to_level(20, session)
        self.assertIn("lilypad", session.unlocked_plants)
        self.assertIn("lilypad", session.selected_seeds)

        session_roof = Session(current_level_idx=0)
        skip_to_level(40, session_roof)
        self.assertIn("flowerpot", session_roof.unlocked_plants)
        self.assertIn("flowerpot", session_roof.selected_seeds)

    def test_skip_to_endless_grand_slam(self):
        """Test jumping to level 51 (index 50, endless) grants all 52 plants and master belt."""
        session = Session(current_level_idx=0)
        skip_to_level(len(LEVELS) - 1, session)

        self.assertEqual(len(session.unlocked_plants), len(UNLOCK_ORDER))
        self.assertEqual(len(UNLOCK_ORDER), 52)
        for p in UNLOCK_ORDER:
            self.assertIn(p, session.unlocked_plants)

        self.assertIn("master_belt", session.unlocked_artifacts)
        self.assertEqual(session.max_seed_slots, 10)
        self.assertEqual(len(session.selected_seeds), 10)

    def test_controller_warp_portal_interaction(self):
        """Test controller warp portal hotkeys, 6-chapter 51-level overlay rendering, and card clicking."""
        import tempfile
        session = Session(current_level_idx=0)
        audio = PygameAudioAdapter()
        with tempfile.TemporaryDirectory() as tmp:
            storage = JsonSaveAdapter(file_path=Path(tmp) / "test_save.json")
            ctrl = GameController(session, audio, storage)

            ctrl.mode = "battle"
            ctrl.world = skip_to_level(0, session)

            ctrl.handle_event(InputEvent(kind="key", key_name="toggle_warp"))
            self.assertEqual(ctrl.mode, "warp")

            buttons = render_warp_overlay(self.canvas, session, (500, 300))
            self.assertIn("warp_0", buttons)
            for ci in range(len(CHAPTERS)):
                self.assertIn(f"warp_chap_{ci}", buttons)
            self.assertIn("warp_next", buttons)
            self.assertIn("warp_close", buttons)

            # 切换传送门页签至第 6 章无尽查看 warp_50
            c5_rect = buttons["warp_chap_5"]
            ctrl.handle_event(
                InputEvent(kind="click", x=float(c5_rect.centerx), y=float(c5_rect.centery)),
                overlay_buttons=buttons,
            )
            btns_endless = render_warp_overlay(self.canvas, session, (500, 300))
            self.assertIn("warp_50", btns_endless)

            # 切换传送门页签至第 3 章泳池后点击第 25 关 (idx 24)
            c2_rect = buttons["warp_chap_2"]
            ctrl.handle_event(
                InputEvent(kind="click", x=float(c2_rect.centerx), y=float(c2_rect.centery)),
                overlay_buttons=buttons,
            )
            btns_pool = render_warp_overlay(self.canvas, session, (500, 300))
            self.assertIn("warp_24", btns_pool)
            lvl24_rect = btns_pool["warp_24"]
            ctrl.handle_event(
                InputEvent(kind="click", x=float(lvl24_rect.centerx), y=float(lvl24_rect.centery)),
                overlay_buttons=btns_pool,
            )
            # 跳关后先进入选卡界面让玩家自由挑选已解锁植物
            self.assertEqual(ctrl.mode, "seed_select")
            self.assertEqual(ctrl.session.current_level_idx, 24)
            self.assertEqual(ctrl.session.selected_seeds, [])
            self.assertIn("auto_sun_magnet", ctrl.session.unlocked_artifacts)
            self.assertIn("torchwood", ctrl.session.unlocked_plants)

            # 验证玩家可在跳关后自由点击已解锁植物并点击“开始迎战!”进入战斗
            from app.renderers.seed_select import render_seed_select
            seed_btns = render_seed_select(self.canvas, session, (0, 0))
            self.assertIn("catalog_torchwood", seed_btns)
            self.assertIn("clear_seeds", seed_btns)
            tw_rect = seed_btns["catalog_torchwood"]
            ctrl.handle_event(
                InputEvent(kind="click", x=float(tw_rect.centerx), y=float(tw_rect.centery)),
                seed_buttons=seed_btns,
            )
            self.assertIn("torchwood", ctrl.session.selected_seeds)
            start_btn = seed_btns["start_battle"]
            ctrl.handle_event(
                InputEvent(kind="click", x=float(start_btn.centerx), y=float(start_btn.centery)),
                seed_buttons=seed_btns,
            )
            self.assertEqual(ctrl.mode, "battle")

            ctrl.handle_event(InputEvent(kind="key", key_name="skip_next"))
            self.assertEqual(ctrl.mode, "seed_select")
            self.assertEqual(ctrl.session.current_level_idx, 25)

    def test_menu_arbitrary_level_unlock_and_warp(self):
        """Fresh save allows browsing all 6 menu chapters, clicking any level, unlocking rewards, endless 48-plant unlock."""
        import tempfile
        session = Session(current_level_idx=0, highest_level=0)
        audio = PygameAudioAdapter()
        with tempfile.TemporaryDirectory() as tmp:
            storage = JsonSaveAdapter(file_path=Path(tmp) / "test_save.json")
            ctrl = GameController(session, audio, storage)

            menu_btns = render_menu(self.canvas, session, (0, 0))
            for ci in range(len(CHAPTERS)):
                self.assertIn(f"chapter_{ci}", menu_btns)
            for i in range(10):
                self.assertIn(f"level_{i}", menu_btns)
            self.assertIn("open_warp", menu_btns)

            # 1. Press [L] right on Main Menu -> opens warp -> [Esc] returns to Main Menu
            ctrl.handle_event(InputEvent(kind="key", key_name="toggle_warp"))
            self.assertEqual(ctrl.mode, "warp")
            ctrl.handle_event(InputEvent(kind="key", key_name="escape"))
            self.assertEqual(ctrl.mode, "menu")

            # 2. Switch to Chapter 2 (Pool) and click Level 25 (index 24, pool) directly -> unlocks prior plants/artifacts
            chap2_rect = menu_btns["chapter_2"]
            ctrl.handle_event(
                InputEvent(kind="click", x=float(chap2_rect.centerx), y=float(chap2_rect.centery)),
                menu_buttons=menu_btns,
            )
            self.assertEqual(ctrl.session.menu_chapter_idx, 2)
            menu_btns_pool = render_menu(self.canvas, session, (0, 0))
            lvl24_rect = menu_btns_pool["level_24"]
            ctrl.handle_event(
                InputEvent(kind="click", x=float(lvl24_rect.centerx), y=float(lvl24_rect.centery)),
                menu_buttons=menu_btns_pool,
            )
            self.assertEqual(ctrl.session.current_level_idx, 24)
            self.assertGreaterEqual(ctrl.session.highest_level, 24)
            self.assertIn("lilypad", ctrl.session.unlocked_plants)
            self.assertIn("tanglekelp", ctrl.session.unlocked_plants)
            self.assertIn("auto_sun_magnet", ctrl.session.unlocked_artifacts)

            # 3. Click Endless button on fresh session -> unlocks all 48 plants + 10 slots
            fresh_session = Session(current_level_idx=0, highest_level=0)
            ctrl2 = GameController(fresh_session, audio, storage)
            menu_btns2 = render_menu(self.canvas, fresh_session, (0, 0))
            end_rect = menu_btns2["endless"]
            ctrl2.handle_event(
                InputEvent(kind="click", x=float(end_rect.centerx), y=float(end_rect.centery)),
                menu_buttons=menu_btns2,
            )
            self.assertEqual(ctrl2.mode, "seed_select")
            self.assertEqual(len(ctrl2.session.unlocked_plants), len(UNLOCK_ORDER))
            self.assertEqual(ctrl2.session.max_seed_slots, 10)
            ctrl2.handle_event(InputEvent(kind="key", key_name="toggle_warp"))
            self.assertEqual(ctrl2.mode, "warp")
            ctrl2.handle_event(InputEvent(kind="key", key_name="escape"))
            self.assertEqual(ctrl2.mode, "seed_select")


if __name__ == "__main__":
    unittest.main()
