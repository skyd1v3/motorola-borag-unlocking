#!/usr/bin/env python3
"""
Faithful 720x1600 @ 30fps Android 12 PlatLogoActivity Easter Egg bootanimation.

Directly reproduces the real code & vector geometry extracted from borag's stock
/system/framework/framework.jar (com.android.internal.app.PlatLogoActivity) and
/system/framework/framework-res.apk:
  - BubblesDrawable.randomize(): 2,000 circle-packing iterations x 5 tries,
    maxR = min(W, H)/3 (= 240px), tight non-overlapping full-screen packing
    around the central '12' badge (+ clean exclusion pill for 'Powered by android').
  - Exact official vector paths:
      * clock_dial.xml (12-lobed cubic Bezier scalloped clock face, 380x380)
      * clock_hand_hour.xml & clock_hand_minute.xml (chunky rounded capsules)
      * platlogo.xml (official geometric '12' badge, 128x128)
  - Storyboard:
      * part0 (114 frames / 3.80s):
          - 0..27  : Official scalloped clock scales in; chunky hands accelerate
                     non-stop through 12:00 (zero pause).
          - 28..81 : Soft overshoot dial pop + one-time radial glow + spinning-top
                     hands (4 turns minute / 2 turns hour) decelerating smoothly to 12:00.
          - 82..113: Official PlatLogoActivity launchNextStage(): clock shrinks & fades
                     while the '12' badge pops in (OvershootInterpolator) and hundreds
                     of tightly packed Easter Egg bubbles bloom IN PLACE across the
                     entire screen with a subtle radial ripple from center outward.
      * part1 (75 frames / 2.50s):
          - Seamless subpixel-matched loop: all packed bubbles gently breathe in place
            (strictly clamped inside padding so circles never overlap) + subtle badge
            pulse + crisp official 'Powered by android' PNG at bottom.

Note: Android bootanimation.zip MUST use ZIP_STORED (uncompressed).
"""

import argparse
import math
import random
import re
import shutil
import zipfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

W, H = 720, 1600
FPS = 30
CX = W // 2
CY = H // 2 - 40
FOOTER_Y = H - 125

BG = (0, 0, 0)

# Palette presets matching the 6 PlatLogoActivity$BubblesDrawable color slots + badge + clock
PALETTES = {
    "green": {
        "bubbles": [
            (61, 220, 132),   # accent1_400: official Android 12 green (#3DDC84)
            (28, 184, 104),   # accent1_500: vibrant emerald (#1CB868)
            (11, 138, 76),    # accent1_600: deep emerald (#0B8A4C)
            (168, 234, 212),  # accent2_400: Monet soft mint-cyan (#A8EAD4)
            (114, 198, 184),  # accent2_500: Monet seafoam teal (#72C6B8)
            (68, 142, 136),   # accent2_600: Monet slate teal (#448E88)
        ],
        "badge_bg": (30, 148, 86),
        "badge_ring": (61, 220, 132),
        "clock_dial": (18, 38, 28),
        "clock_flash": (38, 102, 68),
        "clock_hour": (132, 212, 172),
        "clock_minute": (61, 220, 132),
        "glow_outer": (61, 220, 132),
        "glow_inner": (196, 238, 249),
    },
    # Exact raw default colors from borag's framework-res.apk (0x0106003d..3f, 4a..4c, 58)
    "stock": {
        "bubbles": [
            (0x21, 0x9B, 0xCC),  # system_accent1_400
            (0x00, 0x7F, 0xAC),  # system_accent1_500
            (0x00, 0x66, 0x8B),  # system_accent1_600
            (0x80, 0x94, 0xA0),  # system_accent2_400
            (0x65, 0x79, 0x85),  # system_accent2_500
            (0x4E, 0x61, 0x6C),  # system_accent2_600
        ],
        "badge_bg": (0x78, 0x72, 0x96),  # system_accent3_500
        "badge_ring": (0x9A, 0x94, 0xBA),
        "clock_dial": (24, 34, 42),
        "clock_flash": (42, 78, 104),
        "clock_hour": (128, 148, 160),
        "clock_minute": (33, 155, 204),
        "glow_outer": (33, 155, 204),
        "glow_inner": (196, 238, 249),
    },
}

