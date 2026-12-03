# -*- coding: utf-8 -*-
"""Projectile kinematics, trajectories, homing physics, and impact resolution.
Includes parabolic lobbing, 5-way Starfruit stars, Cattail homing, Torchwood igniting,
screendoor piercing, and butter splat stuns.
"""

import math
import random
from config.data_loader import get_balance, t
from domain.model.world import World
from domain.model.projectile import Projectile
from domain.model.particle import CombatParticle, FloatingText
from domain.rules.damage import apply_damage
from domain.spec.math_util import lerp


def update_projectiles(world: World, dt: float) -> None:
    for proj in world.projectiles:
        if not proj.alive:
            continue

        if proj.is_lobbed:
            _update_lobbed_projectile(proj, world, dt)
        elif proj.homing:
            _update_homing_projectile(proj, world, dt)
        else:
            _update_straight_projectile(proj, world, dt)


def _update_straight_projectile(proj: Projectile, world: World, dt: float) -> None:
    step_x = proj.vx * dt
    step_y = proj.vy * dt
    proj.x += step_x
    proj.y += step_y
    proj.range_traveled += math.hypot(step_x, step_y)

    if proj.range_traveled >= proj.max_range or proj.x > 1250 or proj.x < -50 or proj.y < -50 or proj.y > 800:
        proj.alive = False
        return

    # 火炬树桩点燃豌豆（寒冰豌豆被融化为普通豌豆，普通豌豆升级为双倍伤害火球）
    if proj.bullet_type in ("pea", "snowpea"):
        for plant in world.get_plants_in_row(proj.row):
            if plant.spec_id == "torchwood" and abs(proj.x - plant.x) < 34:
                if proj.bullet_type == "snowpea":
                    proj.bullet_type = "pea"
                else:
                    proj.bullet_type = "firepea"
                    mult = float(get_balance("combat", "fire_pea_damage_multiplier", 2.0))
                    proj.damage = max(proj.damage * mult, 40.0)
                    world.particles.append(
                        CombatParticle(
                            kind="flame",
                            x=proj.x,
                            y=proj.y,
                            vx=random.uniform(15, 35),
                            vy=random.uniform(-15, 15),
                            color=(255, 160, 30),
                            size=8.0,
                            lifetime=0.25,
                        )
                    )
                break

    if proj.bullet_type == "firepea" and random.random() < 0.4:
        world.particles.append(
            CombatParticle(
                kind="spark",
                x=proj.x - 6,
                y=proj.y + random.uniform(-4, 4),
                vx=random.uniform(-30, -5),
                vy=random.uniform(-8, 8),
                color=(255, 140, 20),
                size=4.0,
                lifetime=0.15,
            )
        )

    # 2D 斜向/竖向子弹（如杨桃五角星）检测全屏僵尸；纯水平直线子弹仅检测同行僵尸
    is_2d = abs(proj.vy) > 1.0 or proj.bullet_type == "star"
    zombies = world.zombies if is_2d else world.get_zombies_in_row(proj.row)

    for z in zombies:
        if not z.is_alive or z.hypnotized or z.underground or z.id in proj.hit_zombie_ids:
            continue

        # 潜水状态的潜水僵尸免疫平射子弹
        if z.submerged and not z.eating:
            continue

        # 仙人掌防空刺只打击空中气球目标
        if proj.bullet_type == "cactus_air" and not z.flying:
            continue

        # 空中气球僵尸免疫普通平射子弹，但杨桃五角星与仙人掌防空刺可刺破气球
        if z.flying and proj.bullet_type not in ("star", "cactus_air"):
            continue

        if is_2d:
            body_top = z.y - (135 if z.flying else 95)
            body_bot = z.y + 15
            hit = abs(proj.x - z.x) < 30 and (body_top <= proj.y <= body_bot)
        else:
            hit = abs(proj.x - z.x) < 28

        if hit:
            proj.hit_zombie_ids.add(z.id)

            if z.flying and proj.bullet_type in ("star", "cactus_air"):
                z.balloon_popped = True
                z.shield_hp = 0.0
                pop_key = "combat.floating.star_pop_balloon" if proj.bullet_type == "star" else "combat.floating.cattail_pop_balloon"
                world.floating_texts.append(FloatingText(t(pop_key), z.x, z.y - 65, (255, 225, 80)))

            slow_sec = float(get_balance("combat", "snowpea_slow_duration", 4.0)) if proj.bullet_type in ("snowpea", "icy_fume") else 0.0
            if proj.bullet_type == "firepea":
                z.slow_timer = 0.0  # 火焰融化寒冰减速

            actual_damage = proj.damage
            if proj.bullet_type in ("magic_card", "card"):
                hypno_chance = float(get_balance("combat", "magic_hypno_chance", 0.10))
                sun_chance = float(get_balance("combat", "magic_sun_chance", 0.20))
                crit_chance = float(get_balance("combat", "magic_crit_chance", 0.35))
                elite_immune = ("gargantuar", "zomboni", "black_football", "jalapeno_zombie")
                if z.spec_id not in elite_immune and random.random() < hypno_chance:
                    z.hypnotize()
                    world.floating_texts.append(FloatingText(t("combat.floating.magic_hypno"), z.x, z.y - 30, (230, 130, 255)))
                    for _ in range(8):
                        world.particles.append(
                            CombatParticle(
                                kind="magic",
                                x=z.x + random.uniform(-15, 15),
                                y=z.y - random.uniform(20, 50),
                                vx=random.uniform(-40, 40),
                                vy=random.uniform(-40, 10),
                                color=(235, 120, 255),
                                size=random.uniform(5.0, 8.0),
                                lifetime=0.3,
                            )
                        )
                else:
                    roll = random.random()
                    if roll < sun_chance:
                        sun_bonus = int(get_balance("combat", "magic_sun_bonus", 15))
                        world.sun += sun_bonus
                        world.floating_texts.append(FloatingText(t("combat.floating.magic_sun", sun=sun_bonus), z.x, z.y - 25, (255, 235, 60)))
                    elif roll < sun_chance + crit_chance:
                        actual_damage += float(get_balance("combat", "magic_crit_bonus", 22.0))
                        world.floating_texts.append(FloatingText(t("combat.floating.magic_crit"), z.x, z.y - 25, (255, 130, 190)))

            # 喷雾、激光与莲藕导弹无视铁栅门护盾直接伤害本体
            bypass_door = proj.bullet_type in ("fume", "icy_fume", "gloom", "laser", "lotus_missile") and z.shield_type == "door"
            apply_damage(z, actual_damage, bypass_shield=bypass_door, slow_duration=slow_sec)

            # 莲藕导弹：命中产生范围爆炸溅射并生成金橙火花粒子
            if proj.bullet_type == "lotus_missile":
                splash_dmg = float(get_balance("combat", "lotus_splash_damage", 45.0))
                splash_rad = float(get_balance("combat", "lotus_splash_radius", 110.0))
                splash_hits = 0
                for oz in world.zombies:
                    if oz is not z and oz.is_alive and not oz.hypnotized and not oz.underground and not oz.flying:
                        if math.hypot(oz.x - proj.x, (oz.y - 28.0) - proj.y) <= splash_rad:
                            apply_damage(oz, splash_dmg, bypass_shield=(oz.shield_type == "door"))
                            splash_hits += 1
                if splash_hits >= 1:
                    world.floating_texts.append(FloatingText(t("combat.floating.lotus_boom"), proj.x, proj.y - 28, (255, 200, 70)))
                for _ in range(10):
                    world.particles.append(
                        CombatParticle(
                            kind="ash",
                            x=proj.x + random.uniform(-16, 16),
                            y=proj.y + random.uniform(-16, 16),
                            vx=random.uniform(-90, 90),
                            vy=random.uniform(-90, 90),
                            color=(255, 175, 50),
                            size=random.uniform(5.0, 9.0),
                            lifetime=0.28,
                        )
                    )

            color = (
                (140, 220, 255) if proj.bullet_type in ("snowpea", "icy_fume")
                else (255, 120, 40) if proj.bullet_type in ("firepea", "lotus_missile")
                else (255, 235, 80) if proj.bullet_type == "star"
                else (180, 240, 100)
            )
            world.particles.append(
                CombatParticle(
                    kind="splat",
                    x=proj.x,
                    y=proj.y,
                    vx=random.uniform(-40, 40),
                    vy=random.uniform(-40, 40),
                    color=color,
                    size=6.0,
                    lifetime=0.2,
                )
            )

            if not proj.piercing:
                proj.alive = False
                break


