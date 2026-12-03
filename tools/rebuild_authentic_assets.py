# -*- coding: utf-8 -*-
"""全量原版纯净素材重建与像素级净化脚本。

彻底根除此前 `clean_greenscreen_assets.py` 造成的植物茎叶透明穿洞、投手绿幕残留、
激光豆超宽画布错位、猫尾草/高坚果悬空、简笔画假贴图及卡牌违和问题。
重建范围：40 种植物序列帧、17 种僵尸序列帧、40 张统一风格卡牌、全部子弹贴图。
"""

from __future__ import annotations

import math
import urllib.request
from collections import deque
from pathlib import Path
from typing import Optional

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageSequence

BASE_DIR = Path(__file__).resolve().parent.parent
ASSETS_DIR = BASE_DIR / "assets"
PLANTS_DIR = ASSETS_DIR / "plants"
ZOMBIES_DIR = ASSETS_DIR / "zombies"
CARDS_DIR = ASSETS_DIR / "cards"
ITEMS_DIR = ASSETS_DIR / "items"
CACHE_DIR = BASE_DIR / "download_cache"
RAW_GH_CACHE = CACHE_DIR / "raw_gh"
SCRATCH_DIR = Path(r"C:\Users\Lenovo\.gemini\antigravity\brain\8efa45a3-7107-4e6d-8f36-cd60f1d13bd7\scratch")

GH_BASES = [
    "https://cdn.jsdelivr.net/gh/Plants-vs-Zombies-MODDED/game@main/game/images/",
    "https://raw.githubusercontent.com/Plants-vs-Zombies-MODDED/game/main/game/images/",
]

# 33 种可直接从官方开源库获取原生透明动画的植物
GH_PLANT_ANIMATIONS: dict[str, list[tuple[str, str]]] = {
    "sunflower": [("idle", "Plants/SunFlower/SunFlower1.gif")],
    "peashooter": [("idle", "Plants/Peashooter/Peashooter.gif")],
    "wallnut": [
        ("idle", "Plants/WallNut/WallNut.webp"),
        ("cracked1", "Plants/WallNut/Wallnut_cracked1.webp"),
        ("cracked2", "Plants/WallNut/Wallnut_cracked2.webp"),
    ],
    "snowpea": [("idle", "Plants/SnowPea/SnowPea.gif")],
    "potatomine": [
        ("init", "Plants/PotatoMine/PotatoMineNotReady.gif"),
        ("armed", "Plants/PotatoMine/PotatoMine.gif"),
        ("explode", "Plants/PotatoMine/ExplosionSpudow.gif"),
    ],
    "repeater": [("idle", "Plants/Repeater/Repeater.gif")],
    "threepeater": [("idle", "Plants/Threepeater/Threepeater.gif")],
    "squash": [
        ("idle", "Plants/Squash/Squash.gif"),
        ("attack", "Plants/Squash/SquashAttack.gif"),
    ],
    "cherrybomb": [("idle", "Plants/CherryBomb/CherryBomb.gif")],
    "chomper": [
        ("idle", "Plants/Chomper/Chomper.gif"),
        ("attack", "Plants/Chomper/ChomperAttack.gif"),
        ("digest", "Plants/Chomper/ChomperDigest.gif"),
    ],
    "puffshroom": [("idle", "Plants/PuffShroom/PuffShroom.gif")],
    "sunshroom": [
        ("small", "Plants/SunShroom/SunShroom2.gif"),
        ("idle", "Plants/SunShroom/SunShroom.gif"),
    ],
    "fumeshroom": [
        ("idle", "Plants/FumeShroom/FumeShroom.gif"),
        ("attack", "Plants/FumeShroom/FumeShroomAttack.gif"),
    ],
    "scaredyshroom": [
        ("idle", "Plants/ScaredyShroom/ScaredyShroom.gif"),
        ("cry", "Plants/ScaredyShroom/ScaredyShroomCry.gif"),
    ],
    "spikeweed": [("idle", "Plants/Spikeweed/Spikeweed.gif")],
    "hypnoshroom": [("idle", "Plants/HypnoShroom/HypnoShroom.gif")],
    "iceshroom": [("idle", "Plants/IceShroom/IceShroom.gif")],
    "doomshroom": [
        ("idle", "Plants/DoomShroom/DoomShroom.gif"),
        ("explode", "Plants/DoomShroom/BeginBoom.gif"),
    ],
    "jalapeno": [("idle", "Plants/Jalapeno/Jalapeno.gif")],
    "lilypad": [("idle", "Plants/LilyPad/LilyPad.gif")],
    "tanglekelp": [
        ("idle", "Plants/TangleKlep/Float.gif"),
        ("attack", "Plants/TangleKlep/Grab.png"),
    ],
    "blover": [
        ("idle", "Plants/Blover/Blover.gif"),
        ("blow", "Plants/Blover/BloverBlow.gif"),
    ],
    "torchwood": [("idle", "Plants/Torchwood/Torchwood.gif")],
    "tallnut": [
        ("idle", "Plants/TallNut/TallNut.gif"),
        ("cracked1", "Plants/TallNut/TallnutCracked1.gif"),
        ("cracked2", "Plants/TallNut/TallnutCracked2.gif"),
    ],
    "garlic": [
        ("idle", "Plants/Garlic/Garlic.gif"),
        ("bite", "Plants/Garlic/Garlic_body2.gif"),
    ],
    "starfruit": [("idle", "Plants/Starfruit/Starfruit.gif")],
    "twinsunflower": [("idle", "Plants/TwinSunflower/TwinSunflower1.gif")],
    "gatlingpea": [("idle", "Plants/GatlingPea/GatlingPea.gif")],
    "cattail": [
        ("idle", "Plants/Cattail/Cattail.gif"),
        ("attack", "Plants/Cattail/Attack.gif"),
    ],
    "spikerock": [("idle", "Plants/Spikerock/Spikerock.gif")],
    "gloomshroom": [
        ("idle", "Plants/GloomShroom/GloomShroom.gif"),
        ("attack", "Plants/GloomShroom/GloomShroomAttack.gif"),
    ],
    "splitpea": [("idle", "Plants/SplitPea/SplitPea.gif")],
    "laserbean": [
        ("idle", "Plants/LaserPea/LaserPea.gif"),
        ("attack", "Plants/LaserPea/LaserPeaAttack.gif"),
    ],
    # 新增 7 种原生 GIF 植物（注意源仓库 PumpkinHead2.gif 实为后壁背面，cracked1 由 idle 雕刻裂痕合成）
    "pumpkin": [
        ("idle", "Plants/PumpkinHead/PumpkinHead1.gif"),
        ("cracked2", "Plants/PumpkinHead/Pumpkin_damage2.gif"),
        ("back", "Plants/PumpkinHead/Pumpkin_back.gif"),
    ],
    "cactus": [
        ("idle", "Plants/Cactus/Cactus.gif"),
        ("attack", "Plants/Cactus/Attack.gif"),
        ("tall", "Plants/Cactus/Elongation.gif"),
    ],
    "plantern": [("idle", "Plants/Plantern/Plantern.gif")],
    "gravebuster": [("idle", "Plants/GraveBuster/GraveBuster.gif")],
    "flowerpot": [("idle", "Plants/FlowerPot/FlowerPot.gif")],
    "seashroom": [("idle", "Plants/SeaShroom/SeaShroom.gif")],
    "icyfume": [
        ("idle", "Plants/IcyFumeShroom/FumeShroom.gif"),
        ("attack", "Plants/IcyFumeShroom/FumeShroomAttack.gif"),
    ],
    # 新增 4 种高阶平衡强化植物
    "snowrepeater": [("idle", "Plants/SnowRepeater/SnowPea.gif")],
    "bigchomper": [
        ("idle", "Plants/BigChomper/Chomper.gif"),
        ("attack", "Plants/BigChomper/ChomperAttack.gif"),
        ("digest", "Plants/BigChomper/ChomperDigest.gif"),
    ],
    "tenmannut": [("idle", "Plants/TenManNut/Spikeweed.gif")],
    "lotusroot": [("idle", "Plants/LotusRoot/Peashooter.gif")],
}

