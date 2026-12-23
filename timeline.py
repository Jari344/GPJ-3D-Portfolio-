#!/usr/bin/env python3
"""Master timeline, privacy blur windows, meme/SFX cues, and Romanized Hinglish subtitles."""
from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path

ROOT = Path("/data/data/com.termux/files/home/storage/shared/Video.")
WORK = ROOT / "work"
SCREEN_SRC = ROOT / "Screen_Recording_20261222_100404_Termux.mp4"
FACE_SRC = ROOT / "video_20261222_094123.mp4"
MEME_DIR = WORK / "memes"
MIXKIT_DIR = WORK / "sfx"
LOCAL_SFX_DIR = Path("/storage/emulated/0/EDITING/drive_assets/sfx")
ASSETS_DIR = WORK / "assets"
OUT_DIR = ROOT / "out"

# Exact email blur window & box on source 1152x720 screen recording (gamingplayerjarishorts@gmail.com row only)
EMAIL_BLUR = {
    "src_start": 108.5,
    "src_end": 307.6,
    "x": 182,
    "y": 162,
    "w": 348,
    "h": 22,
}

# Exact face square crop on auto-rotated 1920x800 face video (hides vivo watermark cleanly)
FACE_CROP = {"x": 640, "y": 0, "size": 760}

# Intro slide timing (right when he says "Aapko meri screen aa chuki hogi!")
INTRO_SLIDE_START = 27.10
INTRO_SLIDE_END = 27.95


@dataclass
class Segment:
    kind: str           # "intro", "intro_slide", "main", "speed", "meme"
    src_start: float
    src_end: float
    speed: float = 1.0
    meme_file: str = ""
    meme_gain_db: float = 0.0
    label: str = ""
    out_start: float = 0.0
    out_end: float = 0.0

    @property
    def out_dur(self) -> float:
        if self.kind == "meme":
            return self.src_end - self.src_start
        return (self.src_end - self.src_start) / self.speed


