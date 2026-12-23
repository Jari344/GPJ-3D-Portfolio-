#!/usr/bin/env python3
"""Build proofread, Whisper-aligned Hinglish captions (SRT, VTT, ASS word-highlight).

Anchors every phrase to the real speech timestamps detected by whisper.cpp
and FFmpeg silencedetect on Ai.m4a, keeping captions accurate and readable.
"""

from __future__ import annotations

from pathlib import Path


# (start_s, end_s, proofread Hinglish phrase)
SEGMENTS: list[tuple[float, float, str]] = [
    (0.08, 3.60, "Kya aapko lagta hai"),
    (3.98, 6.10, "AI ek robot hai,"),
    (6.18, 8.43, "jo sochta hai jaise insaan?"),
    (8.82, 11.10, "Chaliye aaj is confusion ko clear karte hain."),
    (11.51, 13.45, "AI actually kya hai?"),
    (13.50, 15.26, "AI matlab Artificial Intelligence."),
    (15.61, 19.44, "Asal mein yeh ek bahut bada pattern recognition system hai."),
    (19.51, 21.70, "Yeh sochta nahi, yeh predict karta hai."),
    (21.74, 24.45, "Jaise aapka phone keyboard agla word suggest karta hai,"),
    (24.50, 28.54, "bas usi cheez ko AI advanced level pe karta hai."),
    (28.61, 31.15, "AI model ko train kiya jaata hai"),
    (31.55, 33.75, "laakhon karodon examples pe —"),
    (33.80, 36.25, "jaise text, images, code."),
    (36.30, 38.00, "Yeh data se pattern seekhta hai:"),
    (38.38, 41.79, "is tarah ke sawaal ka is tarah ka jawaab dena hai."),
    (42.26, 44.75, "Isko hum learning kehte hain."),
    (45.20, 47.74, "Lekin yeh insaani learning jaisa nahi hota."),
    (47.81, 50.85, "Koi feeling ya understanding nahi hoti,"),
    (50.90, 52.66, "sirf mathematical patterns."),
    (53.01, 56.14, "Jaise ChatGPT mein agar aap"),
    (56.69, 58.70, "koi emotional cheez doge, woh nahi manega."),
    (59.10, 61.25, "Kyunki uske paas emotions nahi hain —"),
    (61.30, 64.58, "sirf mathematical patterns hain."),
    (65.15, 67.38, "Jab aap AI se kuch poochte ho,"),
    (67.45, 71.81, "yeh har word ke baad most likely word predict karta hai,"),
    (71.89, 73.39, "ek time pe ek word."),
    (73.77, 76.15, "Aur yeh itna fast aur accurate hota hai,"),
    (76.20, 78.63, "lagta hai jaise yeh samajh raha hai."),
    (79.01, 82.13, "Lekin real mein yeh statistics aur probability hoti hai."),
    (83.30, 86.75, "Myth vs Reality!"),
    (86.82, 88.71, "Myth: AI conscious hai."),
    (89.07, 91.06, "AI ko emotions hain."),
    (91.12, 95.64, "Reality: AI data se seekhe patterns reproduce karta hai."),
    (95.71, 97.90, "Na bhookh lagti hai, na darr lagta hai,"),
    (97.95, 100.30, "na khushi hoti hai, na koi emotion."),
    (100.35, 103.00, "AI kis kis kaam aata hai?"),
    (103.05, 104.25, "Coding ke kaam aata hai."),
    (104.30, 105.45, "Writing ke kaam aata hai."),
    (105.50, 107.74, "Design aur research ke liye kaam aata hai."),
    (107.81, 110.62, "Aur in sab mein insaanon ki madad karta hai,"),
    (110.68, 112.86, "kyunki yeh repetitive patterns"),
    (112.90, 114.58, "bahut fast pehchaan leta hai."),
    (114.64, 116.10, "Lekin creativity, judgment,"),
    (116.15, 117.75, "aur real-world decisions"),
    (117.80, 119.46, "abhi bhi insaan leta hai."),
    (119.53, 121.55, "To agli baar jab koi kahe"),
    (121.60, 122.90, "\"AI sochta hai\","),
    (122.95, 124.50, "aap bata sakte ho:"),
    (124.55, 125.20, "\"Nahi,"),
    (125.25, 126.55, "AI predict karta hai.\""),
    (126.60, 129.12, "Aur yeh difference samajhna zaroori hai."),
]


def fmt_srt(s: float) -> str:
    ms = max(0, round(s * 1000))
    h, r = divmod(ms, 3_600_000)
    m, r = divmod(r, 60_000)
    sec, milli = divmod(r, 1000)
    return f"{h:02d}:{m:02d}:{sec:02d},{milli:03d}"


