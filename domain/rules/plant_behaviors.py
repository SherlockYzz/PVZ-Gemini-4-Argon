# -*- coding: utf-8 -*-
"""全 52 种植物战斗行为、技能状态机与特效处理模块。"""

import math
import random
from config.data_loader import get_balance, t
from domain.model.world import World
from domain.model.plant import Plant
from domain.model.zombie import Zombie
from domain.model.projectile import Projectile
from domain.model.sun import Sun
from domain.model.particle import CombatParticle, FloatingText
from domain.spec.plants import BehaviorKind
from domain.spec.math_util import lerp
from domain.rules.damage import apply_damage
from domain.rules.environment import clear_ice_row

_METAL_SHIELD_TYPES = frozenset({"bucket", "door", "football_helmet", "helmet"})


def is_targetable_ground_zombie(z: Zombie) -> bool:
    """常规地面植物可瞄准并击中的敌方僵尸（排除地下矿工与空中气球）。"""
    return z.is_alive and not z.hypnotized and not z.underground and not z.flying


def update_plants(world: World, dt: float) -> None:
    """驱动全场上全部 48 种植物（含外层护甲、底座）的年龄、状态机与技能周期。"""
    for prot in list(world.protectors.values()):
        if prot.is_alive:
            prot.age += dt

    for car in list(world.carriers.values()):
        if car.is_alive:
            car.age += dt

    for (col, row), plant in list(world.plants.items()):
        if not plant.is_alive:
            continue

        plant.age += dt
        b_spec = plant.spec.behavior

        if plant.scale > 1.0:
            plant.scale = max(1.0, plant.scale - dt * 2.0)
        if plant.attack_anim_timer > 0:
            plant.attack_anim_timer = max(0.0, plant.attack_anim_timer - dt)

        # 特殊/一次性/状态驱动植物分发
        if plant.spec_id == "potatomine":
            _tick_potatomine(plant, row, b_spec, world, dt)
            continue
        if plant.spec_id in ("cherrybomb", "jalapeno", "doomshroom"):
            _tick_exploder(plant, b_spec, world, dt)
            continue
        if plant.spec_id == "iceshroom":
            _tick_iceshroom(plant, b_spec, world, dt)
            continue
        if plant.spec_id == "blover":
            _tick_blover(plant, b_spec, world, dt)
            continue
        if plant.spec_id == "tanglekelp":
            _tick_tanglekelp(plant, row, b_spec, world)
            continue
        if plant.spec_id == "gravebuster":
            _tick_gravebuster(plant, col, row, world, dt)
            continue
        if plant.spec_id == "magnetshroom":
            _tick_magnetshroom(plant, world, dt)
            continue
        if plant.spec_id in ("chomper", "bigchomper"):
            _tick_chomper(plant, row, world, dt)
            continue
        if plant.spec_id == "squash":
            _tick_squash(plant, row, world, dt)
            continue
        if plant.spec_id == "scaredyshroom":
            if _check_scaredy_hiding(plant, row, world):
                continue

        # 静默功能植物（坚果/高坚果/荆棘高坚果/火炬/路灯/大蒜/魅惑/花盆/睡莲/南瓜）无周期行为
        if b_spec.kind in (BehaviorKind.DEFENDER,) or plant.spec_id in ("torchwood", "plantern", "garlic", "hypnoshroom", "tenmannut"):
            continue

        # 处理连发子弹队列
        if plant.burst_remaining > 0:
            _tick_burst_queue(plant, b_spec, world, dt)

        # 周期触发行为
        plant.timer -= dt
        if plant.timer <= 0:
            _trigger_periodic_behavior(plant, row, b_spec, world)


