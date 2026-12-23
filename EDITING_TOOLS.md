# Installed Editing & Whisper Toolkit

Quick reference for everything installed on this Termux device and in this folder.

## Speech-to-Text & Captions (Offline Whisper)
- **Binary**: `whisper-cli` (native ARM64 `whisper.cpp` with `dotprod` + `FMA` + `FP16`)
- **Model**: `~/.local/share/whisper.cpp/models/ggml-base.bin` (multilingual: English, Hindi, Urdu, Arabic, etc.)
- **One-command caption tool**: `tools/whisper_captions.py`
  ```bash
  # Generate .srt, .vtt, .txt, and word-highlight .ass captions
  python3 tools/whisper_captions.py Ai.m4a --lang hi --aspect 9:16

  # Burn captions directly onto a video (never overwrites input)
  python3 tools/whisper_captions.py clip.mp4 --burn out/clip_captioned.mp4 --aspect 9:16

  # Turn audio + looping motion background into a captioned Short
  python3 tools/whisper_captions.py Ai.m4a --bg drive_assets/bg/black_topo.mp4 --burn out/short.mp4
  ```
- **Note on "WhisperFlow"**: The commercial *Wispr Flow* voice-dictation app is a separate Android Play Store app, and the PyPI `whisperflow` package depends on desktop `PyAudio` + `torch`. This native `whisper.cpp` setup runs Whisper locally and fast on Android/Termux with word-level timestamps and zero PyTorch bloat.

## Procedural Motion Backgrounds
- **Generator**: `tools/motion_bg.py` (seamless-looping 9:16 / 16:9 / 1:1 MP4 backgrounds)
  ```bash
  python3 tools/motion_bg.py --list
  python3 tools/motion_bg.py --style obsidian-mesh --aspect 9:16 --duration 8 --out backgrounds/obsidian_9x16.mp4
  ```
- **Downloaded Google Drive Assets** (`drive_assets/`):
  - `bg/`: `black_topo.mp4`, `grid_motion.mp4`, `grey_topo.mp4`, `neon_light.mp4` (4K 9:16 vertical)
  - `sfx/`: 10 WAV sound effects (whooshes, riser, shutter, keyboard, click, gears, slice ring, ticking, paper)
  - `gfx/`: `flare_1.mp4`, `film_burn_14.mp4`
  - `characters/`: 9 high-res transparent-RGBA Viral Character cutouts

## Core Editing CLI & Python Packages
- **Video/Audio CLI**: `ffmpeg 9.1` (x264, x265, vpx, aom, svtav1, libass, harfbuzz, fribidi, loudnorm, xfade, frei0r), `ffprobe`, `sox`, `rubberband`, `mediainfo`, `magick` (ImageMagick 7.1), `rsvg-convert`, `jq`, `yt-dlp`, `gdown`, `cmake`, `ninja`, `fontconfig`
- **Python Libraries**: `moviepy 2.1.2` (set `IMAGEIO_FFMPEG_EXE=$(which ffmpeg)`), `opencv-python 5.1.0`, `scipy 1.18.1`, `numpy 2.5.5`, `pillow 13.0.0`, `scenedetect 0.7.4`, `pysubs2 1.9.1`, `webvtt-py 1.0.0`, `srt 3.5.3`, `soundfile 0.14.0`, `edge-tts 7.4.2`

## Current Video Project (`project_ai/`)
- `PLAN.md` — 19-scene timeline & visual system
- `build_captions.py` — generates proofread Whisper-aligned `captions/Ai_clean.{srt,vtt,ass}`
- `build_audio.py` — cleans voice, 2-pass normalizes to `-14 LUFS`, mixes Drive SFX + ambient bed -> `project_ai/build/master_mix.m4a`
- `build_video.py` — renders `out/AI_Explainer_Short.mp4` (`--preview` builds a 19-scene contact sheet)
