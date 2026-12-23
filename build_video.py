#!/usr/bin/env python3
"""Studio motion-graphics compositor for 'AI Sochta Hai ya Predict Karta Hai?'.

Combines:
  - Google Drive 4K (pre-scaled 1080x1920@30) motion backgrounds with tinted scrim
  - Google Drive Viral Characters (trimmed RGBA cutouts with glow & smooth motion)
  - Google Drive Flare & Film Burn transitions at act cuts
  - Custom animated vector GFX cards, live neural network, probability bars & gauges
  - Master audio mix (-14 LUFS voice + 26 Drive SFX + ducked ambient pad)
  - Proofread Whisper-aligned word-highlight ASS captions (captions/Ai_clean.ass)

Usage:
    python3 project_ai/build_video.py --preview   # Fast 19-scene contact sheet PNG
    python3 project_ai/build_video.py             # Full 1080x1920 30fps master render
"""

from __future__ import annotations

import argparse
import math
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont


ROOT = Path("/data/data/com.termux/files/home/storage/shared/EDITING")
BUILD = ROOT / "project_ai" / "build"
BG_DIR = BUILD / "bg"
GFX_DIR = BUILD / "gfx"
CHAR_DIR = BUILD / "chars"
MASTER_AUDIO = BUILD / "master_mix.m4a"
ASS_FILE = ROOT / "captions" / "Ai_clean.ass"
OUT_FINAL = ROOT / "out" / "AI_Explainer_Short.mp4"
PREVIEW_OUT = Path("/data/data/com.termux/files/home/.gemini/antigravity-cli/brain/819b3567-20de-44ba-9a18-482484528cdc/scratch/scenes_preview.png")

W, H, FPS = 1080, 1920, 30
TOTAL_DUR = 131.22

# Cohesive palette: Dark Monochrome Editorial Tech Documentary
COL_BG = (11, 14, 20)
COL_INK = (245, 242, 235)
COL_MUTED = (165, 178, 194)
COL_CYAN = (56, 189, 248)
COL_AMBER = (245, 183, 49)
COL_RED = (239, 68, 68)
COL_GREEN = (34, 197, 94)
COL_CARD = (13, 18, 28, 224)
COL_CARD_SOFT = (18, 25, 38, 198)
COL_BORDER = (56, 189, 248, 95)

FONT_BOLD = "/system/fonts/SourceSansPro-Bold.ttf"
FONT_SEMI = "/system/fonts/SourceSansPro-SemiBold.ttf"
FONT_REG = "/system/fonts/SourceSansPro-Regular.ttf"

_FONT_CACHE: dict[tuple[str, int], ImageFont.FreeTypeFont] = {}
_CHAR_CACHE: dict[str, Image.Image] = {}
_GLOW_CACHE: dict[tuple[str, tuple[int, int, int], int], Image.Image] = {}


def get_font(size: int, weight: str = "bold") -> ImageFont.FreeTypeFont:
    path = FONT_BOLD if weight == "bold" else (FONT_SEMI if weight == "semi" else FONT_REG)
    key = (path, size)
    if key not in _FONT_CACHE:
        _FONT_CACHE[key] = ImageFont.truetype(path, size=size)
    return _FONT_CACHE[key]


def ease_out_cubic(x: float) -> float:
    x = max(0.0, min(1.0, x))
    return 1.0 - (1.0 - x) ** 3


def ease_out_back(x: float) -> float:
    x = max(0.0, min(1.0, x))
    c1 = 1.70158
    c3 = c1 + 1.0
    return 1.0 + c3 * ((x - 1.0) ** 3) + c1 * ((x - 1.0) ** 2)


def clamp01(x: float) -> float:
    return max(0.0, min(1.0, x))


def load_char(name: str, target_h: int | None = None, target_w: int | None = None) -> Image.Image:
    raw = _CHAR_CACHE.get(name)
    if raw is None:
        raw = Image.open(CHAR_DIR / f"{name}.png").convert("RGBA")
        _CHAR_CACHE[name] = raw
    if target_h is None and target_w is None:
        return raw
    rw, rh = raw.size
    if target_h is not None and target_w is not None:
        scale = min(target_w / rw, target_h / rh)
    elif target_h is not None:
        scale = target_h / rh
    else:
        assert target_w is not None
        scale = target_w / rw
    nw, nh = max(1, round(rw * scale)), max(1, round(rh * scale))
    return raw.resize((nw, nh), Image.Resampling.LANCZOS)


def make_char_with_glow(name: str, color: tuple[int, int, int], max_w: int, max_h: int) -> Image.Image:
    key = (name, color, max_h * 10000 + max_w)
    if key in _GLOW_CACHE:
        return _GLOW_CACHE[key]
    ch = load_char(name, target_h=max_h, target_w=max_w)
    pad = 44
    cw, ch_h = ch.size
    canvas = Image.new("RGBA", (cw + pad * 2, ch_h + pad * 2), (0, 0, 0, 0))
    alpha = ch.split()[3]
    glow_layer = Image.new("RGBA", (cw + pad * 2, ch_h + pad * 2), (0, 0, 0, 0))
    solid = Image.new("RGBA", ch.size, (*color, 130))
    glow_layer.paste(solid, (pad, pad), alpha)
    glow_layer = glow_layer.filter(ImageFilter.GaussianBlur(radius=22))
    canvas.alpha_composite(glow_layer)
    canvas.alpha_composite(ch, (pad, pad))
    _GLOW_CACHE[key] = canvas
    return canvas


def paste_alpha(dst: Image.Image, src: Image.Image, cx: int, cy: int, opacity: float = 1.0, scale: float = 1.0) -> None:
    opacity = clamp01(opacity)
    if opacity <= 0.01:
        return
    img = src
    if abs(scale - 1.0) > 0.005:
        nw = max(1, int(round(src.width * scale)))
        nh = max(1, int(round(src.height * scale)))
        img = src.resize((nw, nh), Image.Resampling.BILINEAR)
    if opacity < 0.99:
        r, g, b, a = img.split()
        a = a.point(lambda p: int(p * opacity))
        img = Image.merge("RGBA", (r, g, b, a))
    dst.alpha_composite(img, (int(cx - img.width / 2), int(cy - img.height / 2)))


def draw_centered_text(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    text: str,
    font: ImageFont.FreeTypeFont,
    fill: tuple[int, ...],
    shadow: bool = True,
) -> None:
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    x = cx - tw / 2 - bbox[0]
    y = cy - th / 2 - bbox[1]
    if shadow:
        draw.text((x + 3, y + 4), text, font=font, fill=(0, 0, 0, 170))
    draw.text((x, y), text, font=font, fill=fill)