def _tick_potatomine(plant: Plant, row: int, b_spec, world: World, dt: float) -> None:
    if plant.state == "priming":
        plant.state_timer -= dt
        if plant.state_timer <= 0:
            plant.state = "idle"
    elif plant.state == "idle":
        triggered = any(
            is_targetable_ground_zombie(z) and abs(z.x - plant.x) < 38
            for z in world.get_zombies_in_row(row)
        )
        if triggered:
            radius = b_spec.area_radius or 82.0
            for z in world.get_zombies_in_row(row):
                if is_targetable_ground_zombie(z) and abs(z.x - plant.x) < radius:
                    apply_damage(z, b_spec.damage, is_ash=True)
            plant.hp = 0
            world.shake.trigger(magnitude=8.0, duration=0.22)
            world.floating_texts.append(FloatingText(t("combat.floating.spudow"), plant.x, plant.y - 32, (255, 220, 80)))
            for _ in range(10):
                world.particles.append(
                    CombatParticle(
                        kind="ash",
                        x=plant.x + random.uniform(-16, 16),
                        y=plant.y + random.uniform(-12, 8),
                        vx=random.uniform(-60, 60),
                        vy=random.uniform(-70, 10),
                        color=(140, 95, 55),
                        size=random.uniform(7, 13),
                        lifetime=0.35,
                    )
                )


def _tick_exploder(plant: Plant, b_spec, world: World, dt: float) -> None:
    plant.state_timer += dt
    trigger_delay = b_spec.delay if b_spec.delay > 0 else 1.0
    if plant.state_timer >= trigger_delay:
        detonate_explosive_plant(plant, world)
        plant.hp = 0


def detonate_explosive_plant(plant: Plant, world: World) -> None:
    px, py = plant.x, plant.y
    world.shake.trigger(magnitude=12.0, duration=0.35)

    if plant.spec_id == "jalapeno":
        for z in world.get_zombies_in_row(plant.row):
            if not z.underground:
                apply_damage(z, 1800.0, is_ash=True)
        if clear_ice_row(world, plant.row):
            world.floating_texts.append(FloatingText(t("combat.floating.ice_melted"), px, py - 35, (255, 190, 90)))
        for lx in range(world.layout.grid_x, world.layout.grid_right, 40):
            world.particles.append(
                CombatParticle(
                    kind="flame",
                    x=lx,
                    y=py + random.uniform(-12, 12),
                    vx=random.uniform(-20, 20),
                    vy=random.uniform(-45, -10),
                    color=(255, 110, 30),
                    size=random.uniform(9, 15),
                    lifetime=0.45,
                )
            )
    elif plant.spec_id == "cherrybomb":
        for z in world.zombies:
            if z.is_alive and not z.hypnotized and not z.underground:
                if math.hypot(z.x - px, z.y - py) < 185.0:
                    apply_damage(z, 1800.0, is_ash=True)
        for _ in range(20):
            world.particles.append(
                CombatParticle(
                    kind="ash",
                    x=px + random.uniform(-60, 60),
                    y=py + random.uniform(-60, 60),
                    vx=random.uniform(-110, 110),
                    vy=random.uniform(-110, 110),
                    color=(255, 90, 40),
                    size=random.uniform(8, 16),
                    lifetime=0.45,
                )
            )
    elif plant.spec_id == "doomshroom":
        for z in world.zombies:
            if z.is_alive and not z.hypnotized and not z.underground:
                if math.hypot(z.x - px, z.y - py) < 320.0:
                    apply_damage(z, 3000.0, is_ash=True)
        for _ in range(30):
            world.particles.append(
                CombatParticle(
                    kind="ash",
                    x=px + random.uniform(-110, 110),
                    y=py + random.uniform(-110, 110),
                    vx=random.uniform(-130, 130),
                    vy=random.uniform(-130, 130),
                    color=(140, 80, 180),
                    size=random.uniform(10, 18),
                    lifetime=0.6,
                )
            )


def _tick_iceshroom(plant: Plant, b_spec, world: World, dt: float) -> None:
    plant.state_timer += dt
    if plant.state_timer >= (b_spec.delay or 0.8):
        world.shake.trigger(magnitude=6.0, duration=0.25)
        ice_freeze = float(get_balance("combat", "ice_shroom_freeze_duration", 4.0))
        ice_slow = float(get_balance("combat", "ice_shroom_slow_duration", 10.0))
        for z in world.zombies:
            if z.is_alive and not z.hypnotized and not z.underground:
                apply_damage(z, b_spec.damage, freeze_duration=ice_freeze, slow_duration=ice_slow, bypass_shield=True)
        world.floating_texts.append(FloatingText(t("combat.floating.ice_freeze_all"), plant.x - 20, plant.y - 35, (140, 235, 255)))
        for _ in range(28):
            world.particles.append(
                CombatParticle(
                    kind="ice",
                    x=random.uniform(world.layout.grid_x, world.layout.grid_right),
                    y=random.uniform(world.layout.grid_y, world.layout.grid_y + world.layout.rows * world.layout.cell_h),
                    vx=random.uniform(-25, 25),
                    vy=random.uniform(-35, 15),
                    color=(165, 235, 255),
                    size=random.uniform(5.0, 9.0),
                    lifetime=0.55,
                )
            )
        plant.hp = 0


