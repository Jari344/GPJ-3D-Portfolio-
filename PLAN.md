# Video Plan — "AI Sochta Hai ya Predict Karta Hai?"

## Brief
- **Goal**: Explain in clear Hinglish that AI is a pattern-recognition & next-word prediction system, not a conscious human-like brain.
- **Audience**: Hindi/Hinglish-speaking mobile viewers interested in AI, tech, and productivity.
- **Platform**: YouTube Shorts / Instagram Reels / TikTok (`9:16`, `1080x1920`, 30 fps, H.264 + AAC).
- **Length**: `131.22 s` (anchored to `Ai.m4a`, normalized to `-14 LUFS`).
- **Tone**: Dark monochrome editorial tech documentary — crisp, sharp, high contrast, zero clutter.

## Visual System
- **Palette**: Graphite `#0B0E14` · Warm ink `#F5F2EB` · Signal cyan `#38BDF8` · Editorial amber `#F5B731` · Myth red `#EF4444` · Reality green `#22C55E`
- **Font**: `Source Sans Pro` Bold / SemiBold (`/system/fonts/`)
- **Safe zones**: Hero visuals `y=170..1180`, captions `y≈1270..1410` (`MarginV=510`, right clear `120 px`, bottom clear `380 px`)

## Scene Timeline (aligned to Whisper + silencedetect)
| # | Time (s) | Line / Beat | Background (Drive) | Hero Visual / Character (Drive) | SFX (Drive) |
|---|---|---|---|---|---|
| 1 | 0.0–6.1 | Hook: "Kya aapko lagta hai AI ek robot hai?" | `black_topo.mp4` | `contemplative.png` + bold hook card "AI = ROBOT ?" | `whoosh_slow.wav` |
| 2 | 6.1–8.8 | "Jo sochta hai jaise insaan sochta hai?" | `black_topo.mp4` | `audience_1.png` + pulsing question badge | `ticking.wav` |
| 3 | 8.8–11.5 | "Chaliye aaj is confusion ko clear karte hain" | `grid_motion.mp4` | `breaking_chains.png` + "MYTH BUSTED" stamp | `whoosh_fast.wav` + `flare_1` |
| 4 | 11.5–15.5 | "AI = Artificial Intelligence" | `grid_motion.mp4` | Kinetic title card `A.I.` -> `ARTIFICIAL INTELLIGENCE` | `slice_ring.wav` |
| 5 | 15.5–21.7 | "Bahut bada pattern recognition system" | `grid_motion.mp4` | Animated neural node-network GFX + "PREDICT, NOT THINK" | `gears.wav` |
| 6 | 21.7–28.6 | "Phone keyboard agla word suggest karta hai" | `grey_topo.mp4` | `cellphone.png` + live autocomplete UI bar GFX | `keyboard.wav` + `click.wav` |
| 7 | 28.6–36.4 | "Train kiya jaata hai — text, images, code" | `black_topo.mp4` | `books_light.png` + 3 stacked data pills (Text/Images/Code) | `whoosh_fast.wav` + `shutter.wav` |
| 8 | 36.4–45.1 | "Patterns seekhta hai — Learning" | `grid_motion.mp4` | Q -> A pattern mapping diagram card | `paper.wav` |
| 9 | 45.1–52.9 | "No feelings, sirf mathematical patterns" | `black_topo.mp4` | `contemplative.png` + cross-out feelings vs MATH MATRIX | `whoosh_slow.wav` |
| 10 | 52.9–64.9 | "ChatGPT emotional cheez doge..." | `grey_topo.mp4` | Chat bubble UI GFX + "0% EMOTION / 100% MATH" meter | `keyboard.wav` + `click.wav` |
| 11 | 64.9–73.6 | "Har word ke baad next most likely word" | `grid_motion.mp4` | Live probability bar chart (`next word` bars!) | `ticking.wav` |
| 12 | 73.6–83.1 | "Fast & accurate — statistics & probability" | `neon_light.mp4` | Big stat ring `98.4% LIKELY` + "STATISTICS" card | `riser.wav` + `film_burn_14` |
| 13 | 83.1–91.1 | "Myth vs Reality — MYTH" | `black_topo.mp4` | `battle_self.png` + red `MYTH` card (Conscious? Emotions?) | `slice_ring.wav` |
| 14 | 91.1–101.5 | "REALITY — no hunger, fear, happiness" | `black_topo.mp4` | Green `REALITY` card + 4 crossed icons (Hunger/Fear/Joy/Mood) | `whoosh_fast.wav` |
| 15 | 101.5–107.8 | "Coding, Writing, Design, Research" | `grid_motion.mp4` | `business_man.png` + 2×2 animated use-case grid | `click.wav` + `shutter.wav` |
| 16 | 107.8–114.6 | "Repetitive patterns bahut fast pehchaan leta hai" | `neon_light.mp4` | Dual speed meter: AI SPEED vs HUMAN | `gears.wav` |
| 17 | 114.6–119.5 | "Creativity, judgment, real-world decisions — insaan" | `grey_topo.mp4` | `controlling_hand.png` + 3 emerald badges | `whoosh_slow.wav` |
| 18 | 119.5–126.5 | "Agli baar: Nahi, AI predict karta hai" | `black_topo.mp4` | `confident.png` + kinetic stamp `NOT THINK -> PREDICT` | `whoosh_fast.wav` + `flare_1` |
| 19 | 126.5–131.2 | Outro: "Yeh difference samajhna zaroori hai" | `black_topo.mp4` | Minimalist end-card hold + fade out | `slice_ring.wav` |

## Assets Used
- Source narration: `Ai.m4a` (read-only)
- Drive backgrounds, SFX, GFX transitions, and Viral Characters from `drive_assets/` (sourced from user-provided Google Drive folder `1WThOjJi3gUIMaukGYnp38WpHzIJx-cx2`).
- Captions: Whisper-timed (`whisper.cpp` `ggml-base.bin`) + proofread Romanized Hinglish (`captions/Ai_clean.{srt,vtt,ass}`).