def _update_lobbed_projectile(proj: Projectile, world: World, dt: float) -> None:
    proj.flight_t += dt / max(0.01, proj.flight_duration)
    t = min(1.0, proj.flight_t)

    proj.x = lerp(proj.start_x, proj.target_x, t)
    arc_y = 4.0 * proj.arc_height * t * (1.0 - t)
    proj.y = lerp(proj.start_y, proj.target_y, t) - arc_y

    if t >= 1.0:
        proj.alive = False
        _detonate_lobbed_impact(proj, world)


def _detonate_lobbed_impact(proj: Projectile, world: World) -> None:
    tx, ty = proj.target_x, proj.target_y
    bullet_type = proj.bullet_type

    if bullet_type in ("cob", "cob_missile"):
        world.shake.trigger(magnitude=14.0, duration=0.4)
        for z in world.zombies:
            if z.is_alive and not z.hypnotized and not z.underground:
                if math.hypot(z.x - tx, z.y - ty) < 170.0:
                    apply_damage(z, 1800.0, is_ash=True)
        for _ in range(18):
            world.particles.append(
                CombatParticle(
                    kind="ash",
                    x=tx + random.uniform(-65, 65),
                    y=ty + random.uniform(-65, 65),
                    vx=random.uniform(-110, 110),
                    vy=random.uniform(-110, 110),
                    color=(255, 160, 40),
                    size=random.uniform(8, 15),
                    lifetime=0.45,
                )
            )
        return

    # 常规抛投命中（可越过铁栅门护盾直击本体）
    zombies_in_row = world.get_zombies_in_row(proj.row)
    primary_zombie = None
    min_dist = 9999.0
    for z in zombies_in_row:
        if z.is_alive and not z.hypnotized and not z.underground and not z.flying:
            d = abs(z.x - tx)
            if d < min_dist and d < 60.0:
                min_dist = d
                primary_zombie = z

    butter_duration = float(get_balance("combat", "butter_stun_duration", 4.0)) if bullet_type == "butter" else 0.0
    slow_duration = float(get_balance("combat", "winter_slow_duration", 5.0)) if bullet_type in ("wintermelon", "winter_melon") else 0.0

    if primary_zombie:
        apply_damage(
            primary_zombie,
            proj.damage,
            bypass_shield=(primary_zombie.shield_type == "door"),
            butter_duration=butter_duration,
            slow_duration=slow_duration,
        )
        if butter_duration > 0:
            world.floating_texts.append(FloatingText(t("combat.floating.butter_stun"), primary_zombie.x, primary_zombie.y - 30, (255, 230, 80)))

    # 西瓜 / 冰西瓜范围溅射伤害
    if bullet_type in ("melon", "wintermelon", "winter_melon"):
        splash_dmg = float(get_balance("combat", "melon_splash_damage", 26.0))
        splash_rad = float(get_balance("combat", "melon_splash_radius", 110.0))
        for z in world.zombies:
            if z.is_alive and not z.hypnotized and not z.underground and not z.flying and z != primary_zombie:
                if math.hypot(z.x - tx, z.y - ty) < splash_rad:
                    apply_damage(z, splash_dmg, bypass_shield=(z.shield_type == "door"), slow_duration=slow_duration)