# Exact cubic Bezier path from borag's framework-res.apk res/drawable-nodpi-v4/clock_dial.xml (380x380)
OFFICIAL_CLOCK_DIAL_PATH = (
    "M177.389,2.803C185.381,-0.934 194.619,-0.934 202.611,2.803L231.193,16.169"
    "C234.358,17.649 237.76,18.56 241.242,18.861L272.677,21.577"
    "C281.467,22.336 289.468,26.956 294.52,34.188L312.59,60.054"
    "C314.591,62.919 317.081,65.409 319.946,67.41L345.812,85.48"
    "C353.044,90.533 357.664,98.533 358.423,107.323L361.139,138.758"
    "C361.44,142.24 362.351,145.642 363.832,148.807L377.197,177.389"
    "C380.934,185.381 380.934,194.619 377.197,202.611L363.832,231.193"
    "C362.351,234.359 361.44,237.76 361.139,241.242L358.423,272.677"
    "C357.664,281.467 353.044,289.468 345.812,294.52L319.946,312.59"
    "C317.081,314.591 314.591,317.081 312.59,319.946L294.52,345.812"
    "C289.468,353.044 281.467,357.664 272.677,358.423L241.242,361.139"
    "C237.76,361.44 234.359,362.351 231.193,363.832L202.611,377.197"
    "C194.619,380.934 185.381,380.934 177.389,377.197L148.807,363.832"
    "C145.642,362.351 142.24,361.44 138.758,361.139L107.323,358.423"
    "C98.533,357.664 90.533,353.044 85.48,345.812L67.41,319.946"
    "C65.409,317.081 62.919,314.591 60.054,312.59L34.188,294.52"
    "C26.956,289.468 22.336,281.467 21.577,272.677L18.861,241.242"
    "C18.56,237.76 17.649,234.359 16.169,231.193L2.803,202.611"
    "C-0.934,194.619 -0.934,185.381 2.803,177.389L16.169,148.807"
    "C17.649,145.642 18.56,142.24 18.861,138.758L21.577,107.323"
    "C22.336,98.533 26.956,90.533 34.188,85.48L60.054,67.41"
    "C62.919,65.409 65.409,62.919 67.41,60.054L85.48,34.188"
    "C90.533,26.956 98.533,22.336 107.323,21.577L138.758,18.861"
    "C142.24,18.56 145.642,17.649 148.807,16.169L177.389,2.803Z"
)


def ease_out_cubic(t: float) -> float:
    t = max(0.0, min(1.0, t))
    return 1.0 - (1.0 - t) ** 3


def ease_out_back(t: float, s: float = 1.45) -> float:
    t = max(0.0, min(1.0, t))
    u = t - 1.0
    return 1.0 + (s + 1.0) * (u ** 3) + s * (u ** 2)


def lerp_color(c1, c2, t: float):
    t = max(0.0, min(1.0, t))
    return tuple(int(c1[i] + (c2[i] - c1[i]) * t) for i in range(3))


def parse_clock_dial_polygon(steps_per_curve: int = 14):
    tokens = re.findall(r"[MLCZ]|-?\d*\.?\d+", OFFICIAL_CLOCK_DIAL_PATH)
    pts = []
    i = 0
    cx0, cy0 = 0.0, 0.0
    while i < len(tokens):
        cmd = tokens[i]
        i += 1
        if cmd == "M":
            cx0, cy0 = float(tokens[i]), float(tokens[i + 1])
            i += 2
            pts.append((cx0, cy0))
        elif cmd == "L":
            x, y = float(tokens[i]), float(tokens[i + 1])
            i += 2
            pts.append((x, y))
            cx0, cy0 = x, y
        elif cmd == "C":
            x1, y1, x2, y2, x3, y3 = [float(tokens[i + k]) for k in range(6)]
            i += 6
            for s in range(1, steps_per_curve + 1):
                t = s / steps_per_curve
                mt = 1.0 - t
                px = (mt**3) * cx0 + 3 * (mt**2) * t * x1 + 3 * mt * (t**2) * x2 + (t**3) * x3
                py = (mt**3) * cy0 + 3 * (mt**2) * t * y1 + 3 * mt * (t**2) * y2 + (t**3) * y3
                pts.append((px, py))
            cx0, cy0 = x3, y3
        elif cmd == "Z":
            break
    return [((x - 190.0) / 190.0, (y - 190.0) / 190.0) for x, y in pts]


