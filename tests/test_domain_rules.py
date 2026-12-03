# -*- coding: utf-8 -*-
"""Comprehensive Domain Rules & Combat Invariant Tests.
Validates all 40 plants, 17 zombies, 20 levels, damage authority, and grid geometry.
"""

import sys
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from domain.spec.plants import PLANTS
from domain.spec.zombies import ZOMBIES
from domain.spec.levels import LEVELS, CHAPTERS
from domain.spec.field_layout import LAND_LAYOUT, POOL_LAYOUT, ROOF_LAYOUT
from domain.model.zombie import Zombie
from domain.model.world import World
from domain.model.session import Session
from domain.rules.damage import apply_damage
from domain.rules.planting import can_plant, perform_plant, shovel_plant


class TestDomainRules(unittest.TestCase):
    def test_plants_integrity(self):
        self.assertGreaterEqual(len(PLANTS), 40)
        for new_id in ("scaredyshroom", "gloomshroom", "blover", "tanglekelp"):
            self.assertIn(new_id, PLANTS)
        self.assertEqual(PLANTS["twinsunflower"].cost, 150)
        self.assertEqual(PLANTS["sunflower"].cost, 50)
        self.assertEqual(PLANTS["threepeater"].cost, 325)
        self.assertEqual(PLANTS["starfruit"].behavior.bullet_type, "star")
        self.assertGreater(PLANTS["kernelpult"].behavior.butter_chance, 0.0)

    def test_zombies_integrity(self):
        self.assertGreaterEqual(len(ZOMBIES), 17)
        for z_id in ("newspaper", "screendoor", "football", "gargantuar", "balloon", "jackbox", "digger"):
            self.assertIn(z_id, ZOMBIES)
        self.assertGreater(ZOMBIES["newspaper"].shield_hp, 0)
        self.assertEqual(ZOMBIES["screendoor"].shield_type, "door")
        self.assertTrue(ZOMBIES["ducky"].is_water)
        self.assertTrue(ZOMBIES["snorkel"].can_dive)

    def test_levels_and_layouts(self):
        self.assertEqual(len(LEVELS), 51)
        self.assertEqual(len(CHAPTERS), 6)
        self.assertFalse(LEVELS[0].is_pool)
        self.assertFalse(LEVELS[10].is_pool)
        self.assertTrue(LEVELS[20].is_pool)
        self.assertTrue(LEVELS[30].has_fog)
        self.assertTrue(LEVELS[40].is_roof)
        self.assertTrue(LEVELS[50].is_endless)

        self.assertEqual(POOL_LAYOUT.rows, 6)
        self.assertEqual(POOL_LAYOUT.pool_rows, frozenset({2, 3}))
        self.assertTrue(POOL_LAYOUT.is_water_tile(0, 2))
        self.assertFalse(POOL_LAYOUT.is_water_tile(0, 1))
        self.assertTrue(ROOF_LAYOUT.is_roof)
        self.assertEqual(ROOF_LAYOUT.rows, 5)

    def test_damage_authority_and_shields(self):
        z = Zombie.create("newspaper", row=1, x=500, y=200)
        self.assertGreater(z.shield_hp, 0)
        initial_shield = z.shield_hp
        initial_body = z.hp

        dealt, is_dead = apply_damage(z, 40.0)
        self.assertEqual(dealt, 40.0)
        self.assertFalse(is_dead)
        self.assertEqual(z.shield_hp, initial_shield - 40.0)
        self.assertEqual(z.hp, initial_body)

        dealt, is_dead = apply_damage(z, initial_shield)
        self.assertFalse(is_dead)
        self.assertEqual(z.shield_hp, 0)
        self.assertTrue(z.is_enraged)
        self.assertGreater(z.health_ratio, 0.0)

        apply_damage(z, 20.0, butter_duration=4.0)
        self.assertEqual(z.butter_timer, 4.0)
        self.assertEqual(z.effective_speed, 0.0)

    def test_planting_upgrades_and_carriers(self):
        session = Session(
            unlocked_plants={
                "sunflower", "twinsunflower", "lilypad", "peashooter",
                "fumeshroom", "gloomshroom", "tanglekelp",
            }
        )
        world = World(layout=POOL_LAYOUT, sun=1000)

        # 1. 睡莲与向日葵升级双子
        can_pad, _ = can_plant("lilypad", col=3, row=2, world=world, session=session)
        self.assertTrue(can_pad)
        pad = perform_plant("lilypad", col=3, row=2, world=world, session=session)
        self.assertIsNotNone(pad)

        sun = perform_plant("sunflower", col=3, row=2, world=world, session=session)
        self.assertIsNotNone(sun)
        self.assertEqual(sun.carrier, pad)

        twin = perform_plant("twinsunflower", col=3, row=2, world=world, session=session)
        self.assertIsNotNone(twin)
        self.assertEqual(twin.spec_id, "twinsunflower")

        # 2. 忧郁菇升级自大喷菇
        can_gloom_empty, _ = can_plant("gloomshroom", col=1, row=0, world=world, session=session)
        self.assertFalse(can_gloom_empty)
        fume = perform_plant("fumeshroom", col=1, row=0, world=world, session=session)
        self.assertIsNotNone(fume)
        gloom = perform_plant("gloomshroom", col=1, row=0, world=world, session=session)
        self.assertIsNotNone(gloom)
        self.assertEqual(gloom.spec_id, "gloomshroom")

        # 3. 缠绕水草只能直接种水格，不能种陆地或睡莲上
        ok_land, _ = can_plant("tanglekelp", col=4, row=0, world=world, session=session)
        self.assertFalse(ok_land)
        ok_water, _ = can_plant("tanglekelp", col=5, row=2, world=world, session=session)
        self.assertTrue(ok_water)
        kelp = perform_plant("tanglekelp", col=5, row=2, world=world, session=session)
        self.assertIsNotNone(kelp)

    def test_golden_shovel_refund(self):
        session = Session(unlocked_artifacts={"golden_shovel"})
        world = World(sun=100)
        perform_plant("peashooter", col=0, row=0, world=world, session=session)
        self.assertEqual(world.sun, 0)

        success = shovel_plant(0, 0, world, session)
        self.assertTrue(success)
        self.assertEqual(world.sun, 100)
        self.assertIsNone(world.get_plant_at(0, 0))

    def test_pos_to_cell_out_of_bounds_safety(self):
        layout = LAND_LAYOUT
        col, row = layout.pos_to_cell(-100, -100)
        self.assertIsNone(col)
        self.assertIsNone(row)

        col, row = layout.pos_to_cell(1300, 300)
        self.assertIsNone(col)
        self.assertIsNone(row)

        col, row = layout.pos_to_cell(500, 20)
        self.assertIsNone(col)
        self.assertIsNone(row)

        cx, cy = layout.center(3, 2)
        col, row = layout.pos_to_cell(cx, cy)
        self.assertEqual(col, 3)
        self.assertEqual(row, 2)

    def test_external_configs_and_classic_balance(self):
        from config.data_loader import load_game_data, load_texts, get_balance, t
        from domain.model.plant import Plant
        from domain.rules.combat import update_combat

        data = load_game_data()
        texts = load_texts()
        self.assertEqual(len(data["plants"]), 52)
        self.assertEqual(len(data["zombies"]), 25)
        self.assertEqual(len(data["levels"]), 51)
        self.assertEqual(len(data["chapters"]), 6)
        self.assertEqual(len(texts["artifacts"]), 6)
        self.assertTrue(t("menu.btn_start"))
        self.assertEqual(float(get_balance("combat", "slow_bite_multiplier", 0.0)), 0.5)

        # 开局阳光合理在 50~150 之间，早期关固定 50
        self.assertEqual(LEVELS[0].initial_sun, 50)
        self.assertEqual(LEVELS[5].initial_sun, 50)
        for lvl in LEVELS:
            self.assertGreaterEqual(lvl.initial_sun, 50)
            self.assertLessEqual(lvl.initial_sun, 150)

        # 僵尸具备原版 >=100 DPS 啃咬威胁，减速同步减半啃咬速度
        for z in ZOMBIES.values():
            self.assertGreaterEqual(z.damage, 100.0)

        world = World(layout=LAND_LAYOUT, sun=50)
        session = Session()
        cx, cy = LAND_LAYOUT.get_cell_center(2, 1)
        sunflower = Plant.create("sunflower", 2, 1, cx, cy)
        world.plants[(2, 1)] = sunflower
        z_norm = Zombie.create("basic", 1, cx + 10.0, LAND_LAYOUT.get_row_ground_y(1))
        world.zombies = [z_norm]
        world.rebuild_spatial_index()
        # 1.5 秒正常啃咬造成约 150 伤害（300 HP 3 秒吃完）
        for _ in range(90):
            update_combat(world, session, 1.0 / 60.0)
        self.assertAlmostEqual(sunflower.hp, 150.0, delta=5.0)

        # 施加寒冰减速后，1.5 秒内啃咬伤害减半为约 75
        sunflower.hp = 300.0
        z_norm.apply_slow(5.0)
        for _ in range(90):
            update_combat(world, session, 1.0 / 60.0)
        self.assertAlmostEqual(sunflower.hp, 225.0, delta=5.0)

        # 水面单独睡莲也会被水路僵尸啃食消耗
        pool_world = World(layout=POOL_LAYOUT, sun=50)
        px, py = POOL_LAYOUT.get_cell_center(4, 2)
        pad = Plant.create("lilypad", 4, 2, px, py)
        pool_world.carriers[(4, 2)] = pad
        duck = Zombie.create("ducky", 2, px + 8.0, POOL_LAYOUT.get_row_ground_y(2))
        pool_world.zombies = [duck]
        pool_world.rebuild_spatial_index()
        update_combat(pool_world, session, 1.0)
        self.assertLess(pad.hp, pad.max_hp)


if __name__ == "__main__":
    unittest.main()