# 缺失或需升级的僵尸原生透明动画 (共 25 种中负责拉取/更新的序列)
GH_ZOMBIE_ANIMATIONS: dict[str, list[tuple[str, str]]] = {
    "flag": [
        ("walk", "Zombies/FlagZombie/FlagZombie.gif"),
        ("attack", "Zombies/FlagZombie/FlagZombieAttack.gif"),
    ],
    "runner": [
        ("walk", "Zombies/MustacheZombie/Zombie.gif"),
        ("attack", "Zombies/MustacheZombie/ZombieAttack.gif"),
    ],
    "backup": [
        ("walk", "Zombies/BackupDancer/BackupDancer.gif"),
        ("attack", "Zombies/BackupDancer/Attack.gif"),
    ],
    "dancing": [
        ("walk", "Zombies/DancingZombie/DancingZombie.gif"),
        ("attack", "Zombies/DancingZombie/Attack.gif"),
        ("summon", "Zombies/DancingZombie/Summon1.gif"),
    ],
    "zomboni": [
        ("walk", "Zombies/Zomboni/1.gif"),
        ("damaged1", "Zombies/Zomboni/2.gif"),
        ("damaged2", "Zombies/Zomboni/3.gif"),
    ],
    "black_football": [
        ("walk", "Zombies/HeiFootballZombie/FootballZombie.gif"),
        ("attack", "Zombies/HeiFootballZombie/Attack.gif"),
        ("walknohelmet", "Zombies/HeiFootballZombie/OrnLost.gif"),
        ("attacknohelmet", "Zombies/HeiFootballZombie/OrnLostAttack.gif"),
    ],
    "cone_ducky": [
        ("walk", "Zombies/DuckyTubeZombie2/Walk1.gif"),
        ("attack", "Zombies/DuckyTubeZombie2/Attack.gif"),
    ],
    "bucket_ducky": [
        ("walk", "Zombies/DuckyTubeZombie3/Walk1.gif"),
        ("attack", "Zombies/DuckyTubeZombie3/Attack.gif"),
    ],
    "trash": [
        ("walk", "Zombies/TrashZombie/ScreenDoorZombie.gif"),
        ("attack", "Zombies/TrashZombie/ScreenDoorZombieAttack.gif"),
    ],
    "jalapeno_zombie": [
        ("walk", "Zombies/JalapenoZombie/Zombie.png"),
        ("attack", "Zombies/JalapenoZombie/ZombieAttack.png"),
    ],
    "screendoor": [
        ("walk", "Zombies/ScreenDoorZombie/ScreenDoorZombie.gif"),
        ("attack", "Zombies/ScreenDoorZombie/ScreenDoorZombieAttack.gif"),
    ],
    "football": [
        ("walk", "Zombies/FootballZombie/FootballZombie.gif"),
        ("attack", "Zombies/FootballZombie/Attack.gif"),
        ("walknohelmet", "Zombies/FootballZombie/OrnLost.gif"),
        ("attacknohelmet", "Zombies/FootballZombie/OrnLostAttack.gif"),
    ],
    "gargantuar": [
        ("walk", "Zombies/Gargantuar/Walk.webp"),
        ("attack", "Zombies/Gargantuar/Attack.webp"),
        ("walknoimp", "Zombies/Gargantuar/WalkNoImp.webp"),
        ("attacknoimp", "Zombies/Gargantuar/AttackNoImp.webp"),
    ],
    "imp": [
        ("walk", "Zombies/Imp/Zombie.gif"),
        ("attack", "Zombies/Imp/ZombieAttack.gif"),
    ],
    "balloon": [
        ("fly", "Zombies/BalloonZombie/1.gif"),
        ("walk", "Zombies/BalloonZombie/Walk2.gif"),
        ("attack", "Zombies/BalloonZombie/Attack2.gif"),
    ],
    "jackbox": [
        ("walk", "Zombies/JackinTheBoxZombie/Walk.gif"),
        ("attack", "Zombies/JackinTheBoxZombie/Attack.gif"),
        ("open", "Zombies/JackinTheBoxZombie/OpenBox.gif"),
    ],
    "digger": [
        ("dig", "Zombies/Diggerzombie/Walk1.gif"),
        ("walk", "Zombies/Diggerzombie/Walk2.gif"),
        ("attack", "Zombies/Diggerzombie/Attack2.gif"),
    ],
}


