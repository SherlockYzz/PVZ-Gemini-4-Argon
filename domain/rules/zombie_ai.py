# -*- coding: utf-8 -*-
"""全 25 种僵尸 AI、三层防线啃食优先级（南瓜头 -> 主体 -> 底座）与精英技能逻辑。"""

import math
import random
from config.data_loader import get_balance, t
from domain.model.world import World
from domain.model.zombie import Zombie
from domain.model.particle import CombatParticle, FloatingText
from domain.spec.math_util import lerp
from domain.rules.damage import apply_damage
from domain.rules.environment import clear_ice_row


def _trigger_drown(z: Zombie, world: World) -> None:
    z.hp = 0.0
    z.shield_hp = 0.0
    for _ in range(10):
        world.particles.append(
            CombatParticle(
                kind="splash",
                x=z.x + random.uniform(-16, 16),
                y=z.y - random.uniform(10, 45),
                vx=random.uniform(-45, 45),
                vy=random.uniform(-60, -15),
                color=(140, 225, 255),
                size=random.uniform(5.0, 9.0),
                lifetime=0.35,
            )
        )
    world.floating_texts.append(FloatingText(t("combat.floating.drown"), z.x, z.y - 35, (120, 215, 255)))


def _pick_front_defense_target(world: World, col: int, row: int):
    """三层防线按原版严谨顺序获取前排阻挡目标：南瓜头外甲 -> 主植物（魅惑/大蒜/地刺等）-> 底层睡莲/花盆。"""
    main_p = world.get_plant_at(col, row)
    prot = world.get_protector_at(col, row)
    # 魅惑菇、大蒜、地刺王/地刺等不可被常规套壳覆盖机制吞掉时先按特质判定
    if prot and prot.is_alive:
        if not main_p or main_p.spec_id not in ("spikeweed", "spikerock"):
            return prot, "protector"
    if main_p and main_p.is_alive:
        return main_p, "plant"
    carrier = world.get_carrier_at(col, row)
    if carrier and carrier.is_alive:
        return carrier, "carrier"
    return None, ""


def _destroy_cell_layers(world: World, col: int, row: int) -> None:
    """冰车碾压与辣椒僵尸焚毁整个格子所有植物层（护甲/主植物/底座）。"""
    for mapping in (world.protectors, world.plants, world.carriers):
        unit = mapping.get((col, row))
        if unit:
            unit.hp = 0.0