def draw_card(
    draw: ImageDraw.ImageDraw,
    box: tuple[int, int, int, int],
    radius: int = 28,
    fill: tuple[int, int, int, int] = COL_CARD,
    outline: tuple[int, int, int, int] | None = COL_BORDER,
    width: int = 3,
) -> None:
    x0, y0, x1, y1 = box
    draw.rounded_rectangle((x0 + 6, y0 + 10, x1 + 6, y1 + 10), radius=radius, fill=(0, 0, 0, 115))
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def draw_pill(
    draw: ImageDraw.ImageDraw,
    cx: float,
    cy: float,
    text: str,
    font: ImageFont.FreeTypeFont,
    bg: tuple[int, int, int, int],
    fg: tuple[int, int, int, int],
    border: tuple[int, int, int, int] | None = None,
    pad_x: int = 30,
    pad_y: int = 14,
) -> tuple[int, int, int, int]:
    bbox = draw.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    box = (int(cx - tw / 2 - pad_x), int(cy - th / 2 - pad_y), int(cx + tw / 2 + pad_x), int(cy + th / 2 + pad_y))
    draw.rounded_rectangle(box, radius=(box[3] - box[1]) // 2, fill=bg, outline=border, width=2 if border else 0)
    draw_centered_text(draw, cx, cy, text, font, fg, shadow=False)
    return box


def draw_cross(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, color: tuple[int, int, int, int], w: int = 7) -> None:
    draw.line((cx - r, cy - r, cx + r, cy + r), fill=color, width=w)
    draw.line((cx - r, cy + r, cx + r, cy - r), fill=color, width=w)


def draw_check(draw: ImageDraw.ImageDraw, cx: float, cy: float, r: float, color: tuple[int, int, int, int], w: int = 7) -> None:
    draw.line((cx - r * 0.85, cy + r * 0.05, cx - r * 0.2, cy + r * 0.72), fill=color, width=w)
    draw.line((cx - r * 0.2, cy + r * 0.72, cx + r * 0.9, cy - r * 0.65), fill=color, width=w)


@dataclass
class Scene:
    idx: int
    start: float
    end: float
    bg: str
    tint: tuple[int, int, int]
    bg_dim: float
    transition: str | None = None  # "flare_1" or "film_burn_14"


SCENES: list[Scene] = [
    Scene(1,  0.00,   6.12, "black_topo",  (10, 18, 28), 0.34),
    Scene(2,  6.12,   8.82, "black_topo",  (12, 18, 28), 0.32),
    Scene(3,  8.82,  11.50, "grid_motion", (10, 22, 34), 0.30, transition="flare_1"),
    Scene(4, 11.50,  15.55, "grid_motion", (10, 24, 38), 0.32),
    Scene(5, 15.55,  21.72, "grid_motion", (8,  20, 32), 0.26),
    Scene(6, 21.72,  28.58, "grey_topo",   (12, 18, 28), 0.24),
    Scene(7, 28.58,  36.30, "black_topo",  (12, 20, 30), 0.30),
    Scene(8, 36.30,  45.10, "grid_motion", (10, 22, 34), 0.28),
    Scene(9, 45.10,  52.90, "black_topo",  (14, 16, 26), 0.32),
    Scene(10, 52.90, 64.95, "grey_topo",   (12, 18, 28), 0.22, transition="flare_1"),
    Scene(11, 64.95, 73.60, "grid_motion", (8,  22, 36), 0.28),
    Scene(12, 73.60, 83.10, "neon_light",  (10, 18, 32), 0.28),
    Scene(13, 83.10, 91.08, "black_topo",  (24, 12, 14), 0.30, transition="film_burn_14"),
    Scene(14, 91.08, 101.50, "black_topo", (8,  24, 18), 0.30),
    Scene(15, 101.50, 107.80, "grid_motion", (10, 22, 34), 0.28),
    Scene(16, 107.80, 114.60, "neon_light",  (10, 20, 34), 0.28),
    Scene(17, 114.60, 119.50, "grey_topo",   (10, 22, 22), 0.22),
    Scene(18, 119.50, 126.55, "black_topo",  (14, 18, 26), 0.32, transition="flare_1"),
    Scene(19, 126.55, TOTAL_DUR, "black_topo", (10, 14, 22), 0.24),
]

# Precomputed neural network topology for Scene 5
_NN_LAYERS = [
    [(210, 480), (210, 620), (210, 760), (210, 900)],
    [(540, 420), (540, 560), (540, 700), (540, 840), (540, 980)],
    [(870, 530), (870, 700), (870, 870)],
]


def draw_scene_overlay(scene: Scene, lt: float, gt: float) -> Image.Image:
    """Render transparent RGBA foreground overlay (characters + kinetic GFX) at 1080x1920."""
    dur = scene.end - scene.start
    ov = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(ov, "RGBA")
    cx = W // 2

    # Persistent minimal header tag + progress bar (subtle editorial anchor)
    draw_pill(
        d, cx, 108, "EXPLAINER  ·  AI",
        get_font(26, "semi"), (12, 16, 24, 180), (*COL_MUTED, 225),
        border=(245, 242, 235, 50), pad_x=24, pad_y=10,
    )
    # Thin top progress bar
    prog = clamp01(gt / TOTAL_DUR)
    d.rectangle((0, 0, W, 8), fill=(255, 255, 255, 35))
    bar_w = int(W * prog)
    if bar_w > 0:
        d.rectangle((0, 0, bar_w, 8), fill=(*COL_CYAN, 255))
        if bar_w > 18:
            d.rectangle((bar_w - 18, 0, bar_w, 8), fill=(*COL_AMBER, 255))

    # Global smooth entrance / micro-exit
    enter = ease_out_cubic(lt / 0.42)
    float_y = math.sin(gt * 1.9) * 8.0

    # --- Scene-specific choreography ---
    i = scene.idx

    if i == 1:
        # Hook: "Kya aapko lagta hai AI ek robot hai?"
        ch = make_char_with_glow("contemplative", COL_CYAN, 520, 680)
        paste_alpha(ov, ch, cx, int(845 + (1 - enter) * 90 + float_y), opacity=enter, scale=0.95 + 0.05 * enter)

        pop = ease_out_back(lt / 0.5)
        draw_card(d, (110, 210, 970, 410), radius=34, fill=COL_CARD, outline=(*COL_AMBER, 185), width=4)
        draw_centered_text(d, cx, 272, "AI = ROBOT ?", get_font(86, "bold"), (*COL_AMBER, 255))
        sub_a = int(255 * clamp01((lt - 0.35) / 0.4))
        draw_centered_text(d, cx, 358, "YA KUCH AUR HI HAI?", get_font(36, "semi"), (*COL_INK, sub_a))

        if lt > 2.2:
            pa = ease_out_back((lt - 2.2) / 0.35)
            draw_pill(d, 825, 488 + float_y * 0.6, "?", get_font(66, "bold"), (*COL_RED, int(235 * clamp01(pa))), (*COL_INK, 255), pad_x=28, pad_y=8)

    elif i == 2:
        # "Jo sochta hai jaise insaan sochta hai?"
        ch = make_char_with_glow("audience_1", COL_CYAN, 880, 420)
        paste_alpha(ov, ch, cx, int(940 + (1 - enter) * 60 + float_y * 0.6), opacity=enter)

        # Pulsing thought ring behind headline
        pulse_r = 165 + 14 * math.sin(lt * 5.0)
        d.ellipse((cx - pulse_r, 430 - pulse_r, cx + pulse_r, 430 + pulse_r), outline=(*COL_CYAN, 110), width=4)
        d.ellipse((cx - pulse_r - 36, 430 - pulse_r - 36, cx + pulse_r + 36, 430 + pulse_r + 36), outline=(*COL_AMBER, 65), width=2)
        draw_centered_text(d, cx, 395, "INSAN JAISA", get_font(72, "bold"), (*COL_INK, 255))
        draw_centered_text(d, cx, 475, "SOCHTA HAI?", get_font(72, "bold"), (*COL_AMBER, 255))

    elif i == 3:
        # "Chaliye aaj is confusion ko clear karte hain"
        ch = make_char_with_glow("breaking_chains", COL_AMBER, 540, 700)
        paste_alpha(ov, ch, cx, int(810 + (1 - enter) * 80 + float_y), opacity=enter, scale=0.92 + 0.08 * enter)
        draw_card(d, (130, 215, 950, 385), radius=30, fill=COL_CARD, outline=(*COL_AMBER, 220), width=4)
        draw_centered_text(d, cx, 275, "CONFUSION", get_font(56, "semi"), (*COL_MUTED, 230))
        line_p = ease_out_cubic((lt - 0.35) / 0.35)
        d.line((250, 275, int(250 + 580 * line_p), 275), fill=(*COL_RED, 255), width=8)
        ca = int(255 * clamp01((lt - 0.55) / 0.35))
        draw_centered_text(d, cx, 340, "CLEAR KARTE HAIN", get_font(52, "bold"), (*COL_GREEN, ca))

    elif i == 4:
        # "AI actually kya hai? Artificial Intelligence"
        ai_s = 0.78 + 0.22 * ease_out_back(lt / 0.55)
        glow_r = 250 + 18 * math.sin(lt * 3.0)
        d.ellipse((cx - glow_r, 560 - glow_r, cx + glow_r, 560 + glow_r), fill=(*COL_CYAN, 26), outline=(*COL_CYAN, 110), width=3)
        draw_centered_text(d, cx, 550, "A.I.", get_font(int(210 * ai_s), "bold"), (*COL_INK, 255))

        a2 = ease_out_cubic((lt - 1.1) / 0.5)
        if a2 > 0.01:
            draw_card(d, (95, 760, 985, 960), radius=30, fill=COL_CARD, outline=(*COL_CYAN, int(200 * a2)), width=4)
            draw_centered_text(d, cx, 828, "ARTIFICIAL", get_font(64, "bold"), (*COL_CYAN, int(255 * a2)))
            draw_centered_text(d, cx, 902, "INTELLIGENCE", get_font(64, "bold"), (*COL_AMBER, int(255 * a2)))
            # Draw-on underline
            uw = int(680 * a2)
            d.line((cx - uw // 2, 945, cx + uw // 2, 945), fill=(*COL_AMBER, 220), width=5)

    elif i == 5:
        # "Pattern recognition system — yeh sochta nahi, predict karta hai"
        draw_centered_text(d, cx, 248, "PATTERN RECOGNITION", get_font(60, "bold"), (*COL_CYAN, 255))
        draw_centered_text(d, cx, 312, "SYSTEM", get_font(48, "semi"), (*COL_MUTED, 235))

        # Live animated Neural Network edges & travelling signal pulses
        edge_idx = 0
        for l_idx in range(len(_NN_LAYERS) - 1):
            for (x1, y1) in _NN_LAYERS[l_idx]:
                for (x2, y2) in _NN_LAYERS[l_idx + 1]:
                    d.line((x1, y1, x2, y2), fill=(56, 189, 248, 62), width=3)
                    t_pulse = (lt * 0.85 + edge_idx * 0.17 + l_idx * 0.35) % 1.0
                    px = x1 + (x2 - x1) * t_pulse
                    py = y1 + (y2 - y1) * t_pulse
                    col_p = COL_AMBER if (edge_idx % 3 == 0) else COL_CYAN
                    d.ellipse((px - 7, py - 7, px + 7, py + 7), fill=(*col_p, 235))
                    edge_idx += 1

        for l_idx, layer in enumerate(_NN_LAYERS):
            for n_idx, (nx, ny) in enumerate(layer):
                r = 26 + 4 * math.sin(lt * 4.5 + l_idx + n_idx)
                col_n = COL_AMBER if l_idx == 2 else COL_CYAN
                d.ellipse((nx - r - 8, ny - r - 8, nx + r + 8, ny + r + 8), fill=(*col_n, 45))
                d.ellipse((nx - r, ny - r, nx + r, ny + r), fill=(12, 18, 30, 255), outline=(*col_n, 245), width=4)

        if lt > 3.2:
            pa = ease_out_cubic((lt - 3.2) / 0.4)
            draw_pill(d, 300, 1085, "    SOCHTA NAHI", get_font(34, "bold"), (60, 18, 22, int(230 * pa)), (*COL_RED, int(255 * pa)), border=(*COL_RED, 180))
            draw_cross(d, 165, 1085, 11, (*COL_RED, int(255 * pa)), w=5)
            draw_pill(d, 770, 1085, "    PREDICT KARTA HAI", get_font(34, "bold"), (16, 46, 30, int(230 * pa)), (*COL_GREEN, int(255 * pa)), border=(*COL_GREEN, 180))
            draw_check(d, 608, 1085, 12, (*COL_GREEN, int(255 * pa)), w=5)

    elif i == 6:
        # "Jaise aapka phone keyboard agla word suggest karta hai"
        ch = make_char_with_glow("cellphone", COL_CYAN, 820, 310)
        paste_alpha(ov, ch, cx, int(415 + (1 - enter) * -50 + float_y * 0.7), opacity=enter)

        # Animated Phone Keyboard Autocomplete UI Card
        draw_card(d, (88, 595, 992, 1045), radius=34, fill=COL_CARD, outline=(*COL_CYAN, 175), width=3)
        draw_centered_text(d, cx, 662, "PHONE KEYBOARD EXAMPLE", get_font(34, "semi"), (*COL_MUTED, 230))

        # Typing box
        draw_card(d, (132, 710, 948, 825), radius=20, fill=(24, 32, 48, 240), outline=(*COL_INK, 75), width=2)
        phrase = "Aaj mausam bohot "
        n_chars = min(len(phrase), max(0, int((lt - 0.3) * 14)))
        cursor = "|" if int(lt * 3) % 2 == 0 else ""
        shown = phrase[:n_chars] + cursor
        draw_centered_text(d, cx, 768, shown, get_font(48, "bold"), (*COL_INK, 255), shadow=False)

        # Suggestion pills lighting up
        sugs = ["achha", "garm", "suhana"]
        active_idx = int(max(0, lt - 1.7) * 1.1) % 3
        for s_i, word in enumerate(sugs):
            sx = 270 + s_i * 270
            is_act = (s_i == active_idx and lt > 1.7)
            bg = (*COL_AMBER, 245) if is_act else (32, 42, 60, 230)
            fg = (12, 15, 22, 255) if is_act else (*COL_INK, 235)
            bdr = (*COL_AMBER, 255) if is_act else (*COL_CYAN, 80)
            draw_pill(d, sx, 922, word, get_font(38, "bold"), bg, fg, border=bdr, pad_x=38, pad_y=18)

        draw_centered_text(d, cx, 1005, "Next word prediction — just bigger!", get_font(28, "semi"), (*COL_CYAN, 225))

    elif i == 7:
        # "Train kiya jaata hai — laakhon examples: text, images, code"
        ch = make_char_with_glow("books_light", COL_AMBER, 440, 740)
        paste_alpha(ov, ch, cx, int(740 + (1 - enter) * 80 + float_y), opacity=enter)

        draw_centered_text(d, cx, 235, "TRAINING DATA", get_font(68, "bold"), (*COL_INK, 255))
        draw_centered_text(d, cx, 305, "Laakhon • Karodon Examples", get_font(36, "semi"), (*COL_AMBER, 240))

        # 3 staggered data pills positioned cleanly flanking the glowing gap
        items = [
            (2.8, 255, 580, "TEXT", COL_CYAN),
            (4.2, 825, 580, "IMAGES", COL_AMBER),
            (5.4, 540, 440, "CODE", COL_GREEN),
        ]
        for t_in, px, py, lbl, col in items:
            a = ease_out_back((lt - t_in) / 0.4) if lt > t_in else 0.0
            if a > 0.02:
                draw_pill(d, px, py + (1 - clamp01(a)) * 30, lbl, get_font(44, "bold"), (14, 20, 32, 235), (*col, 255), border=(*col, 220), pad_x=38, pad_y=18)

    elif i == 8:
        # "Pattern seekhta hai: is tarah ke sawaal -> is tarah ka jawaab = LEARNING"
        draw_centered_text(d, cx, 255, "DATA SE PATTERN", get_font(64, "bold"), (*COL_INK, 255))
        draw_centered_text(d, cx, 325, "AI = LEARNING", get_font(48, "bold"), (*COL_CYAN, 255))

        # Flow boxes
        draw_card(d, (110, 430, 970, 565), radius=26, fill=COL_CARD, outline=(*COL_CYAN, 175), width=3)
        draw_centered_text(d, cx, 498, "SAWAAL (INPUT PATTERN)", get_font(40, "bold"), (*COL_CYAN, 255))

        # Animated downward connector dots
        for k in range(4):
            py = 590 + ((lt * 130 + k * 38) % 135)
            d.ellipse((cx - 8, py - 8, cx + 8, py + 8), fill=(*COL_AMBER, 240))
        draw_pill(d, cx, 660, "PATTERN MATCHING", get_font(30, "bold"), (20, 28, 42, 240), (*COL_AMBER, 255), border=(*COL_AMBER, 190))

        for k in range(4):
            py = 735 + ((lt * 130 + k * 38) % 115)
            d.ellipse((cx - 8, py - 8, cx + 8, py + 8), fill=(*COL_CYAN, 240))

        a_j = ease_out_cubic((lt - 1.4) / 0.5)
        draw_card(d, (110, 860, 970, 995), radius=26, fill=COL_CARD, outline=(*COL_GREEN, int(200 * a_j)), width=3)
        draw_centered_text(d, cx, 928, "JAWAAB (OUTPUT PATTERN)", get_font(40, "bold"), (*COL_GREEN, int(255 * max(0.35, a_j))))

        if lt > 5.0:
            pa = ease_out_back((lt - 5.0) / 0.45)
            draw_pill(d, cx, 1085, "ISKO KEHTE HAIN: LEARNING", get_font(36, "bold"), (*COL_AMBER, int(240 * clamp01(pa))), (12, 16, 22, 255), pad_x=36, pad_y=16)

    elif i == 9:
        # "No feelings / understanding — sirf mathematical patterns"
        ch = make_char_with_glow("contemplative", COL_RED, 430, 620)
        paste_alpha(ov, ch, 290, int(740 + float_y), opacity=enter * 0.95)

        draw_centered_text(d, cx, 245, "HUMAN ≠ A.I.", get_font(76, "bold"), (*COL_INK, 255))

        # Right side stacked pills
        p1 = ease_out_cubic((lt - 0.8) / 0.35)
        p2 = ease_out_cubic((lt - 2.0) / 0.35)
        p3 = ease_out_cubic((lt - 3.6) / 0.45)
        if p1 > 0.02:
            draw_card(d, (515, 450, 980, 565), radius=22, fill=(44, 16, 22, 230), outline=(*COL_RED, int(220 * p1)), width=3)
            draw_cross(d, 565, 508, 13, (*COL_RED, int(255 * p1)), w=5)
            draw_centered_text(d, 765, 508, "NO FEELINGS", get_font(36, "bold"), (*COL_RED, int(255 * p1)))
        if p2 > 0.02:
            draw_card(d, (515, 600, 980, 715), radius=22, fill=(44, 16, 22, 230), outline=(*COL_RED, int(220 * p2)), width=3)
            draw_cross(d, 560, 658, 13, (*COL_RED, int(255 * p2)), w=5)
            draw_centered_text(d, 768, 658, "NO UNDERSTANDING", get_font(32, "bold"), (*COL_RED, int(255 * p2)))
        if p3 > 0.02:
            draw_card(d, (515, 765, 980, 975), radius=24, fill=(10, 28, 42, 240), outline=(*COL_CYAN, int(235 * p3)), width=4)
            draw_centered_text(d, 747, 830, "ONLY MATH", get_font(44, "bold"), (*COL_CYAN, int(255 * p3)))
            # Subtle matrix digits
            nums = f"0.84  0.11  0.05\n0.23  0.69  0.08\n{0.50 + 0.3*math.sin(lt):.2f}  0.19  0.31"
            d.multiline_text((605, 868), nums, font=get_font(26, "semi"), fill=(*COL_AMBER, int(220 * p3)), spacing=6)

    elif i == 10:
        # "ChatGPT emotional cheez doge -> 0% Emotion, 100% Math"
        draw_centered_text(d, cx, 235, "CHATGPT EXAMPLE", get_font(56, "bold"), (*COL_INK, 255))

        draw_card(d, (88, 305, 992, 665), radius=32, fill=COL_CARD, outline=(*COL_CYAN, 155), width=3)
        # User bubble
        draw_card(d, (310, 355, 945, 455), radius=24, fill=(38, 52, 74, 245), outline=(*COL_INK, 80), width=2)
        draw_centered_text(d, 628, 405, "\"Mujhe bohot tension hai...\"", get_font(36, "semi"), (*COL_INK, 255), shadow=False)

        # AI bubble appears
        a_ai = ease_out_cubic((lt - 2.0) / 0.45)
        if a_ai > 0.02:
            draw_card(d, (130, 495, 795, 620), radius=24, fill=(14, 34, 48, 245), outline=(*COL_CYAN, int(220 * a_ai)), width=2)
            draw_centered_text(d, 462, 538, "AI: Computing likely reply...", get_font(32, "bold"), (*COL_CYAN, int(255 * a_ai)), shadow=False)
            draw_centered_text(d, 462, 584, "[ No actual feelings felt ]", get_font(28, "semi"), (*COL_AMBER, int(235 * a_ai)), shadow=False)

        # Meters
        m_p = ease_out_cubic((lt - 3.6) / 0.9)
        draw_card(d, (88, 725, 992, 1030), radius=30, fill=COL_CARD_SOFT, outline=(*COL_AMBER, 135), width=3)
        draw_centered_text(d, 255, 800, "EMOTIONS", get_font(36, "bold"), (*COL_RED, 255))
        draw_centered_text(d, 875, 800, "0%", get_font(44, "bold"), (*COL_RED, 255))
        d.rounded_rectangle((140, 840, 940, 868), radius=14, fill=(45, 22, 26, 230))
        d.rounded_rectangle((140, 840, 158, 868), radius=9, fill=(*COL_RED, 255))

        draw_centered_text(d, 290, 922, "MATH PATTERNS", get_font(36, "bold"), (*COL_CYAN, 255))
        pct_math = int(100 * m_p)
        draw_centered_text(d, 860, 922, f"{pct_math}%", get_font(44, "bold"), (*COL_CYAN, 255))
        d.rounded_rectangle((140, 962, 940, 990), radius=14, fill=(18, 34, 48, 230))
        if m_p > 0.02:
            d.rounded_rectangle((140, 962, int(140 + 800 * m_p), 990), radius=14, fill=(*COL_CYAN, 255))

    elif i == 11:
        # "Har word ke baad next most likely word predict karta hai"
        draw_centered_text(d, cx, 235, "NEXT-WORD PREDICTION", get_font(56, "bold"), (*COL_CYAN, 255))
        draw_pill(d, cx, 308, "1 TIME PE  ·  1 WORD", get_font(30, "bold"), (24, 32, 46, 230), (*COL_AMBER, 255), border=(*COL_AMBER, 175))

        # Prompt card
        draw_card(d, (88, 380, 992, 515), radius=26, fill=COL_CARD, outline=(*COL_INK, 90), width=3)
        word_step = int(lt / 2.2) % 3
        prompts = ['"AI does not think, AI _____"', '"Har word ke baad _____"', '"Ye statistics aur _____"']
        draw_centered_text(d, cx, 448, prompts[word_step], get_font(40, "bold"), (*COL_INK, 255))

        # Animated Probability bars
        draw_card(d, (88, 555, 992, 1020), radius=30, fill=COL_CARD, outline=(*COL_CYAN, 175), width=3)
        bars_sets = [
            [("predicts", 0.78, COL_AMBER), ("generates", 0.14, COL_CYAN), ("learns", 0.08, COL_MUTED)],
            [("next word", 0.84, COL_AMBER), ("sentence", 0.11, COL_CYAN), ("token", 0.05, COL_MUTED)],
            [("probability", 0.89, COL_AMBER), ("patterns", 0.08, COL_CYAN), ("math", 0.03, COL_MUTED)],
        ]
        bars = bars_sets[word_step]
        local_bp = ease_out_cubic(((lt % 2.2)) / 0.55)
        for bi, (lbl, val, col) in enumerate(bars):
            by = 640 + bi * 125
            draw_centered_text(d, 235, by, lbl, get_font(38, "bold"), (*col, 255))
            d.rounded_rectangle((380, by - 22, 845, by + 22), radius=12, fill=(24, 34, 48, 235))
            bw = max(18, int(465 * val * local_bp))
            d.rounded_rectangle((380, by - 22, 380 + bw, by + 22), radius=12, fill=(*col, 255))
            draw_centered_text(d, 912, by, f"{int(val * 100 * local_bp)}%", get_font(38, "bold"), (*col, 255))

    elif i == 12:
        # "Itna fast aur accurate — real mein statistics aur probability"
        draw_centered_text(d, cx, 245, "FAST & ACCURATE", get_font(66, "bold"), (*COL_INK, 255))
        draw_centered_text(d, cx, 315, "Isliye lagta hai jaise samajh raha hai", get_font(32, "semi"), (*COL_MUTED, 230))

        # Big radial probability arc gauge
        gcx, gcy, gr = cx, 645, 215
        d.arc((gcx - gr, gcy - gr, gcx + gr, gcy + gr), start=135, end=405, fill=(32, 44, 62, 235), width=36)
        sweep_p = ease_out_cubic(min(1.0, lt / 1.8))
        end_ang = 135 + 270 * 0.94 * sweep_p
        d.arc((gcx - gr, gcy - gr, gcx + gr, gcy + gr), start=135, end=end_ang, fill=(*COL_CYAN, 255), width=36)
        tip_rad = math.radians(end_ang)
        tx = gcx + (gr - 18) * math.cos(tip_rad)
        ty = gcy + (gr - 18) * math.sin(tip_rad)
        d.ellipse((tx - 20, ty - 20, tx + 20, ty + 20), fill=(*COL_AMBER, 255))
        val_txt = f"{98.4 * sweep_p:.1f}%"
        draw_centered_text(d, gcx, gcy - 18, val_txt, get_font(96, "bold"), (*COL_AMBER, 255))
        draw_centered_text(d, gcx, gcy + 58, "CONFIDENCE SCORE", get_font(30, "semi"), (*COL_INK, 220))

        a_stat = ease_out_cubic((lt - 3.6) / 0.5)
        if a_stat > 0.02:
            draw_card(d, (105, 920, 975, 1080), radius=30, fill=COL_CARD, outline=(*COL_AMBER, int(220 * a_stat)), width=4)
            draw_centered_text(d, cx, 1000, "STATISTICS  +  PROBABILITY", get_font(48, "bold"), (*COL_AMBER, int(255 * a_stat)))

    elif i == 13:
        # "Myth vs Reality — MYTH: conscious? emotions?"
        ch = make_char_with_glow("battle_self", COL_RED, 860, 560)
        paste_alpha(ov, ch, cx, int(680 + float_y * 0.7), opacity=enter)

        # Split header
        draw_pill(d, 315, 255, "MYTH", get_font(56, "bold"), (*COL_RED, 235), (*COL_INK, 255), pad_x=52, pad_y=16)
        draw_centered_text(d, cx, 255, "vs", get_font(42, "semi"), (*COL_MUTED, 230))
        draw_pill(d, 765, 255, "REALITY", get_font(56, "bold"), (22, 48, 34, 215), (*COL_GREEN, 200), border=(*COL_GREEN, 130), pad_x=38, pad_y=16)

        if lt > 2.6:
            pa = ease_out_cubic((lt - 2.6) / 0.4)
            draw_card(d, (110, 925, 970, 1085), radius=28, fill=(44, 14, 18, 235), outline=(*COL_RED, int(240 * pa)), width=4)
            draw_centered_text(d, cx, 975, "MYTH: AI conscious hai?", get_font(40, "bold"), (*COL_INK, int(255 * pa)))
            draw_centered_text(d, cx, 1038, "AI ko emotions hote hain?", get_font(40, "bold"), (*COL_RED, int(255 * pa)))

    elif i == 14:
        # "REALITY: reproduces patterns — no hunger, fear, happiness, emotion"
        draw_pill(d, cx, 235, "     REALITY", get_font(58, "bold"), (14, 52, 32, 240), (*COL_GREEN, 255), border=(*COL_GREEN, 230), pad_x=56, pad_y=18)
        draw_check(d, cx - 122, 235, 18, (*COL_GREEN, 255), w=7)
        draw_card(d, (96, 330, 984, 490), radius=28, fill=COL_CARD, outline=(*COL_GREEN, 185), width=3)
        draw_centered_text(d, cx, 388, "Sirf data se seekhe patterns", get_font(44, "bold"), (*COL_INK, 255))
        draw_centered_text(d, cx, 444, "REPRODUCE karta hai", get_font(46, "bold"), (*COL_CYAN, 255))

        # 4 staggered crossed-out human states
        states = [
            (3.6, 300, 650, "BHOOKH", "No Hunger"),
            (4.5, 780, 650, "DARR", "No Fear"),
            (5.4, 300, 870, "KHUSHI", "No Happiness"),
            (6.2, 780, 870, "EMOTION", "No Feelings"),
        ]
        for t_in, bx, by, hi_txt, en_txt in states:
            p = ease_out_back((lt - t_in) / 0.35) if lt > t_in else 0.0
            if p > 0.02:
                draw_card(d, (bx - 210, by - 82, bx + 210, by + 82), radius=26, fill=(38, 16, 20, 232), outline=(*COL_RED, int(220 * clamp01(p))), width=3)
                draw_centered_text(d, bx, by - 12, hi_txt, get_font(44, "bold"), (*COL_INK, int(255 * clamp01(p))))
                draw_centered_text(d, bx, by + 38, en_txt, get_font(28, "semi"), (*COL_RED, int(245 * clamp01(p))))
                draw_cross(d, bx + 172, by - 48, 14, (*COL_RED, 255), w=5)

    elif i == 15:
        # "Coding, Writing, Design, Research"
        ch = make_char_with_glow("business_man", COL_CYAN, 380, 620)
        paste_alpha(ov, ch, 230, int(745 + float_y), opacity=enter)

        draw_centered_text(d, cx, 240, "AI KIS KAAM AATA HAI?", get_font(56, "bold"), (*COL_AMBER, 255))

        grid = [
            (1.2, 650, 445, "01", "CODING", COL_CYAN),
            (2.4, 650, 620, "02", "WRITING", COL_AMBER),
            (3.6, 650, 795, "03", "DESIGN", COL_GREEN),
            (4.4, 650, 970, "04", "RESEARCH", COL_CYAN),
        ]
        for t_in, gx, gy, num, lbl, col in grid:
            active = lt >= t_in
            a = ease_out_cubic((lt - t_in) / 0.35) if active else 0.18
            bg_c = (14, 24, 38, int(235 if active else 140))
            out_c = (*col, int(240 if active else 60))
            draw_card(d, (415, gy - 66, 985, gy + 66), radius=24, fill=bg_c, outline=out_c, width=3 if active else 2)
            draw_centered_text(d, 488, gy, num, get_font(40, "bold"), (*col, int(255 * max(0.35, a))))
            draw_centered_text(d, 720, gy, lbl, get_font(46, "bold"), (*COL_INK, int(255 * max(0.35, a))))

    elif i == 16:
        # "Repetitive patterns bahut fast pehchaan leta hai"
        draw_centered_text(d, cx, 265, "PATTERN SPEED", get_font(68, "bold"), (*COL_INK, 255))
        draw_centered_text(d, cx, 338, "Repetitive Tasks & Data", get_font(36, "semi"), (*COL_CYAN, 235))

        draw_card(d, (88, 445, 992, 955), radius=34, fill=COL_CARD, outline=(*COL_CYAN, 175), width=3)
        ai_p = ease_out_cubic(min(1.0, lt / 1.1))
        hu_p = ease_out_cubic(min(1.0, lt / 6.2)) * 0.24

        draw_centered_text(d, 230, 560, "A.I. SPEED", get_font(40, "bold"), (*COL_AMBER, 255))
        draw_centered_text(d, 865, 560, "1000×", get_font(48, "bold"), (*COL_AMBER, 255))
        d.rounded_rectangle((140, 610, 940, 672), radius=22, fill=(24, 34, 48, 235))
        d.rounded_rectangle((140, 610, int(140 + 800 * ai_p), 672), radius=22, fill=(*COL_AMBER, 255))

        draw_centered_text(d, 240, 765, "MANUAL", get_font(40, "bold"), (*COL_MUTED, 235))
        draw_centered_text(d, 875, 765, "1×", get_font(46, "bold"), (*COL_MUTED, 235))
        d.rounded_rectangle((140, 815, 940, 877), radius=22, fill=(24, 34, 48, 235))
        d.rounded_rectangle((140, 815, int(140 + max(24, 800 * hu_p)), 877), radius=22, fill=(*COL_CYAN, 210))

        draw_centered_text(d, cx, 1030, "AI helps humans work faster!", get_font(36, "semi"), (*COL_GREEN, 240))

    elif i == 17:
        # "Creativity, judgment, real-world decisions — abhi bhi INSAAN leta hai"
        ch = make_char_with_glow("controlling_hand", COL_GREEN, 600, 420)
        paste_alpha(ov, ch, cx, int(395 + float_y * 0.5), opacity=enter)

        pillars = [
            (0.2, 695, "CREATIVITY"),
            (1.3, 835, "JUDGMENT"),
            (2.3, 975, "REAL-WORLD DECISIONS"),
        ]
        for t_in, py, lbl in pillars:
            a = ease_out_back((lt - t_in) / 0.38) if lt > t_in else 0.0
            if a > 0.02:
                draw_card(d, (130, py - 56, 950, py + 56), radius=26, fill=(14, 40, 28, 238), outline=(*COL_GREEN, int(235 * clamp01(a))), width=3)
                draw_check(d, 195, py, 16, (*COL_GREEN, int(255 * clamp01(a))), w=6)
                draw_centered_text(d, cx + 22, py, lbl, get_font(42, "bold"), (*COL_INK, int(255 * clamp01(a))))

        draw_pill(d, cx, 1095, "CONTROL = INSAAN KE HAATH", get_font(30, "bold"), (*COL_AMBER, 235), (12, 16, 22, 255), pad_x=32, pad_y=12)

    elif i == 18:
        # "Agli baar koi kahe AI sochta hai -> Nahi, AI predict karta hai!"
        ch = make_char_with_glow("confident", COL_AMBER, 520, 680)
        paste_alpha(ov, ch, cx, int(835 + float_y), opacity=enter, scale=0.95 + 0.05 * enter)

        draw_card(d, (105, 195, 975, 445), radius=32, fill=COL_CARD, outline=(*COL_AMBER, 210), width=4)
        shift_p = ease_out_cubic((lt - 3.3) / 0.4)
        y_myth = int(320 - 52 * shift_p)
        draw_centered_text(d, cx, y_myth, "\"AI SOCHTA HAI\"", get_font(54, "semi"), (*COL_MUTED, 235))
        sp = ease_out_cubic((lt - 2.6) / 0.35)
        if sp > 0.02:
            d.line((230, y_myth, int(230 + 620 * sp), y_myth), fill=(*COL_RED, 255), width=9)

        if lt > 3.7:
            pa = ease_out_back((lt - 3.7) / 0.4)
            draw_centered_text(d, cx, 376, "NAHI — AI PREDICT KARTA HAI", get_font(48, "bold"), (*COL_AMBER, int(255 * clamp01(pa))))

    elif i == 19:
        # Outro hold + fade to black
        fade_out = clamp01((dur - lt) / 1.4)
        draw_centered_text(d, cx, 575, "AI  ≠  HUMAN", get_font(104, "bold"), (*COL_INK, int(255 * fade_out)))
        draw_card(d, (140, 685, 940, 815), radius=28, fill=COL_CARD, outline=(*COL_AMBER, int(200 * fade_out)), width=3)
        draw_centered_text(d, cx, 750, "Difference samajhna zaroori hai.", get_font(44, "bold"), (*COL_AMBER, int(255 * fade_out)))

    return ov


def read_bg_frame_gen(path: Path, total_frames: int):
    """Yield exact total_frames raw RGB24 frames (1080x1920) looping cleanly via ffmpeg."""
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error",
        "-stream_loop", "-1", "-i", str(path),
        "-frames:v", str(total_frames),
        "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ]
    frame_bytes = W * H * 3
    proc = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    assert proc.stdout is not None
    try:
        for _ in range(total_frames):
            buf = proc.stdout.read(frame_bytes)
            if len(buf) < frame_bytes:
                break
            yield np.frombuffer(buf, dtype=np.uint8).reshape((H, W, 3))
    finally:
        proc.stdout.close()
        proc.wait()


def build_vignette_mask() -> np.ndarray:
    y = np.linspace(-1.0, 1.0, H, dtype=np.float32)[:, None]
    x = np.linspace(-1.0, 1.0, W, dtype=np.float32)[None, :]
    r2 = x * x * 0.9 + y * y * 0.72
    vig = 1.0 - 0.58 * np.clip((r2 - 0.12) / 1.35, 0.0, 1.0)
    # Extra lower-third scrim so captions always read at ultra-high contrast
    cap_scrim = 1.0 - 0.42 * np.clip((y - 0.25) / 0.55, 0.0, 1.0)
    return (vig * cap_scrim)[:, :, None]


def apply_scrim(frame_rgb: np.ndarray, tint: tuple[int, int, int], dim: float, vig: np.ndarray) -> np.ndarray:
    base = frame_rgb.astype(np.float32) * dim
    tint_arr = np.array(tint, dtype=np.float32) * (1.0 - dim * 0.45)
    out = (base + tint_arr) * vig
    return np.clip(out, 0, 255).astype(np.uint8)


def load_gfx_frames(name: str) -> list[np.ndarray]:
    path = GFX_DIR / f"{name}.mp4"
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error",
        "-i", str(path), "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ]
    raw = subprocess.check_output(cmd)
    fb = W * H * 3
    n = len(raw) // fb
    return [np.frombuffer(raw[i * fb : (i + 1) * fb], dtype=np.uint8).reshape((H, W, 3)) for i in range(n)]


def screen_blend(base: np.ndarray, top: np.ndarray, strength: float) -> np.ndarray:
    b = base.astype(np.float32) / 255.0
    t = (top.astype(np.float32) / 255.0) * strength
    res = 1.0 - (1.0 - b) * (1.0 - t)
    return np.clip(res * 255.0, 0, 255).astype(np.uint8)


def render_preview() -> None:
    vig = build_vignette_mask()
    tiles: list[Image.Image] = []
    for s in SCENES:
        mid_lt = (s.end - s.start) * 0.62
        gt = s.start + mid_lt
        # Grab 1 frame at t=1.0s from background
        raw = subprocess.check_output([
            "ffmpeg", "-hide_banner", "-loglevel", "error",
            "-ss", "1.0", "-i", str(BG_DIR / f"{s.bg}.mp4"),
            "-frames:v", "1", "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
        ])
        bg = apply_scrim(np.frombuffer(raw, dtype=np.uint8).reshape((H, W, 3)), s.tint, s.bg_dim, vig)
        canvas = Image.fromarray(bg, mode="RGB").convert("RGBA")
        ov = draw_scene_overlay(s, mid_lt, gt)
        canvas.alpha_composite(ov)
        # Simulated caption position bar for safe-zone check
        d = ImageDraw.Draw(canvas, "RGBA")
        d.rounded_rectangle((120, 1340, 960, 1445), radius=16, fill=(0, 0, 0, 120), outline=(245, 183, 49, 130), width=2)
        draw_centered_text(d, W // 2, 1392, f"CAPTION ZONE  ·  S{s.idx} ({s.start:.1f}s)", get_font(30, "semi"), (245, 183, 49, 220), shadow=False)
        thumb = canvas.convert("RGB").resize((240, 426), Image.Resampling.LANCZOS)
        tiles.append(thumb)

    cols, rows = 5, 4
    sheet = Image.new("RGB", (cols * 244 + 8, rows * 430 + 8), (8, 10, 14))
    for idx, t in enumerate(tiles):
        r, c = divmod(idx, cols)
        sheet.paste(t, (c * 244 + 6, r * 430 + 6))
    PREVIEW_OUT.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(PREVIEW_OUT)
    print(f"Saved preview contact sheet ({len(tiles)} scenes): {PREVIEW_OUT}")


def render_full() -> None:
    vig = build_vignette_mask()
    gfx_cache: dict[str, list[np.ndarray]] = {
        "flare_1": load_gfx_frames("flare_1"),
        "film_burn_14": load_gfx_frames("film_burn_14"),
    }
    raw_video = BUILD / "video_no_subs.mp4"
    raw_video.parent.mkdir(parents=True, exist_ok=True)
    OUT_FINAL.parent.mkdir(parents=True, exist_ok=True)

    enc_cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo",
        "-s", f"{W}x{H}", "-pix_fmt", "rgb24", "-r", str(FPS),
        "-i", "-",
        "-c:v", "libx264", "-preset", "fast", "-crf", "20",
        "-pix_fmt", "yuv420p",
        str(raw_video),
    ]
    enc = subprocess.Popen(enc_cmd, stdin=subprocess.PIPE)
    assert enc.stdin is not None

    total_frames = 0
    try:
        for s in SCENES:
            f_start = round(s.start * FPS)
            f_end = round(s.end * FPS)
            n_frames = max(1, f_end - f_start)
            print(f"Rendering Scene {s.idx:02d}/{len(SCENES)}  [{s.start:5.1f}s -> {s.end:5.1f}s]  bg={s.bg}  ({n_frames}f)", flush=True)
            bg_gen = read_bg_frame_gen(BG_DIR / f"{s.bg}.mp4", n_frames)
            gfx_frames = gfx_cache.get(s.transition) if s.transition else None

            for lf, bg_rgb in enumerate(bg_gen):
                lt = lf / FPS
                gt = (f_start + lf) / FPS
                scrimmed = apply_scrim(bg_rgb, s.tint, s.bg_dim, vig)
                canvas = Image.fromarray(scrimmed, mode="RGB").convert("RGBA")
                ov = draw_scene_overlay(s, lt, gt)
                canvas.alpha_composite(ov)
                frame = np.asarray(canvas.convert("RGB"), dtype=np.uint8)

                # Blend Drive flare/burn transition on the opening frames of act cuts
                if gfx_frames and lf < len(gfx_frames):
                    env = math.sin(math.pi * (lf / max(1, len(gfx_frames) - 1)))
                    frame = screen_blend(frame, gfx_frames[lf], 0.58 * env)

                # Gentle fade-to-black on the final 1.2s
                if gt > TOTAL_DUR - 1.2:
                    fade = clamp01((TOTAL_DUR - gt) / 1.2)
                    frame = (frame.astype(np.float32) * fade).astype(np.uint8)

                enc.stdin.write(frame.tobytes())
                total_frames += 1

        enc.stdin.close()
        ret = enc.wait()
        if ret != 0:
            raise RuntimeError(f"Video encoder failed with exit code {ret}")
    except Exception:
        enc.kill()
        raise

    print(f"Base video rendered ({total_frames} frames). Muxing audio + burning Whisper ASS captions...", flush=True)
    ass_esc = str(ASS_FILE.resolve()).replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(raw_video),
            "-i", str(MASTER_AUDIO),
            "-map", "0:v:0", "-map", "1:a:0",
            "-vf", f"ass='{ass_esc}'",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-shortest",
            "-movflags", "+faststart",
            str(OUT_FINAL),
        ],
        check=True,
    )
    mb = OUT_FINAL.stat().st_size / (1024 * 1024)
    print(f"DONE! Final video: {OUT_FINAL} ({mb:.2f} MB)")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--preview", action="store_true", help="Render 19-scene visual contact sheet only.")
    args = parser.parse_args()
    if args.preview:
        render_preview()
    else:
        render_full()
    return 0


if __name__ == "__main__":
    sys.exit(main())
