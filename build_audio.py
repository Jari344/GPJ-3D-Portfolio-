#!/usr/bin/env python3
"""Studio audio mixer for the AI explainer video.

1. Cleans Ai.m4a (highpass + gentle denoise) and 2-pass normalizes to -14 LUFS / -1.5 dBTP.
2. Synthesizes a subtle, copyright-free dark ambient synth pad bed.
3. Places Google Drive SFX (from drive_assets/sfx/) cleanly at scene transitions.
4. Auto-ducks the ambient bed under the voice and writes project_ai/build/master_mix.m4a.
"""

from __future__ import annotations

import json
import math
import subprocess
from pathlib import Path

import numpy as np
import soundfile as sf


ROOT = Path("/data/data/com.termux/files/home/storage/shared/EDITING")
SRC_VOICE = ROOT / "Ai.m4a"
SFX_DIR = ROOT / "drive_assets" / "sfx"
BUILD = ROOT / "project_ai" / "build"
SR = 48000


def probe_duration(path: Path) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
        text=True,
    )
    return float(out.strip())


def clean_and_normalize_voice(out_wav: Path) -> None:
    cleaned = BUILD / "voice_cleaned.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(SRC_VOICE),
            "-af", "highpass=f=80,lowpass=f=12000,afftdn=nf=-22",
            "-ar", str(SR), "-ac", "1", "-c:a", "pcm_s16le",
            str(cleaned),
        ],
        check=True,
    )
    # Pass 1: measure loudnorm
    p1 = subprocess.run(
        [
            "ffmpeg", "-hide_banner",
            "-i", str(cleaned),
            "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json",
            "-f", "null", "-",
        ],
        capture_output=True, text=True, check=True,
    )
    raw = p1.stderr
    js_start = raw.rfind("{")
    js_end = raw.rfind("}") + 1
    stats = json.loads(raw[js_start:js_end])
    af = (
        f"loudnorm=I=-14:TP=-1.5:LRA=11:"
        f"measured_I={stats['input_i']}:measured_TP={stats['input_tp']}:"
        f"measured_LRA={stats['input_lra']}:measured_thresh={stats['input_thresh']}:"
        f"offset={stats['target_offset']}:linear=true"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(cleaned),
            "-af", af,
            "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le",
            str(out_wav),
        ],
        check=True,
    )
    print(f"Voice normalized: {stats['input_i']} LUFS -> -14.0 LUFS")


def make_ambient_pad(duration_s: float, out_wav: Path) -> None:
    """Warm, minimal dark documentary synth drone (D sus2), copyright-free."""
    n = int(round(duration_s * SR))
    t = np.arange(n, dtype=np.float32) / SR
    # Very gentle breathing LFOs so bed feels alive without distracting from speech
    lfo1 = 0.65 + 0.35 * np.sin(2.0 * math.pi * t / 11.0)
    lfo2 = 0.60 + 0.40 * np.sin(2.0 * math.pi * t / 17.0 + 1.1)
    lfo3 = 0.55 + 0.45 * np.cos(2.0 * math.pi * t / 23.0 + 0.5)

    # D2, A2, E3, F3 (soft moody minor-ish documentary chord)
    sig_l = (
        0.38 * np.sin(2.0 * math.pi * 73.42 * t) * lfo1
        + 0.24 * np.sin(2.0 * math.pi * 110.00 * t + 0.3) * lfo2
        + 0.14 * np.sin(2.0 * math.pi * 164.81 * t) * lfo3
        + 0.10 * np.sin(2.0 * math.pi * 146.83 * t + 0.9) * lfo1
        + 0.06 * np.sin(2.0 * math.pi * 220.00 * t) * lfo2
    )
    sig_r = (
        0.38 * np.sin(2.0 * math.pi * 73.42 * t + 0.08) * lfo1
        + 0.24 * np.sin(2.0 * math.pi * 110.22 * t) * lfo3
        + 0.14 * np.sin(2.0 * math.pi * 164.45 * t + 0.6) * lfo2
        + 0.10 * np.sin(2.0 * math.pi * 146.83 * t + 1.4) * lfo1
        + 0.06 * np.sin(2.0 * math.pi * 220.30 * t + 0.4) * lfo3
    )

    # Subtle rhythmic low pulse (every 1.0s) for momentum
    pulse = np.exp(-((t % 1.0) / 0.18) ** 2) * 0.08
    pulse *= (t > 8.5).astype(np.float32) * (t < duration_s - 4.0).astype(np.float32)
    sig_l += pulse * np.sin(2.0 * math.pi * 55.0 * t)
    sig_r += pulse * np.sin(2.0 * math.pi * 55.0 * t)

    stereo = np.stack([sig_l, sig_r], axis=1)
    # Normalize peak to ~0.35 then apply gentle fade in/out
    stereo /= max(1e-6, float(np.max(np.abs(stereo))))
    stereo *= 0.22

    fade_in = np.clip(t / 2.2, 0.0, 1.0)[:, None]
    fade_out = np.clip((duration_s - t) / 3.0, 0.0, 1.0)[:, None]
    stereo *= fade_in * fade_out
    sf.write(str(out_wav), stereo.astype(np.float32), SR)
    print(f"Ambient bed generated: {out_wav.name} ({duration_s:.2f}s)")