def update_zombies(world: World, dt: float) -> None:
    slow_bite_mult = float(get_balance("combat", "slow_bite_multiplier", 0.5))
    vault_dur = float(get_balance("combat", "vault_duration", 0.45))
    vault_post_spd = float(get_balance("combat", "vault_post_speed", 18.0))
    digger_spd = float(get_balance("combat", "digger_underground_speed", 38.0))
    digger_stun = float(get_balance("combat", "digger_stun_duration", 1.0))
    jackbox_rad = float(get_balance("combat", "jackbox_explosion_radius", 135.0))
    garg_interval = float(get_balance("combat", "gargantuar_smash_interval", 1.2))
    garg_smash_dmg = float(get_balance("combat", "gargantuar_smash_damage", 1800.0))
    garg_spikerock_dmg = float(get_balance("combat", "gargantuar_spikerock_smash_damage", 300.0))
    spikeweed_dps = float(get_balance("combat", "spikeweed_dps", 35.0))
    spikerock_dps = float(get_balance("combat", "spikerock_dps", 75.0))
    zomboni_spikerock_dmg = float(get_balance("combat", "zomboni_spikerock_cost_hp", 450.0))
    zomboni_tenmannut_dmg = float(get_balance("combat", "zomboni_tenmannut_cost_hp", 1800.0))
    tenmannut_reflect = float(get_balance("combat", "tenmannut_reflect_dps", 65.0))
    jalapeno_dmg = float(get_balance("combat", "jalapeno_zombie_damage", 650.0))
    ice_dur = float(get_balance("combat", "ice_trail_duration", 22.0))
    dance_interval = float(get_balance("combat", "dancing_summon_interval", 13.5))

    for z in world.zombies:
        if not z.is_alive:
            continue

        # 1. 水池溺水判定（陆生非飞行非地下僵尸落水立即淹死）
        if world.layout.is_water(z.row) and not z.is_water and not z.flying and not z.underground:
            _trigger_drown(z, world)
            continue

        z.total_lifetime += dt
        if z.flash_timer > 0:
            z.flash_timer = max(0.0, z.flash_timer - dt)
        if z.freeze_timer > 0:
            z.freeze_timer = max(0.0, z.freeze_timer - dt)
        if z.slow_timer > 0:
            z.slow_timer = max(0.0, z.slow_timer - dt)
        if z.butter_timer > 0:
            z.butter_timer = max(0.0, z.butter_timer - dt)
        if z.digger_stun_timer > 0:
            z.digger_stun_timer = max(0.0, z.digger_stun_timer - dt)

        # 冻结 / 黄油 / 破土眩晕状态下不能移动或攻击
        if z.freeze_timer > 0 or z.butter_timer > 0 or z.digger_stun_timer > 0:
            continue

        bite_mult = slow_bite_mult if z.slow_timer > 0 else 1.0

        # 2. 巨人僵尸半血投掷背上的小鬼
        if z.spec_id == "gargantuar" and z.has_imp and not z.hypnotized:
            if z.hp <= z.max_hp * 0.5 and z.x > world.layout.grid_x + 240:
                z.has_imp = False
                imp_x = max(world.layout.grid_x + 140.0, z.x - 240.0)
                world.zombies.append(Zombie.create("imp", z.row, imp_x, z.y))
                world.floating_texts.append(FloatingText(t("combat.floating.garg_throw_imp"), z.x, z.y - 60, (255, 190, 90)))

        # 3. 舞王僵尸定期召唤最多 4 只伴舞僵尸
        if z.spec_id == "dancing" and not z.hypnotized:
            z.summon_timer -= dt
            if z.summon_timer <= 0 and world.layout.grid_x + 90 <= z.x <= world.layout.grid_right - 40:
                z.summon_timer = dance_interval
                gy_cur = world.layout.get_row_ground_y(z.row)
                offsets = [
                    (z.row, z.x - 90),
                    (z.row, z.x + 90),
                    (z.row - 1, z.x),
                    (z.row + 1, z.x),
                ]
                summoned = 0
                for sr, sx in offsets:
                    if 0 <= sr < world.layout.rows and not world.layout.is_water(sr):
                        s_x = max(world.layout.grid_x + 40.0, min(world.layout.grid_right + 20.0, sx))
                        world.zombies.append(Zombie.create("backup", sr, s_x, world.layout.get_row_ground_y(sr)))
                        summoned += 1
                if summoned > 0:
                    world.floating_texts.append(FloatingText(t("combat.floating.dancing_summon"), z.x, gy_cur - 50, (255, 175, 240)))

        # 4. 辣椒僵尸进场倒计时（冰冻暂停、减速减半；低血击杀可安全熄火，不再绝地强爆；引爆按 650 烈焰先烧外甲）
        if z.spec_id == "jalapeno_zombie" and not z.hypnotized:
            if z.x <= world.layout.grid_right - 15:
                fuse_rate = 0.0 if z.freeze_timer > 0 else (0.5 if z.slow_timer > 0 else 1.0)
                z.jalapeno_timer -= dt * fuse_rate
                if 0.0 < z.jalapeno_timer <= 3.0 and not z.jackbox_opening:
                    z.jackbox_opening = True
                    world.floating_texts.append(FloatingText(t("combat.floating.jalapeno_warn"), z.x - 40, z.y - 58, (255, 110, 60)))
                if z.jalapeno_timer <= 0:
                    world.shake.trigger(magnitude=9.0, duration=0.28)
                    for col_i in range(world.layout.cols):
                        rem_dmg = jalapeno_dmg
                        prot = world.get_protector_at(col_i, z.row)
                        if prot and prot.is_alive:
                            absorbed = min(prot.hp, rem_dmg)
                            prot.take_damage(absorbed)
                            rem_dmg -= absorbed
                        main_p = world.get_plant_at(col_i, z.row)
                        if rem_dmg > 0 and main_p and main_p.is_alive and main_p.spec_id not in ("spikeweed", "spikerock"):
                            absorbed = min(main_p.hp, rem_dmg)
                            main_p.take_damage(absorbed)
                            rem_dmg -= absorbed
                        car = world.get_carrier_at(col_i, z.row)
                        if rem_dmg > 0 and car and car.is_alive:
                            car.take_damage(rem_dmg)
                    clear_ice_row(world, z.row)
                    for lx in range(world.layout.grid_x, world.layout.grid_right, 40):
                        world.particles.append(
                            CombatParticle(
                                kind="flame", x=lx, y=z.y - 25,
                                vx=random.uniform(-25, 25), vy=random.uniform(-45, -10),
                                color=(255, 95, 25), size=random.uniform(9, 14), lifetime=0.45,
                            )
                        )
                    world.floating_texts.append(FloatingText(t("combat.floating.jalapeno_zombie_boom"), z.x, z.y - 45, (255, 110, 60)))
                    z.hp = 0.0
                    z.shield_hp = 0.0
                    continue

        # 5. 小丑僵尸魔盒自爆倒计时
        if z.spec_id == "jackbox" and not z.hypnotized:
            z.jackbox_timer -= dt
            if 0.0 < z.jackbox_timer <= 1.0 and not z.jackbox_opening:
                z.jackbox_opening = True
                world.floating_texts.append(FloatingText(t("combat.floating.jackbox_warn"), z.x, z.y - 50, (255, 90, 90)))
            elif z.jackbox_timer <= 0.0:
                world.shake.trigger(magnitude=11.0, duration=0.35)
                for mapping in (world.plants, world.carriers, world.protectors):
                    for unit in list(mapping.values()):
                        if unit.is_alive and math.hypot(unit.x - z.x, unit.y - z.y) <= jackbox_rad:
                            unit.hp = 0.0
                for _ in range(18):
                    world.particles.append(
                        CombatParticle(
                            kind="ash", x=z.x + random.uniform(-45, 45), y=z.y - random.uniform(10, 60),
                            vx=random.uniform(-110, 110), vy=random.uniform(-110, 110),
                            color=(255, 140, 60), size=random.uniform(7, 13), lifetime=0.4,
                        )
                    )
                world.floating_texts.append(FloatingText(t("combat.floating.jackbox_boom"), z.x, z.y - 40, (255, 100, 80)))
                z.hp = 0.0
                z.shield_hp = 0.0
                continue

        # 6. 矿工僵尸地下掘进与破土反转
        if z.spec_id == "digger" and z.underground:
            dig_step = (digger_spd * (0.5 if z.slow_timer > 0 else 1.0)) * dt
            z.x -= dig_step
            if z.x <= world.layout.grid_x + 28:
                z.underground = False
                z.digger_stun_timer = digger_stun
                z.walk_dir = 1
                world.floating_texts.append(FloatingText(t("combat.floating.digger_emerge"), z.x, z.y - 35, (235, 195, 90)))
            continue

        # 7. 气球僵尸空中飞行越过地面植物
        if z.flying:
            z.eating = False
            z.x -= z.effective_speed * dt
            continue

        # 8. 撑杆 / 海豚空中跳跃过程插值
        if z.vaulting:
            z.vault_progress += dt / max(0.01, vault_dur)
            prog = min(1.0, z.vault_progress)
            z.x = lerp(z.vault_start_x, z.vault_target_x, prog)
            if z.vault_progress >= 1.0:
                z.vaulting = False
                z.has_vaulted = True
                z.base_speed = vault_post_spd
            continue

        # 9. 魅惑僵尸友军向右进攻敌方僵尸
        if z.hypnotized:
            step = z.effective_speed * dt
            z.x += step
            enemy_in_front = next(
                (
                    other for other in world.get_zombies_in_row(z.row)
                    if other.is_alive and not other.hypnotized and not other.underground and not other.flying
                    and 0 <= (other.x - z.x) < 35
                ),
                None,
            )
            if enemy_in_front:
                z.x -= step
                z.eating = True
                enemy_in_front.apply_damage(z.damage * bite_mult * dt)
                other_mult = slow_bite_mult if enemy_in_front.slow_timer > 0 else 1.0
                z.apply_damage(enemy_in_front.damage * other_mult * dt)
            else:
                z.eating = False
            continue

        # 10. 敌方僵尸遇到迎面而来的魅惑僵尸
        hypno_target = next(
            (
                other for other in world.get_zombies_in_row(z.row)
                if other.is_alive and other.hypnotized and 0 <= (z.x - other.x) < 35
            ),
            None,
        )
        if hypno_target:
            z.eating = True
            hypno_target.apply_damage(z.damage * bite_mult * dt)
            other_mult = slow_bite_mult if hypno_target.slow_timer > 0 else 1.0
            z.apply_damage(hypno_target.damage * other_mult * dt)
            continue

        # 11. 冰车僵尸碾压植物与留下光滑冰道
        if z.spec_id == "zomboni":
            cur_c, cur_r = world.layout.pos_to_cell(z.x, world.layout.get_row_center_y(z.row))
            if cur_c is not None and not world.layout.is_water(z.row):
                world.ice_trails[(cur_c, z.row)] = ice_dur
            check_x = z.x - 16
            f_col, _ = world.layout.pos_to_cell(check_x, world.layout.get_row_center_y(z.row))
            if f_col is not None:
                main_p = world.get_plant_at(f_col, z.row)
                if main_p and main_p.is_alive and main_p.spec_id in ("spikeweed", "spikerock", "tenmannut"):
                    if main_p.spec_id == "spikerock":
                        main_p.take_damage(zomboni_spikerock_dmg)
                    elif main_p.spec_id == "tenmannut":
                        main_p.take_damage(zomboni_tenmannut_dmg)
                    else:
                        main_p.hp = 0.0
                    z.hp = 0.0
                    world.shake.trigger(magnitude=6.0, duration=0.2)
                    pop_key = "combat.floating.tenmannut_punctured" if main_p.spec_id == "tenmannut" else "combat.floating.zomboni_punctured"
                    world.floating_texts.append(FloatingText(t(pop_key), z.x, z.y - 45, (255, 210, 80)))
                    continue
                if main_p or world.get_protector_at(f_col, z.row) or world.get_carrier_at(f_col, z.row):
                    _destroy_cell_layers(world, f_col, z.row)
                    world.floating_texts.append(FloatingText(t("combat.floating.zomboni_crushed"), z.x, z.y - 45, (180, 230, 255)))
            z.eating = False
            z.x -= z.effective_speed * dt
            continue

        # 12. 常规僵尸检测前方三层防线目标（南瓜头 -> 主体 -> 底座）
        check_x = z.x + 12 if z.walk_dir > 0 else z.x - 12
        target_plant = None
        target_layer = ""
        col, _ = world.layout.pos_to_cell(check_x, world.layout.get_row_center_y(z.row))
        if col is not None:
            target_plant, target_layer = _pick_front_defense_target(world, col, z.row)

        if target_plant and target_plant.is_alive:
            if target_plant.spec_id == "hypnoshroom":
                target_plant.hp = 0
                z.hypnotize()
                world.floating_texts.append(FloatingText(t("combat.floating.hypno_bite"), z.x, z.y - 25, (220, 120, 255)))
                continue

            if target_plant.spec_id == "garlic":
                bite_damage = target_plant.max_hp * 0.5
                plant_died = target_plant.take_damage(bite_damage)
                world.floating_texts.append(
                    FloatingText(
                        t("combat.floating.garlic_broken" if plant_died else "combat.floating.garlic_half"),
                        target_plant.x, target_plant.y - 30, (255, 100, 100) if plant_died else (240, 180, 50),
                    )
                )
                options = [r for r in (z.row - 1, z.row + 1) if 0 <= r < world.layout.rows]
                if options:
                    new_r = random.choice(options)
                    z.row = new_r
                    z.y = world.layout.get_row_ground_y(new_r)
                    if world.layout.is_water(new_r) and not z.is_water:
                        _trigger_drown(z, world)
                        continue
                world.floating_texts.append(FloatingText(t("combat.floating.garlic_divert"), z.x, z.y - 25, (200, 240, 120)))
                continue

            if z.spec_id in ("pole", "dolphin") and not z.has_vaulted and z.walk_dir < 0:
                main_cell_p = world.get_plant_at(col, z.row) if col is not None else None
                is_tall_blocker = target_plant.spec_id in ("tallnut", "tenmannut") or (
                    main_cell_p is not None and main_cell_p.is_alive and main_cell_p.spec_id in ("tallnut", "tenmannut")
                )
                if is_tall_blocker:
                    z.has_vaulted = True
                    z.base_speed = vault_post_spd
                    world.floating_texts.append(FloatingText(t("combat.floating.tallnut_block"), target_plant.x, target_plant.y - 35, (255, 220, 80)))
                else:
                    z.vaulting = True
                    z.vault_progress = 0.0
                    z.vault_start_x = z.x
                    z.vault_target_x = z.x - world.layout.cell_w * 1.15
                    world.floating_texts.append(FloatingText(t("combat.floating.pole_vault"), z.x, z.y - 25, (255, 200, 50)))
                    continue

            if target_plant.spec_id in ("spikeweed", "spikerock"):
                if z.spec_id == "gargantuar":
                    z.eating = True
                    z.eat_timer += bite_mult * dt
                    if z.eat_timer >= garg_interval:
                        z.eat_timer = 0.0
                        smash_dmg = garg_spikerock_dmg if target_plant.spec_id == "spikerock" else garg_smash_dmg
                        target_plant.take_damage(smash_dmg)
                else:
                    dmg_rate = spikerock_dps if target_plant.spec_id == "spikerock" else spikeweed_dps
                    apply_damage(z, dmg_rate * dt, bypass_shield=True)
                    z.eating = False
                    z.x += z.walk_dir * z.effective_speed * dt
                continue

            if z.spec_id == "snorkel":
                z.submerged = False

            z.eating = True
            if z.spec_id == "gargantuar":
                z.eat_timer += bite_mult * dt
                if z.eat_timer >= garg_interval:
                    z.eat_timer = 0.0
                    world.shake.trigger(magnitude=5.0, duration=0.15)
                    plant_died = target_plant.take_damage(garg_smash_dmg)
                    if plant_died:
                        z.eating = False
                        if target_layer == "protector":
                            world.floating_texts.append(FloatingText(t("combat.floating.pumpkin_broken"), target_plant.x, target_plant.y - 30, (255, 175, 70)))
            else:
                plant_died = target_plant.take_damage(z.damage * bite_mult * dt)
                if target_plant.spec_id == "tenmannut" and tenmannut_reflect > 0:
                    apply_damage(z, tenmannut_reflect * dt, bypass_shield=True)
                    if not z.is_alive:
                        z.eating = False
                if plant_died:
                    z.eating = False
                    if target_layer == "protector":
                        world.floating_texts.append(FloatingText(t("combat.floating.pumpkin_broken"), target_plant.x, target_plant.y - 30, (255, 175, 70)))
        else:
            z.eating = False
            if z.spec_id == "snorkel":
                z.submerged = True
            z.x += z.walk_dir * z.effective_speed * dt
            if z.walk_dir > 0 and z.x >= world.layout.grid_right - 12:
                z.walk_dir = -1