def build_raw_segments() -> list[Segment]:
    """Curated edit timeline preserving 100% of spoken content while cutting dead air."""
    # Major hand-placed speed ramps & meme cutaways (in source seconds)
    raw = [
        # --- INTRO: Large centered circle facecam ---
        Segment("intro", 0.00, 14.85, label="intro_hook"),
        Segment("meme", 0.00, 1.28, meme_file="jethalal_are_baap_re.mp4", meme_gain_db=-1.0, label="meme_are_baap_re"),
        Segment("intro", 14.90, 27.10, label="intro_promise"),
        Segment("intro_slide", 27.10, 27.95, label="intro_to_pip"),
        # --- STEP 1: AI WEBSITE ---
        Segment("main", 27.95, 46.80, label="step1_intro"),
        Segment("speed", 46.80, 91.20, speed=6.0, label="speed_folder_nav"),
        Segment("main", 91.20, 146.90, label="launch_agy"),
        # Tightened silent typing gap (6.9s -> 1.8s fast-forward)
        Segment("speed", 146.90, 153.80, speed=4.0, label="speed_type_1"),
        Segment("main", 153.80, 156.60, label="prompt_mid_1"),
        Segment("speed", 156.60, 160.70, speed=4.0, label="speed_type_2"),
        Segment("main", 160.70, 234.30, label="why_website_matters"),
        Segment("speed", 234.30, 238.10, speed=3.5, label="speed_type_3"),
        Segment("main", 238.10, 300.20, label="html_css_js_analogy"),
        # Prompt submitted! Keyboard smash meme!
        Segment("meme", 0.00, 2.35, meme_file="keyboard_smash.mp4", meme_gain_db=-2.0, label="meme_keyboard_smash"),
        Segment("main", 300.20, 306.50, label="generating_intro"),
        Segment("main", 308.40, 346.00, label="website_ready_files"),
        Segment("speed", 346.00, 350.10, speed=3.5, label="speed_zip_1"),
        Segment("main", 350.10, 374.00, label="spck_editor"),
        Segment("speed", 374.00, 392.70, speed=5.0, label="speed_open_preview"),
        Segment("main", 392.70, 402.30, label="preview_open"),
        # "Bande ne website to bahut pyaari banayi hai!"
        Segment("meme", 0.35, 2.65, meme_file="salman_wah_kya_scene.mp4", meme_gain_db=9.5, label="meme_wah_kya_scene"),
        Segment("main", 403.80, 433.25, label="tour_ember_olive"),
        # "AI bahut aage pahuch chuka hai bhai, hum peeche reh gaye!"
        Segment("meme", 1.45, 5.15, meme_file="jethalal_arey_wah.mp4", meme_gain_db=-2.0, label="meme_arey_wah"),
        Segment("main", 433.80, 457.10, label="tour_iframe_booking"),
        # --- STEP 2: GITHUB UPLOAD ---
        Segment("main", 459.00, 553.40, label="github_create_repo"),
        Segment("speed", 553.40, 563.20, speed=4.0, label="speed_file_select"),
        Segment("main", 563.20, 620.05, label="github_upload_assets"),
        # "GitHub ke commit ka matlab kuch aur hi hota hai!"
        Segment("meme", 0.40, 2.20, meme_file="huh_cat.mp4", meme_gain_db=-1.5, label="meme_huh_cat"),
        Segment("main", 621.40, 631.00, label="github_processing"),
        # --- STEP 3: VERCEL DEPLOY ---
        Segment("main", 631.00, 682.25, label="vercel_import"),
        Segment("speed", 682.25, 687.90, speed=4.0, label="speed_vercel_deploy"),
        Segment("main", 687.90, 713.70, label="site_deployed"),
        # Google search returns nothing for "xyz website"!
        Segment("meme", 0.00, 2.00, meme_file="lokesh_o_bhai_ye_kya_hai.mp4", meme_gain_db=0.0, label="meme_o_bhai"),
        Segment("main", 715.80, 764.00, label="why_google_missing"),
        # --- STEP 4: GOOGLE SEARCH CONSOLE ---
        Segment("main", 764.00, 829.00, label="gsc_add_property"),
        Segment("speed", 829.00, 832.00, speed=2.5, label="speed_gsc_gap"),
        Segment("main", 832.00, 913.30, label="gsc_verify_upload"),
        Segment("speed", 913.30, 915.90, speed=2.5, label="speed_outro_gap"),
        Segment("main", 915.90, 921.50, label="final_google_promise"),
        Segment("meme", 0.00, 1.03, meme_file="allu_arjun_bohot_aage.mp4", meme_gain_db=-1.0, label="meme_bohot_aage"),
        Segment("main", 921.80, 929.80, label="outro_bye"),
    ]

    # Compute exact output timestamps
    t = 0.0
    for seg in raw:
        seg.out_start = round(t, 4)
        t += seg.out_dur
        seg.out_end = round(t, 4)
    return raw


def src_to_out(src_t: float, segs: list[Segment]) -> float | None:
    """Map a source timestamp to output timestamp (returns None if trimmed out)."""
    for seg in segs:
        if seg.kind == "meme":
            continue
        if seg.src_start <= src_t <= seg.src_end:
            return seg.out_start + (src_t - seg.src_start) / seg.speed
    return None


def get_chapter_pills(segs: list[Segment]) -> list[tuple[float, float, str]]:
    """Return (out_start, out_end, png_filename) for STEP 1..4 pop-in pills."""
    specs = [
        (28.3, "step_1.png", 6.0),
        (459.4, "step_2.png", 6.0),
        (631.4, "step_3.png", 6.0),
        (775.4, "step_4.png", 6.0),
    ]
    out = []
    for st, png, dur in specs:
        ot = src_to_out(st, segs)
        if ot is not None:
            out.append((ot, ot + dur, png))
    return out


def get_overlays(segs: list[Segment]) -> list[dict]:
    """Green-screen / VFX overlays layered over main footage."""
    res = []
    ot = src_to_out(688.2, segs)
    if ot is not None:
        res.append({
            "kind": "chromakey",
            "file": str(MEME_DIR / "cat_thumbs_up_gs.mp4"),
            "out_start": ot,
            "dur": 3.4,
            "x": 1520,
            "y": 640,
            "h": 410,
            "vol": 0.25,
        })
    return res