def _tick_blover(plant: Plant, b_spec, world: World, dt: float) -> None:
    plant.state = "blow"
    plant.state_timer += dt
    if plant.state_timer >= (b_spec.delay or 0.9):
        blown_balloons = 0
        push_dist = float(get_balance("combat", "blover_push_distance", 36.0))
        blover_slow = float(get_balance("combat", "blover_slow_duration", 4.0))
        fog_clear = float(get_balance("combat", "blover_fog_clear_duration", 9.0))

        for z in world.zombies:
            if not z.is_alive or z.hypnotized:
                continue
            if z.flying:
                z.hp = 0.0
                z.shield_hp = 0.0
                blown_balloons += 1
                world.floating_texts.append(FloatingText(t("combat.floating.blover_popped"), z.x, z.y - 70, (170, 255, 200)))
            elif not z.underground:
                z.x = min(world.layout.grid_right + 40.0, z.x + push_dist)
                z.apply_slow(blover_slow)

        if world.has_fog:
            world.fog_clear_timer = max(world.fog_clear_timer, fog_clear)
            world.floating_texts.append(FloatingText(t("combat.floating.blover_clear_fog"), plant.x - 20, plant.y - 55, (180, 255, 220)))

        summary_text = (
            t("combat.floating.blover_summary_popped", count=blown_balloons)
            if blown_balloons > 0
            else t("combat.floating.blover_summary_push")
        )
        world.floating_texts.append(FloatingText(summary_text, plant.x - 10, plant.y - 35, (150, 255, 190)))
        for _ in range(24):
            world.particles.append(
                CombatParticle(
                    kind="wind",
                    x=random.uniform(world.layout.grid_x, world.layout.grid_right),
                    y=random.uniform(world.layout.grid_y, world.layout.grid_y + world.layout.rows * world.layout.cell_h),
                    vx=random.uniform(160, 320),
                    vy=random.uniform(-20, 20),
                    color=(190, 255, 220),
                    size=random.uniform(4.0, 7.0),
                    lifetime=0.45,
                )
            )
        plant.hp = 0


def _tick_tanglekelp(plant: Plant, row: int, b_spec, world: World) -> None:
    for z in world.get_zombies_in_row(row):
        if is_targetable_ground_zombie(z) and abs(z.x - plant.x) < 48:
            apply_damage(z, b_spec.damage, is_ash=True)
            world.floating_texts.append(FloatingText(t("combat.floating.tanglekelp_kill"), plant.x, plant.y - 35, (100, 230, 180)))
            for _ in range(12):
                world.particles.append(
                    CombatParticle(
                        kind="splash",
                        x=plant.x + random.uniform(-16, 16),
                        y=plant.y + random.uniform(-10, 10),
                        vx=random.uniform(-50, 50),
                        vy=random.uniform(-80, -20),
                        color=(120, 220, 255),
                        size=random.uniform(5.0, 9.0),
                        lifetime=0.4,
                    )
                )
            plant.hp = 0
            break


def _tick_gravebuster(plant: Plant, col: int, row: int, world: World, dt: float) -> None:
    plant.grave_timer -= dt
    if plant.grave_timer <= 0:
        world.tombstones.discard((col, row))
        reward_sun = int(get_balance("combat", "gravebuster_sun_reward", 25))
        world.sun += reward_sun
        world.floating_texts.append(FloatingText(t("combat.floating.grave_eaten", sun=reward_sun), plant.x, plant.y - 35, (255, 230, 90)))
        for _ in range(10):
            world.particles.append(
                CombatParticle(
                    kind="ash",
                    x=plant.x + random.uniform(-16, 16),
                    y=plant.y + random.uniform(-8, 8),
                    vx=random.uniform(-50, 50),
                    vy=random.uniform(-60, -10),
                    color=(125, 115, 105),
                    size=random.uniform(5.0, 8.0),
                    lifetime=0.35,
                )
            )
        plant.hp = 0