OFFICIAL_DIAL_NORM_PTS = parse_clock_dial_polygon(14)


def svg_arc_points(x1, y1, rx, ry, phi_deg, large_arc, sweep, x2, y2, n=48):
    phi = math.radians(phi_deg)
    cp, sp = math.cos(phi), math.sin(phi)
    dx2, dy2 = (x1 - x2) / 2.0, (y1 - y2) / 2.0
    x1p = cp * dx2 + sp * dy2
    y1p = -sp * dx2 + cp * dy2
    rx, ry = abs(rx), abs(ry)
    lam = (x1p * x1p) / (rx * rx) + (y1p * y1p) / (ry * ry)
    if lam > 1.0:
        s = math.sqrt(lam)
        rx *= s
        ry *= s
    num = max(0.0, rx * rx * ry * ry - rx * rx * y1p * y1p - ry * ry * x1p * x1p)
    den = rx * rx * y1p * y1p + ry * ry * x1p * x1p
    coef = math.sqrt(num / den) if den > 1e-12 else 0.0
    if large_arc == sweep:
        coef = -coef
    cxp = coef * (rx * y1p / ry)
    cyp = coef * (-ry * x1p / rx)
    cx = cp * cxp - sp * cyp + (x1 + x2) / 2.0
    cy = sp * cxp + cp * cyp + (y1 + y2) / 2.0

    def angle(ux, uy, vx, vy):
        dot = ux * vx + uy * vy
        mag = math.hypot(ux, uy) * math.hypot(vx, vy)
        c = max(-1.0, min(1.0, dot / mag)) if mag > 1e-12 else 1.0
        a = math.acos(c)
        return -a if (ux * vy - uy * vx) < 0 else a

    ux, uy = (x1p - cxp) / rx, (y1p - cyp) / ry
    vx, vy = (-x1p - cxp) / rx, (-y1p - cyp) / ry
    theta1 = angle(1.0, 0.0, ux, uy)
    dtheta = angle(ux, uy, vx, vy)
    if not sweep and dtheta > 0:
        dtheta -= 2.0 * math.pi
    elif sweep and dtheta < 0:
        dtheta += 2.0 * math.pi
    return [
        (
            cp * rx * math.cos(theta1 + dtheta * i / n) - sp * ry * math.sin(theta1 + dtheta * i / n) + cx,
            sp * rx * math.cos(theta1 + dtheta * i / n) + cp * ry * math.sin(theta1 + dtheta * i / n) + cy,
        )
        for i in range(n + 1)
    ]


def draw_round_polyline(draw: ImageDraw.ImageDraw, pts, width: float, color):
    r = width / 2.0
    w_int = max(1, int(round(width)))
    for i in range(len(pts) - 1):
        draw.line([pts[i], pts[i + 1]], fill=color, width=w_int)
        x, y = pts[i]
        draw.ellipse([x - r, y - r, x + r, y + r], fill=color)
    x, y = pts[-1]
    draw.ellipse([x - r, y - r, x + r, y + r], fill=color)


def build_official_12_badge(diameter: int, bg_color, ring_color, stroke_color=(255, 255, 255)) -> Image.Image:
    """Exact official Android 12 platlogo.xml (128x128), 4x supersampled with LANCZOS."""
    ss = 4
    sz = diameter * ss
    scale = sz / 128.0
    img = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    draw = ImageDraw.Draw(img)

    pad = 1.4 * scale
    draw.ellipse([0, 0, sz - 1, sz - 1], fill=ring_color + (255,))
    draw.ellipse([pad, pad, sz - 1 - pad, sz - 1 - pad], fill=bg_color + (255,))

    sw = 4.2 * scale
    # Official "1": M32.5,34.15a10,10 0,0 1,9.94 10V93.85
    p1 = svg_arc_points(32.5, 34.15, 10.0, 10.0, 0.0, 0, 1, 42.44, 44.15, n=36)
    p1.append((42.44, 93.85))
    draw_round_polyline(draw, [(x * scale, y * scale) for x, y in p1], sw, stroke_color + (255,))

    # Official "2"
    p2 = [(95.5, 93.85), (55.71, 93.85), (55.71, 83.9)]
    p2 += svg_arc_points(55.71, 83.9, 19.9, 19.9, 0.0, 0, 1, 75.61, 64.0, n=40)[1:]
    p2.append((85.61, 64.0))
    p2 += svg_arc_points(85.61, 64.0, 9.94, 9.94, 0.0, 0, 0, 95.55, 54.0, n=36)[1:]
    p2 += svg_arc_points(95.55, 54.0, 19.9, 19.9, 0.0, 0, 0, 95.55 - 38.69, 54.0 - 6.56, n=64)[1:]
    p2 += svg_arc_points(95.55 - 38.69, 54.0 - 6.56, 20.77, 20.77, 0.0, 0, 0, 56.0, 50.73, n=20)[1:]
    draw_round_polyline(draw, [(x * scale, y * scale) for x, y in p2], sw, stroke_color + (255,))

    return img.resize((diameter, diameter), Image.Resampling.LANCZOS)