def get_sfx_events(segs: list[Segment]) -> list[tuple[float, str, float]]:
    """Return (out_time, file_path, gain_db) for Mixkit + local SFX."""
    ev: list[tuple[float, str, float]] = []

    def add(out_t: float | None, name: str, gain_db: float = -8.0, local: bool = False) -> None:
        if out_t is None or out_t < 0:
            return
        p = (LOCAL_SFX_DIR if local else MIXKIT_DIR) / name
        if p.is_file():
            ev.append((out_t, str(p), gain_db))

    # Intro hook pop
    add(0.15, "pop_explainer.mp3", -6.0)
    # Before/after each meme + transitions
    for seg in segs:
        if seg.label == "meme_are_baap_re":
            add(seg.out_start - 0.12, "whoosh_fast.mp3", -11.0)
        elif seg.label == "intro_to_pip":
            add(seg.out_start - 0.08, "whoosh_cinematic.mp3", -7.0)
            add(seg.out_end - 0.05, "pop_explainer.mp3", -6.0)
        elif seg.label == "speed_folder_nav":
            add(seg.out_start, "tech_slide.mp3", -10.0)
            add(seg.out_start + 0.1, "keyboard.wav", -14.0, local=True)
        elif seg.label == "speed_type_1":
            add(seg.out_start, "keyboard.wav", -15.0, local=True)
        elif seg.label == "speed_open_preview":
            add(seg.out_start, "whoosh_swoosh.mp3", -10.0)
        elif seg.label == "meme_keyboard_smash":
            add(seg.out_end - 0.1, "sweep_magic.mp3", -11.0)
        elif seg.label == "meme_wah_kya_scene":
            add(seg.out_start - 0.10, "pop_msg.mp3", -10.0)
        elif seg.label == "meme_arey_wah":
            add(seg.out_start - 0.12, "whoosh_fast.mp3", -11.0)
        elif seg.label == "github_create_repo":
            add(seg.out_start + 0.05, "tech_alert.mp3", -12.0)
        elif seg.label == "meme_huh_cat":
            add(seg.out_start - 0.05, "boing.mp3", -10.0)
        elif seg.label == "vercel_import":
            add(seg.out_start + 0.05, "tech_slide.mp3", -10.0)
        elif seg.label == "speed_vercel_deploy":
            add(seg.out_start, "tech_glitch.mp3", -13.0)
        elif seg.label == "site_deployed":
            add(seg.out_start + 0.1, "tech_bleep_ok.mp3", -7.0)
            add(seg.out_start + 0.2, "sweep_magic.mp3", -11.0)
        elif seg.label == "gsc_add_property":
            add(seg.out_start + 0.05, "tech_slide.mp3", -10.0)
        elif seg.label == "meme_bohot_aage":
            add(seg.out_end - 0.1, "applause_laugh.mp3", -14.0)

    # Highlight pop for "mera jugaad hai bhaiya!"
    add(src_to_out(115.0, segs), "pop_msg.mp3", -9.0)
    return ev