def fmt_vtt(s: float) -> str:
    return fmt_srt(s).replace(",", ".")


def fmt_ass(s: float) -> str:
    cs = max(0, round(s * 100))
    h, r = divmod(cs, 360_000)
    m, r = divmod(r, 6_000)
    sec, c = divmod(r, 100)
    return f"{h}:{m:02d}:{sec:02d}.{c:02d}"


def chunk_phrase(start: float, end: float, text: str, max_words: int = 4, max_chars: int = 23) -> list[tuple[float, float, list[str]]]:
    words = text.split()
    groups: list[list[str]] = []
    cur: list[str] = []
    cur_len = 0
    for w in words:
        if cur and (len(cur) >= max_words or cur_len + 1 + len(w) > max_chars):
            groups.append(cur)
            cur = []
            cur_len = 0
        cur.append(w)
        cur_len += len(w) + (1 if cur_len else 0)
    if cur:
        groups.append(cur)

    # Weight timing proportionally by character length (+1 for natural syllable floor)
    total_w = sum(max(2, len(w) + 1) for g in groups for w in g)
    dur = max(0.3, end - start)
    t = start
    out: list[tuple[float, float, list[str]]] = []
    for g in groups:
        gw = sum(max(2, len(w) + 1) for w in g)
        g_end = t + dur * (gw / total_w)
        out.append((t, g_end, g))
        t = g_end
    if out:
        out[-1] = (out[-1][0], end, out[-1][2])
    return out


def main() -> None:
    out_dir = Path("/data/data/com.termux/files/home/storage/shared/EDITING/captions")
    out_dir.mkdir(parents=True, exist_ok=True)

    cues: list[tuple[float, float, list[str]]] = []
    for s, e, txt in SEGMENTS:
        cues.extend(chunk_phrase(s, e, txt))

    # Write SRT & VTT
    srt_lines: list[str] = []
    vtt_lines: list[str] = ["WEBVTT\n"]
    for i, (s, e, words) in enumerate(cues, 1):
        txt = " ".join(words)
        srt_lines.append(f"{i}\n{fmt_srt(s)} --> {fmt_srt(e)}\n{txt}\n")
        vtt_lines.append(f"{fmt_vtt(s)} --> {fmt_vtt(e)}\n{txt}\n")
    (out_dir / "Ai_clean.srt").write_text("\n".join(srt_lines), encoding="utf-8")
    (out_dir / "Ai_clean.vtt").write_text("\n".join(vtt_lines), encoding="utf-8")

    # Write ASS with word-by-word warm amber highlight (#F5B731 -> BGR &H0031B7F5)
    primary = "&H00EBF2F5"  # #F5F2EB warm white
    accent = "&H0031B7F5"   # #F5B731 editorial amber
    header = (
        "[Script Info]\n"
        "ScriptType: v4.00+\n"
        "PlayResX: 1080\n"
        "PlayResY: 1920\n"
        "WrapStyle: 0\n"
        "ScaledBorderAndShadow: yes\n\n"
        "[V4+ Styles]\n"
        "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,"
        "Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,"
        "Alignment,MarginL,MarginR,MarginV,Encoding\n"
        f"Style: Default,Source Sans Pro,72,{primary},{accent},&H00080A0F,&H96080A0F,"
        "-1,0,0,0,100,100,0.5,0,1,6,3,2,80,120,490,1\n\n"
        "[Events]\n"
        "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n"
    )
    events: list[str] = []
    for s, e, words in cues:
        weights = [max(2, len(w) + 1) for w in words]
        tw = sum(weights)
        dur = max(0.2, e - s)
        wt = s
        for idx, (w, wg) in enumerate(zip(words, weights)):
            w_end = e if idx == len(words) - 1 else wt + dur * (wg / tw)
            parts = []
            for j, w2 in enumerate(words):
                safe = w2.replace("{", "\\{").replace("}", "\\}")
                if j == idx:
                    parts.append(f"{{\\c{accent}&\\fscx108\\fscy108}}{safe}{{\\c{primary}&\\fscx100\\fscy100}}")
                else:
                    parts.append(safe)
            events.append(f"Dialogue: 0,{fmt_ass(wt)},{fmt_ass(w_end)},Default,,0,0,0,,{' '.join(parts)}")
            wt = w_end

    (out_dir / "Ai_clean.ass").write_text(header + "\n".join(events) + "\n", encoding="utf-8")
    print(f"Wrote {len(cues)} cues, {len(events)} word-highlight events -> {out_dir}/Ai_clean.{{srt,vtt,ass}}")


if __name__ == "__main__":
    main()
