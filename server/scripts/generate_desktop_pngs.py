"""Generate crisp PNG equivalents of HELI preset SVG avatars and post illustrations for Desktop UI."""

from pathlib import Path
from PIL import Image, ImageDraw

ROOT_IMAGES = Path(__file__).resolve().parent.parent / "static" / "images"
OUT_ROOT = ROOT_IMAGES / "desktop_png"
OUT_AVATARS = OUT_ROOT / "avatars"
OUT_POSTS = OUT_ROOT / "posts"

AVATAR_THEMES = {
    "avatar_bear": ("#fde68a", "#92400e", "bear"),
    "avatar_bird": ("#bae6fd", "#0284c7", "bird"),
    "avatar_cat": ("#fed7aa", "#ea580c", "cat"),
    "avatar_cloud": ("#e0f2fe", "#38bdf8", "cloud"),
    "avatar_coffee": ("#fef3c7", "#78350f", "coffee"),
    "avatar_corgi": ("#ffedd5", "#d97706", "corgi"),
    "avatar_dino": ("#bbf7d0", "#16a34a", "dino"),
    "avatar_duck": ("#fef08a", "#eab308", "duck"),
    "avatar_fox": ("#fef08a", "#ea580c", "fox"),
    "avatar_hamster": ("#fce7f3", "#d97706", "hamster"),
    "avatar_moon": ("#1e1b4b", "#fde047", "moon"),
    "avatar_panda": ("#e2e8f0", "#0f172a", "panda"),
    "avatar_penguin": ("#cffafe", "#1e293b", "penguin"),
    "avatar_plant": ("#dcfce7", "#15803d", "plant"),
    "avatar_rabbit": ("#fce7f3", "#f472b6", "rabbit"),
    "avatar_star": ("#312e81", "#facc15", "star"),
    "avatar_sun": ("#fef9c3", "#f59e0b", "sun"),
    "avatar_whale": ("#dbeafe", "#2563eb", "whale"),
}

POST_THEMES = {
    "autumn_leaves": ("#7c2d12", "#f59e0b", "#fde68a", "leaves"),
    "baking_bread": ("#78350f", "#f59e0b", "#fef3c7", "warm"),
    "beach_dawn": ("#0ea5e9", "#fb7185", "#fde68a", "dawn"),
    "cat_sleeping": ("#1e293b", "#64748b", "#fde68a", "night"),
    "coding_night": ("#090d16", "#0f766e", "#5eead4", "tech"),
    "coffee_quiet": ("#292524", "#d97706", "#fef3c7", "coffee"),
    "cozy_room": ("#3b2f2f", "#fb923c", "#fef08a", "warm"),
    "cycling_park": ("#065f46", "#34d399", "#fef08a", "park"),
    "flower_pot": ("#14532d", "#f472b6", "#bbf7d0", "plant"),
    "graduation_hat": ("#1e1b4b", "#6366f1", "#fde047", "grad"),
    "guitar_music": ("#4c1d95", "#a855f7", "#fbcfe8", "music"),
    "library_books": ("#451a03", "#b45309", "#fde68a", "books"),
    "morning_coffee": ("#7c2d12", "#fb923c", "#ffedd5", "dawn"),
    "night_train": ("#090d16", "#1e3a8a", "#93c5fd", "night"),
    "rain_night": ("#090d16", "#1e1b4b", "#38bdf8", "rain"),
    "starry_sky": ("#0f172a", "#312e81", "#fef08a", "stars"),
    "study_desk": ("#1e293b", "#334155", "#fbbf24", "desk"),
    "sunflower": ("#0369a1", "#eab308", "#fef08a", "sunflower"),
    "sunset_bridge": ("#7f1d1d", "#f97316", "#fde047", "sunset"),
    "warm_tea": ("#064e3b", "#10b981", "#d1fae5", "tea"),
}


def _hex_to_rgb(hx: str) -> tuple[int, int, int]:
    hx = hx.lstrip("#")
    return int(hx[0:2], 16), int(hx[2:4], 16), int(hx[4:6], 16)


