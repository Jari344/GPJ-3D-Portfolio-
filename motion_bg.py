#!/usr/bin/env python3
"""Procedural seamless-looping motion background generator.

Creates crisp, copyright-free MP4 motion backgrounds (9:16 vertical, 16:9 horizontal,
or custom dimensions) with mathematically seamless loops (exact period = duration).

Examples:
    python3 motion_bg.py --style obsidian-mesh --aspect 9:16 --duration 8 --out backgrounds/obsidian_9x16.mp4
    python3 motion_bg.py --style paper-grain --aspect 16:9 --duration 10 --out backgrounds/paper_16x9.mp4
    python3 motion_bg.py --list
"""

from __future__ import annotations

import argparse
import math
import shutil
import subprocess
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter


PRESETS: dict[str, str] = {
    "obsidian-mesh": "Deep charcoal silk light folds with warm amber & muted teal drift",
    "paper-grain": "Warm editorial studio paper with soft architectural moving light bands",
    "ocean-horizon": "Layered deep navy & petrol fluid wave contours with soft horizon glow",
    "grid-horizon": "Clean dark drafting perspective grid scrolling seamlessly with vignette",
    "ember-dust": "Espresso-black studio backdrop with depth-layered rising warm dust motes",
    "prism-lines": "Minimalist graphite canvas with crisp diagonal light ribbons gliding across",
}


def hex_to_rgb(value: str) -> np.ndarray:
    h = value.strip().lstrip("#")
    if len(h) != 6:
        raise ValueError(f"Expected 6-digit hex color, got: {value!r}")
    return np.array([int(h[0:2], 16), int(h[2:4], 16), int(h[4:6], 16)], dtype=np.float32)


def make_vignette(h: int, w: int, strength: float = 0.45) -> np.ndarray:
    y = np.linspace(-1.0, 1.0, h, dtype=np.float32)[:, None]
    x = np.linspace(-1.0, 1.0, w, dtype=np.float32)[None, :]
    r2 = x * x * 0.85 + y * y * 1.05
    vig = 1.0 - strength * np.clip((r2 - 0.15) / 1.45, 0.0, 1.0)
    return vig[:, :, None]