# Curated Romanized Hinglish subtitles mapped from exact listened source timestamps.
# Use *word* around punchy keywords to highlight them in electric yellow!
RAW_SUBTITLES: list[tuple[float, float, str]] = [
    # --- INTRO (0 - 27.1s) ---
    (0.8, 2.1, "Hello *everyone!*"),
    (2.3, 4.9, "Toh kaise ho aap sab? Swagat hai *nayi video* mein!"),
    (5.1, 8.0, "Aaj ki is video mein main tumko *sikhaunga*"),
    (8.3, 10.8, "apne business ke liye *khud se* website kaise banayein!"),
    (11.3, 14.8, "Kai log *hazaaron laakhon* rupaye charge karte hain!"),
    (15.8, 18.9, "Par itne rupaye hain kiske paas? *Naye businessman* ke paas?"),
    (19.3, 22.9, "Isi liye ye tutorial hai — na *coding* lagegi,"),
    (23.1, 24.6, "na *GitHub* jhanjhat lagega!"),
    (24.8, 27.0, "Har cheez *step-by-step* dikhegi!"),
    # --- STEP 1: TERMUX & AI ---
    (27.3, 29.4, "Aapko meri *screen* aa chuki hogi!"),
    (30.0, 34.8, "Sabse pehla step hai: *AI se* website banana!"),
    (35.0, 38.8, "Koi bhi AI use kar sakte ho — main use karunga *Antigravity!*"),
    (39.0, 46.2, "Pehle main us *folder* mein chala jata hoon CLI ke liye!"),
    (91.7, 96.0, "Main folder mein aa chuka hoon!"),
    (96.1, 100.5, "Ab main *agy* command daal kar CLI kholunga!"),
    (100.8, 104.5, "Update puch raha hai — ye step *mandatory* nahi hai."),
    (104.6, 109.5, "Tum *ChatGPT* ya *Claude Code* bhi use kar sakte ho!"),
    (109.6, 113.8, "PC hai toh *Claude Code* meri recommendation hai!"),
    (114.0, 119.5, "Nahi hai? Main *jugaad* karke phone mein chala raha hoon!"),
    (119.6, 124.2, "Alag video chahiye toh *comment* mein bata dena!"),
    (124.5, 128.9, "Ab dekho main isko *prompt* kya deta hoon:"),
    (131.1, 136.5, "'Make me a *business website* for my restaurant'"),
    (136.6, 146.9, "Yahan aap apna *business prompt* daal sakte ho!"),
    (160.7, 166.5, "Waise website *kaam kya* aati hai? Pehle ye samjho!"),
    (166.6, 173.5, "City wale log toh aa sakte hain — par maan lo"),
    (173.6, 180.5, "koi *Mumbai* se aaya hai tumhare shehar mein!"),
    (180.6, 188.0, "Wo Google pe search karega: *menu* kya hai?"),
    (188.1, 195.0, "*Ratings* aur *reviews* kaise hain? Website kaisi hai?"),
    (195.1, 203.0, "Google Maps + ek *achhi website* = zyada customers!"),
    (203.1, 211.5, "Online trust aur *business growth* ka sabse bada advantage!"),
    (217.9, 224.0, "Prompt mein add karo: *menu, about, photos*"),
    (224.5, 234.2, "jo bhi sections chahiye woh sab *likh do!*"),
    (238.1, 245.0, "Ab ye last line *yaad rakhna:*"),
    (245.2, 253.0, "'Make using *HTML, CSS* and *JavaScript*'"),
    (258.1, 265.0, "Front-end ke liye *3 languages* use hoti hain:"),
    (265.2, 272.5, "*HTML* = body ka *skeleton* (structure)!"),
    (272.6, 279.5, "*CSS* = kapde aur *design* (khoobsurti)!"),
    (279.6, 286.0, "Jaise ye headphone ke *cover* ke bina boring lagta hai!"),
    (286.1, 294.0, "Aur *JavaScript* = uska *dimaag* (actions aur logic)!"),
    (294.2, 300.0, "Chalo ab ye *prompt* enter kar deta hoon!"),
    (300.3, 306.4, "Thodi der mein website *generate* ho jayegi!"),
    # --- WEBSITE GENERATED ---
    (308.4, 314.5, "Boom! *Antigravity* ne website bana kar de di!"),
    (314.6, 320.3, "Ab chalte hain *File Explorer* mein!"),
    (322.2, 333.0, "Main in sab files ko *ZIP* kar leta hoon"),
    (336.2, 345.9, "taaki *code editor* mein ek baar mein khul sake!"),
    (350.3, 353.5, "Click -> *Compress* folder!"),
    (356.6, 366.0, "Coding ke liye main *Spck Editor* use karta hoon"),
    (366.1, 374.0, "kyunki phone pe iska *experience* best hai!"),
    (392.7, 398.0, "Ab *index.html* khol ke dekhte hain kaisi bani hai!"),
    (398.2, 402.2, "Bande ne website to *bahut pyaari* banayi hai!"),
    (403.8, 412.0, "*About section* dekho... aur ye hai *Menu section!*"),
    (412.1, 419.5, "*Book Table* booking section bhi bana diya!"),
    (419.6, 427.0, "Itni mast *AI-generated images* daal di — lag hi nahi raha!"),
    (427.1, 433.2, "*AI bahut aage* pahunch chuka hai bhai, hum peeche reh gaye!"),
    (433.8, 441.5, "*Reviews section*, Google *map iframe* bhi laga diya!"),
    (441.6, 450.0, "Copy address, opening hours, *reservation form* — sab kuch!"),
    (450.1, 457.0, "Ab chalte hain jahan code *upload* karna hai!"),
    # --- STEP 2: GITHUB ---
    (459.0, 466.0, "Sabse pehle kholo *GitHub!*"),
    (466.1, 474.5, "Log bolenge terminal mein ye karo, wo karo — *Cool down!*"),
    (475.0, 483.0, "Main sabse *easy* tarika batata hoon!"),
    (483.1, 494.5, "Upar *'+' icon* pe click karke *New Repository* kholo!"),
    (494.6, 502.5, "Repo ka naam daalo — jaise *xyz-website!*"),
    (505.9, 511.5, "*Add README* pe tick kar do!"),
    (511.6, 521.5, "Na git push, na git commit — bilkul *simple* hai!"),
    (522.0, 530.5, "Ab *Add File -> Upload Files* pe click karo!"),
    (530.6, 542.5, "PC pe drag-and-drop karo ya phone se *select* karo!"),
    (545.2, 553.2, "Main sab files *Select All* karke upload kar deta hoon!"),
    (563.2, 571.0, "Saare files *ek baar mein* add ho jayenge!"),
    (571.1, 581.0, "Ab *assets* folder ki photos bhi select all karo!"),
    (581.1, 587.0, "Upload hone mein thoda *time* lega!"),
    (589.3, 597.5, "Jaldi ho ja bhai — saari *photos* aa rahi hain!"),
    (597.6, 606.0, "Ab click karo *Commit Changes!*"),
    (606.1, 613.5, "Ha! Ye relationship wala *commit* nahi hai!"),
    (613.6, 619.9, "GitHub mein *commit* ka matlab files *save* karna hota hai!"),
    (621.4, 629.5, "GitHub account banana bahut *easy* hai!"),
    # --- STEP 3: VERCEL ---
    (630.5, 639.0, "Ab kholo *Vercel* aur *Create New Project!*"),
    (639.1, 648.0, "Vercel ko apne *GitHub account* se login karna!"),
    (648.1, 657.0, "Tumhari repos yahan dikh jayengi — bas *Import* click karo!"),
    (657.1, 665.5, "Website ka naam rakho — *baaki mat chhedo!*"),
    (665.6, 675.0, "Back-end aur env variables aage ke level mein aata hai."),
    (675.1, 682.1, "Private OTP verify karke wapas aata hoon..."),
    (688.0, 695.5, "*BAM!* Website *deploy* ho chuki hai!!"),
    (695.6, 703.5, "Visit karke dekho — live *URL* mil gaya hai!"),
    (703.6, 709.5, "Ab Google pe search karte hain *'xyz website'*..."),
    (709.6, 713.6, "Arrey... *kuch aa hi nahi raha!*"),
    (715.8, 725.5, "Kyunki abhi *Google ko batana* baaki hai ki site live hai!"),
    (725.6, 738.0, "Jaise main search karunga *'Jari Portfolio'* —"),
    (738.1, 751.5, "dekho sabse *upar* meri site aati hai!"),
    (751.6, 763.8, "Kyunki maine usko Google mein *submit* kar rakha hai!"),
    # --- STEP 4: GOOGLE SEARCH CONSOLE ---
    (764.0, 774.5, "Portfolio aur projects *sab dikhta hai* Google pe!"),
    (775.0, 784.0, "Ab kholo *Google Search Console* aur login karo!"),
    (784.1, 793.5, "Left *3-bars menu* -> *Add Property* pe click karo!"),
    (793.6, 804.0, "Domain nahi — *URL Prefix* select karo!"),
    (804.1, 814.5, "Vercel wala *URL paste* karo aur *Continue* dabao!"),
    (814.6, 824.0, "Ab *HTML file* download karo (sabse easy method)!"),
    (824.1, 828.9, "Ab wapas *GitHub repo* kholo!"),
    (832.0, 843.0, "*Add File -> Upload Files* pe jao!"),
    (843.1, 853.0, "Wo HTML verification file *upload* kar do!"),
    (853.1, 858.0, "Aur dabao *Commit Changes!*"),
    (858.1, 868.5, "2 second ruk kar wapas Search Console mein..."),
    (868.6, 879.0, "Click karo *VERIFY!* — aur *Ownership Verified!*"),
    (879.1, 895.0, "Ab Google is site ka *data & clicks* track karega!"),
    (895.1, 913.0, "Kuch dino mein Google pe *search ranking* aa jayegi!"),
    (915.9, 921.4, "Aur tumhari website *Google par* dikhne lagegi!"),
    (921.8, 926.2, "Toh aaj ki is video mein *bas itna hi!*"),
    (926.3, 929.7, "Milte hain *next video* mein — tab tak ke liye bye!"),
]