def _draw_gradient(img: Image.Image, top_hex: str, bot_hex: str) -> None:
    w, h = img.size
    r1, g1, b1 = _hex_to_rgb(top_hex)
    r2, g2, b2 = _hex_to_rgb(bot_hex)
    draw = ImageDraw.Draw(img)
    for y in range(h):
        t = y / max(1, h - 1)
        r = int(r1 + (r2 - r1) * t)
        g = int(g1 + (g2 - g1) * t)
        b = int(b1 + (b2 - b1) * t)
        draw.line([(0, y), (w, y)], fill=(r, g, b))


def _render_avatar(name: str, bg_hex: str, fg_hex: str, motif: str) -> Image.Image:
    size = 160
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)
    draw.ellipse([4, 4, size - 4, size - 4], fill=bg_hex)

    cx, cy = size // 2, size // 2
    if motif in ("bear", "panda", "corgi", "cat", "rabbit", "fox", "hamster"):
        # Ears
        if motif == "rabbit":
            draw.ellipse([44, 18, 68, 72], fill="#ffffff", outline=fg_hex, width=4)
            draw.ellipse([92, 18, 116, 72], fill="#ffffff", outline=fg_hex, width=4)
        elif motif in ("cat", "fox", "corgi"):
            draw.polygon([(38, 64), (44, 24), (72, 52)], fill=fg_hex)
            draw.polygon([(122, 64), (116, 24), (88, 52)], fill=fg_hex)
        else:
            draw.ellipse([32, 30, 62, 60], fill=fg_hex)
            draw.ellipse([98, 30, 128, 60], fill=fg_hex)

        face_fill = "#ffffff" if motif in ("panda", "rabbit") else fg_hex
        draw.ellipse([36, 42, 124, 128], fill=face_fill)
        if motif == "fox":
            draw.polygon([(38, 86), (80, 128), (62, 86)], fill="#ffffff")
            draw.polygon([(122, 86), (80, 128), (98, 86)], fill="#ffffff")
        if motif == "panda":
            draw.ellipse([50, 66, 70, 88], fill="#0f172a")
            draw.ellipse([90, 66, 110, 88], fill="#0f172a")
            draw.ellipse([56, 72, 64, 80], fill="#ffffff")
            draw.ellipse([96, 72, 104, 80], fill="#ffffff")
        else:
            draw.ellipse([55, 72, 65, 84], fill="#0f172a")
            draw.ellipse([95, 72, 105, 84], fill="#0f172a")
        draw.ellipse([74, 90, 86, 100], fill="#0f172a")
    elif motif in ("bird", "duck", "penguin", "whale", "dino"):
        draw.ellipse([34, 42, 126, 128], fill=fg_hex)
        if motif == "penguin":
            draw.ellipse([48, 58, 112, 124], fill="#ffffff")
        elif motif == "whale":
            draw.ellipse([46, 86, 114, 126], fill="#eff6ff")
        draw.ellipse([56, 68, 66, 78], fill="#0f172a" if motif != "penguin" else "#0f172a")
        draw.ellipse([94, 68, 104, 78], fill="#0f172a")
        if motif in ("bird", "duck", "penguin"):
            draw.polygon([(72, 84), (88, 84), (80, 96)], fill="#f59e0b")
    elif motif == "moon":
        draw.ellipse([40, 34, 122, 116], fill=fg_hex)
        draw.ellipse([60, 28, 134, 102], fill=bg_hex)
    elif motif == "sun":
        draw.ellipse([44, 44, 116, 116], fill=fg_hex)
        for dx, dy in [(0, -48), (0, 48), (-48, 0), (48, 0), (-34, -34), (34, -34), (-34, 34), (34, 34)]:
            draw.ellipse([cx + dx - 7, cy + dy - 7, cx + dx + 7, cy + dy + 7], fill=fg_hex)
    elif motif == "star":
        pts = [(80, 26), (94, 62), (132, 64), (102, 88), (112, 126), (80, 104), (48, 126), (58, 88), (28, 64), (66, 62)]
        draw.polygon(pts, fill=fg_hex)
    elif motif == "cloud":
        draw.ellipse([34, 66, 92, 114], fill="#ffffff", outline=fg_hex, width=4)
        draw.ellipse([66, 52, 124, 110], fill="#ffffff", outline=fg_hex, width=4)
        draw.rectangle([50, 82, 110, 112], fill="#ffffff")
    elif motif == "plant":
        draw.rectangle([76, 74, 84, 126], fill=fg_hex)
        draw.ellipse([42, 46, 84, 82], fill="#22c55e")
        draw.ellipse([76, 40, 118, 76], fill="#16a34a")
    elif motif == "coffee":
        draw.rounded_rectangle([44, 58, 112, 120], radius=14, fill="#ffffff", outline=fg_hex, width=5)
        draw.arc([104, 68, 128, 102], start=-90, end=90, fill=fg_hex, width=5)
        draw.rectangle([50, 68, 106, 84], fill=fg_hex)

    return img


