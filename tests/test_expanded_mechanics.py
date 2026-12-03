# -*- coding: utf-8 -*-
"""全面测试 48 植物、25 僵尸、6 章节 51 关扩展玩法机制与依赖倒置 (DIP) 解耦架构。

覆盖：
1. 南瓜头三层防线啃食优先级与分层铲除/黄金铲返还；
2. 黑夜墓碑禁种、墓碑吞噬者消化产阳光、旗帜大波从墓碑钻出伏兵；
3. 迷雾地图机制、路灯花圆形透视照亮与三叶草全局吹散浓雾；
4. 冰车碾压三层植物并留冰道、冰道禁种、地刺/地刺王扎爆冰车轮胎、火爆辣椒整行融冰；
5. 舞王周期召唤 4 路伴舞、辣椒僵尸定时整行自爆焚烧；
6. 磁力菇汲取铁桶/铁门/橄榄盔金属护甲及震出地下矿工；
7. 屋顶斜瓦地形开局自动预铺花盆、无花盆禁种、先铺花盆后种植物与套南瓜头；
8. 仙人掌切换增高打击空中气球、寒冰大喷菇穿透铁门并附加减速；
9. 多旗帜波次生成比例 (`flag_ratios`) 与触发状态；
10. GameController 严格面向 `SoundPort` / `SavePort` 协议的 DIP 注入运行测试。
"""

import os
import sys
import unittest
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

os.environ["SDL_VIDEODRIVER"] = "dummy"
os.environ["SDL_AUDIODRIVER"] = "dummy"

import pygame
pygame.init()

from config.data_loader import get_balance
from domain.model.plant import Plant
from domain.model.session import Session
from domain.model.world import World
from domain.model.zombie import Zombie
from domain.rules.combat import update_combat
from domain.rules.environment import is_fog_cleared_at
from domain.rules.planting import can_plant, perform_plant, shovel_plant
from domain.rules.progress import check_progress
from domain.rules.projectile_rules import update_projectiles
from domain.rules.wave_builder import build_level_waves
from domain.spec.field_layout import LAND_LAYOUT, ROOF_LAYOUT
from domain.spec.levels import LEVELS
from infra.pygame_input import InputEvent
from app.controller import GameController
from app.renderers.menu import render_menu
from app.renderers.seed_select import render_seed_select
from app.renderers.battle import render_battle
from app.renderers.hud import render_hud


class _FakeSoundPort:
    def __init__(self):
        self.sounds: list[str] = []
        self.music: list[str] = []
        self.stopped = False

    def play_sound(self, name: str) -> None:
        self.sounds.append(name)

    def play_music(self, track: str) -> None:
        self.music.append(track)

    def stop_music(self) -> None:
        self.stopped = True


class _InMemorySavePort:
    def __init__(self, initial: Session | None = None):
        self.saved: Session = initial or Session()
        self.save_calls = 0

    def load(self) -> Session:
        return self.saved

    def save(self, session: Session) -> bool:
        self.saved = session
        self.save_calls += 1
        return True


