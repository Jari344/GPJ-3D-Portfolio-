#!/usr/bin/env python3
"""Offline Whisper caption & word-highlight subtitle tool (powered by whisper.cpp).

Transcribes any audio or video file locally with ARM64-accelerated whisper-cli,
exports clean .srt, .vtt, .txt, and viral word-highlight .ass captions, and can
optionally burn captions onto a video or onto a looping motion background.

Examples:
    # Transcribe audio/video -> captions/<stem>.{srt,vtt,ass,txt}
    python3 whisper_captions.py Ai.m4a --lang auto --aspect 9:16

    # Burn captions directly onto a video (writes to out/, never overwrites input)
    python3 whisper_captions.py clip.mp4 --burn out/clip_captioned.mp4 --aspect 9:16

    # Turn audio + looping motion background into a captioned Short!
    python3 whisper_captions.py Ai.m4a --bg backgrounds/obsidian-mesh_9x16.mp4 --burn out/Ai_short.mp4
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path


DEFAULT_MODEL_DIR = Path.home() / ".local" / "share" / "whisper.cpp" / "models"


@dataclass
class Word:
    text: str
    start_ms: int
    end_ms: int


def find_whisper_cli() -> str:
    for candidate in (
        shutil.which("whisper-cli"),
        str(Path.home() / ".local" / "bin" / "whisper-cli"),
        str(Path.home() / ".local" / "share" / "whisper.cpp" / "build" / "bin" / "whisper-cli"),
    ):
        if candidate and Path(candidate).is_file() and os.access(candidate, os.X_OK):
            return candidate
    raise FileNotFoundError("whisper-cli not found. Expected in PATH or ~/.local/bin/whisper-cli")


def resolve_model(model_arg: str) -> Path:
    p = Path(model_arg).expanduser()
    if p.is_file():
        return p
    candidate = DEFAULT_MODEL_DIR / f"ggml-{model_arg}.bin"
    if candidate.is_file():
        return candidate
    available = sorted(f.name for f in DEFAULT_MODEL_DIR.glob("ggml-*.bin")) if DEFAULT_MODEL_DIR.is_dir() else []
    raise FileNotFoundError(
        f"Whisper model {model_arg!r} not found at {candidate}. Available in {DEFAULT_MODEL_DIR}: {available}"
    )


def extract_wav(src: Path, wav_out: Path) -> None:
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-i", str(src),
        "-vn", "-ac", "1", "-ar", "16000", "-c:a", "pcm_s16le",
        str(wav_out),
    ]
    subprocess.run(cmd, check=True)


def run_whisper(whisper_cli: str, model_path: Path, wav_path: Path, prefix: Path, lang: str, threads: int, translate: bool) -> Path:
    cmd = [
        whisper_cli,
        "-m", str(model_path),
        "-f", str(wav_path),
        "-l", lang,
        "-t", str(threads),
        "-ojf",
        "-of", str(prefix),
        "--no-prints",
    ]
    if translate:
        cmd.append("-tr")
    subprocess.run(cmd, check=True)
    json_path = prefix.with_suffix(".json")
    if not json_path.is_file():
        raise RuntimeError(f"Expected JSON output not found: {json_path}")
    return json_path


SPECIAL_TOKEN_RE = re.compile(r"^\[_.*\]$|^<\|.*\|>$")


def parse_words(json_path: Path) -> tuple[list[Word], str]:
    data = json.loads(json_path.read_text(encoding="utf-8"))
    detected_lang = data.get("result", {}).get("language", "en")
    words: list[Word] = []

    for seg in data.get("transcription", []):
        tokens = seg.get("tokens") or []
        if not tokens:
            text = (seg.get("text") or "").strip()
            off = seg.get("offsets") or {}
            if text:
                words.append(Word(text, int(off.get("from", 0)), int(off.get("to", 0))))
            continue

        cur_text = ""
        cur_start: int | None = None
        cur_end = 0
        for tok in tokens:
            raw = tok.get("text", "")
            if not raw or SPECIAL_TOKEN_RE.match(raw.strip()):
                continue
            off = tok.get("offsets") or {}
            t0 = int(off.get("from", 0))
            t1 = max(t0, int(off.get("to", t0)))

            starts_new = raw.startswith((" ", "\n", "\t")) or (cur_text == "")
            piece = raw.strip()
            if not piece:
                continue

            # Keep punctuation attached to the preceding word (e.g. ",", ".", "!", "?")
            if re.fullmatch(r"[.,!?;:)\]]+", piece) and cur_text:
                cur_text += piece
                cur_end = max(cur_end, t1)
                continue

            if starts_new and cur_text:
                words.append(Word(cur_text, cur_start if cur_start is not None else t0, max(cur_end, (cur_start or t0) + 60)))
                cur_text = piece
                cur_start = t0
                cur_end = t1
            else:
                if not cur_text:
                    cur_start = t0
                cur_text += piece
                cur_end = max(cur_end, t1)

        if cur_text:
            words.append(Word(cur_text, cur_start if cur_start is not None else 0, max(cur_end, (cur_start or 0) + 60)))

    # Ensure strictly monotonic non-overlapping word timings
    cleaned: list[Word] = []
    for w in words:
        s = max(0, w.start_ms)
        e = max(s + 50, w.end_ms)
        if cleaned and s < cleaned[-1].end_ms:
            if s > cleaned[-1].start_ms + 30:
                cleaned[-1].end_ms = s
            else:
                s = cleaned[-1].end_ms
                e = max(s + 50, e)
        cleaned.append(Word(w.text, s, e))
    return cleaned, detected_lang


def group_words(words: list[Word], max_words: int, max_chars: int, pause_split_ms: int = 550) -> list[list[Word]]:
    groups: list[list[Word]] = []
    cur: list[Word] = []
    cur_len = 0
    for w in words:
        if cur:
            gap = w.start_ms - cur[-1].end_ms
            ends_sentence = cur[-1].text.endswith((".", "!", "?", "।", "؟"))
            if (
                len(cur) >= max_words
                or cur_len + 1 + len(w.text) > max_chars
                or gap > pause_split_ms
                or ends_sentence
            ):
                groups.append(cur)
                cur = []
                cur_len = 0
        cur.append(w)
        cur_len += len(w.text) + (1 if cur_len else 0)
    if cur:
        groups.append(cur)
    return groups


def fmt_srt_time(ms: int) -> str:
    ms = max(0, int(ms))
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, milli = divmod(rem, 1000)
    return f"{h:02d}:{m:02d}:{s:02d},{milli:03d}"


def fmt_vtt_time(ms: int) -> str:
    return fmt_srt_time(ms).replace(",", ".")


def fmt_ass_time(ms: int) -> str:
    ms = max(0, int(ms))
    h, rem = divmod(ms, 3_600_000)
    m, rem = divmod(rem, 60_000)
    s, milli = divmod(rem, 1000)
    cs = milli // 10
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def hex_to_ass_bgr(hex_color: str) -> str:
    h = hex_color.strip().lstrip("#")
    if len(h) != 6:
        raise ValueError(f"Expected 6-digit hex color, got {hex_color!r}")
    r, g, b = h[0:2], h[2:4], h[4:6]
    return f"&H00{b.upper()}{g.upper()}{r.upper()}"


def ass_escape(text: str) -> str:
    return text.replace("\\", "\\\\").replace("{", "\\{").replace("}", "\\}")


def write_srt(groups: list[list[Word]], out_path: Path) -> None:
    lines: list[str] = []
    for idx, grp in enumerate(groups, 1):
        start = grp[0].start_ms
        end = max(start + 700, grp[-1].end_ms)
        if idx < len(groups):
            next_start = groups[idx][0].start_ms
            if end > next_start:
                end = max(start + 200, next_start - 40)
        text = " ".join(w.text for w in grp)
        lines.append(f"{idx}\n{fmt_srt_time(start)} --> {fmt_srt_time(end)}\n{text}\n")
    out_path.write_text("\n".join(lines), encoding="utf-8")


def write_vtt(groups: list[list[Word]], out_path: Path) -> None:
    lines: list[str] = ["WEBVTT\n"]
    for idx, grp in enumerate(groups, 1):
        start = grp[0].start_ms
        end = max(start + 700, grp[-1].end_ms)
        if idx < len(groups):
            next_start = groups[idx][0].start_ms
            if end > next_start:
                end = max(start + 200, next_start - 40)
        text = " ".join(w.text for w in grp)
        lines.append(f"{fmt_vtt_time(start)} --> {fmt_vtt_time(end)}\n{text}\n")
    out_path.write_text("\n".join(lines), encoding="utf-8")


def write_txt(words: list[Word], out_path: Path) -> None:
    out_path.write_text(" ".join(w.text for w in words).strip() + "\n", encoding="utf-8")


def write_ass_word_highlight(
    groups: list[list[Word]],
    out_path: Path,
    aspect: str,
    font: str,
    accent_hex: str,
    text_hex: str,
    uppercase: bool,
) -> None:
    if aspect == "9:16":
        res_x, res_y, font_size, margin_v, margin_lr, outline = 1080, 1920, 74, 540, 70, 5
    elif aspect == "1:1":
        res_x, res_y, font_size, margin_v, margin_lr, outline = 1080, 1080, 62, 160, 70, 4
    else:
        res_x, res_y, font_size, margin_v, margin_lr, outline = 1920, 1080, 64, 110, 120, 4

    primary = hex_to_ass_bgr(text_hex)
    accent = hex_to_ass_bgr(accent_hex)

    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        f"PlayResX: {res_x}\n"
        f"PlayResY: {res_y}\n"
        "WrapStyle: 0\n"
        "ScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,"
        "Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,"
        "Alignment,MarginL,MarginR,MarginV,Encoding\n"
        f"Style: Default,{font},{font_size},{primary},{accent},&H00000000,&H80000000,"
        f"-1,0,0,0,100,100,0,0,1,{outline},2,2,{margin_lr},{margin_lr},{margin_v},1\n\n"
        "[Events]\n"
        "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n"
    )

    events: list[str] = []
    for g_idx, grp in enumerate(groups):
        group_end_cap = groups[g_idx + 1][0].start_ms if g_idx + 1 < len(groups) else grp[-1].end_ms + 300
        for active_i, active_w in enumerate(grp):
            w_start = active_w.start_ms
            if active_i + 1 < len(grp):
                w_end = max(w_start + 50, grp[active_i + 1].start_ms)
            else:
                w_end = min(group_end_cap, max(w_start + 250, active_w.end_ms + 150))
            parts = []
            for j, w in enumerate(grp):
                txt = ass_escape(w.text.upper() if uppercase else w.text)
                if j == active_i:
                    parts.append(f"{{\\c{accent}&\\fscx108\\fscy108}}{txt}{{\\c{primary}&\\fscx100\\fscy100}}")
                else:
                    parts.append(txt)
            line_txt = " ".join(parts)
            events.append(f"Dialogue: 0,{fmt_ass_time(w_start)},{fmt_ass_time(w_end)},Default,,0,0,0,,{line_txt}")

    out_path.write_text(header + "\n".join(events) + "\n", encoding="utf-8")


def has_video_stream(path: Path) -> bool:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=codec_type", "-of", "csv=p=0", str(path)],
        capture_output=True, text=True, check=False,
    )
    return "video" in res.stdout


def probe_duration(path: Path) -> float:
    res = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=nw=1:nk=1", str(path)],
        capture_output=True, text=True, check=True,
    )
    return float(res.stdout.strip())


def escape_filter_path(path: Path) -> str:
    # Escape characters significant to FFmpeg filtergraph parsing
    s = str(path.resolve())
    return s.replace("\\", "\\\\").replace(":", "\\:").replace("'", "\\'")


def burn_video(input_media: Path, ass_path: Path, out_video: Path, bg_video: Path | None) -> None:
    if out_video.resolve() == input_media.resolve():
        raise ValueError("Refusing to overwrite input media. Choose a different --burn path.")
    out_video.parent.mkdir(parents=True, exist_ok=True)
    ass_esc = escape_filter_path(ass_path)

    if bg_video:
        dur = probe_duration(input_media)
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-stream_loop", "-1", "-i", str(bg_video),
            "-i", str(input_media),
            "-map", "0:v:0", "-map", "1:a:0",
            "-t", f"{dur:.3f}",
            "-vf", f"ass='{ass_esc}'",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart",
            str(out_video),
        ]
    else:
        if not has_video_stream(input_media):
            raise ValueError("Input has no video stream. Pass --bg <loop.mp4> to create a captioned video from audio.")
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(input_media),
            "-vf", f"ass='{ass_esc}'",
            "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-pix_fmt", "yuv420p",
            "-c:a", "copy", "-movflags", "+faststart",
            str(out_video),
        ]
    subprocess.run(cmd, check=True)


def main() -> int:
    parser = argparse.ArgumentParser(description="Transcribe media with whisper.cpp and build styled SRT/VTT/ASS captions.")
    parser.add_argument("input", type=Path, help="Input audio or video file.")
    parser.add_argument("--out-dir", type=Path, default=Path("captions"), help="Output directory for caption files (default: captions/).")
    parser.add_argument("--model", default="base", help="Whisper model name (base, small, tiny) or .bin path.")
    parser.add_argument("--lang", default="auto", help="Language code ('en', 'hi', 'ur', 'ar', 'es', or 'auto').")
    parser.add_argument("--translate", action="store_true", help="Translate spoken audio into English.")
    parser.add_argument("--threads", type=int, default=max(2, min(6, os.cpu_count() or 4)), help="CPU threads for whisper-cli.")
    parser.add_argument("--aspect", choices=["9:16", "16:9", "1:1"], default="9:16", help="Caption layout & safe zone preset.")
    parser.add_argument("--font", default="Source Sans Pro", help="Font name for ASS captions.")
    parser.add_argument("--accent", default="#FFD23F", help="Active-word highlight hex color (default: #FFD23F).")
    parser.add_argument("--color", default="#FFFFFF", help="Base caption text hex color (default: #FFFFFF).")
    parser.add_argument("--uppercase", action="store_true", help="Uppercase ASS caption text.")
    parser.add_argument("--max-words", type=int, help="Max words per caption group (default: 4 for 9:16, 7 for 16:9).")
    parser.add_argument("--burn", type=Path, help="Optional output MP4 path to burn ASS captions into.")
    parser.add_argument("--bg", type=Path, help="Optional looping motion background MP4 (for audio-only inputs).")
    args = parser.parse_args()

    src = args.input.expanduser()
    if not src.is_file():
        print(f"Error: input file not found: {src}", file=sys.stderr)
        return 1

    whisper_cli = find_whisper_cli()
    model_path = resolve_model(args.model)
    args.out_dir.mkdir(parents=True, exist_ok=True)
    stem = src.stem

    max_words = args.max_words or (4 if args.aspect == "9:16" else 7)
    max_chars = 24 if args.aspect == "9:16" else 42

    with tempfile.TemporaryDirectory(prefix="whisper_cap_") as td:
        td_path = Path(td)
        wav = td_path / "audio16k.wav"
        print(f"[1/3] Extracting 16 kHz mono audio from {src.name}...")
        extract_wav(src, wav)

        print(f"[2/3] Transcribing with {model_path.name} (lang={args.lang}, threads={args.threads})...")
        json_path = run_whisper(whisper_cli, model_path, wav, td_path / "transcript", args.lang, args.threads, args.translate)
        words, detected_lang = parse_words(json_path)

    if not words:
        print("Warning: no speech detected in input.", file=sys.stderr)
        return 2

    groups = group_words(words, max_words=max_words, max_chars=max_chars)
    srt_path = args.out_dir / f"{stem}.srt"
    vtt_path = args.out_dir / f"{stem}.vtt"
    txt_path = args.out_dir / f"{stem}.txt"
    ass_path = args.out_dir / f"{stem}.ass"

    print(f"[3/3] Writing captions ({len(words)} words, {len(groups)} groups, lang={detected_lang})...")
    write_srt(groups, srt_path)
    write_vtt(groups, vtt_path)
    write_txt(words, txt_path)
    write_ass_word_highlight(groups, ass_path, args.aspect, args.font, args.accent, args.color, args.uppercase)

    print(f"  SRT: {srt_path}")
    print(f"  VTT: {vtt_path}")
    print(f"  TXT: {txt_path}")
    print(f"  ASS: {ass_path}")

    if args.burn:
        print(f"Burning captions -> {args.burn} ...")
        burn_video(src, ass_path, args.burn, args.bg)
        mb = args.burn.stat().st_size / (1024 * 1024)
        print(f"  MP4: {args.burn} ({mb:.2f} MB)")

    return 0


if __name__ == "__main__":
    sys.exit(main())