def _tick_magnetshroom(plant: Plant, world: World, dt: float) -> None:
    if plant.magnet_cooldown > 0:
        plant.magnet_cooldown = max(0.0, plant.magnet_cooldown - dt)
        return

    rng_rad = float(get_balance("combat", "magnet_range", 330.0))
    cd_sec = float(get_balance("combat", "magnet_cooldown", 12.0))

    # 优先震出范围内存活的地下矿工僵尸
    for z in world.zombies:
        if z.is_alive and not z.hypnotized and z.spec_id == "digger" and z.underground:
            if math.hypot(z.x - plant.x, z.y - plant.y) <= rng_rad:
                z.underground = False
                z.shield_hp = 0.0
                z.digger_stun_timer = float(get_balance("combat", "digger_stun_duration", 1.0))
                plant.magnet_cooldown = cd_sec
                plant.scale = 1.25
                world.floating_texts.append(FloatingText(t("combat.floating.magnet_uproot"), z.x, z.y - 40, (255, 180, 120)))
                return

    # 其次吸取射程内带有金属护甲（铁桶、铁栅门/垃圾桶、橄榄盔、黑橄榄盔、矿工帽）的僵尸护盾
    targets = [
        z for z in world.zombies
        if z.is_alive and not z.hypnotized and z.shield_hp > 0 and z.shield_type in _METAL_SHIELD_TYPES
        and math.hypot(z.x - plant.x, z.y - plant.y) <= rng_rad
    ]
    if targets:
        best = min(targets, key=lambda z: math.hypot(z.x - plant.x, z.y - plant.y))
        best.shield_hp = 0.0
        plant.magnet_cooldown = cd_sec
        plant.scale = 1.25
        world.floating_texts.append(FloatingText(t("combat.floating.magnet_steal"), best.x, best.y - 45, (180, 210, 255)))


def _tick_chomper(plant: Plant, row: int, world: World, dt: float) -> None:
    is_big = (plant.spec_id == "bigchomper")
    bite_reach = 105.0 if is_big else 85.0
    check_reach = 108.0 if is_big else 88.0
    garg_dmg = float(get_balance("combat", "bigchomper_gargantuar_damage" if is_big else "chomper_gargantuar_damage", 750.0 if is_big else 550.0))
    garg_cd = float(get_balance("combat", "bigchomper_gargantuar_cooldown" if is_big else "chomper_gargantuar_cooldown", 2.5 if is_big else 3.0))
    digest_sec = float(get_balance("combat", "bigchomper_digest_seconds" if is_big else "chomper_digest_seconds", 7.5 if is_big else 12.0))
    attack_delay = float(plant.spec.behavior.delay) if (is_big and plant.spec.behavior.delay > 0) else float(get_balance("combat", "chomper_attack_delay", 0.45))

    if plant.state == "chewing":
        plant.state_timer -= dt
        if plant.state_timer <= 0:
            plant.state = "idle"
    elif plant.state == "attack":
        plant.state_timer -= dt
        if plant.state_timer <= 0:
            target = next(
                (
                    z for z in world.get_zombies_in_row(row)
                    if is_targetable_ground_zombie(z)
                    and (z.id == plant.target_zombie_id or -10 <= (z.x - plant.x) < check_reach)
                ),
                None,
            )
            if target:
                if target.spec_id in ("gargantuar", "zomboni"):
                    apply_damage(target, garg_dmg)
                    plant.state = "chewing"
                    plant.state_timer = garg_cd
                    world.floating_texts.append(FloatingText(t("combat.floating.chomper_bite_garg"), plant.x, plant.y - 30, (255, 190, 100)))
                else:
                    apply_damage(target, 2000.0, is_ash=True)
                    plant.state = "chewing"
                    plant.state_timer = digest_sec
                    world.floating_texts.append(FloatingText(t("combat.floating.chomper_chew"), plant.x, plant.y - 30, (140, 240, 100)))
            else:
                plant.state = "idle"
            plant.target_zombie_id = None
    elif plant.state == "idle":
        for z in world.get_zombies_in_row(row):
            if is_targetable_ground_zombie(z) and -10 <= (z.x - plant.x) < bite_reach:
                plant.state = "attack"
                plant.state_timer = attack_delay
                plant.target_zombie_id = z.id
                break