def load_sfx_stereo(path: Path, max_dur_s: float = 3.5) -> np.ndarray | None:
    if not path.is_file():
        return None
    tmp = BUILD / f"_sfx_{path.stem}.wav"
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(path), "-t", f"{max_dur_s:.2f}",
            "-ar", str(SR), "-ac", "2", "-c:a", "pcm_s16le",
            str(tmp),
        ],
        check=True,
    )
    data, _ = sf.read(str(tmp), dtype="float32")
    if data.ndim == 1:
        data = np.stack([data, data], axis=1)
    # Peak normalize each SFX gently to 0.85 before cue gain
    peak = float(np.max(np.abs(data)))
    if peak > 1e-5:
        data = data * (0.85 / peak)
    return data


def build_sfx_track(duration_s: float, out_wav: Path) -> None:
    n = int(round(duration_s * SR))
    mix = np.zeros((n, 2), dtype=np.float32)

    # (time_s, filename, gain, max_dur_s)
    cues = [
        (0.05,  "whoosh_slow.wav", 0.22, 1.8),
        (6.10,  "ticking.wav",     0.14, 2.0),
        (8.65,  "whoosh_fast.wav", 0.28, 1.0),
        (11.40, "slice_ring.wav",  0.22, 1.6),
        (15.55, "gears.wav",       0.13, 2.5),
        (21.70, "keyboard.wav",    0.18, 2.2),
        (24.20, "click.wav",       0.22, 0.8),
        (28.55, "whoosh_fast.wav", 0.24, 1.0),
        (33.75, "shutter.wav",     0.20, 0.9),
        (36.30, "paper.wav",       0.18, 1.8),
        (45.10, "whoosh_slow.wav", 0.22, 1.6),
        (53.00, "keyboard.wav",    0.16, 2.0),
        (58.80, "click.wav",       0.20, 0.8),
        (65.05, "ticking.wav",     0.13, 2.5),
        (79.00, "riser.wav",       0.20, 3.2),
        (83.15, "slice_ring.wav",  0.28, 1.6),
        (91.05, "whoosh_fast.wav", 0.26, 1.0),
        (101.55, "shutter.wav",    0.20, 0.9),
        (103.00, "click.wav",      0.16, 0.6),
        (104.25, "click.wav",      0.16, 0.6),
        (105.45, "click.wav",      0.16, 0.6),
        (107.80, "gears.wav",      0.13, 2.2),
        (114.60, "whoosh_slow.wav", 0.20, 1.6),
        (119.50, "whoosh_fast.wav", 0.26, 1.0),
        (124.45, "slice_ring.wav", 0.26, 1.6),
        (126.55, "whoosh_slow.wav", 0.18, 2.0),
    ]

    cache: dict[tuple[str, float], np.ndarray | None] = {}
    placed = 0
    for ts, fname, gain, max_d in cues:
        key = (fname, max_d)
        if key not in cache:
            cache[key] = load_sfx_stereo(SFX_DIR / fname, max_d)
        clip = cache[key]
        if clip is None:
            continue
        start = max(0, int(round(ts * SR)))
        end = min(n, start + clip.shape[0])
        if end > start:
            seg = clip[: end - start] * gain
            # Gentle tail fade so nothing clicks
            fade = min(len(seg), int(0.06 * SR))
            if fade > 1:
                seg = seg.copy()
                seg[-fade:] *= np.linspace(1.0, 0.0, fade, dtype=np.float32)[:, None]
            mix[start:end] += seg
            placed += 1

    mix = np.clip(mix, -0.95, 0.95)
    sf.write(str(out_wav), mix, SR)
    print(f"SFX track built: {placed} Drive SFX cues placed")


def main() -> None:
    BUILD.mkdir(parents=True, exist_ok=True)
    dur = probe_duration(SRC_VOICE)
    voice_wav = BUILD / "voice_norm.wav"
    bed_wav = BUILD / "ambient_bed.wav"
    sfx_wav = BUILD / "sfx_track.wav"
    out_m4a = BUILD / "master_mix.m4a"

    clean_and_normalize_voice(voice_wav)
    make_ambient_pad(dur, bed_wav)
    build_sfx_track(dur, sfx_wav)

    # Mix: voice + ducked ambient bed + Drive SFX, then gentle limiter to prevent any clipping
    fc = (
        "[0:a]asplit=2[vo][sc];"
        "[1:a][sc]sidechaincompress=threshold=0.03:ratio=5:attack=25:release=380[bed_duck];"
        "[vo][bed_duck][2:a]amix=inputs=3:duration=first:normalize=0,"
        "alimiter=limit=0.89:attack=5:release=60[out]"
    )
    subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(voice_wav),
            "-i", str(bed_wav),
            "-i", str(sfx_wav),
            "-filter_complex", fc,
            "-map", "[out]",
            "-c:a", "aac", "-b:a", "192k", "-ar", str(SR),
            str(out_m4a),
        ],
        check=True,
    )
    mb = out_m4a.stat().st_size / (1024 * 1024)
    print(f"Master mix ready: {out_m4a} ({dur:.2f}s, {mb:.2f} MB)")


if __name__ == "__main__":
    main()