def _update_homing_projectile(proj: Projectile, world: World, dt: float) -> None:
    best_target = None
    if proj.target_zombie_id is not None:
        for z in world.zombies:
            if z.id == proj.target_zombie_id and z.is_alive and not z.hypnotized and not z.underground:
                best_target = z
                break

    if not best_target:
        candidates = [z for z in world.zombies if z.is_alive and not z.hypnotized and not z.underground]
        if candidates:
            flying = [z for z in candidates if z.flying]
            if flying:
                best_target = min(flying, key=lambda z: z.x)
            else:
                best_target = min(candidates, key=lambda z: math.hypot(z.x - proj.x, (z.y - 45) - proj.y))
            if best_target:
                proj.target_zombie_id = best_target.id

    if best_target:
        target_y = best_target.y - (110 if best_target.flying else 50)
        dx = best_target.x - proj.x
        dy = target_y - proj.y
        dist = math.hypot(dx, dy)
        speed = 420.0
        if dist > 0:
            desired_vx = (dx / dist) * speed
            desired_vy = (dy / dist) * speed
        else:
            desired_vx, desired_vy = speed, 0.0

        steer = min(1.0, dt * 18.0)
        proj.vx = lerp(proj.vx, desired_vx, steer)
        proj.vy = lerp(proj.vy, desired_vy, steer)

    proj.x += proj.vx * dt
    proj.y += proj.vy * dt

    if proj.x > 1250 or proj.x < -50 or proj.y < -50 or proj.y > 800:
        proj.alive = False
        return

    for z in world.zombies:
        if not z.is_alive or z.hypnotized or z.underground:
            continue

        body_top = z.y - (145 if z.flying else 95)
        body_bottom = z.y + 15
        is_hit = False
        if abs(proj.x - z.x) <= 32 and (body_top <= proj.y <= body_bottom):
            is_hit = True
        elif math.hypot(proj.x - z.x, proj.y - (z.y - (100 if z.flying else 45))) < 36.0:
            is_hit = True

        if is_hit:
            if z.flying:
                z.balloon_popped = True
                z.shield_hp = 0.0
                world.floating_texts.append(FloatingText(t("combat.floating.cattail_pop_balloon"), z.x, z.y - 65, (255, 200, 80)))

            apply_damage(z, proj.damage)
            proj.alive = False
            world.particles.append(
                CombatParticle(
                    kind="splat",
                    x=proj.x,
                    y=proj.y,
                    vx=random.uniform(-20, 20),
                    vy=random.uniform(-20, 20),
                    color=(240, 140, 180),
                    size=6.0,
                    lifetime=0.18,
                )
            )
            break