def _tick_squash(plant: Plant, row: int, world: World, dt: float) -> None:
    jump_dur = float(get_balance("combat", "squash_jump_duration", 0.45))
    trig_range = float(get_balance("combat", "squash_trigger_range", 95.0))
    imp_rad = float(get_balance("combat", "squash_impact_radius", 70.0))
    squash_dmg = float(get_balance("combat", "squash_damage", 1800.0))
    if plant.state == "idle":
        candidates = [
            z for z in world.get_zombies_in_row(row)
            if is_targetable_ground_zombie(z) and abs(z.x - plant.x) < trig_range
        ]
        if candidates:
            target = min(candidates, key=lambda z: abs(z.x - plant.x))
            plant.state = "squash_jump"
            plant.state_timer = jump_dur
            plant.start_x = plant.x
            plant.target_x = target.x
    elif plant.state == "squash_jump":
        plant.state_timer -= dt
        prog = min(1.0, max(0.0, 1.0 - plant.state_timer / max(0.01, jump_dur)))
        plant.x = lerp(plant.start_x, plant.target_x, prog)
        if plant.state_timer <= 0:
            world.shake.trigger(magnitude=7.0, duration=0.2)
            for z in world.get_zombies_in_row(row):
                if is_targetable_ground_zombie(z) and abs(z.x - plant.target_x) < imp_rad:
                    apply_damage(z, squash_dmg, is_ash=True)
            plant.hp = 0


def _check_scaredy_hiding(plant: Plant, row: int, world: World) -> bool:
    fear_rad = float(get_balance("combat", "scaredy_fear_radius", 155.0))
    danger_rows = [r for r in (row - 1, row, row + 1) if 0 <= r < world.layout.rows]
    scared = any(
        is_targetable_ground_zombie(z) and abs(z.x - plant.x) < fear_rad
        for r in danger_rows
        for z in world.get_zombies_in_row(r)
    )
    if scared:
        plant.state = "cry"
        return True
    plant.state = "idle"
    return False


def _tick_burst_queue(plant: Plant, b_spec, world: World, dt: float) -> None:
    plant.sub_timer -= dt
    if plant.sub_timer > 0:
        return
    plant.burst_remaining -= 1
    plant.sub_timer = 0.15
    target_r = plant.burst_target_row
    if plant.burst_is_backward:
        row_cy = world.layout.get_row_center_y(target_r)
        world.projectiles.append(
            Projectile.create_straight(
                bullet_type="pea", row=target_r, x=plant.x - 22, y=row_cy - 8,
                damage=b_spec.damage, vx=-340.0,
            )
        )
        if plant.burst_remaining == 0:
            plant.burst_is_backward = False
    elif b_spec.kind == BehaviorKind.HOMING:
        target = pick_cattail_target(world)
        if target:
            world.projectiles.append(
                Projectile.create_homing("spike", plant.row, plant.x + 16, plant.y - 12, damage=b_spec.damage, target_zombie_id=target.id)
            )
    else:
        _fire_burst_bullet(plant, target_r, b_spec, world)


def _trigger_periodic_behavior(plant: Plant, row: int, b_spec, world: World) -> None:
    kind = b_spec.kind

    if kind == BehaviorKind.PRODUCER:
        plant.timer = b_spec.interval
        plant.scale = 1.25
        yield_val = b_spec.produce_sun
        if plant.spec_id == "sunshroom":
            grow_age = float(get_balance("economy", "sunshroom_grow_age", 30.0))
            small_y = int(get_balance("economy", "sunshroom_small_yield", 15))
            big_y = int(get_balance("economy", "sunshroom_big_yield", 25))
            yield_val = small_y if plant.age < grow_age else big_y
        pop_x = plant.x + random.uniform(-18, 18)
        pop_y = plant.y + random.uniform(5, 25)
        world.suns.append(Sun.create_from_plant(plant.x, plant.y - 10, pop_x, pop_y, value=yield_val))

    elif kind == BehaviorKind.SHOOTER:
        _handle_shooter(plant, row, b_spec, world)

    elif kind == BehaviorKind.LOBBER:
        _handle_lobber(plant, row, b_spec, world)

    elif kind == BehaviorKind.HOMING:
        target = pick_cattail_target(world)
        if target:
            plant.timer = b_spec.interval
            plant.attack_anim_timer = 0.45
            world.projectiles.append(
                Projectile.create_homing("spike", row, plant.x + 16, plant.y - 12, damage=b_spec.damage, target_zombie_id=target.id)
            )
            if b_spec.burst_count > 1:
                plant.burst_remaining = b_spec.burst_count - 1
                plant.sub_timer = 0.18
                plant.burst_target_row = row

    elif kind == BehaviorKind.MELEE or plant.spec_id == "agave":
        _update_agave_melee(plant, b_spec, world)

    elif kind == BehaviorKind.AURA:
        _update_aura_plant(plant, b_spec, world)

    elif plant.spec_id == "starfruit":
        _update_starfruit(plant, b_spec, world)