def download_gh_asset(rel_path: str) -> Path:
    local_path = RAW_GH_CACHE / rel_path
    local_path.parent.mkdir(parents=True, exist_ok=True)
    if local_path.exists() and local_path.stat().st_size > 100:
        return local_path

    last_err = None
    for base in GH_BASES:
        url = base + rel_path
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
            with urllib.request.urlopen(req, timeout=20) as resp:
                data = resp.read()
            if len(data) > 50:
                local_path.write_bytes(data)
                return local_path
        except Exception as exc:
            last_err = exc
    raise RuntimeError(f"Failed downloading {rel_path}: {last_err}")


def extract_frames_safely(img_path: Path, crop_x_max: Optional[int] = None, max_frames: int = 24) -> list[Image.Image]:
    """提取 GIF/WebP/PNG 动画序列帧，并正确处理透明帧合成与均匀采样。"""
    im = Image.open(img_path)
    raw_frames: list[Image.Image] = []
    n_frames = getattr(im, "n_frames", 1)

    # 检测 disposal 模式，决定直接转 RGBA 还是合成
    if n_frames <= 1:
        frame = im.convert("RGBA")
        if crop_x_max is not None:
            frame = frame.crop((0, 0, min(frame.width, crop_x_max), frame.height))
        return [frame]

    prev_canvas: Optional[Image.Image] = None
    for idx in range(n_frames):
        im.seek(idx)
        cur = im.convert("RGBA")
        disposal = im.info.get("disposal", 2)
        if idx == 0 or disposal == 2:
            frame_out = cur
        else:
            # 保留前帧未覆盖部分（针对 disposal=1 的增量动画）
            base = prev_canvas.copy() if prev_canvas is not None else Image.new("RGBA", cur.size, (0, 0, 0, 0))
            # 如果当前帧四角全是透明或覆盖面积足够大，检查是否实际上是全帧替换
            bbox = cur.getbbox()
            if bbox and (bbox[2] - bbox[0]) > cur.width * 0.45:
                frame_out = cur
            else:
                base.alpha_composite(cur)
                frame_out = base
        prev_canvas = frame_out.copy()
        if crop_x_max is not None:
            frame_out = frame_out.crop((0, 0, min(frame_out.width, crop_x_max), frame_out.height))
        raw_frames.append(frame_out)

    if len(raw_frames) > max_frames:
        step = len(raw_frames) / max_frames
        raw_frames = [raw_frames[int(i * step)] for i in range(max_frames)]
    return raw_frames


def remove_isolated_pixels(im: Image.Image, min_component: int = 5) -> Image.Image:
    """清除面积极小的孤立噪点像素，保持主体轮廓完整。"""
    im = im.convert("RGBA")
    w, h = im.size
    px = im.load()
    visited = [[False] * w for _ in range(h)]

    for y in range(h):
        for x in range(w):
            if visited[y][x] or px[x, y][3] <= 15:
                continue
            comp = []
            q = deque([(x, y)])
            visited[y][x] = True
            while q:
                cx, cy = q.popleft()
                comp.append((cx, cy))
                for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
                    nx, ny = cx + dx, cy + dy
                    if 0 <= nx < w and 0 <= ny < h and not visited[ny][nx] and px[nx, ny][3] > 15:
                        visited[ny][nx] = True
                        q.append((nx, ny))
            if len(comp) < min_component:
                for cx, cy in comp:
                    px[cx, cy] = (0, 0, 0, 0)
    return im


def crop_union_bbox(frames: list[Image.Image], pad_x: int = 2, pad_top: int = 2, pad_bottom: int = 1) -> list[Image.Image]:
    """对同组动画序列帧按联合非透明包围盒紧致裁切，确保植物脚底居中接地。"""
    if not frames:
        return frames
    cleaned = [remove_isolated_pixels(f, min_component=4) for f in frames]
    w, h = cleaned[0].size
    union = None
    for f in cleaned:
        b = f.getbbox()
        if b:
            if union is None:
                union = list(b)
            else:
                union[0] = min(union[0], b[0])
                union[1] = min(union[1], b[1])
                union[2] = max(union[2], b[2])
                union[3] = max(union[3], b[3])
    if not union:
        return cleaned

    left = max(0, union[0] - pad_x)
    top = max(0, union[1] - pad_top)
    right = min(w, union[2] + pad_x)
    bottom = min(h, union[3] + pad_bottom)
    return [f.crop((left, top, right, bottom)) for f in cleaned]


def generate_breathing_frames(src_img: Image.Image, target_h: int = 120, num_frames: int = 12) -> list[Image.Image]:
    """基于纯净透明高清静帧生成底部锚定的流畅呼吸缩放序列帧。"""
    src = src_img.convert("RGBA")
    bbox = src.getbbox()
    if bbox:
        src = src.crop(bbox)
    ratio = target_h / max(1, src.height)
    base_w = max(12, int(src.width * ratio))
    base = src.resize((base_w, target_h), Image.Resampling.LANCZOS)

    canvas_w = base_w + 12
    canvas_h = target_h + 10
    frames: list[Image.Image] = []
    for i in range(num_frames):
        theta = 2.0 * math.pi * (i / num_frames)
        sy = 1.0 + 0.032 * math.sin(theta)
        sx = 1.0 - 0.018 * math.sin(theta)
        cw = max(8, int(base_w * sx))
        ch = max(8, int(target_h * sy))
        scaled = base.resize((cw, ch), Image.Resampling.LANCZOS)
        canvas = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
        px = (canvas_w - cw) // 2
        py = canvas_h - 1 - ch
        canvas.alpha_composite(scaled, (px, py))
        frames.append(canvas)
    return crop_union_bbox(frames)