def _fmt_ass_time(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    cs = int(round((sec - int(sec)) * 100))
    if cs >= 100:
        cs = 0
        s += 1
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"


def _fmt_srt_time(sec: float) -> str:
    sec = max(0.0, sec)
    h = int(sec // 3600)
    m = int((sec % 3600) // 60)
    s = int(sec % 60)
    ms = int(round((sec - int(sec)) * 1000))
    if ms >= 1000:
        ms = 0
        s += 1
    return f"{h:02d}:{m:02d}:{s:02d},{ms:03d}"


def _ass_highlight(text: str) -> str:
    """Convert *word* markers into electric yellow Techno Gamerz pop highlights."""
    parts = text.split("*")
    out = []
    for i, part in enumerate(parts):
        if not part:
            continue
        if i % 2 == 1:
            out.append(r"{\c&H000AD6FF&\b1}" + part + r"{\c&H00FFFFFF&\b1}")
        else:
            out.append(part)
    return "".join(out)


def write_subtitles(segs: list[Segment], ass_path: Path, srt_path: Path, max_out_t: float | None = None,
                    play_res: tuple[int, int] = (1920, 1080)) -> int:
    pw, ph = play_res
    sx = pw / 1920.0
    sy = ph / 1080.0
    fs_main = max(24, int(round(50 * sy)))
    fs_intro = max(24, int(round(54 * sy)))
    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {pw}
PlayResY: {ph}
WrapStyle: 0
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Main,Droid Sans,{fs_main},&H00FFFFFF,&H000AD6FF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,{max(2, int(round(5*sy)))},{max(1, int(round(2*sy)))},2,{int(round(300*sx))},{int(round(120*sx))},{int(round(48*sy))},1
Style: Intro,Droid Sans,{fs_intro},&H00FFFFFF,&H000AD6FF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,{max(2, int(round(5*sy)))},{max(1, int(round(2*sy)))},2,{int(round(100*sx))},{int(round(100*sx))},{int(round(46*sy))},1

[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text
"""
    intro_end_out = src_to_out(INTRO_SLIDE_START, segs) or 28.0
    events_ass = []
    events_srt = []
    idx = 0
    for st, en, txt in RAW_SUBTITLES:
        ost = src_to_out(st, segs)
        oen = src_to_out(en, segs)
        if ost is None and oen is None:
            continue
        if ost is None:
            ost = src_to_out(min(st + 0.5, en), segs)
        if oen is None:
            oen = (ost + (en - st)) if ost is not None else None
        if ost is None or oen is None or oen <= ost + 0.1:
            continue
        if max_out_t is not None:
            if ost >= max_out_t:
                continue
            oen = min(oen, max_out_t)
        style = "Intro" if ost < intro_end_out else "Main"
        ass_txt = _ass_highlight(txt)
        events_ass.append(f"Dialogue: 0,{_fmt_ass_time(ost)},{_fmt_ass_time(oen)},{style},,0,0,0,,{{\\fad(90,90)}}{ass_txt}")
        idx += 1
        plain = txt.replace("*", "")
        events_srt.append(f"{idx}\n{_fmt_srt_time(ost)} --> {_fmt_srt_time(oen)}\n{plain}\n")

    ass_path.write_text(header + "\n".join(events_ass) + "\n", encoding="utf-8")
    srt_path.write_text("\n".join(events_srt), encoding="utf-8")
    return idx


if __name__ == "__main__":
    segs = build_raw_segments()
    total = segs[-1].out_end
    print(f"Total segments: {len(segs)}, Final duration: {total:.2f}s ({total/60:.2f} min)")
    for s in segs:
        print(f"  [{s.out_start:6.2f} -> {s.out_end:6.2f}] ({s.out_dur:5.2f}s) {s.kind:11s} {s.label:22s} src={s.src_start:.2f}-{s.src_end:.2f} x{s.speed:.1f}")
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    n = write_subtitles(segs, WORK / "subtitles.ass", OUT_DIR / "Final_Business_Website_AI_Tutorial.srt")
    print(f"Wrote {n} Hinglish subtitle cues.")
    json.dump([s.__dict__ for s in segs], open(WORK / "timeline.json", "w"), indent=2)