def _handle_shooter(plant: Plant, row: int, b_spec, world: World) -> None:
    if plant.spec_id == "splitpea":
        row_zombies = world.get_zombies_in_row(row)
        front_z = [z for z in row_zombies if is_targetable_ground_zombie(z) and z.x > plant.x - 20]
        back_z = [z for z in row_zombies if is_targetable_ground_zombie(z) and z.x < plant.x - 10]
        if front_z or back_z:
            plant.timer = b_spec.interval
            row_cy = world.layout.get_row_center_y(row)
            if front_z:
                world.projectiles.append(
                    Projectile.create_straight("pea", row=row, x=plant.x + 22, y=row_cy - 8, damage=b_spec.damage, vx=340.0)
                )
            if back_z:
                world.projectiles.append(
                    Projectile.create_straight("pea", row=row, x=plant.x - 22, y=row_cy - 8, damage=b_spec.damage, vx=-340.0)
                )
                plant.burst_remaining = 1
                plant.sub_timer = 0.15
                plant.burst_is_backward = True
                plant.burst_target_row = row
        return

    if plant.spec_id == "cactus":
        row_zombies = world.get_zombies_in_row(row)
        air_targets = [z for z in row_zombies if z.is_alive and z.flying and z.x > plant.x - 20]
        gnd_targets = [z for z in row_zombies if is_targetable_ground_zombie(z) and z.x > plant.x - 20]
        if air_targets:
            plant.state = "tall"
            plant.timer = b_spec.interval
            plant.attack_anim_timer = 0.35
            row_cy = world.layout.get_row_center_y(row)
            world.projectiles.append(
                Projectile.create_straight(
                    bullet_type="cactus_air", row=row, x=plant.x + 24, y=row_cy - 34, damage=b_spec.damage,
                )
            )
            return
        elif gnd_targets:
            plant.state = "idle"
            plant.timer = b_spec.interval
            plant.attack_anim_timer = 0.3
            row_cy = world.layout.get_row_center_y(row)
            world.projectiles.append(
                Projectile.create_straight(
                    bullet_type="cactus_spike", row=row, x=plant.x + 24, y=row_cy - 8, damage=b_spec.damage,
                )
            )
            return
        plant.state = "idle"
        return

    rows_to_check = [row]
    if b_spec.rows_spread > 0:
        rows_to_check = [r for r in (row - 1, row, row + 1) if 0 <= r < world.layout.rows]

    has_target = any(
        any(is_targetable_ground_zombie(z) and z.x > plant.x - 20 for z in world.get_zombies_in_row(r))
        for r in rows_to_check
    )
    if has_target:
        plant.timer = b_spec.interval
        for r in rows_to_check:
            _fire_shooter(plant, r, b_spec, world)