def extract_clean_magicshroom(src_path: Path) -> Image.Image:
    """高精度抠除魔术菇高清图标的草坪绿底，完整保留黑礼帽、红心扑克与白紫菌体。"""
    im = Image.open(src_path).convert("RGBA")
    w, h = im.size
    px = im.load()

    def is_bg_green(r: int, g: int, b: int, a: int) -> bool:
        if a < 20:
            return True
        # 魔术菇本体没有任何绿色像素，背景全为饱和草坪绿
        return g > r + 8 and g > b + 16 and r < 145

    visited = set()
    q = deque()
    for x in range(w):
        for y in (0, h - 1):
            if is_bg_green(*px[x, y]):
                visited.add((x, y))
                q.append((x, y))
    for y in range(h):
        for x in (0, w - 1):
            if (x, y) not in visited and is_bg_green(*px[x, y]):
                visited.add((x, y))
                q.append((x, y))

    while q:
        cx, cy = q.popleft()
        px[cx, cy] = (0, 0, 0, 0)
        for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]:
            nx, ny = cx + dx, cy + dy
            if 0 <= nx < w and 0 <= ny < h and (nx, ny) not in visited:
                if is_bg_green(*px[nx, ny]):
                    visited.add((nx, ny))
                    q.append((nx, ny))

    # 清除四周半透明边缘偏绿的羽化残留
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a > 0 and g > r + 10 and g > b + 14:
                px[x, y] = (0, 0, 0, 0)
            elif a > 0 and g > max(r, b) + 3:
                # 对最外缘 1px 过渡色做去绿偏并柔化 Alpha
                new_g = min(g, max(r, b))
                px[x, y] = (r, new_g, b, int(a * 0.55))

    cleaned_im = remove_isolated_pixels(im, min_component=12)
    return cleaned_im.filter(ImageFilter.UnsharpMask(radius=1.2, percent=135, threshold=2))


def clean_light_halo(im: Image.Image) -> Image.Image:
    """清除 GIF 轮廓最外层 1~2px 的纯白半透明毛边，不影响人物内部白色护甲/牙齿。"""
    im = im.convert("RGBA")
    w, h = im.size
    px = im.load()

    def is_white_fringe(r: int, g: int, b: int, a: int) -> bool:
        return a > 0 and r > 185 and g > 185 and b > 185 and (max(r, g, b) - min(r, g, b)) < 32

    for _ in range(2):
        to_clear = []
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                if not is_white_fringe(r, g, b, a):
                    continue
                # 仅当 4-邻域存在透明背景像素时判定为外缘白毛刺
                if any(
                    0 <= x + dx < w and 0 <= y + dy < h and px[x + dx, y + dy][3] < 25
                    for dx, dy in [(-1, 0), (1, 0), (0, -1), (0, 1)]
                ) or x in (0, w - 1) or y in (0, h - 1):
                    to_clear.append((x, y))
        for cx, cy in to_clear:
            px[cx, cy] = (0, 0, 0, 0)
    return im


def clean_kernelpult_existing() -> None:
    """净化玉米投手叶隙间残留的小块深暗绿幕三角。"""
    kp_dir = PLANTS_DIR / "kernelpult"
    if not kp_dir.exists():
        return
    frames = []
    files = sorted(kp_dir.glob("idle_*.png"), key=lambda p: int(p.stem.split("_")[1]))
    for f in files:
        im = Image.open(f).convert("RGBA")
        px = im.load()
        w, h = im.size
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                if a > 0 and r < 24 and b < 24 and g > 48 and g > r * 2.2:
                    px[x, y] = (0, 0, 0, 0)
        frames.append(im)
    cropped = crop_union_bbox(frames)
    for idx, cf in enumerate(cropped):
        cf.save(kp_dir / f"idle_{idx}.png")
    print(f"  [OK] kernelpult cleaned ({len(cropped)} frames)")


def save_plant_frames(plant_id: str, action_frames: dict[str, list[Image.Image]]) -> None:
    out_dir = PLANTS_DIR / plant_id
    out_dir.mkdir(parents=True, exist_ok=True)
    for old_png in out_dir.glob("*.png"):
        old_png.unlink()

    total = 0
    first_size = (0, 0)
    # 按每个动作序列分别紧致裁切，避免爆炸/飞跃大动作撑大待机画布导致主体缩水
    for act, flist in action_frames.items():
        if not flist:
            continue
        cropped = crop_union_bbox(flist, pad_x=2, pad_top=2, pad_bottom=1)
        if act == "idle" or first_size == (0, 0):
            first_size = cropped[0].size
        for idx, cf in enumerate(cropped):
            cf.save(out_dir / f"{act}_{idx}.png")
        total += len(cropped)
    print(f"  [OK] {plant_id:15s} -> {total:2d} frames ({first_size[0]}x{first_size[1]})")


def _build_pumpkin_cracked1_from_idle(idle_frames: list[Image.Image]) -> list[Image.Image]:
    """在完好镂空笑脸前壳基础上雕刻轻度裂纹与檐边缺角，避免误用后壁图遮住内部植物。"""
    result: list[Image.Image] = []
    for im in idle_frames:
        fr = im.convert("RGBA").copy()
        w, h = fr.size
        px = fr.load()
        # 定义两条雕刻在实心南瓜皮上的细锯齿裂痕 (左额、右颊) 及右侧顶檐小缺角
        cracks = [
            [(int(w * 0.24), int(h * 0.19)), (int(w * 0.28), int(h * 0.25)), (int(w * 0.27), int(h * 0.31)), (int(w * 0.31), int(h * 0.35))],
            [(int(w * 0.72), int(h * 0.24)), (int(w * 0.76), int(h * 0.31)), (int(w * 0.73), int(h * 0.37))],
            [(int(w * 0.68), int(h * 0.74)), (int(w * 0.63), int(h * 0.83)), (int(w * 0.59), int(h * 0.90))],
        ]
        for path in cracks:
            for (x0, y0), (x1, y1) in zip(path, path[1:]):
                steps = max(abs(x1 - x0), abs(y1 - y0), 1)
                for s in range(steps + 1):
                    cx = int(round(x0 + (x1 - x0) * s / steps))
                    cy = int(round(y0 + (y1 - y0) * s / steps))
                    if 0 <= cx < w and 0 <= cy < h and px[cx, cy][3] > 60:
                        px[cx, cy] = (46, 22, 6, 255)
                        if cx + 1 < w and px[cx + 1, cy][3] > 60:
                            px[cx + 1, cy] = (242, 192, 74, 255)
        # 右顶檐雕刻一个小缺口
        nx, ny = int(w * 0.74), int(h * 0.14)
        for dy in range(-3, 4):
            for dx in range(-4, 5):
                xx, yy = nx + dx, ny + dy
                if 0 <= xx < w and 0 <= yy < h and abs(dx) + abs(dy) <= 4:
                    if dy <= 1:
                        px[xx, yy] = (0, 0, 0, 0)
                    elif px[xx, yy][3] > 60:
                        px[xx, yy] = (54, 26, 8, 255)
        result.append(fr)
    return result