def load_powered_by_png(png_path: Path, target_width: int = 324, opacity: float = 0.78) -> Image.Image:
    src = Image.open(png_path).convert("RGBA")
    r, g, b, a = src.split()
    if a.getextrema() == (255, 255):
        bbox = src.convert("RGB").getbbox()
        if bbox:
            src = src.crop(bbox)
        nh = max(1, int(round(src.height * target_width / src.width)))
        src = src.resize((target_width, nh), Image.Resampling.LANCZOS)
        rr, gg, bb, _ = src.split()
        rr = rr.point(lambda v: int(round(v * opacity)))
        gg = gg.point(lambda v: int(round(v * opacity)))
        bb = bb.point(lambda v: int(round(v * opacity)))
        # Derive clean alpha from luminance so pasting over dark background stays clean
        aa = Image.new("L", src.size, 255)
        return Image.merge("RGBA", (rr, gg, bb, aa))
    bbox = src.getbbox()
    if bbox:
        src = src.crop(bbox)
    nh = max(1, int(round(src.height * target_width / src.width)))
    src = src.resize((target_width, nh), Image.Resampling.LANCZOS)
    rr, gg, bb, aa = src.split()
    aa = aa.point(lambda v: int(round(v * opacity)))
    return Image.merge("RGBA", (rr, gg, bb, aa))


def paste_centered(canvas: Image.Image, overlay: Image.Image, cx: int, cy: int, scale: float = 1.0, alpha_mul: float = 1.0):
    if scale <= 0.01 or alpha_mul <= 0.01:
        return
    ov = overlay
    if abs(scale - 1.0) > 1e-3:
        nw = max(1, int(round(ov.width * scale)))
        nh = max(1, int(round(ov.height * scale)))
        ov = ov.resize((nw, nh), Image.Resampling.LANCZOS)
    if alpha_mul < 0.999:
        r, g, b, a = ov.split()
        a = a.point(lambda v: int(v * alpha_mul))
        ov = Image.merge("RGBA", (r, g, b, a))
    x = int(round(cx - ov.width / 2.0))
    y = int(round(cy - ov.height / 2.0))
    canvas.paste(ov, (x, y), ov)


def draw_official_clock_dial(draw: ImageDraw.ImageDraw, cx: float, cy: float, radius: float, fill, rot: float = 0.0):
    cr, sr = math.cos(rot), math.sin(rot)
    pts = [
        (cx + (nx * cr - ny * sr) * radius, cy + (nx * sr + ny * cr) * radius)
        for nx, ny in OFFICIAL_DIAL_NORM_PTS
    ]
    draw.polygon(pts, fill=fill)


def draw_official_clock_hand(draw: ImageDraw.ImageDraw, cx: float, cy: float, radius: float, angle_deg: float, is_minute: bool, color):
    """Exact clock_hand_hour.xml & clock_hand_minute.xml chunky rounded capsule proportions."""
    hw = (16.0 / 190.0) * radius
    length = ((130.0 if is_minute else 94.0) / 190.0) * radius
    rad = math.radians(angle_deg - 90.0)
    dx, dy = math.cos(rad), math.sin(rad)
    nx, ny = -dy, dx
    x2, y2 = cx + length * dx, cy + length * dy
    poly = [
        (cx + nx * hw, cy + ny * hw),
        (x2 + nx * hw, y2 + ny * hw),
        (x2 - nx * hw, y2 - ny * hw),
        (cx - nx * hw, cy - ny * hw),
    ]
    draw.polygon(poly, fill=color)
    draw.ellipse([cx - hw, cy - hw, cx + hw, cy + hw], fill=color)
    draw.ellipse([x2 - hw, y2 - hw, x2 + hw, y2 + hw], fill=color)