def _handle_lobber(plant: Plant, row: int, b_spec, world: World) -> None:
    if plant.spec_id == "cobcannon":
        enemy_zombies = [
            z for z in world.zombies if z.is_alive and not z.hypnotized and not z.underground and z.x > 60
        ]
        if enemy_zombies:
            plant.timer = b_spec.interval
            lead = min(enemy_zombies, key=lambda z: z.x)
            world.projectiles.append(
                Projectile.create_lobbed(
                    bullet_type="cob_missile",
                    row=lead.row,
                    start_x=plant.x + 30,
                    start_y=plant.y - 25,
                    target_x=lead.x,
                    target_y=lead.y - 10,
                    damage=b_spec.damage,
                    arc_height=220.0,
                    duration=1.2,
                )
            )
            world.floating_texts.append(FloatingText(t("combat.floating.cob_launch"), plant.x, plant.y - 45, (255, 230, 80)))
            for _ in range(12):
                world.particles.append(
                    CombatParticle(
                        kind="ash", x=plant.x + 35, y=plant.y - 15,
                        vx=random.uniform(-40, 40), vy=random.uniform(-50, 10),
                        color=(255, 180, 50), size=8.0, lifetime=0.3,
                    )
                )
        return

    enemy_zombies = [
        z for z in world.get_zombies_in_row(row) if is_targetable_ground_zombie(z) and z.x > plant.x - 40
    ]
    if enemy_zombies:
        plant.timer = b_spec.interval
        lead = min(enemy_zombies, key=lambda z: z.x)
        b_type = b_spec.bullet_type
        dmg = b_spec.damage
        if plant.spec_id == "kernelpult" and random.random() < b_spec.butter_chance:
            b_type = "butter"
            dmg = b_spec.butter_damage
        world.projectiles.append(
            Projectile.create_lobbed(
                bullet_type=b_type, row=plant.row, start_x=plant.x, start_y=plant.y - 20,
                target_x=lead.x, target_y=lead.y - 15, damage=dmg,
            )
        )


def pick_cattail_target(world: World):
    enemy_zombies = [z for z in world.zombies if z.is_alive and not z.hypnotized and not z.underground and z.x > 30]
    if not enemy_zombies:
        return None
    balloons = [z for z in enemy_zombies if z.flying]
    return min(balloons, key=lambda z: z.x) if balloons else min(enemy_zombies, key=lambda z: z.x)


def _fire_shooter(plant: Plant, target_row: int, b_spec, world: World) -> None:
    bullet_type = b_spec.bullet_type
    row_center_y = world.layout.get_row_center_y(target_row)
    world.projectiles.append(
        Projectile.create_straight(
            bullet_type=bullet_type, row=target_row, x=plant.x + 24, y=row_center_y - 8,
            damage=b_spec.damage,
            piercing=(bullet_type in ("fume", "icy_fume", "laser")),
            max_range=320.0 if plant.spec_id in ("puffshroom", "seashroom") else 2000.0,
        )
    )
    if b_spec.burst_count > 1 and plant.burst_remaining == 0:
        plant.burst_remaining = b_spec.burst_count - 1
        plant.sub_timer = 0.15
        plant.burst_target_row = target_row


def _fire_burst_bullet(plant: Plant, target_row: int, b_spec, world: World) -> None:
    bullet_type = b_spec.bullet_type
    row_center_y = world.layout.get_row_center_y(target_row)
    world.projectiles.append(
        Projectile.create_straight(
            bullet_type=bullet_type, row=target_row, x=plant.x + 24, y=row_center_y - 8,
            damage=b_spec.damage,
            piercing=(bullet_type in ("fume", "icy_fume", "laser")),
            max_range=320.0 if plant.spec_id in ("puffshroom", "seashroom") else 2000.0,
        )
    )


def _update_agave_melee(plant: Plant, b_spec, world: World) -> None:
    reach = world.layout.cell_w * 2.2
    close_zombies = [
        z for z in world.get_zombies_in_row(plant.row)
        if is_targetable_ground_zombie(z) and plant.x - 10 <= z.x <= plant.x + reach
    ]
    if close_zombies:
        plant.timer = b_spec.interval
        plant.scale = 1.35
        plant.attack_anim_timer = 0.4
        world.shake.trigger(magnitude=5.0, duration=0.15)
        exec_hp = float(get_balance("combat", "agave_execute_hp", 120.0))
        for z in close_zombies:
            if z.total_current_hp <= exec_hp:
                apply_damage(z, 9999.0, is_ash=True)
                world.floating_texts.append(FloatingText(t("combat.floating.agave_execute"), z.x, z.y - 35, (120, 255, 180)))
            else:
                apply_damage(z, b_spec.damage)
                world.floating_texts.append(FloatingText(t("combat.floating.agave_slash", dmg=int(b_spec.damage)), z.x, z.y - 30, (140, 240, 180)))
            for _ in range(6):
                world.particles.append(
                    CombatParticle(
                        kind="slash", x=z.x + random.uniform(-10, 10), y=z.y - random.uniform(20, 60),
                        vx=random.uniform(20, 60), vy=random.uniform(-40, -10),
                        color=(120, 255, 170), size=random.uniform(5.0, 9.0), lifetime=0.25,
                    )
                )