def rebuild_all_plants() -> None:
    print("=== 1. Rebuilding 48 Plant Sprite Sets ===")
    # A. 原生透明 GIF/WebP 植物
    for plant_id, specs in GH_PLANT_ANIMATIONS.items():
        action_dict: dict[str, list[Image.Image]] = {}
        crop_x = 105 if plant_id == "laserbean" else None
        for act, rel_url in specs:
            src_file = download_gh_asset(rel_url)
            action_dict[act] = extract_frames_safely(src_file, crop_x_max=crop_x, max_frames=20)
        if plant_id == "pumpkin" and "idle" in action_dict:
            action_dict["cracked1"] = _build_pumpkin_cracked1_from_idle(action_dict["idle"])
        save_plant_frames(plant_id, action_dict)

    # B. 3 种 Fandom Wiki 原生透明 HD 投手（若本地已存在且缓存已清理则保留）
    for p_id, fn, th in [
        ("cabbagepult", "hd_cabbagepult.png", 110),
        ("melonpult", "hd_melonpult.png", 112),
        ("wintermelon", "hd_wintermelon.png", 115),
    ]:
        if (CACHE_DIR / fn).exists():
            im = Image.open(CACHE_DIR / fn).convert("RGBA")
            save_plant_frames(p_id, {"idle": generate_breathing_frames(im, target_h=th)})

    # C. 玉米加农炮
    if (CACHE_DIR / "hd_cobcannon_anim.gif").exists():
        cob_frames = extract_frames_safely(CACHE_DIR / "hd_cobcannon_anim.gif", max_frames=20)
        save_plant_frames("cobcannon", {"idle": cob_frames})

    # D. 魔术菇
    if (CACHE_DIR / "magicshroom_hd.png").exists():
        magic_clean = extract_clean_magicshroom(CACHE_DIR / "magicshroom_hd.png")
        save_plant_frames("magicshroom", {"idle": generate_breathing_frames(magic_clean, target_h=105)})

    # E. 龙舌兰
    if (CACHE_DIR / "agave_hd.png").exists():
        agave_im = Image.open(CACHE_DIR / "agave_hd.png").convert("RGBA")
        save_plant_frames("agave", {"idle": generate_breathing_frames(agave_im, target_h=112)})

    # F. 磁力菇 (来自官方原生透明高清立绘生成呼吸序列)
    mag_src = download_gh_asset("Plants/MagnetShroomOld/0.gif")
    mag_im = Image.open(mag_src).convert("RGBA")
    save_plant_frames("magnetshroom", {"idle": generate_breathing_frames(mag_im, target_h=105)})

    # G. 玉米投手 (净化现有干净篮子版叶底残留)
    clean_kernelpult_existing()


def rebuild_all_zombies() -> None:
    print("\n=== 2. Rebuilding / Completing 25 Zombie Sprite Sets ===")
    for z_id, specs in GH_ZOMBIE_ANIMATIONS.items():
        z_dir = ZOMBIES_DIR / z_id
        z_dir.mkdir(parents=True, exist_ok=True)
        for old_png in z_dir.glob("*.png"):
            old_png.unlink()

        total = 0
        for act, rel_url in specs:
            src_file = download_gh_asset(rel_url)
            frames = extract_frames_safely(src_file, max_frames=20)
            if z_id in ("football", "black_football"):
                frames = [clean_light_halo(fr) for fr in frames]
            for idx, fr in enumerate(frames):
                fr.save(z_dir / f"{act}_{idx}.png")
            total += len(frames)
        print(f"  [OK] downloaded zombie {z_id:12s} -> {total} frames")

    # 对全部 17 种僵尸的每一个动作序列分别执行紧致 union bbox 裁切并剔除全空无效帧
    for z_dir in sorted(ZOMBIES_DIR.iterdir()):
        if not z_dir.is_dir():
            continue
        act_groups: dict[str, list[tuple[int, Path]]] = {}
        for png in z_dir.glob("*.png"):
            parts = png.stem.rsplit("_", 1)
            act = parts[0]
            idx = int(parts[1]) if len(parts) > 1 and parts[1].isdigit() else 0
            act_groups.setdefault(act, []).append((idx, png))

        for act, items in act_groups.items():
            items.sort(key=lambda x: x[0])
            imgs = []
            valid_paths = []
            for _, p in items:
                im = Image.open(p).convert("RGBA")
                if im.getbbox() is None:
                    p.unlink()
                    continue
                imgs.append(im)
                valid_paths.append(p)
            if not imgs:
                continue
            cropped = crop_union_bbox(imgs, pad_x=2, pad_top=2, pad_bottom=1)
            for idx_new, cf in enumerate(cropped):
                # 统一写回从 0 开始的紧凑编号
                out_p = z_dir / f"{act}_{idx_new}.png"
                cf.save(out_p)
            # 若原文件有因剔除空帧留下的多余尾帧，删掉
            for extra_idx in range(len(cropped), len(items) + 2):
                ep = z_dir / f"{act}_{extra_idx}.png"
                if ep.exists() and extra_idx >= len(cropped):
                    ep.unlink()
        sample = next((z_dir / fn for fn in ["fly_0.png", "walk_0.png", "dig_0.png", "attack_0.png"] if (z_dir / fn).exists()), None)
        s_str = f"{Image.open(sample).size}" if sample else "n/a"
        print(f"  [TRIM] zombie {z_dir.name:12s} sample={s_str}")