class TestExpandedMechanics(unittest.TestCase):
    def test_pumpkin_three_layer_defense_and_shovel_order(self):
        """验证南瓜头外甲先承伤、破甲后转伤主体植物，以及由表及里分层铲除返还。"""
        session = Session(
            unlocked_plants={"sunflower", "pumpkin"},
            unlocked_artifacts={"golden_shovel"},
        )
        world = World(layout=LAND_LAYOUT, sun=1000)

        sunflower = perform_plant("sunflower", 3, 2, world, session)
        self.assertIsNotNone(sunflower)
        pumpkin = perform_plant("pumpkin", 3, 2, world, session)
        self.assertIsNotNone(pumpkin)
        self.assertEqual(world.get_protector_at(3, 2), pumpkin)

        # 清空卡片冷却后校验不允许在同一格重复套第二层南瓜头
        session.seed_cooldowns.clear()
        dup_ok, dup_reason = can_plant("pumpkin", 3, 2, world, session)
        self.assertFalse(dup_ok)
        self.assertIn("南瓜头", dup_reason)

        # 僵尸优先啃食外层南瓜头，主植物不受损
        gx, gy = LAND_LAYOUT.get_cell_center(3, 2)
        z = Zombie.create("basic", row=2, x=gx + 10.0, y=LAND_LAYOUT.get_row_ground_y(2))
        world.zombies = [z]
        world.rebuild_spatial_index()

        orig_p_hp = pumpkin.hp
        update_combat(world, session, dt=1.0)
        self.assertLess(pumpkin.hp, orig_p_hp)
        self.assertEqual(sunflower.hp, sunflower.max_hp)

        # 黄金阳光铲先铲内部向日葵 (+50)，再铲外层南瓜头 (+125)
        sun_before = world.sun
        self.assertTrue(shovel_plant(3, 2, world, session))
        self.assertIsNone(world.get_plant_at(3, 2))
        self.assertIsNotNone(world.get_protector_at(3, 2))
        self.assertEqual(world.sun, sun_before + 50)

        self.assertTrue(shovel_plant(3, 2, world, session))
        self.assertIsNone(world.get_protector_at(3, 2))
        self.assertEqual(world.sun, sun_before + 50 + 125)

    def test_tombstone_block_buster_and_huge_wave_ambush(self):
        """验证墓碑阻挡普通种植、墓碑吞噬者清理产阳光、旗帜波破土伏兵。"""
        session = Session(
            unlocked_plants={"peashooter", "gravebuster", "pumpkin"},
            current_level_idx=10,
        )
        world = World(layout=LAND_LAYOUT, sun=500)
        world.tombstones.add((6, 1))
        world.tombstones.add((7, 3))

        ok_pea, _ = can_plant("peashooter", 6, 1, world, session)
        ok_pump, _ = can_plant("pumpkin", 6, 1, world, session)
        ok_empty_gb, _ = can_plant("gravebuster", 2, 1, world, session)
        ok_gb, _ = can_plant("gravebuster", 6, 1, world, session)
        self.assertFalse(ok_pea)
        self.assertFalse(ok_pump)
        self.assertFalse(ok_empty_gb)
        self.assertTrue(ok_gb)

        buster = perform_plant("gravebuster", 6, 1, world, session)
        self.assertIsNotNone(buster)
        sun_after_plant = world.sun
        dur = float(get_balance("combat", "gravebuster_duration", 3.2))
        for _ in range(int(dur / 0.1) + 2):
            update_combat(world, session, dt=0.1)

        self.assertFalse(world.has_tombstone_at(6, 1))
        self.assertFalse(buster.is_alive)
        self.assertEqual(world.sun, sun_after_plant + int(get_balance("combat", "gravebuster_sun_reward", 25)))

        # 剩下的墓碑 (7, 3) 在旗帜波到来时冒出僵尸且竖起横幅
        world.wave_state.pending_spawns = [{
            "spawn_time": 1.0,
            "spec_id": "flag",
            "row": 0,
            "flag_index": 0,
            "is_final_flag": True,
        }]
        world.wave_state.total_zombies = 1
        world.game_time = 0.99
        check_progress(world, session, dt=0.05)

        self.assertGreater(world.banner_timer, 0.0)
        self.assertTrue(world.wave_state.final_wave_triggered)
        self.assertTrue(any(z.row == 3 for z in world.zombies))

    def test_fog_plantern_and_blover_visibility(self):
        """验证迷雾隐蔽判定、路灯花环形照亮以及三叶草吹散浓雾。"""
        session = Session(unlocked_plants={"plantern", "blover"})
        world = World(layout=LAND_LAYOUT, sun=500, has_fog=True)

        far_x, far_y = LAND_LAYOUT.get_cell_center(7, 2)
        self.assertFalse(is_fog_cleared_at(world, far_x, far_y))

        px, py = LAND_LAYOUT.get_cell_center(6, 2)
        world.plants[(6, 2)] = Plant.create("plantern", 6, 2, px, py)
        self.assertTrue(is_fog_cleared_at(world, far_x, far_y))

        # 拆除路灯花后再次被迷雾笼罩，激活三叶草后全屏驱雾
        del world.plants[(6, 2)]
        self.assertFalse(is_fog_cleared_at(world, far_x, far_y))
        world.plants[(1, 1)] = Plant.create("blover", 1, 1, *LAND_LAYOUT.get_cell_center(1, 1))
        update_combat(world, session, dt=1.0)
        self.assertGreater(world.fog_clear_timer, 0.0)
        self.assertTrue(is_fog_cleared_at(world, far_x, far_y))

    def test_zomboni_ice_trail_spikerock_puncture_and_jalapeno_melt(self):
        """验证冰车压碎防线留冰道、地刺扎爆轮胎及火爆辣椒整行融冰。"""
        session = Session(unlocked_plants={"wallnut", "spikeweed", "jalapeno"})
        world = World(layout=LAND_LAYOUT, sun=1000)
        c6_x, c6_y = LAND_LAYOUT.get_cell_center(6, 1)
        world.plants[(6, 1)] = Plant.create("wallnut", 6, 1, c6_x, c6_y)

        # 冰车碾压坚果并留下冰道
        zomboni = Zombie.create("zomboni", row=1, x=c6_x + 12.0, y=LAND_LAYOUT.get_row_ground_y(1))
        world.zombies = [zomboni]
        world.rebuild_spatial_index()
        update_combat(world, session, dt=0.05)

        self.assertFalse(world.plants[(6, 1)].is_alive)
        self.assertIn((6, 1), world.ice_trails)
        can_ice, reason_ice = can_plant("wallnut", 6, 1, world, session)
        self.assertFalse(can_ice)
        self.assertIn("冰道", reason_ice)

        # 前方格部署地刺扎爆冰车轮胎
        c4_x, c4_y = LAND_LAYOUT.get_cell_center(4, 1)
        world.plants[(4, 1)] = Plant.create("spikeweed", 4, 1, c4_x, c4_y)
        zomboni.x = c4_x + 12.0
        update_combat(world, session, dt=0.05)
        self.assertFalse(zomboni.is_alive)
        self.assertFalse(world.plants[(4, 1)].is_alive)

        # 火爆辣椒整行融化冰道
        j_x, j_y = LAND_LAYOUT.get_cell_center(1, 1)
        world.plants[(1, 1)] = Plant.create("jalapeno", 1, 1, j_x, j_y)
        for _ in range(15):
            update_combat(world, session, dt=0.1)
        self.assertNotIn((6, 1), world.ice_trails)

    def test_dancing_summon_and_jalapeno_zombie_explosion(self):
        """验证舞王召唤 4 路伴舞与辣椒僵尸定时爆破造成 650 烈焰伤害（先烧外甲再烧本体，坚果能存活）。"""
        session = Session()
        world = World(layout=LAND_LAYOUT, sun=500)
        world.plants[(2, 2)] = Plant.create("peashooter", 2, 2, *LAND_LAYOUT.get_cell_center(2, 2))
        world.plants[(5, 2)] = Plant.create("wallnut", 5, 2, *LAND_LAYOUT.get_cell_center(5, 2))

        dancer = Zombie.create("dancing", row=2, x=750.0, y=LAND_LAYOUT.get_row_ground_y(2))
        dancer.summon_timer = 0.02
        jp_z = Zombie.create("jalapeno_zombie", row=2, x=820.0, y=LAND_LAYOUT.get_row_ground_y(2))
        jp_z.jalapeno_timer = 0.02
        world.zombies = [dancer, jp_z]
        world.rebuild_spatial_index()

        update_combat(world, session, dt=0.05)
        backups = [z for z in world.zombies if z.spec_id == "backup"]
        self.assertEqual(len(backups), 4)
        self.assertFalse(jp_z.is_alive)
        # 300HP 豌豆射手被 650 烈焰烧毁，4000HP 坚果墙成功扛住扣至 3350HP
        self.assertFalse(world.plants[(2, 2)].is_alive)
        self.assertTrue(world.plants[(5, 2)].is_alive)
        self.assertAlmostEqual(world.plants[(5, 2)].hp, world.plants[(5, 2)].max_hp - 650.0, delta=10.0)

    def test_magnetshroom_disarms_metal_and_uproots_digger(self):
        """验证磁力菇吸走黑橄榄头盔及震出地下矿工。"""
        session = Session(unlocked_plants={"magnetshroom"})
        world = World(layout=LAND_LAYOUT, sun=500)
        mx, my = LAND_LAYOUT.get_cell_center(3, 2)
        mag = Plant.create("magnetshroom", 3, 2, mx, my)
        world.plants[(3, 2)] = mag

        digger = Zombie.create("digger", row=2, x=mx + 120.0, y=LAND_LAYOUT.get_row_ground_y(2))
        black_fb = Zombie.create("black_football", row=1, x=mx + 140.0, y=LAND_LAYOUT.get_row_ground_y(1))
        world.zombies = [digger, black_fb]
        world.rebuild_spatial_index()

        # 优先震出地下矿工并进入冷却
        update_combat(world, session, dt=0.05)
        self.assertFalse(digger.underground)
        self.assertGreater(digger.digger_stun_timer, 0.0)
        self.assertGreater(mag.magnet_cooldown, 0.0)

        # 冷却结束后吸走黑橄榄球头盔
        mag.magnet_cooldown = 0.0
        update_combat(world, session, dt=0.05)
        self.assertEqual(black_fb.shield_hp, 0.0)
        self.assertGreater(mag.magnet_cooldown, 0.0)

    def test_roof_flowerpot_opening_and_planting_rules(self):
        """验证第 5 章屋顶开局预铺花盆与无花盆禁种、放花盆后再种植物与套南瓜。"""
        from usecases.start_level import start_level

        session = Session(
            current_level_idx=40,
            unlocked_plants={"sunflower", "flowerpot", "melonpult", "pumpkin"},
        )
        world = start_level(40, session)
        world.sun = 1000
        self.assertTrue(world.layout.is_roof)
        self.assertEqual(len(world.carriers), 3 * ROOF_LAYOUT.rows)

        # 第 5 列起最初空无花盆，不可直接种植物
        ok_no_pot, reason = can_plant("melonpult", 5, 2, world, session)
        self.assertFalse(ok_no_pot)
        self.assertIn("花盆", reason)

        # 放上花盆后即可正常部署西瓜与外层南瓜头
        session.seed_cooldowns.clear()
        self.assertTrue(can_plant("flowerpot", 5, 2, world, session)[0])
        pot = perform_plant("flowerpot", 5, 2, world, session)
        melon = perform_plant("melonpult", 5, 2, world, session)
        pump = perform_plant("pumpkin", 5, 2, world, session)
        self.assertIsNotNone(pot)
        self.assertIsNotNone(melon)
        self.assertIsNotNone(pump)

    def test_cactus_antiair_and_icyfume_piercing_slow(self):
        """验证仙人掌对气球升高射出防空刺与寒冰大喷菇穿透门盾减速。"""
        session = Session(unlocked_plants={"cactus", "icyfume"})
        world = World(layout=LAND_LAYOUT, sun=1000)

        cx1, cy1 = LAND_LAYOUT.get_cell_center(1, 0)
        cactus = Plant.create("cactus", 1, 0, cx1, cy1)
        cactus.timer = 0.0
        world.plants[(1, 0)] = cactus

        balloon = Zombie.create("balloon", row=0, x=700.0, y=LAND_LAYOUT.get_row_ground_y(0))
        world.zombies.append(balloon)
        update_combat(world, session, dt=0.05)

        self.assertEqual(cactus.state, "tall")
        self.assertTrue(any(p.bullet_type == "cactus_air" for p in world.projectiles))

        for _ in range(40):
            update_projectiles(world, dt=0.04)
            if balloon.balloon_popped:
                break
        self.assertTrue(balloon.balloon_popped)

        # 寒冰大喷菇喷冰雾绕过铁门直接伤本体并减速
        cx2, cy2 = LAND_LAYOUT.get_cell_center(1, 2)
        icy = Plant.create("icyfume", 1, 2, cx2, cy2)
        icy.timer = 0.0
        world.plants[(1, 2)] = icy
        sd = Zombie.create("screendoor", row=2, x=cx2 + 120.0, y=LAND_LAYOUT.get_row_ground_y(2))
        orig_shield = sd.shield_hp
        orig_hp = sd.hp
        world.zombies.append(sd)
        world.rebuild_spatial_index()

        update_combat(world, session, dt=0.05)
        self.assertTrue(any(p.bullet_type == "icy_fume" for p in world.projectiles))
        for _ in range(20):
            update_projectiles(world, dt=0.03)
        self.assertEqual(sd.shield_hp, orig_shield)
        self.assertLess(sd.hp, orig_hp)
        self.assertGreater(sd.slow_timer, 0.0)

    def test_multi_flag_wave_ratios_and_dip_controller(self):
        """验证 3 旗大决战波次旗帜分布以及 GameController 对抽象 Port 依赖倒置的纯内存驱动。"""
        wave = build_level_waves(LEVELS[49])  # 5-10 三旗最终决战
        self.assertEqual(len(wave.flag_ratios), 3)
        self.assertEqual(wave.flag_ratios, sorted(wave.flag_ratios))
        flags = [sp for sp in wave.pending_spawns if sp["spec_id"] == "flag"]
        self.assertEqual(len(flags), 3)
        self.assertTrue(flags[-1]["is_final_flag"])

        # 测试仅注入纯内存 Fake Port 即可驱动 Controller
        fake_sound = _FakeSoundPort()
        fake_save = _InMemorySavePort()
        ctrl = GameController(fake_save.load(), fake_sound, fake_save)
        canvas = pygame.Surface((1200, 760))

        # 切换到第 5 章（屋顶），点选 5-1 关卡进入选卡与战斗并完成全场景渲染
        menu_btns = render_menu(canvas, ctrl.session, (0, 0))
        c4 = menu_btns["chapter_4"]
        ctrl.handle_event(InputEvent(kind="click", x=float(c4.centerx), y=float(c4.centery)), menu_buttons=menu_btns)
        self.assertEqual(ctrl.session.menu_chapter_idx, 4)

        menu_btns2 = render_menu(canvas, ctrl.session, (0, 0))
        self.assertIn("level_40", menu_btns2)
        l40 = menu_btns2["level_40"]
        ctrl.handle_event(InputEvent(kind="click", x=float(l40.centerx), y=float(l40.centery)), menu_buttons=menu_btns2)
        ctrl.handle_event(InputEvent(kind="click", x=float(menu_btns2["start"].centerx), y=float(menu_btns2["start"].centery)), menu_buttons=menu_btns2)
        self.assertEqual(ctrl.mode, "seed_select")

        seed_btns = render_seed_select(canvas, ctrl.session, (float(l40.centerx), float(l40.centery)))
        # 验证 48 株解锁（4-10 通关或 5-1 前至少包含大量植物）且能智能配阵并开战
        auto_btn = seed_btns["auto_fill"]
        ctrl.handle_event(InputEvent(kind="click", x=float(auto_btn.centerx), y=float(auto_btn.centery)), seed_buttons=seed_btns)
        self.assertIn("flowerpot", ctrl.session.selected_seeds)
        start_b = seed_btns["start_battle"]
        ctrl.handle_event(InputEvent(kind="click", x=float(start_b.centerx), y=float(start_b.centery)), seed_buttons=seed_btns)
        self.assertEqual(ctrl.mode, "battle")
        self.assertIsNotNone(ctrl.world)
        render_battle(canvas, ctrl.world, ctrl.session, (300, 300))
        render_hud(canvas, ctrl.world, ctrl.session, (300, 300), ctrl.hud_rects)
        self.assertGreater(fake_save.save_calls, 0)
        self.assertIn("click", fake_sound.sounds)

    def test_magicshroom_nerfed_chance_and_elite_immunity(self):
        """验证魔术菇魅惑率已收敛至 10%，且对巨人/冰车/黑橄榄球/辣椒僵尸免疫魅惑。"""
        import random
        from unittest.mock import patch
        from domain.model.projectile import Projectile

        self.assertAlmostEqual(float(get_balance("combat", "magic_hypno_chance", 0.0)), 0.10)
        world = World(layout=LAND_LAYOUT, sun=500)
        for idx, ztype in enumerate(("gargantuar", "zomboni", "black_football", "jalapeno_zombie")):
            z = Zombie.create(ztype, row=idx, x=600.0, y=LAND_LAYOUT.get_row_ground_y(idx))
            world.zombies.append(z)
            world.projectiles.append(Projectile.create_straight("magic_card", idx, 595.0, z.y - 20, damage=28.0))
        world.rebuild_spatial_index()

        # 即使随机值极小 (0.01 < 0.10)，上述 4 类强力精英依然不可被魔术扑克直接魅惑
        with patch.object(random, "random", return_value=0.01):
            update_projectiles(world, dt=0.02)
        for z in world.zombies:
            self.assertFalse(z.hypnotized, f"{z.spec_id} should be immune to magicshroom hypnotize")

    def test_jalapeno_zombie_counterplay_kill_and_slow(self):
        """验证辣椒僵尸低血打死绝不强制自爆、寒冰减速减半引信及南瓜头护体吸收 650 火伤。"""
        session = Session()
        world = World(layout=LAND_LAYOUT, sun=500)
        cx, cy = LAND_LAYOUT.get_cell_center(2, 1)
        pea = Plant.create("peashooter", 2, 1, cx, cy)
        pump = Plant.create("pumpkin", 2, 1, cx, cy)
        world.plants[(2, 1)] = pea
        world.protectors[(2, 1)] = pump

        # 1. 打成低血量并在引爆前击杀，不会爆炸烧植物
        jp_killed = Zombie.create("jalapeno_zombie", row=1, x=750.0, y=LAND_LAYOUT.get_row_ground_y(1))
        jp_killed.jalapeno_timer = 10.0
        jp_killed.hp = jp_killed.max_hp * 0.10  # 10% 低残血
        world.zombies = [jp_killed]
        world.rebuild_spatial_index()
        update_combat(world, session, dt=0.2)
        self.assertTrue(jp_killed.is_alive)
        self.assertTrue(pea.is_alive)
        jp_killed.apply_damage(999.0)
        update_combat(world, session, dt=0.2)
        self.assertFalse(jp_killed.is_alive)
        self.assertTrue(pea.is_alive)

        # 2. 寒冰减速期间引信倒计时速度减半，且在 3 秒内激活警示标志；引爆先由南瓜外甲吸收 650 火伤
        jp_slow = Zombie.create("jalapeno_zombie", row=1, x=720.0, y=LAND_LAYOUT.get_row_ground_y(1))
        jp_slow.jalapeno_timer = 3.2
        jp_slow.apply_slow(10.0)
        world.zombies = [jp_slow]
        world.rebuild_spatial_index()
        update_combat(world, session, dt=1.0)  # 减速后仅扣 0.5s -> 剩余 2.7s
        self.assertAlmostEqual(jp_slow.jalapeno_timer, 2.7, delta=0.05)
        self.assertTrue(jp_slow.jackbox_opening)

        jp_slow.slow_timer = 0.0
        jp_slow.jalapeno_timer = 0.05
        update_combat(world, session, dt=0.1)
        self.assertFalse(jp_slow.is_alive)
        self.assertTrue(pump.is_alive)
        self.assertTrue(pea.is_alive)
        self.assertEqual(pump.hp, pump.max_hp - 650.0)
        self.assertEqual(pea.hp, pea.max_hp)

    def test_new_four_strong_plants_mechanics(self):
        """验证新增 4 株强力植物：寒冰双发、超级大嘴花、荆棘高坚果、莲藕重炮核心机制。"""
        from domain.spec.field_layout import POOL_LAYOUT

        session = Session(unlocked_plants={"snowrepeater", "bigchomper", "tenmannut", "lotusroot"})
        world = World(layout=POOL_LAYOUT, sun=2000)

        # 1. 寒冰双发 (行0)：单轮开火+连发吐出 2 颗带减速的 snowpea 子弹
        sr = perform_plant("snowrepeater", 1, 0, world, session)
        self.assertIsNotNone(sr)
        sr.timer = 0.0
        z0 = Zombie.create("basic", row=0, x=800.0, y=POOL_LAYOUT.get_row_ground_y(0))
        world.zombies.append(z0)
        world.rebuild_spatial_index()
        update_combat(world, session, dt=0.05)
        update_combat(world, session, dt=0.16)
        snow_projs = [p for p in world.projectiles if p.row == 0 and p.bullet_type == "snowpea"]
        self.assertEqual(len(snow_projs), 2)

        # 2. 超级大嘴花 (行1)：消化时间 7.5s 且重咬巨人 750 伤害
        bc = perform_plant("bigchomper", 2, 1, world, session)
        self.assertIsNotNone(bc)
        garg = Zombie.create("gargantuar", row=1, x=bc.x + 40.0, y=POOL_LAYOUT.get_row_ground_y(1))
        g_hp0 = garg.hp
        world.zombies.append(garg)
        world.rebuild_spatial_index()
        update_combat(world, session, dt=0.05)  # 触发咬击
        update_combat(world, session, dt=0.40)  # 完成咬击结算
        self.assertEqual(garg.hp, g_hp0 - 750.0)
        self.assertAlmostEqual(bc.state_timer, 2.5, delta=0.1)

        # 3. 荆棘高坚果 (行4)：反伤啃食僵尸、阻挡撑杆跳跃并扎爆冰车轮胎
        tmn = perform_plant("tenmannut", 3, 4, world, session)
        self.assertIsNotNone(tmn)
        pole = Zombie.create("pole", row=4, x=tmn.x + 12.0, y=POOL_LAYOUT.get_row_ground_y(4))
        world.zombies.append(pole)
        world.rebuild_spatial_index()
        update_combat(world, session, dt=0.5)
        self.assertTrue(pole.has_vaulted)
        self.assertLess(pole.hp, pole.max_hp)  # 啃咬受到荆棘反伤
        tmn_hp_before_zomboni = tmn.hp
        zomb = Zombie.create("zomboni", row=4, x=tmn.x + 16.0, y=POOL_LAYOUT.get_row_ground_y(4))
        world.zombies.append(zomb)
        world.rebuild_spatial_index()
        update_combat(world, session, dt=0.05)
        self.assertFalse(zomb.is_alive)
        self.assertTrue(tmn.is_alive)
        self.assertAlmostEqual(tmn.hp, tmn_hp_before_zomboni - 1800.0, delta=5.0)

        # 4. 莲藕重炮 (行2 泳池水面直种)：发射 lotus_missile 穿门伤本体且范围溅射同行与邻行僵尸
        ok_water, _ = can_plant("lotusroot", 1, 2, world, session)
        self.assertTrue(ok_water)
        lotus = perform_plant("lotusroot", 1, 2, world, session)
        self.assertIsNotNone(lotus)
        sd_water = Zombie.create("ducky", row=2, x=600.0, y=POOL_LAYOUT.get_row_ground_y(2))
        sd_water.shield_type = "door"
        sd_water.shield_hp = 500.0
        neighbor = Zombie.create("ducky", row=3, x=615.0, y=POOL_LAYOUT.get_row_ground_y(3))
        orig_n_hp = neighbor.hp
        world.zombies.extend([sd_water, neighbor])
        lotus.timer = 0.0
        world.rebuild_spatial_index()
        update_combat(world, session, dt=0.05)
        missiles = [p for p in world.projectiles if p.bullet_type == "lotus_missile"]
        self.assertEqual(len(missiles), 1)
        missiles[0].x = sd_water.x
        update_projectiles(world, dt=0.01)
        self.assertEqual(sd_water.shield_hp, 500.0)
        self.assertEqual(sd_water.hp, sd_water.max_hp - 90.0)
        self.assertEqual(neighbor.hp, orig_n_hp - 45.0)


if __name__ == "__main__":
    unittest.main()
