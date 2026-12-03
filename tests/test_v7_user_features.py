# -*- coding: utf-8 -*-
"""Comprehensive verification suite for User Feature Requests & Bug Fixes:
1. Threepeater 3-lane simultaneous shooting with distinct lane Y coordinates
2. Torchwood pea ignition into firepea & snowpea extinguish
3. Starfruit 5-way authentic star bullets, 2D multi-lane hit & balloon popping
4. Ice-shroom full-screen freeze, Blover balloon blow-away, Gloom-shroom 3x3 door piercing
5. Tangle Kelp aquatic kill, Scaredy-shroom cowering when zombies approach
6. Digger tunneling & reverse walk, Gargantuar imp-throw at half HP, Endless wave escalation
7. Slot capacity expansion (8 -> 9 -> 10), Magic-shroom, Agave, Splitpea, Cob Cannon, Spikerock, Save safety
"""

import sys
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

import pygame
pygame.init()

from domain.spec.plants import PLANTS
from domain.spec.levels import LEVELS
from domain.spec.field_layout import POOL_LAYOUT
from domain.model.plant import Plant
from domain.model.zombie import Zombie
from domain.model.projectile import Projectile
from domain.model.world import World
from domain.model.session import Session
from domain.rules.combat import update_combat
from domain.rules.projectile_rules import update_projectiles
from domain.rules.damage import apply_damage
from domain.rules.planting import can_plant, perform_plant
from domain.rules.progress import check_progress
from usecases.plant_seed import execute_plant_action