def _extract_clean_sphere_from_catapult(
    src_path: Path,
    crop_box: tuple[int, int, int, int],
    out_size: tuple[int, int],
    basket_filter: Optional[str] = None,
    ellipse_ratio_y: float = 0.90,
) -> Image.Image:
    """从纯净透明 HD 投手立绘抽取圆润纯净的空中果实弹药，彻底清除底下篮筐与冰底座残余。"""
    im = Image.open(src_path).convert("RGBA").crop(crop_box)
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    w, h = im.size
    px = im.load()

    # 1. 根据果实色调特征剔除底部篮筐木色 / 冰托过亮浅白色
    if basket_filter == "brown_basket":
        cut_y_start = int(h * 0.72)
        for y in range(cut_y_start, h):
            for x in range(w):
                r, g, b, a = px[x, y]
                if a > 0 and (r > g - 4 and r > 85 and b < 78) or (y > int(h * 0.88) and r < 45 and g < 45):
                    px[x, y] = (0, 0, 0, 0)
    elif basket_filter == "ice_cradle":
        cut_y_start = int(h * 0.70)
        for y in range(cut_y_start, h):
            for x in range(w):
                r, g, b, a = px[x, y]
                # 冰西瓜底托是一层泛白的浅冰晶；纯蓝瓜身 r < 110 且颜色偏深蓝
                if a > 0 and (r > 105 or y > int(h * 0.83)):
                    px[x, y] = (0, 0, 0, 0)

    # 2. 用柔和椭圆遮罩修整果球底弧边缘
    cx = w / 2.0
    cy = h * (ellipse_ratio_y * 0.5)
    rx = w * 0.52
    ry = h * (ellipse_ratio_y * 0.52)
    for y in range(int(h * 0.52), h):
        for x in range(w):
            d = ((x - cx) / max(1.0, rx)) ** 2 + ((y - cy) / max(1.0, ry)) ** 2
            if d > 1.04:
                px[x, y] = (0, 0, 0, 0)
            elif d > 0.94:
                r, g, b, a = px[x, y]
                fade = max(0.0, (1.04 - d) / 0.10)
                px[x, y] = (r, g, b, int(a * fade))

    final_bbox = im.getbbox()
    if final_bbox:
        im = im.crop(final_bbox)
    return im.resize(out_size, Image.Resampling.LANCZOS)