def _update_aura_plant(plant: Plant, b_spec, world: World) -> None:
    if plant.spec_id == "laserbean":
        targets = [
            z for z in world.get_zombies_in_row(plant.row)
            if is_targetable_ground_zombie(z) and z.x >= plant.x - 20
        ]
        if targets:
            plant.timer = b_spec.interval
            plant.scale = 1.25
            plant.attack_anim_timer = 0.45
            world.shake.trigger(magnitude=4.0, duration=0.12)
            for z in targets:
                apply_damage(z, b_spec.damage, bypass_shield=(z.shield_type == "door"))
            world.floating_texts.append(FloatingText(t("combat.floating.laser_pierce"), plant.x + 80, plant.y - 25, (80, 220, 255)))
            for lx in range(int(plant.x + 30), int(world.layout.grid_right + 30), 40):
                world.particles.append(
                    CombatParticle(
                        kind="laser", x=lx, y=plant.y - 8,
                        vx=random.uniform(10, 30), vy=random.uniform(-3, 3),
                        color=(80, 230, 255), size=6.5, lifetime=0.25,
                    )
                )
    elif plant.spec_id in ("fumeshroom", "icyfume"):
        targets = [
            z for z in world.get_zombies_in_row(plant.row)
            if is_targetable_ground_zombie(z) and 0 <= z.x - plant.x <= world.layout.cell_w * 4.2
        ]
        if targets:
            plant.timer = b_spec.interval
            plant.attack_anim_timer = 0.5
            world.projectiles.append(
                Projectile.create_straight(
                    bullet_type=b_spec.bullet_type,
                    row=plant.row,
                    x=plant.x + 24,
                    y=plant.y - 8,
                    damage=b_spec.damage,
                    piercing=True,
                    max_range=world.layout.cell_w * 4.2,
                )
            )
    elif plant.spec_id == "gloomshroom":
        reach_x = world.layout.cell_w * 1.65
        rows_3x3 = [r for r in (plant.row - 1, plant.row, plant.row + 1) if 0 <= r < world.layout.rows]
        targets = [
            z for r in rows_3x3
            for z in world.get_zombies_in_row(r)
            if is_targetable_ground_zombie(z) and abs(z.x - plant.x) <= reach_x
        ]
        if targets:
            plant.timer = b_spec.interval
            plant.scale = 1.2
            plant.attack_anim_timer = 0.65
            for z in targets:
                apply_damage(z, b_spec.damage, bypass_shield=(z.shield_type == "door"))
            for angle_idx in range(8):
                ang = angle_idx * (math.pi / 4.0)
                world.particles.append(
                    CombatParticle(
                        kind="gloom", x=plant.x + math.cos(ang) * 20, y=plant.y + math.sin(ang) * 20,
                        vx=math.cos(ang) * 165.0, vy=math.sin(ang) * 165.0,
                        color=(175, 95, 235), size=10.0, lifetime=0.38,
                    )
                )


def _update_starfruit(plant: Plant, b_spec, world: World) -> None:
    """杨桃：向 5 个星角方向同时发射黄色五角星子弹！"""
    has_enemy = any(z.is_alive and not z.hypnotized and not z.underground for z in world.zombies)
    if not has_enemy:
        return
    plant.timer = b_spec.interval
    plant.scale = 1.2
    speed = 340.0
    cos30 = 0.866
    sin30 = 0.5
    directions = [
        (-speed, 0.0),
        (0.0, -speed),
        (0.0, speed),
        (speed * cos30, -speed * sin30),
        (speed * cos30, speed * sin30),
    ]
    for vx, vy in directions:
        world.projectiles.append(
            Projectile.create_straight(
                bullet_type="star", row=plant.row, x=plant.x, y=plant.y - 6,
                damage=b_spec.damage, vx=vx, vy=vy,
            )
        )