def _render_post(name: str, top_hex: str, mid_hex: str, acc_hex: str, motif: str) -> Image.Image:
    w, h = 480, 260
    img = Image.new("RGB", (w, h))
    _draw_gradient(img, top_hex, mid_hex)
    draw = ImageDraw.Draw(img, "RGBA")

    # Horizon / rolling hills
    draw.ellipse([-60, 170, 320, 310], fill=(15, 23, 42, 110))
    draw.ellipse([180, 180, 560, 320], fill=(15, 23, 42, 140))

    if motif in ("dawn", "sunset", "sunflower"):
        draw.ellipse([190, 72, 290, 172], fill=acc_hex)
    elif motif in ("night", "stars", "rain"):
        draw.ellipse([360, 36, 412, 88], fill="#fef08a")
        for sx, sy in [(60, 42), (120, 74), (190, 36), (255, 62), (310, 40), (430, 110)]:
            draw.ellipse([sx, sy, sx + 4, sy + 4], fill=(255, 255, 255, 200))
        if motif == "rain":
            for rx in range(40, 460, 44):
                draw.line([(rx, 20), (rx - 12, 150)], fill=(186, 230, 253, 130), width=2)
    elif motif in ("coffee", "warm", "tea", "desk"):
        draw.rounded_rectangle([185, 110, 295, 200], radius=16, fill=(255, 255, 255, 220))
        draw.ellipse([205, 86, 275, 116], fill=acc_hex)
        draw.arc([285, 132, 315, 178], start=-90, end=90, fill=(255, 255, 255, 220), width=6)
    elif motif in ("leaves", "park", "plant"):
        for lx, ly in [(120, 90), (210, 66), (300, 100), (370, 72)]:
            draw.ellipse([lx, ly, lx + 42, ly + 24], fill=acc_hex)
    else:
        draw.ellipse([180, 60, 300, 180], fill=(255, 255, 255, 45))
        draw.ellipse([205, 85, 275, 155], fill=acc_hex)

    return img


def generate_all() -> tuple[int, int]:
    OUT_AVATARS.mkdir(parents=True, exist_ok=True)
    OUT_POSTS.mkdir(parents=True, exist_ok=True)

    av_count = 0
    for svg_path in sorted((ROOT_IMAGES / "avatars").glob("*.svg")):
        stem = svg_path.stem
        bg, fg, motif = AVATAR_THEMES.get(stem, ("#e2e8f0", "#0f172a", "cloud"))
        img = _render_avatar(stem, bg, fg, motif)
        img.save(OUT_AVATARS / f"{stem}.png", format="PNG")
        av_count += 1

    post_count = 0
    for svg_path in sorted((ROOT_IMAGES / "posts").glob("*.svg")):
        stem = svg_path.stem
        top_c, mid_c, acc_c, motif = POST_THEMES.get(stem, ("#0f172a", "#1e293b", "#00bc7d", "warm"))
        img = _render_post(stem, top_c, mid_c, acc_c, motif)
        img.save(OUT_POSTS / f"{stem}.png", format="PNG")
        post_count += 1

    return av_count, post_count


if __name__ == "__main__":
    a, p = generate_all()
    print(f"Generated {a} avatar PNGs and {p} post PNGs in {OUT_ROOT}")