class TestUserFeaturesAndBugFixes(unittest.TestCase):
    def setUp(self):
        self.session = Session(
            unlocked_plants={
                "sunflower", "twinsunflower", "peashooter", "repeater", "threepeater",
                "gatlingpea", "torchwood", "lilypad", "cattail", "starfruit",
                "iceshroom", "blover", "fumeshroom", "gloomshroom", "tanglekelp",
                "scaredyshroom", "spikerock", "spikeweed",
            }
        )
        self.world = World(layout=POOL_LAYOUT, sun=3000)

    def test_threepeater_fires_three_distinct_lanes(self):
        cx, cy = self.world.layout.get_cell_center(1, 1)
        threepeater = Plant.create("threepeater", col=1, row=1, x=cx, y=cy)
        self.world.plants[(1, 1)] = threepeater

        zombie = Zombie.create("basic", row=2, x=800, y=self.world.layout.get_row_ground_y(2))
        self.world.zombies.append(zombie)

        threepeater.timer = 0.0
        update_combat(self.world, self.session, dt=0.05)

        self.assertEqual(len(self.world.projectiles), 3)
        rows = [p.row for p in self.world.projectiles]
        ys = [p.y for p in self.world.projectiles]
        self.assertEqual(sorted(rows), [0, 1, 2])
        self.assertNotEqual(ys[0], ys[1])
        self.assertNotEqual(ys[1], ys[2])

    def test_starfruit_fires_5_star_bullets_and_hits_cross_lane_and_balloon(self):
        """Validates Starfruit shoots 5 authentic star bullets in 5 directions and pops balloons."""
        cx, cy = self.world.layout.get_cell_center(4, 1)
        star = Plant.create("starfruit", col=4, row=1, x=cx, y=cy)
        self.world.plants[(4, 1)] = star

        # Balloon zombie directly above Starfruit in row 0
        balloon = Zombie.create("balloon", row=0, x=cx, y=self.world.layout.get_row_ground_y(0))
        self.world.zombies.append(balloon)

        star.timer = 0.0
        update_combat(self.world, self.session, dt=0.05)

        # Must fire 5 star bullets (NOT peas!)
        self.assertEqual(len(self.world.projectiles), 5)
        self.assertTrue(all(p.bullet_type == "star" for p in self.world.projectiles))

        # Check 5 distinct directional velocity vectors
        dirs = {(round(p.vx, 1), round(p.vy, 1)) for p in self.world.projectiles}
        self.assertEqual(len(dirs), 5)
        self.assertTrue(any(vy < -100 for _, vy in dirs))  # Upward star
        self.assertTrue(any(vy > 100 for _, vy in dirs))   # Downward star
        self.assertTrue(any(vx < -100 for vx, _ in dirs))  # Backward star

        # Advance projectile ticks so upward star hits row 0 balloon
        for _ in range(40):
            update_projectiles(self.world, dt=0.025)
            if balloon.balloon_popped:
                break
        self.assertTrue(balloon.balloon_popped)

    def test_iceshroom_freezes_all_enemies(self):
        cx, cy = self.world.layout.get_cell_center(2, 1)
        ice = Plant.create("iceshroom", col=2, row=1, x=cx, y=cy)
        self.world.plants[(2, 1)] = ice

        z1 = Zombie.create("basic", row=0, x=750, y=self.world.layout.get_row_ground_y(0))
        z2 = Zombie.create("ducky", row=2, x=850, y=self.world.layout.get_row_ground_y(2))
        self.world.zombies.extend([z1, z2])

        update_combat(self.world, self.session, dt=0.85)
        self.assertFalse(ice.is_alive)
        self.assertGreater(z1.freeze_timer, 0.0)
        self.assertGreater(z2.freeze_timer, 0.0)
        self.assertEqual(z1.effective_speed, 0.0)

    def test_blover_blows_away_all_balloons(self):
        cx, cy = self.world.layout.get_cell_center(2, 1)
        blover = Plant.create("blover", col=2, row=1, x=cx, y=cy)
        self.world.plants[(2, 1)] = blover

        b1 = Zombie.create("balloon", row=0, x=600, y=self.world.layout.get_row_ground_y(0))
        b2 = Zombie.create("balloon", row=4, x=750, y=self.world.layout.get_row_ground_y(4))
        g1 = Zombie.create("basic", row=1, x=700, y=self.world.layout.get_row_ground_y(1))
        self.world.zombies.extend([b1, b2, g1])

        update_combat(self.world, self.session, dt=0.95)
        self.assertFalse(blover.is_alive)
        self.assertFalse(b1.is_alive)
        self.assertFalse(b2.is_alive)
        self.assertGreater(g1.x, 700.0)
        self.assertGreater(g1.slow_timer, 0.0)

    def test_gloomshroom_pierces_screendoor_in_3x3(self):
        cx, cy = self.world.layout.get_cell_center(3, 1)
        gloom = Plant.create("gloomshroom", col=3, row=1, x=cx, y=cy)
        self.world.plants[(3, 1)] = gloom

        sd = Zombie.create("screendoor", row=0, x=cx + 40, y=self.world.layout.get_row_ground_y(0))
        orig_shield = sd.shield_hp
        orig_hp = sd.hp
        self.world.zombies.append(sd)

        gloom.timer = 0.0
        update_combat(self.world, self.session, dt=0.05)

        self.assertEqual(sd.shield_hp, orig_shield)
        self.assertLess(sd.hp, orig_hp)

    def test_tanglekelp_kills_water_zombie(self):
        cx, cy = self.world.layout.get_cell_center(4, 2)
        kelp = Plant.create("tanglekelp", col=4, row=2, x=cx, y=cy)
        self.world.plants[(4, 2)] = kelp

        ducky = Zombie.create("ducky", row=2, x=cx + 20, y=self.world.layout.get_row_ground_y(2))
        self.world.zombies.append(ducky)

        update_combat(self.world, self.session, dt=0.05)
        self.assertFalse(ducky.is_alive)
        self.assertFalse(kelp.is_alive)

    def test_scaredyshroom_hides_when_zombie_close(self):
        cx, cy = self.world.layout.get_cell_center(2, 1)
        scaredy = Plant.create("scaredyshroom", col=2, row=1, x=cx, y=cy)
        self.world.plants[(2, 1)] = scaredy

        z = Zombie.create("basic", row=1, x=cx + 90, y=self.world.layout.get_row_ground_y(1))
        self.world.zombies.append(z)

        scaredy.timer = 0.0
        update_combat(self.world, self.session, dt=0.05)
        self.assertEqual(scaredy.state, "cry")
        self.assertEqual(len(self.world.projectiles), 0)

    def test_digger_tunnels_and_reverses_at_left_edge(self):
        digger = Zombie.create("digger", row=1, x=self.world.layout.grid_x + 32, y=self.world.layout.get_row_ground_y(1))
        self.assertTrue(digger.underground)
        self.world.zombies.append(digger)

        for _ in range(20):
            update_combat(self.world, self.session, dt=0.05)
            if not digger.underground:
                break

        self.assertFalse(digger.underground)
        self.assertEqual(digger.walk_dir, 1)

    def test_gargantuar_throws_imp_at_half_hp(self):
        garg = Zombie.create("gargantuar", row=1, x=800, y=self.world.layout.get_row_ground_y(1))
        self.world.zombies.append(garg)
        apply_damage(garg, garg.max_hp * 0.55)

        update_combat(self.world, self.session, dt=0.05)
        self.assertFalse(garg.has_imp)
        self.assertTrue(any(z.spec_id == "imp" for z in self.world.zombies))

    def test_endless_mode_wave_escalation(self):
        endless_session = Session(current_level_idx=len(LEVELS) - 1)
        w = World(layout=POOL_LAYOUT, sun=500)
        w.wave_state.total_zombies = 10
        w.wave_state.spawned_count = 10
        w.wave_state.pending_spawns = []
        w.zombies = []

        reward = check_progress(w, endless_session, dt=0.05)
        self.assertIsNone(reward)
        self.assertFalse(w.is_victory)
        self.assertEqual(w.wave_state.wave_index, 1)
        self.assertGreater(len(w.wave_state.pending_spawns), 0)
        self.assertEqual(w.sun, 650)

    def test_torchwood_ignites_pea_and_doubles_damage(self):
        cx, cy = self.world.layout.get_cell_center(4, 1)
        torch = Plant.create("torchwood", col=4, row=1, x=cx, y=cy)
        self.world.plants[(4, 1)] = torch

        pea = Projectile.create_straight("pea", row=1, x=cx - 20, y=cy - 8, damage=20.0)
        self.world.projectiles.append(pea)

        update_projectiles(self.world, dt=0.05)
        self.assertEqual(pea.bullet_type, "firepea")
        self.assertEqual(pea.damage, 40.0)

    def test_torchwood_extinguishes_snowpea(self):
        cx, cy = self.world.layout.get_cell_center(3, 1)
        torch = Plant.create("torchwood", col=3, row=1, x=cx, y=cy)
        self.world.plants[(3, 1)] = torch

        snowpea = Projectile.create_straight("snowpea", row=1, x=cx - 15, y=cy - 8, damage=20.0)
        self.world.projectiles.append(snowpea)

        update_projectiles(self.world, dt=0.05)
        self.assertEqual(snowpea.bullet_type, "pea")

    def test_cattail_smart_homing_and_balloon_priority(self):
        cx, cy = self.world.layout.get_cell_center(2, 2)
        lily = Plant.create("lilypad", col=2, row=2, x=cx, y=cy)
        cattail = Plant.create("cattail", col=2, row=2, x=cx, y=cy, carrier=lily)
        self.world.carriers[(2, 2)] = lily
        self.world.plants[(2, 2)] = cattail

        ground_z = Zombie.create("basic", row=4, x=400, y=self.world.layout.get_row_ground_y(4))
        self.world.zombies.append(ground_z)

        balloon_z = Zombie.create("balloon", row=0, x=750, y=self.world.layout.get_row_ground_y(0))
        self.world.zombies.append(balloon_z)

        cattail.timer = 0.0
        update_combat(self.world, self.session, dt=0.05)

        self.assertEqual(len(self.world.projectiles), 1)
        spike = self.world.projectiles[0]
        self.assertEqual(spike.target_zombie_id, balloon_z.id)

        for _ in range(50):
            if not spike.alive:
                break
            update_projectiles(self.world, dt=0.04)

        self.assertFalse(spike.alive)
        self.assertTrue(balloon_z.balloon_popped)
        self.assertEqual(balloon_z.shield_hp, 0.0)

    def test_planting_upgrade_validation_messages(self):
        allowed, reason = can_plant("twinsunflower", col=0, row=0, world=self.world, session=self.session)
        self.assertFalse(allowed)
        self.assertIn("双子向日葵", reason)

        allowed, reason = can_plant("cattail", col=0, row=0, world=self.world, session=self.session)
        self.assertFalse(allowed)
        self.assertIn("猫尾草", reason)

        allowed, reason = can_plant("gatlingpea", col=0, row=0, world=self.world, session=self.session)
        self.assertFalse(allowed)
        self.assertIn("机枪射手", reason)

        self.session.selected_seeds = ["twinsunflower"]
        self.session.active_seed_idx = 0
        planted, err_msg = execute_plant_action(col=0, row=0, world=self.world, session=self.session)
        self.assertIsNone(planted)
        self.assertIn("双子向日葵", err_msg)

    def test_zombie_health_bar_covers_shield_from_first_hit(self):
        bucket_z = Zombie.create("bucket", row=1, x=800, y=self.world.layout.get_row_ground_y(1))
        self.assertEqual(bucket_z.total_max_hp, 1150.0)
        apply_damage(bucket_z, 20.0)
        self.assertEqual(bucket_z.shield_hp, 930.0)
        self.assertLess(bucket_z.health_ratio, 1.0)

    def test_repeater_and_gatling_burst_salvos(self):
        cx, cy = self.world.layout.get_cell_center(0, 1)
        repeater = Plant.create("repeater", col=0, row=1, x=cx, y=cy)
        self.world.plants[(0, 1)] = repeater

        zombie = Zombie.create("basic", row=1, x=700, y=self.world.layout.get_row_ground_y(1))
        self.world.zombies.append(zombie)

        repeater.timer = 0.0
        update_combat(self.world, self.session, dt=0.05)
        self.assertEqual(len(self.world.projectiles), 1)
        self.assertEqual(repeater.burst_remaining, 1)

        update_combat(self.world, self.session, dt=0.16)
        self.assertEqual(len(self.world.projectiles), 2)
        self.assertEqual(repeater.burst_remaining, 0)

    def test_land_zombie_drowns_in_pool_water(self):
        bucket_z = Zombie.create("bucket", row=2, x=600, y=self.world.layout.get_row_ground_y(2))
        self.world.zombies.append(bucket_z)
        update_combat(self.world, self.session, dt=0.05)
        self.assertFalse(bucket_z.is_alive)
        self.assertTrue(any("淹死了" in ft.text for ft in self.world.floating_texts))

    def test_garlic_two_bites_mechanic(self):
        cx, cy = self.world.layout.get_cell_center(3, 0)
        garlic = Plant.create("garlic", col=3, row=0, x=cx, y=cy)
        self.world.plants[(3, 0)] = garlic

        zombie1 = Zombie.create("basic", row=0, x=cx + 10, y=self.world.layout.get_row_ground_y(0))
        self.world.zombies.append(zombie1)
        update_combat(self.world, self.session, dt=0.05)
        self.assertEqual(garlic.hp, 200.0)
        self.assertNotEqual(zombie1.row, 0)

        zombie2 = Zombie.create("basic", row=0, x=cx + 10, y=self.world.layout.get_row_ground_y(0))
        self.world.zombies.append(zombie2)
        update_combat(self.world, self.session, dt=0.05)
        self.assertFalse(garlic.is_alive)

    def test_agave_melee_attack_and_execute_slash(self):
        cx, cy = self.world.layout.get_cell_center(2, 1)
        agave = Plant.create("agave", col=2, row=1, x=cx, y=cy)
        self.world.plants[(2, 1)] = agave

        bucket = Zombie.create("bucket", row=1, x=cx + 60, y=self.world.layout.get_row_ground_y(1))
        self.world.zombies.append(bucket)
        agave.timer = 0.0
        update_combat(self.world, self.session, dt=0.05)
        self.assertEqual(bucket.shield_hp, 875.0)

        imp = Zombie.create("imp", row=1, x=cx + 40, y=self.world.layout.get_row_ground_y(1))
        self.world.zombies.append(imp)
        agave.timer = 0.0
        update_combat(self.world, self.session, dt=0.05)
        self.assertFalse(imp.is_alive)

    def test_slot_capacity_expands_to_9_and_10(self):
        s = Session(highest_level=0)
        self.assertEqual(s.max_seed_slots, 8)

        s_beat_30 = Session(highest_level=30)
        self.assertEqual(s_beat_30.max_seed_slots, 9)

        s_art_9 = Session(unlocked_artifacts={"belt_9"})
        self.assertEqual(s_art_9.max_seed_slots, 9)

        s_beat_45 = Session(highest_level=45)
        self.assertEqual(s_beat_45.max_seed_slots, 10)

        s_art_10 = Session(unlocked_artifacts={"master_belt"})
        self.assertEqual(s_art_10.max_seed_slots, 10)

    def test_magicshroom_fires_magic_cards(self):
        cx, cy = self.world.layout.get_cell_center(1, 1)
        magic = Plant.create("magicshroom", col=1, row=1, x=cx, y=cy)
        self.world.plants[(1, 1)] = magic

        z = Zombie.create("basic", row=1, x=800, y=self.world.layout.get_row_ground_y(1))
        self.world.zombies.append(z)

        magic.timer = 0.0
        update_combat(self.world, self.session, dt=0.05)
        self.assertEqual(len(self.world.projectiles), 1)
        self.assertEqual(self.world.projectiles[0].bullet_type, "magic_card")

    def test_victory_screen_transition_zero_crashes(self):
        from app.renderers.hud import render_hud
        from app.renderers.overlays import render_victory
        from app.hud_layout import compute_hud_layout

        session_won = Session(highest_level=19, unlocked_artifacts={"master_belt"})
        stale_hud = compute_hud_layout(8)
        canvas = pygame.Surface((1200, 760))
        render_hud(canvas, self.world, session_won, (0, 0), stale_hud)
        btns = render_victory(canvas, None)
        self.assertIn("next_level", btns)
        self.assertIn("menu", btns)

    def test_splitpea_dual_shooting_forward_and_backward(self):
        cx, cy = self.world.layout.get_cell_center(3, 1)
        splitpea = Plant.create("splitpea", col=3, row=1, x=cx, y=cy)
        self.world.plants[(3, 1)] = splitpea

        z_back = Zombie.create("basic", row=1, x=cx - 80, y=self.world.layout.get_row_ground_y(1))
        z_front = Zombie.create("basic", row=1, x=cx + 120, y=self.world.layout.get_row_ground_y(1))
        self.world.zombies.extend([z_back, z_front])

        splitpea.timer = 0.0
        update_combat(self.world, self.session, dt=0.033)
        vxs = [p.vx for p in self.world.projectiles]
        self.assertTrue(any(vx > 0 for vx in vxs))
        self.assertTrue(any(vx < 0 for vx in vxs))

        update_combat(self.world, self.session, dt=0.16)
        self.assertGreaterEqual(len([p for p in self.world.projectiles if p.vx < 0]), 2)

    def test_cobcannon_artillery_global_bombardment(self):
        cx, cy = self.world.layout.get_cell_center(1, 0)
        cob = Plant.create("cobcannon", col=1, row=0, x=cx, y=cy)
        self.world.plants[(1, 0)] = cob

        z_distant = Zombie.create("bucket", row=3, x=700, y=self.world.layout.get_row_ground_y(3))
        self.world.zombies.append(z_distant)

        cob.timer = 0.0
        update_combat(self.world, self.session, dt=0.05)
        cobs = [p for p in self.world.projectiles if p.bullet_type == "cob_missile"]
        self.assertEqual(len(cobs), 1)
        cobs[0].flight_t = 1.0
        update_projectiles(self.world, dt=0.05)
        self.assertFalse(z_distant.is_alive)

    def test_spikerock_upgrade_and_high_damage(self):
        cx, cy = self.world.layout.get_cell_center(2, 0)
        self.world.plants[(2, 0)] = Plant.create("spikeweed", col=2, row=0, x=cx, y=cy)

        can_up, _ = can_plant("spikerock", 2, 0, self.world, self.session)
        self.assertTrue(can_up)
        spikerock = perform_plant("spikerock", 2, 0, self.world, self.session)
        self.assertEqual(spikerock.spec_id, "spikerock")

        z = Zombie.create("cone", row=0, x=cx + 10, y=self.world.layout.get_row_ground_y(0))
        self.world.zombies.append(z)
        update_combat(self.world, self.session, dt=1.0)
        self.assertAlmostEqual(z.hp, 200.0 - 95.0, delta=5.0)

    def test_save_load_schema_and_type_safety(self):
        from infra.json_save import JsonSaveAdapter
        import tempfile
        import json
        with tempfile.NamedTemporaryFile("w", delete=False, suffix=".json", encoding="utf-8") as tf:
            json.dump({
                "current_level": "invalid_str",
                "highest_level": "999",
                "menu_chapter_idx": 99,
                "speed_multiplier": 2.5,
                "is_fullscreen": True
            }, tf)
            tmp_path = Path(tf.name)

        try:
            adapter = JsonSaveAdapter(tmp_path)
            s = adapter.load()
            self.assertEqual(s.current_level_idx, 0)
            self.assertEqual(s.highest_level, len(LEVELS) - 1)
            self.assertEqual(s.menu_chapter_idx, 5)
            self.assertEqual(s.speed_multiplier, 2.5)
            self.assertTrue(s.is_fullscreen)
        finally:
            if tmp_path.exists():
                tmp_path.unlink()

    def test_hud_zero_cooldown_safety(self):
        from app.renderers.hud import render_hud
        canvas = pygame.Surface((1200, 760))
        self.session.seed_cooldowns["sunflower"] = 5.0
        orig_cd = PLANTS["sunflower"].cooldown
        object.__setattr__(PLANTS["sunflower"], "cooldown", 0.0)
        try:
            render_hud(canvas, self.world, self.session, (0, 0), None)
        finally:
            object.__setattr__(PLANTS["sunflower"], "cooldown", orig_cd)


if __name__ == "__main__":
    unittest.main()