def render_obsidian_mesh(w: int, h: int, t_norm: float, rng_phase: np.ndarray) -> np.ndarray:
    # Render at half res for buttery smooth silk gradients, then upscale via ffmpeg.
    rw, rh = max(320, w // 2), max(320, h // 2)
    yy, xx = np.mgrid[0:rh, 0:rw].astype(np.float32)
    x = (xx / rw) * 2.0 - 1.0
    y = (yy / rh) * 2.0 - 1.0
    ang = 2.0 * math.pi * t_norm

    base = np.array([15.0, 17.0, 22.0], dtype=np.float32)
    amber = np.array([196.0, 118.0, 52.0], dtype=np.float32)
    teal = np.array([34.0, 118.0, 126.0], dtype=np.float32)
    slate = np.array([58.0, 68.0, 88.0], dtype=np.float32)

    cx1 = 0.52 * math.cos(ang + 0.4)
    cy1 = 0.42 * math.sin(ang + 0.4)
    d1 = np.exp(-((x - cx1) ** 2 / 0.95 + (y - cy1) ** 2 / 0.72))

    cx2 = -0.48 * math.cos(ang + 1.9)
    cy2 = -0.46 * math.sin(ang + 1.9)
    d2 = np.exp(-((x - cx2) ** 2 / 1.05 + (y - cy2) ** 2 / 0.85))

    wave = 0.5 + 0.5 * np.sin(x * 2.4 + y * 1.9 + ang + 0.55 * np.sin(y * 2.8 - ang))
    fold = 0.5 + 0.5 * np.cos(x * 1.6 - y * 2.7 - ang + rng_phase[0])

    img = (
        base
        + slate * (0.28 * wave[:, :, None] + 0.16 * fold[:, :, None])
        + amber * (0.34 * d1[:, :, None])
        + teal * (0.36 * d2[:, :, None])
    )
    img *= make_vignette(rh, rw, strength=0.42)
    return np.clip(img, 0, 255).astype(np.uint8)


def render_paper_grain(w: int, h: int, t_norm: float, grain_base: np.ndarray) -> np.ndarray:
    rw, rh = max(320, w // 2), max(320, h // 2)
    yy, xx = np.mgrid[0:rh, 0:rw].astype(np.float32)
    x = xx / rw
    y = yy / rh
    ang = 2.0 * math.pi * t_norm

    cream = np.array([242.0, 236.0, 225.0], dtype=np.float32)
    shadow = np.array([214.0, 206.0, 193.0], dtype=np.float32)
    accent = np.array([232.0, 221.0, 204.0], dtype=np.float32)

    # Soft moving window-blind light bands (editorial / documentary feel)
    diag = x * 0.78 + y * 0.62
    band1 = 0.5 + 0.5 * np.sin(2.0 * math.pi * (diag * 1.35 - t_norm))
    band1 = band1 ** 1.6
    band2 = 0.5 + 0.5 * np.cos(2.0 * math.pi * ((x * 0.45 - y * 0.85) + t_norm))

    mix = np.clip(0.35 * band1 + 0.20 * band2, 0.0, 1.0)[:, :, None]
    warm = np.exp(-((x - (0.3 + 0.2 * math.sin(ang))) ** 2 + (y - (0.28 + 0.14 * math.cos(ang))) ** 2) / 0.55)

    img = cream * (1.0 - mix) + shadow * mix + (accent - cream) * (0.4 * warm[:, :, None])
    # Subtle static paper fiber texture (gentle, organic, never flickers noisily)
    img += grain_base[:, :, None]
    img *= make_vignette(rh, rw, strength=0.18)
    return np.clip(img, 0, 255).astype(np.uint8)


def render_ocean_horizon(w: int, h: int, t_norm: float) -> np.ndarray:
    rw, rh = max(360, w // 2), max(360, h // 2)
    yy, xx = np.mgrid[0:rh, 0:rw].astype(np.float32)
    x = xx / rw
    y = yy / rh
    ang = 2.0 * math.pi * t_norm

    top_col = np.array([9.0, 20.0, 34.0], dtype=np.float32)
    mid_col = np.array([14.0, 48.0, 72.0], dtype=np.float32)
    low_col = np.array([7.0, 22.0, 36.0], dtype=np.float32)
    crest_col = np.array([76.0, 178.0, 198.0], dtype=np.float32)

    grad = np.clip(y * 1.15, 0.0, 1.0)[:, :, None]
    img = top_col * (1.0 - grad) + mid_col * grad
    glow = np.exp(-((y - (0.44 + 0.03 * math.sin(ang))) ** 2 / 0.09 + (x - 0.5) ** 2 / 0.65))
    img += np.array([32.0, 92.0, 118.0], dtype=np.float32) * (0.55 * glow[:, :, None])

    layers = [
        (0.50, 0.035, 1.0, 1.0, 0.16),
        (0.60, 0.042, 2.0, -1.0, 0.24),
        (0.71, 0.038, 1.0, 2.0, 0.36),
        (0.82, 0.032, 3.0, -1.0, 0.52),
    ]
    for base_y, amp, freq_x, dir_t, shade in layers:
        crest = (
            base_y
            + amp * np.sin(2.0 * math.pi * (x * freq_x + dir_t * t_norm))
            + (amp * 0.45) * np.cos(2.0 * math.pi * (x * (freq_x + 1.0) - dir_t * t_norm))
        )
        mask = (y > crest).astype(np.float32)
        edge = np.exp(-((y - crest) / 0.008) ** 2) * (y <= crest + 0.025)
        layer_col = mid_col * (1.0 - shade) + low_col * shade
        img = img * (1.0 - mask[:, :, None]) + layer_col * mask[:, :, None]
        img += crest_col * (0.38 * edge[:, :, None])

    img *= make_vignette(rh, rw, strength=0.32)
    return np.clip(img, 0, 255).astype(np.uint8)


def render_grid_horizon(w: int, h: int, t_norm: float) -> np.ndarray:
    img = Image.new("RGB", (w, h), (10, 13, 18))
    draw = ImageDraw.Draw(img, "RGBA")

    horizon_y = int(h * 0.42)
    cx = w // 2
    # Subtle atmospheric horizon band
    band_h = max(140, h // 5)
    for dy in range(-band_h, band_h, 4):
        py = horizon_y + dy
        if 0 <= py < h:
            falloff = math.exp(-((dy / (band_h * 0.52)) ** 2))
            alpha = int(46 * falloff)
            draw.line([(0, py), (w, py)], fill=(58, 168, 198, alpha), width=4)

    # Vertical perspective rays fanning from vanishing point
    num_rays = 20
    spread = max(w, h) * 1.45
    for i in range(-num_rays // 2, num_rays // 2 + 1):
        bx = cx + (i / (num_rays / 2)) * spread
        draw.line([(cx, horizon_y), (bx, h + 10)], fill=(78, 190, 214, 78), width=2)

    # Horizontal scrolling lines (seamless loop modulo 1/N)
    rows = 16
    for i in range(rows):
        u = (i + t_norm) / rows  # exact periodic scroll
        depth = u ** 2.35
        py = int(horizon_y + depth * (h - horizon_y + 6))
        if py >= horizon_y:
            alpha = int(20 + 165 * (u ** 1.3))
            width = 1 if u < 0.55 else 2
            draw.line([(0, py), (w, py)], fill=(84, 212, 232, min(220, alpha)), width=width)

    # Subtle upper dot/crosshair architectural grid
    step = max(72, w // 14)
    offset_y = int(t_norm * step) % step
    for gy in range(offset_y - step, horizon_y, step):
        if gy >= 0:
            fade = max(0.0, 1.0 - (horizon_y - gy) / max(1.0, horizon_y))
            a = int(14 + 28 * fade)
            draw.line([(0, gy), (w, gy)], fill=(120, 165, 195, a), width=1)
    for gx in range(cx % step, w, step):
        draw.line([(gx, 0), (gx, horizon_y)], fill=(120, 165, 195, 16), width=1)

    # Clean horizon crisp line
    draw.line([(0, horizon_y), (w, horizon_y)], fill=(130, 224, 240, 150), width=2)

    arr = np.asarray(img, dtype=np.float32)
    arr *= make_vignette(h, w, strength=0.38)
    return np.clip(arr, 0, 255).astype(np.uint8)


def make_particles(count: int, seed: int = 42) -> list[dict[str, float]]:
    rng = np.random.default_rng(seed)
    particles = []
    for _ in range(count):
        depth = float(rng.uniform(0.25, 1.0))
        particles.append(
            {
                "x0": float(rng.uniform(0.0, 1.0)),
                "y0": float(rng.uniform(0.0, 1.0)),
                "speed_y": float(rng.integers(1, 3)) * (1.0 if depth > 0.55 else 1.0),
                "sway_amp": float(rng.uniform(0.01, 0.045)) * depth,
                "sway_freq": float(rng.integers(1, 3)),
                "phase": float(rng.uniform(0.0, 2.0 * math.pi)),
                "radius": float(rng.uniform(1.8, 7.5)) * (depth ** 1.3),
                "alpha": float(rng.uniform(45, 180)) * depth,
                "warm": float(rng.uniform(0.0, 1.0)),
            }
        )
    return particles


def render_ember_dust(
    w: int, h: int, t_norm: float, bg_cache: np.ndarray, particles: list[dict[str, float]]
) -> np.ndarray:
    ang = 2.0 * math.pi * t_norm
    glow = 0.90 + 0.10 * math.sin(ang)
    base = np.clip(bg_cache * glow, 0, 255).astype(np.uint8)
    img = Image.fromarray(base, mode="RGB")
    overlay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay, "RGBA")

    for p in particles:
        y = (p["y0"] - p["speed_y"] * t_norm) % 1.0
        x = (p["x0"] + p["sway_amp"] * math.sin(p["sway_freq"] * ang + p["phase"])) % 1.0
        # Soft fade near bottom/top wrap so zero pop occurs
        fade_y = math.sin(math.pi * y) ** 0.55
        alpha = int(p["alpha"] * fade_y)
        if alpha <= 2:
            continue
        px = x * w
        py = y * h
        r = p["radius"] * (w / 1080.0)
        red = 255
        green = int(165 + 72 * p["warm"])
        blue = int(75 + 85 * p["warm"])
        # Outer halo
        hr = r * 2.6
        draw.ellipse((px - hr, py - hr, px + hr, py + hr), fill=(red, green, blue, alpha // 4))
        # Core spark
        draw.ellipse((px - r, py - r, px + r, py + r), fill=(red, green, blue, alpha))

    overlay = overlay.filter(ImageFilter.GaussianBlur(radius=max(0.8, w / 900.0)))
    combined = Image.alpha_composite(img.convert("RGBA"), overlay).convert("RGB")
    return np.asarray(combined, dtype=np.uint8)


def render_prism_lines(w: int, h: int, t_norm: float) -> np.ndarray:
    img = Image.new("RGB", (w, h), (16, 18, 23))
    draw = ImageDraw.Draw(img, "RGBA")
    ang = 2.0 * math.pi * t_norm

    diag_span = w + h
    num_ribbons = 9
    spacing = diag_span / num_ribbons
    palette = [
        (235, 194, 128),
        (110, 195, 212),
        (195, 206, 224),
    ]
    for i in range(-2, num_ribbons + 3):
        pos = i * spacing + t_norm * spacing
        col = palette[i % len(palette)]
        thickness = max(8, int(min(w, h) * (0.012 + 0.012 * (0.5 + 0.5 * math.sin(ang + i * 1.1)))))
        alpha = int(18 + 30 * (0.5 + 0.5 * math.cos(ang + i * 0.9)))
        p1 = (pos - h * 0.45, 0)
        p2 = (pos + h * 0.25, h)
        p3 = (pos + h * 0.25 + thickness, h)
        p4 = (pos - h * 0.45 + thickness, 0)
        draw.polygon([p1, p2, p3, p4], fill=(*col, alpha))
        # Crisp edge highlight line
        draw.line([p1, p2], fill=(*col, min(140, alpha * 3)), width=2)

    arr = np.asarray(img, dtype=np.float32)
    # Subtle soft sheen sweeping horizontally
    xx = np.linspace(0.0, 1.0, w, dtype=np.float32)[None, :]
    sheen = np.exp(-((xx - (0.5 + 0.35 * math.sin(ang))) ** 2) / 0.10)
    arr += np.array([18.0, 22.0, 30.0], dtype=np.float32) * sheen[:, :, None]
    arr *= make_vignette(h, w, strength=0.38)
    return np.clip(arr, 0, 255).astype(np.uint8)


def resolve_size(aspect: str, width: int | None, height: int | None) -> tuple[int, int]:
    if width and height:
        return (width // 2) * 2, (height // 2) * 2
    presets = {
        "9:16": (1080, 1920),
        "16:9": (1920, 1080),
        "1:1": (1080, 1080),
        "4:5": (1080, 1350),
    }
    if aspect not in presets:
        raise ValueError(f"Unsupported aspect ratio {aspect!r}. Choose from {list(presets)} or set --width/--height.")
    return presets[aspect]


def generate(style: str, out_path: Path, width: int, height: int, fps: int, duration: float, crf: int) -> None:
    if not shutil.which("ffmpeg"):
        raise RuntimeError("ffmpeg not found in PATH")

    total_frames = max(1, round(fps * duration))
    out_path.parent.mkdir(parents=True, exist_ok=True)

    # Determine input frame dimensions piped to ffmpeg
    half_res_styles = {"obsidian-mesh", "paper-grain", "ocean-horizon"}
    if style in half_res_styles:
        in_w = max(360 if style == "ocean-horizon" else 320, width // 2)
        in_h = max(360 if style == "ocean-horizon" else 320, height // 2)
        vf = f"scale={width}:{height}:flags=lanczos,noise=alls=4:allf=t+u" if style != "paper-grain" else f"scale={width}:{height}:flags=lanczos"
    else:
        in_w, in_h = width, height
        vf = "noise=alls=3:allf=t"

    cmd = [
        "ffmpeg",
        "-y",
        "-hide_banner",
        "-loglevel",
        "error",
        "-f",
        "rawvideo",
        "-vcodec",
        "rawvideo",
        "-s",
        f"{in_w}x{in_h}",
        "-pix_fmt",
        "rgb24",
        "-r",
        str(fps),
        "-i",
        "-",
        "-vf",
        vf,
        "-c:v",
        "libx264",
        "-preset",
        "medium",
        "-crf",
        str(crf),
        "-pix_fmt",
        "yuv420p",
        "-movflags",
        "+faststart",
        str(out_path),
    ]

    rng = np.random.default_rng(1337)
    rng_phase = rng.uniform(0.0, 2.0 * math.pi, size=4).astype(np.float32)
    grain_base = rng.normal(0.0, 3.2, size=(in_h, in_w)).astype(np.float32) if style == "paper-grain" else None
    particles = make_particles(75, seed=99) if style == "ember-dust" else None
    bg_cache = None
    if style == "ember-dust":
        yy, xx = np.mgrid[0:height, 0:width].astype(np.float32)
        y = yy / height
        x = xx / width
        base = np.array([16.0, 11.0, 9.0], dtype=np.float32)
        ember_glow = np.exp(-(((y - 0.88) ** 2) / 0.16 + ((x - 0.5) ** 2) / 0.55))
        bg_cache = base + np.array([72.0, 28.0, 8.0], dtype=np.float32) * ember_glow[:, :, None]
        bg_cache *= make_vignette(height, width, strength=0.45)

    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    assert proc.stdin is not None
    try:
        for i in range(total_frames):
            t_norm = i / total_frames  # [0, 1) -> seamless loop!
            if style == "obsidian-mesh":
                frame = render_obsidian_mesh(width, height, t_norm, rng_phase)
            elif style == "paper-grain":
                assert grain_base is not None
                frame = render_paper_grain(width, height, t_norm, grain_base)
            elif style == "ocean-horizon":
                frame = render_ocean_horizon(width, height, t_norm)
            elif style == "grid-horizon":
                frame = render_grid_horizon(width, height, t_norm)
            elif style == "ember-dust":
                assert bg_cache is not None and particles is not None
                frame = render_ember_dust(width, height, t_norm, bg_cache, particles)
            elif style == "prism-lines":
                frame = render_prism_lines(width, height, t_norm)
            else:
                raise ValueError(f"Unknown style: {style}")
            proc.stdin.write(frame.tobytes())
        proc.stdin.close()
        ret = proc.wait()
        if ret != 0:
            raise RuntimeError(f"ffmpeg failed with exit code {ret}")
    except Exception:
        proc.kill()
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description="Generate seamless-looping MP4 motion backgrounds.")
    parser.add_argument("--list", action="store_true", help="List available styles and exit.")
    parser.add_argument("--style", choices=sorted(PRESETS), default="obsidian-mesh", help="Visual style preset.")
    parser.add_argument("--aspect", default="9:16", help="Aspect preset: 9:16, 16:9, 1:1, 4:5.")
    parser.add_argument("--width", type=int, help="Override width (px).")
    parser.add_argument("--height", type=int, help="Override height (px).")
    parser.add_argument("--fps", type=int, default=30, help="Frames per second (default: 30).")
    parser.add_argument("--duration", type=float, default=8.0, help="Loop duration in seconds (default: 8.0).")
    parser.add_argument("--crf", type=int, default=20, help="H.264 CRF quality (default: 20).")
    parser.add_argument("--out", type=Path, help="Output MP4 file path.")
    args = parser.parse_args()

    if args.list:
        for name, desc in PRESETS.items():
            print(f"{name:16s} - {desc}")
        return 0

    w, h = resolve_size(args.aspect, args.width, args.height)
    out = args.out or Path("backgrounds") / f"{args.style}_{w}x{h}_{int(args.duration)}s.mp4"
    print(f"Generating {args.style} ({w}x{h}, {args.fps}fps, {args.duration}s) -> {out}")
    generate(args.style, out, w, h, args.fps, args.duration, args.crf)
    size_mb = out.stat().st_size / (1024 * 1024)
    print(f"Done: {out} ({size_mb:.2f} MB)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