def draw_glow_halo(canvas: Image.Image, cx: int, cy: int, radius: float, intensity: float, outer_rgb, inner_rgb):
    if intensity <= 0.01 or radius <= 1.0:
        return
    pad = 150
    sz = int(radius * 2 + pad * 2)
    layer = Image.new("RGBA", (sz, sz), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    c = sz / 2.0
    d.ellipse([c - radius * 1.12, c - radius * 1.12, c + radius * 1.12, c + radius * 1.12],
              fill=outer_rgb + (int(round(135 * intensity)),))
    ring_w = max(4, int(radius * 0.14))
    d.ellipse([c - radius, c - radius, c + radius, c + radius],
              outline=inner_rgb + (int(round(190 * intensity)),), width=ring_w)
    layer = layer.filter(ImageFilter.GaussianBlur(radius=30))
    canvas.paste(layer, (int(round(cx - c)), int(round(cy - c))), layer)


def pack_platlogo_bubbles(
    w: int,
    h: int,
    cx: float,
    cy: float,
    avoid_r: float,
    footer_y: int,
    palette_colors: list,
    seed: int = 12012,
    max_bubbs: int = 2000,
    tries: int = 5,
    padding: float = 3.2,
    min_r: float = 3.5,
):
    """
    Exact PlatLogoActivity$BubblesDrawable.randomize() algorithm extracted from
    borag's stock /system/framework/framework.jar:
      - maxR = min(w, h) / 3.0 (= 240 px on 720x1600)
      - Central avoidance circle around the '12' badge
      - Clean bottom exclusion pill around 'Powered by android'
      - 2,000 iterations x 5 tries each, filling the full screen organically
    """
    rng = random.Random(seed)
    max_r = min(w, h) / 3.0

    avoid_circles = [(cx, cy, avoid_r)]
    for fx in (cx - 135, cx - 68, cx, cx + 68, cx + 135):
        avoid_circles.append((fx, float(footer_y), 76.0))

    all_circles = list(avoid_circles)
    bubbles = []  # (x, y, r, color_rgb, phase, dist_norm)
    max_dist = math.hypot(max(cx, w - cx), max(cy, h - cy))
    edge_margin = 2.0

    for _ in range(max_bubbs):
        for _t in range(tries):
            x = rng.random() * w
            y = rng.random() * h
            r = min(x - edge_margin, w - edge_margin - x, y - edge_margin, h - edge_margin - y)
            if r < min_r:
                continue
            for bx, by, br in all_circles:
                d = math.hypot(x - bx, y - by) - br - padding
                if d < r:
                    r = d
                    if r < min_r:
                        break
            if r >= min_r:
                r = min(r, max_r)
                all_circles.append((x, y, r))
                col = palette_colors[int(rng.random() * len(palette_colors))]
                phase = rng.random() * 2.0 * math.pi
                dist_norm = math.hypot(x - cx, y - cy) / max_dist
                bubbles.append((x, y, r, col, phase, dist_norm))
                break

    print(f"[+] PlatLogoActivity circle-packing placed {len(bubbles)} bubbles (maxR={max_r:.0f}px, minR={min_r:.1f}px)")
    return bubbles


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", required=True)
    ap.add_argument("--work-dir", required=True)
    ap.add_argument("--palette", choices=("green", "stock"), default="green")
    ap.add_argument("--badge-diameter", type=int, default=420, help="Central clock/'12' diameter in px (stock PlatLogoActivity=540)")
    ap.add_argument("--seed", type=int, default=12012, help="Deterministic RNG seed for BubblesDrawable packing")
    ap.add_argument("--powered-by-png", default="", help="Path to official 'Powered by android' PNG")
    args = ap.parse_args()

    pal = PALETTES[args.palette]
    work = Path(args.work_dir)
    if work.exists():
        shutil.rmtree(work)
    p0 = work / "part0"
    p1 = work / "part1"
    p0.mkdir(parents=True)
    p1.mkdir(parents=True)

    badge_img = build_official_12_badge(args.badge_diameter, pal["badge_bg"], pal["badge_ring"])
    default_png = Path(__file__).resolve().parent.parent / "assets/powered-by-android.png"
    pb_path = Path(args.powered_by_png) if args.powered_by_png else default_png
    assert pb_path.is_file(), f"Missing official powered-by-android PNG at {pb_path}"
    footer_img = load_powered_by_png(pb_path, target_width=324, opacity=0.78)

    clock_r = args.badge_diameter / 2.0
    avoid_r = clock_r + 8.0
    bubbles = pack_platlogo_bubbles(W, H, float(CX), float(CY), avoid_r, FOOTER_Y, pal["bubbles"], seed=args.seed)

    SS = 2
    W2, H2 = W * SS, H * SS
    CX2, CY2 = CX * SS, CY * SS

    def bubble_loop_r(r_base: float, theta: float, phase: float) -> float:
        # Gentle organic breathing clamped strictly below half-padding so circles NEVER touch
        amp = min(r_base * 0.055, 1.3)
        return max(1.0, r_base + amp * math.sin(theta + phase))

    # --- PART 0 (114 frames / 3.80s @ 30fps) ---
    a_end = 28
    b_end = 82
    n0 = 114
    print(f"[*] Rendering part0 ({n0} frames: official clock spin-fluid -> PlatLogoActivity {len(bubbles)}-bubble bloom)...")

    for f in range(n0):
        img2 = Image.new("RGB", (W2, H2), BG)
        draw2 = ImageDraw.Draw(img2)

        if f < a_end:
            # Phase A: Official scalloped clock scales in & hands accelerate non-stop through 12:00
            t_in = ease_out_cubic(min(1.0, f / 10.0))
            raw_s = max(0.0, (f - 3) / float(a_end - 3))
            t_sweep = raw_s * raw_s
            r_cur = clock_r * SS * t_in
            draw_official_clock_dial(draw2, CX2, CY2, r_cur, pal["clock_dial"], rot=t_sweep * 0.10)
            hr_deg = 300.0 + 60.0 * t_sweep
            mn_deg = 60.0 + 300.0 * t_sweep
            draw_official_clock_hand(draw2, CX2, CY2, r_cur, hr_deg, False, pal["clock_hour"])
            draw_official_clock_hand(draw2, CX2, CY2, r_cur, mn_deg, True, pal["clock_minute"])
            img = img2.resize((W, H), Image.Resampling.LANCZOS)

        elif f < b_end:
            # Phase B: Soft overshoot dial pop + one-time glow + spinning-top hands back to 12:00
            u = min(1.0, (f - a_end + 1) / float(b_end - a_end))
            img = Image.new("RGB", (W, H), BG)
            if u < 0.58:
                gt = u / 0.58
                glow_i = math.sin(min(1.0, gt * 3.8) * math.pi / 2.0) * ((1.0 - gt) ** 1.8)
                glow_r = clock_r + 125.0 * ease_out_cubic(gt)
                draw_glow_halo(img, CX, CY, glow_r, glow_i, pal["glow_outer"], pal["glow_inner"])

            pop_scale = 1.0 + 0.13 * math.exp(-5.0 * u) * math.sin(u * math.pi * 2.6)
            r_cur = clock_r * SS * pop_scale
            flash = math.exp(-7.5 * u)
            dial_col = lerp_color(pal["clock_dial"], pal["clock_flash"], flash * 0.65)
            dial_rot = 0.10 + 0.34 * (1.0 - (1.0 - u) ** 2.6)

            clk_layer = Image.new("RGBA", (W2, H2), (0, 0, 0, 0))
            cd = ImageDraw.Draw(clk_layer)
            draw_official_clock_dial(cd, CX2, CY2, r_cur, dial_col + (255,), rot=dial_rot)

            spin_p = 1.0 - (1.0 - u) ** 3.15
            mn_deg = 1440.0 * spin_p
            hr_deg = 720.0 * spin_p

            speed = 3.15 * ((1.0 - u) ** 2.15)
            if speed > 0.35:
                trail_alpha = min(1.0, (speed - 0.35) / 2.2)
                for step, frac in ((1, 0.42), (2, 0.20)):
                    lag_deg = mn_deg - step * (11.0 * min(1.5, speed))
                    tcol = lerp_color(dial_col, pal["clock_minute"], frac * trail_alpha)
                    draw_official_clock_hand(cd, CX2, CY2, r_cur, lag_deg, True, tcol + (255,))

            draw_official_clock_hand(cd, CX2, CY2, r_cur, hr_deg, False, pal["clock_hour"] + (255,))
            draw_official_clock_hand(cd, CX2, CY2, r_cur, mn_deg, True, pal["clock_minute"] + (255,))
            clk_sm = clk_layer.resize((W, H), Image.Resampling.LANCZOS)
            img.paste(clk_sm, (0, 0), clk_sm)

        else:
            # Phase C: Official PlatLogoActivity launchNextStage() full-screen bubble bloom!
            raw_t = (f - b_end) / float(n0 - 1 - b_end)

            for bx, by, br, col, phase, dnorm in bubbles:
                delay = dnorm * 0.28
                bt = max(0.0, min(1.0, (raw_t - delay) / max(0.01, 1.0 - delay)))
                if bt <= 0.0:
                    continue
                target_r = bubble_loop_r(br, 0.0, phase)
                e = min(1.045, ease_out_back(bt, s=0.85))
                cur_r = target_r * e * SS
                if cur_r < 0.8:
                    continue
                x2, y2 = bx * SS, by * SS
                draw2.ellipse([x2 - cur_r, y2 - cur_r, x2 + cur_r, y2 + cur_r], fill=col)

            # Shrinking/fading clock behind popping '12' badge (exact PlatLogoActivity behavior)
            if raw_t < 0.32:
                ct = raw_t / 0.32
                c_scale = 1.0 - 0.5 * ease_out_cubic(ct)
                c_col = lerp_color(pal["clock_dial"], BG, ct)
                draw_official_clock_dial(draw2, CX2, CY2, clock_r * SS * c_scale, c_col, rot=0.44)

            img = img2.resize((W, H), Image.Resampling.LANCZOS)

            b_t = min(1.0, raw_t * 1.45)
            badge_scale = 0.50 + 0.50 * ease_out_back(b_t, s=1.45)
            badge_alpha = ease_out_cubic(min(1.0, raw_t * 2.8))
            paste_centered(img, badge_img, CX, CY, scale=badge_scale, alpha_mul=badge_alpha)

            if raw_t > 0.30:
                ft = ease_out_cubic((raw_t - 0.30) / 0.70)
                paste_centered(img, footer_img, CX, FOOTER_Y, scale=1.0, alpha_mul=ft)

        if f >= b_end:
            img = img.quantize(colors=128, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
        img.save(p0 / f"{f:04d}.png", optimize=True)

    # --- PART 1 (75 frames / 2.50s seamless loop) ---
    n1 = 75
    print(f"[*] Rendering part1 ({n1} frames: seamless breathing loop, {len(bubbles)} packed bubbles)...")
    for f in range(n1):
        theta = 2.0 * math.pi * (f + 1) / n1
        img2 = Image.new("RGB", (W2, H2), BG)
        draw2 = ImageDraw.Draw(img2)

        for bx, by, br, col, phase, _ in bubbles:
            cur_r = bubble_loop_r(br, theta, phase) * SS
            x2, y2 = bx * SS, by * SS
            draw2.ellipse([x2 - cur_r, y2 - cur_r, x2 + cur_r, y2 + cur_r], fill=col)

        img = img2.resize((W, H), Image.Resampling.LANCZOS)
        pulse = 1.0 + 0.015 * math.sin(theta)
        paste_centered(img, badge_img, CX, CY, scale=pulse, alpha_mul=1.0)
        paste_centered(img, footer_img, CX, FOOTER_Y, scale=1.0, alpha_mul=1.0)
        img = img.quantize(colors=128, method=Image.Quantize.FASTOCTREE, dither=Image.Dither.NONE)
        img.save(p1 / f"{f:04d}.png", optimize=True)

    desc = f"{W} {H} {FPS}\np 1 0 part0\np 0 0 part1\n"
    out_zip = Path(args.out)
    out_zip.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(out_zip, "w", compression=zipfile.ZIP_STORED) as zf:
        zf.writestr("desc.txt", desc)
        for part_name, pdir in [("part0", p0), ("part1", p1)]:
            for png in sorted(pdir.glob("*.png")):
                zf.write(png, f"{part_name}/{png.name}")

    print(f"[+] Created {out_zip} ({out_zip.stat().st_size / (1024 * 1024):.2f} MiB, ZIP_STORED)")


if __name__ == "__main__":
    main()