def _build_purple_cloud_bullet(out_size: tuple[int, int], color_core: tuple[int, int, int], color_edge: tuple[int, int, int]) -> Image.Image:
    """绘制柔和多层紫罗兰毒雾气泡团贴图用于大喷菇/忧郁菇穿透烟雾子弹。"""
    w, h = out_size
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(im)
    puffs = [
        (w * 0.30, h * 0.52, min(w, h) * 0.24, 150),
        (w * 0.55, h * 0.42, min(w, h) * 0.30, 195),
        (w * 0.62, h * 0.62, min(w, h) * 0.26, 175),
        (w * 0.78, h * 0.48, min(w, h) * 0.22, 210),
    ]
    for px_c, py_c, rad, alpha in puffs:
        draw.ellipse((px_c - rad, py_c - rad, px_c + rad, py_c + rad), fill=(*color_edge, alpha // 2))
        r_in = rad * 0.65
        draw.ellipse((px_c - r_in, py_c - r_in, px_c + r_in, py_c + r_in), fill=(*color_core, alpha))
    return im.filter(ImageFilter.GaussianBlur(radius=0.8))


def rebuild_all_items() -> None:
    print("\n=== 3. Rebuilding Authentic Projectile & Item Sprites ===")
    ITEMS_DIR.mkdir(parents=True, exist_ok=True)

    # 1. 五角星子弹
    if (CACHE_DIR / "gh_star_proj.gif").exists():
        star_frames = extract_frames_safely(CACHE_DIR / "gh_star_proj.gif", max_frames=1)
        star_im = star_frames[0]
        if star_im.getbbox():
            star_im = star_im.crop(star_im.getbbox())
        star_im.save(ITEMS_DIR / "star.png")

    # 2. 饱满紫雾/冰雾穿透气泡弹 (Fume / Gloom / Icy Fume)
    _build_purple_cloud_bullet((44, 34), (218, 128, 255), (156, 62, 208)).save(ITEMS_DIR / "fume_bullet.png")
    _build_purple_cloud_bullet((46, 38), (195, 95, 245), (125, 38, 175)).save(ITEMS_DIR / "gloom_bullet.png")
    _build_purple_cloud_bullet((44, 34), (145, 232, 255), (55, 148, 230)).save(ITEMS_DIR / "icy_fume_bullet.png")

    # 3. 仙人掌红刺与莲藕导弹
    c_sp = Image.open(download_gh_asset("Plants/Cactus/Projectile32.png")).convert("RGBA")
    if c_sp.getbbox():
        c_sp = c_sp.crop(c_sp.getbbox())
    c_sp.save(ITEMS_DIR / "cactus_spike.png")

    lotus_m = Image.open(download_gh_asset("Plants/LotusRoot/Missile.png")).convert("RGBA")
    if lotus_m.getbbox():
        lotus_m = lotus_m.crop(lotus_m.getbbox())
    lotus_m.save(ITEMS_DIR / "lotus_missile.png")

    # 4. 冰车冰道贴图与黑夜墓碑贴图
    ice_im = Image.open(download_gh_asset("Zombies/Zomboni/ice.png")).convert("RGBA")
    if ice_im.getbbox():
        ice_im = ice_im.crop(ice_im.getbbox())
    ice_im.resize((116, 60), Image.Resampling.LANCZOS).save(ITEMS_DIR / "ice_trail.png")

    tomb_sheet = Image.open(download_gh_asset("interface/Tombstones.png")).convert("RGBA")
    tomb_one = tomb_sheet.crop((0, 0, 86, 92))
    if tomb_one.getbbox():
        tomb_one = tomb_one.crop(tomb_one.getbbox())
    tomb_one.resize((78, 86), Image.Resampling.LANCZOS).save(ITEMS_DIR / "tombstone.png")

    # 5. 黄油与加农炮（若缓存已存在则重抽）
    if (CACHE_DIR / "hd_butter2.png").exists():
        butter_im = Image.open(CACHE_DIR / "hd_butter2.png").convert("RGBA")
        if butter_im.getbbox():
            butter_im = butter_im.crop(butter_im.getbbox())
        butter_im.resize((44, 38), Image.Resampling.LANCZOS).save(ITEMS_DIR / "butter.png")

    if (CACHE_DIR / "hd_cob_missile.png").exists():
        cob_im = Image.open(CACHE_DIR / "hd_cob_missile.png").convert("RGBA")
        if cob_im.getbbox():
            cob_im = cob_im.crop(cob_im.getbbox())
        cob_im = cob_im.rotate(-90, expand=True).resize((72, 36), Image.Resampling.LANCZOS)
        cob_im.save(ITEMS_DIR / "cob_missile.png")

    if (CACHE_DIR / "hd_cabbagepult.png").exists():
        cabbage = _extract_clean_sphere_from_catapult(
            CACHE_DIR / "hd_cabbagepult.png", (34, 0, 218, 122), (38, 34),
            basket_filter="brown_basket", ellipse_ratio_y=0.92,
        )
        cabbage.save(ITEMS_DIR / "cabbage.png")

    if (CACHE_DIR / "hd_melonpult.png").exists():
        melon = _extract_clean_sphere_from_catapult(
            CACHE_DIR / "hd_melonpult.png", (2, 2, 150, 114), (48, 38),
            basket_filter="brown_basket", ellipse_ratio_y=0.92,
        )
        melon.save(ITEMS_DIR / "melon.png")

    if (CACHE_DIR / "hd_wintermelon.png").exists():
        wmelon = _extract_clean_sphere_from_catapult(
            CACHE_DIR / "hd_wintermelon.png", (4, 2, 214, 186), (48, 40),
            basket_filter="ice_cradle", ellipse_ratio_y=0.88,
        )
        wmelon.save(ITEMS_DIR / "winter_melon.png")

    # 6. 净化玉米粒子弹白边
    k_im = Image.open(ITEMS_DIR / "kernel.png").convert("RGBA")
    k_px = k_im.load()
    for y in range(k_im.height):
        for x in range(k_im.width):
            r, g, b, a = k_px[x, y]
            if a > 0 and r > 220 and g > 220 and b > 210:
                k_px[x, y] = (0, 0, 0, 0)
    k_im.save(ITEMS_DIR / "kernel.png")
    print("  [OK] Updated star, fume_bullet, gloom_bullet, butter, cob_missile, cabbage, melon, winter_melon, kernel")


def _load_card_font(size: int = 12) -> ImageFont.ImageFont:
    for fp in [
        r"C:\Windows\Fonts\consolab.ttf",
        r"C:\Windows\Fonts\arialbd.ttf",
        r"C:\Windows\Fonts\simhei.ttf",
    ]:
        if Path(fp).exists():
            return ImageFont.truetype(fp, size)
    return ImageFont.load_default()


def build_card_template() -> Image.Image:
    """基于原版高清卡牌边框与 PlantCardTemplate 合成 64x89 无瑕疵通用卡框模板。"""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    frame_backup = CACHE_DIR / "orig_card_frame.png"
    if not frame_backup.exists():
        Image.open(CARDS_DIR / "card_peashooter.png").convert("RGBA").resize((64, 89), Image.Resampling.LANCZOS).save(frame_backup)

    tpl = Image.new("RGBA", (64, 89), (0, 0, 0, 0))
    base_card = Image.open(frame_backup).convert("RGBA").resize((64, 89), Image.Resampling.LANCZOS)
    tpl.paste(base_card, (0, 0))

    # 替换中间立绘窗口为官方原版纯净绿草坪背景 (Card/PlantCardTemplate.png 上半部分)
    tpl_local = CACHE_DIR / "PlantCardTemplate.png"
    if not tpl_local.exists():
        tpl_local = download_gh_asset("Card/PlantCardTemplate.png")
    grass_src = Image.open(tpl_local).convert("RGBA")
    grass_crop = grass_src.crop((6, 4, 94, 55)).resize((54, 57), Image.Resampling.LANCZOS)
    tpl.paste(grass_crop, (5, 10))

    # 清理底部左侧原有价格数字区域，保留右侧原版小太阳徽章 (x=42..60)
    draw = ImageDraw.Draw(tpl)
    draw.rectangle((6, 70, 41, 84), fill=(246, 244, 224, 255))
    return tpl


def rebuild_all_cards() -> None:
    print("\n=== 4. Rebuilding All 52 Plant Cards with Unified HD Template ===")
    import sys
    if str(BASE_DIR) not in sys.path:
        sys.path.insert(0, str(BASE_DIR))
    from domain.spec.plants import PLANTS

    card_costs = {pid: spec.cost for pid, spec in PLANTS.items()}
    for extra_pid, extra_cost in {
        "pumpkin": 125,
        "cactus": 125,
        "plantern": 25,
        "magnetshroom": 100,
        "gravebuster": 75,
        "flowerpot": 25,
        "seashroom": 0,
        "icyfume": 175,
        "snowrepeater": 250,
        "bigchomper": 225,
        "tenmannut": 200,
        "lotusroot": 325,
    }.items():
        card_costs.setdefault(extra_pid, extra_cost)

    tpl = build_card_template()
    font = _load_card_font(12)

    for p_id, cost_val in card_costs.items():
        out_card = CARDS_DIR / f"card_{p_id}.png"

        # 寻找该植物最纯净的 idle_0（或 armed_0）立绘贴进卡框
        p_dir = PLANTS_DIR / p_id
        sprite_file = next(
            (p_dir / fn for fn in ["idle_0.png", "armed_0.png"] if (p_dir / fn).exists()),
            next(p_dir.glob("*.png"), None),
        )
        if not sprite_file:
            print(f"  [WARN] Missing sprite for card {p_id}")
            continue

        card = tpl.copy()
        sprite = Image.open(sprite_file).convert("RGBA")
        if sprite.getbbox():
            sprite = sprite.crop(sprite.getbbox())

        # 按比例适配 48x50 展示区域，居中放置于鲜绿草坪卡窗
        scale = min(48.0 / max(1, sprite.width), 48.0 / max(1, sprite.height))
        tw = max(8, int(sprite.width * scale))
        th = max(8, int(sprite.height * scale))
        sp_resized = sprite.resize((tw, th), Image.Resampling.LANCZOS)
        card.alpha_composite(sp_resized, (5 + (54 - tw) // 2, 10 + (56 - th) // 2))

        # 底部绘制准确阳光价格
        cost_str = str(cost_val)
        draw = ImageDraw.Draw(card)
        bbox = draw.textbbox((0, 0), cost_str, font=font)
        txt_w = bbox[2] - bbox[0]
        txt_h = bbox[3] - bbox[1]
        tx = max(7, 39 - txt_w)
        ty = 70 + (14 - txt_h) // 2 - 1
        draw.text((tx, ty), cost_str, fill=(22, 22, 22, 255), font=font)

        card.save(out_card)
    print(f"  [OK] Unified {len(card_costs)} cards saved.")


def generate_verification_montages() -> None:
    print("\n=== 5. Generating Verification Montages ===")
    SCRATCH_DIR.mkdir(parents=True, exist_ok=True)
    import sys
    if str(BASE_DIR) not in sys.path:
        sys.path.insert(0, str(BASE_DIR))
    from domain.spec.plants import PLANTS
    from domain.spec.zombies import ZOMBIES

    # 1. 全 52 种植物巡检图
    p_ids = list(PLANTS.keys())
    for extra in ["pumpkin", "cactus", "plantern", "magnetshroom", "gravebuster", "flowerpot", "seashroom", "icyfume", "snowrepeater", "bigchomper", "tenmannut", "lotusroot"]:
        if extra not in p_ids:
            p_ids.append(extra)
    cols = 8
    rows = (len(p_ids) + cols - 1) // cols
    p_canvas = Image.new("RGBA", (cols * 105, rows * 115), (72, 92, 102, 255))
    draw = ImageDraw.Draw(p_canvas)
    for i, p_id in enumerate(p_ids):
        p_dir = PLANTS_DIR / p_id
        f0 = next((p_dir / fn for fn in ["idle_0.png", "armed_0.png"] if (p_dir / fn).exists()), next(p_dir.glob("*.png")))
        im = Image.open(f0).convert("RGBA")
        im.thumbnail((84, 84), Image.Resampling.LANCZOS)
        cx = (i % cols) * 105 + 52
        cy_bot = (i // cols) * 115 + 90
        p_canvas.alpha_composite(im, (cx - im.width // 2, cy_bot - im.height))
        draw.text(((i % cols) * 105 + 6, (i // cols) * 115 + 94), p_id[:13], fill=(255, 245, 190, 255))
    p_canvas.save(SCRATCH_DIR / "plants_after.png")

    # 2. 全 48 张卡牌巡检图
    c_canvas = Image.new("RGBA", (cols * 80, rows * 110), (42, 34, 28, 255))
    c_draw = ImageDraw.Draw(c_canvas)
    for i, p_id in enumerate(p_ids):
        im = Image.open(CARDS_DIR / f"card_{p_id}.png").convert("RGBA").resize((64, 89), Image.Resampling.LANCZOS)
        x = (i % cols) * 80 + 8
        y = (i // cols) * 110 + 4
        c_canvas.alpha_composite(im, (x, y))
        c_draw.text((x, y + 92), p_id[:11], fill=(245, 245, 245, 255))
    c_canvas.save(SCRATCH_DIR / "cards_after.png")

    # 3. 全 25 种僵尸巡检图
    z_ids = list(ZOMBIES.keys())
    for extra in ["backup", "dancing", "zomboni", "black_football", "cone_ducky", "bucket_ducky", "trash", "jalapeno_zombie"]:
        if extra not in z_ids:
            z_ids.append(extra)
    z_cols = 6
    z_rows = (len(z_ids) + z_cols - 1) // z_cols
    z_canvas = Image.new("RGBA", (z_cols * 130, z_rows * 140), (65, 82, 72, 255))
    z_draw = ImageDraw.Draw(z_canvas)
    for i, z_id in enumerate(z_ids):
        z_dir = ZOMBIES_DIR / z_id
        f0 = next(
            (z_dir / fn for fn in ["fly_0.png", "walk_0.png", "dig_0.png", "attack_0.png"] if (z_dir / fn).exists()),
            next(z_dir.glob("*.png")),
        )
        im = Image.open(f0).convert("RGBA")
        im.thumbnail((110, 110), Image.Resampling.LANCZOS)
        cx = (i % z_cols) * 130 + 65
        cy_bot = (i // z_cols) * 140 + 115
        z_canvas.alpha_composite(im, (cx - im.width // 2, cy_bot - im.height))
        z_draw.text(((i % z_cols) * 130 + 10, (i // z_cols) * 140 + 120), z_id[:15], fill=(255, 240, 180, 255))
    z_canvas.save(SCRATCH_DIR / "zombies_after.png")

    # 4. 全部子弹与场景道具巡检图
    items = [
        "star.png", "pea_normal.png", "pea_ice.png", "fire_pea.png", "bullet_mushroom.png",
        "fume_bullet.png", "gloom_bullet.png", "icy_fume_bullet.png", "cabbage.png", "kernel.png",
        "butter.png", "melon.png", "winter_melon.png", "cob_missile.png", "cattail_spike.png",
        "cactus_spike.png", "magic_card.png", "tombstone.png", "ice_trail.png",
    ]
    b_canvas = Image.new("RGBA", (len(items) * 65, 80), (50, 70, 85, 255))
    b_draw = ImageDraw.Draw(b_canvas)
    for i, fn in enumerate(items):
        p = ITEMS_DIR / fn
        if p.exists():
            im = Image.open(p).convert("RGBA")
            im.thumbnail((48, 48), Image.Resampling.LANCZOS)
            b_canvas.alpha_composite(im, (i * 65 + (65 - im.width) // 2, (60 - im.height) // 2))
            b_draw.text((i * 65 + 4, 62), fn.replace(".png", "")[:9], fill=(255, 255, 255, 255))
    b_canvas.save(SCRATCH_DIR / "items_after.png")
    print("  [OK] Montages saved to scratch/")


if __name__ == "__main__":
    rebuild_all_plants()
    rebuild_all_zombies()
    rebuild_all_items()
    rebuild_all_cards()
    generate_verification_montages()
    print("\nALL ASSETS REBUILT SUCCESSFULLY!")
