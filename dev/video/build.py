# -*- coding: utf-8 -*-
"""Build the YouTube videos, subtitles, thumbnails and descriptions.

Requires (any Python 3.9+):  pip install edge-tts imageio-ffmpeg pillow
Run the capture script (QGIS Python) for zh_TW and en first.

  python dev/video/build.py zh_TW en                       (feature video 1.4: script.py, capture.py)
  python dev/video/build.py --script script_c22 zh_TW en   (tutorial on sample c22: script_c22.py, capture_c22.py)
  python dev/video/build.py --script script_c22 --thumbs zh_TW en   (thumbnails only)

A script module defines SCENES, VOICES, RATES, TITLE, FOOTER, GITHUB, PLUGINS and optionally BUILD_SUBDIR (work and
asset folder under video/build), OUT_NAME (file names in video/), THUMB, THUMB_NAME, VERSION (shown on the
thumbnail; default: the plugin's metadata.txt), DESC and UNIT_COL.
"""
import asyncio
import hashlib
import importlib
import json
import math
import os
import re
import subprocess
import sys
import wave

import edge_tts
import imageio_ffmpeg
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
ARGS = sys.argv[1:]
SCRIPT = "script"
if "--script" in ARGS:
    _i = ARGS.index("--script")
    SCRIPT = ARGS[_i + 1]
    del ARGS[_i:_i + 2]
S = importlib.import_module(SCRIPT)
THUMBS_ONLY = "--thumbs" in ARGS
if THUMBS_ONLY:
    ARGS.remove("--thumbs")

ROOT = os.path.dirname(os.path.dirname(HERE))
BUILD = os.path.join(ROOT, "video", "build", getattr(S, "BUILD_SUBDIR", ""))
OUT_NAME = getattr(S, "OUT_NAME", "AutoTraceStratBoundary")
ASSETS = os.path.join(BUILD, "assets")
HELP_IMG = os.path.join(ROOT, "autotrace_strat_boundary", "help", "img")
OUTDIR = os.path.join(ROOT, "video")
FFMPEG = imageio_ffmpeg.get_ffmpeg_exe()

W, H, FPS, SR = 1920, 1080, 30, 48000
LEAD, GAP, TAIL = 0.6, 0.45, 0.9

BG = (246, 241, 231)
HEADER = (91, 58, 41)
HEADER_TXT = (255, 246, 229)
ACCENT = (196, 98, 45)
TEXT = (45, 38, 32)
MUTED = (138, 122, 106)
UNIT_COL = getattr(S, "UNIT_COL", None) or {"O2": (228, 26, 28), "O3": (255, 127, 0), "O4": (77, 175, 74),
                                            "O5": (55, 126, 184)}
CONTACT_COL = {"C": (255, 212, 0), "U": (228, 87, 46), "I": (46, 134, 222)}
SEVERITY_COL = {"錯誤": (214, 39, 40), "error": (214, 39, 40), "警告": (230, 110, 0), "warning": (230, 110, 0)}

FONTS = "C:/Windows/Fonts/"
FONT_FILES = {
    "cjk": FONTS + "msjh.ttc", "cjk_b": FONTS + "msjhbd.ttc",
    "lat": FONTS + "segoeui.ttf", "lat_b": FONTS + "segoeuib.ttf",
}
_font_cache = {}


def has_cjk(text):
    return any(ord(c) >= 0x2E80 for c in text)


def font(size, bold=False, text="", lang="en"):
    kind = "cjk" if (lang == "zh_TW" or has_cjk(text)) else "lat"
    key = (kind + ("_b" if bold else ""), size)
    if key not in _font_cache:
        _font_cache[key] = ImageFont.truetype(FONT_FILES[key[0]], size)
    return _font_cache[key]


def run(cmd, **kw):
    r = subprocess.run(cmd, capture_output=True, **kw)
    if r.returncode != 0:
        sys.stderr.write(r.stderr.decode("utf-8", "replace")[-3000:])
        raise SystemExit("ffmpeg failed")
    return r


# ----------------------------------------------------------------------------- speech
def line_pair(line):
    return (line, line) if isinstance(line, str) else line


async def _tts(text, voice, rate, path):
    await edge_tts.Communicate(text, voice, rate=rate).save(path)


def synth(lang, text):
    """Synthesize *text*; return path of a 48 kHz mono wav (cached by text)."""
    d = os.path.join(BUILD, "tts", lang)
    os.makedirs(d, exist_ok=True)
    key = hashlib.sha1((S.VOICES[lang] + S.RATES[lang] + text).encode("utf-8")).hexdigest()[:16]
    mp3, wav_path = os.path.join(d, key + ".mp3"), os.path.join(d, key + ".wav")
    if not os.path.exists(wav_path):
        for attempt in range(4):
            try:
                asyncio.run(_tts(text, S.VOICES[lang], S.RATES[lang], mp3))
                break
            except Exception as e:  # network hiccup: retry
                if attempt == 3:
                    raise
                print("  retry TTS:", e)
        run([FFMPEG, "-y", "-i", mp3, "-ac", "1", "-ar", str(SR), "-sample_fmt", "s16", wav_path])
    return wav_path


def wav_frames(path):
    with wave.open(path) as w:
        return w.readframes(w.getnframes())


# ----------------------------------------------------------------------------- subtitles
def split_chunks(text, lang):
    """Split one sentence into subtitle chunks."""
    if lang == "zh_TW":
        limit = 22
        parts = re.findall(r"[^，、：；。！？]+[，、：；。！？]?", text)
        chunks, cur = [], ""
        for p in parts:
            if cur and len(cur) + len(p) > limit:
                chunks.append(cur)
                cur = p
            else:
                cur += p
        if cur:
            chunks.append(cur)
        out = []
        for c in chunks:
            while len(c) > limit + 4:
                out.append(c[:limit])
                c = c[limit:]
            out.append(c)
        return [c.rstrip("，、：；。") for c in out]
    limit = 84
    words, chunks, cur = text.split(), [], ""
    for wd in words:
        if cur and len(cur) + 1 + len(wd) > limit:
            chunks.append(cur)
            cur = wd
        else:
            cur = (cur + " " + wd).strip()
    if cur:
        chunks.append(cur)
    return [two_lines(c) for c in chunks]


def two_lines(c, width=42):
    if len(c) <= width:
        return c
    words = c.split()
    best, best_diff = None, 1e9
    for i in range(1, len(words)):
        a, b = " ".join(words[:i]), " ".join(words[i:])
        diff = abs(len(a) - len(b))
        if max(len(a), len(b)) <= width + 6 and diff < best_diff:
            best, best_diff = a + "\n" + b, diff
    return best or c


def srt_time(t):
    ms = int(round(t * 1000))
    h, ms = divmod(ms, 3600000)
    m, ms = divmod(ms, 60000)
    s, ms = divmod(ms, 1000)
    return "%02d:%02d:%02d,%03d" % (h, m, s, ms)


# ----------------------------------------------------------------------------- drawing helpers
def wrap(draw, text, fnt, width):
    """Wrap text to *width* px (CJK by character, latin by word)."""
    lines = []
    for para in text.split("\n"):
        tokens = list(para) if has_cjk(para) else para.split(" ")
        sep = "" if has_cjk(para) else " "
        cur = ""
        for tok in tokens:
            trial = (cur + sep + tok) if cur else tok
            if draw.textlength(trial, font=fnt) <= width:
                cur = trial
            else:
                if cur:
                    lines.append(cur)
                cur = tok
        lines.append(cur)
    return lines


def card(img, box, src, pad=12):
    """Paste *src* fitted into *box* on a white card with a soft shadow; returns the pasted rect."""
    x0, y0, x1, y1 = box
    bw, bh = x1 - x0 - 2 * pad, y1 - y0 - 2 * pad
    sc = min(bw / src.width, bh / src.height)
    im = src.resize((max(1, int(src.width * sc)), max(1, int(src.height * sc))), Image.LANCZOS)
    cx, cy = x0 + (x1 - x0 - im.width) // 2, y0 + (y1 - y0 - im.height) // 2
    shadow = Image.new("RGBA", (im.width + 2 * pad + 40, im.height + 2 * pad + 40), (0, 0, 0, 0))
    ImageDraw.Draw(shadow).rounded_rectangle((20, 24, shadow.width - 20, shadow.height - 16), 14, fill=(0, 0, 0, 70))
    shadow = shadow.filter(ImageFilter.GaussianBlur(10))
    img.alpha_composite(shadow, (cx - pad - 20, cy - pad - 20))
    ImageDraw.Draw(img).rounded_rectangle((cx - pad, cy - pad, cx + im.width + pad, cy + im.height + pad), 12,
                                          fill=(255, 255, 255, 255))
    img.alpha_composite(im.convert("RGBA"), (cx, cy))
    return (cx, cy, cx + im.width, cy + im.height)


def base_slide(lang, title, idx, total):
    img = Image.new("RGBA", (W, H), BG + (255,))
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, 120), fill=HEADER)
    d.rectangle((0, 120, W, 126), fill=ACCENT)
    if title:
        d.text((70, 60), title, font=font(54, True, title, lang), fill=HEADER_TXT, anchor="lm")
    icon = Image.open(os.path.join(ASSETS, "icon512.png")).resize((84, 84), Image.LANCZOS)
    img.alpha_composite(icon, (W - 120, 18))
    foot = S.FOOTER[lang]
    d.text((W - 60, H - 34), foot, font=font(24, False, foot, lang), fill=MUTED, anchor="rm")
    d.rectangle((0, H - 8, int(W * (idx + 1) / total), H), fill=ACCENT)
    return img


def bullets(img, lang, items, box, size=None):
    d = ImageDraw.Draw(img)
    x0, y0, x1, _ = box
    size = size or (40 if lang == "zh_TW" else 36)
    y = y0
    for it in items:
        fnt = font(size, False, it, lang)
        lines = wrap(d, it, fnt, x1 - x0 - 50)
        d.ellipse((x0, y + size * 0.35, x0 + 18, y + size * 0.35 + 18), fill=ACCENT)
        for ln in lines:
            d.text((x0 + 40, y), ln, font=fnt, fill=TEXT)
            y += int(size * 1.38)
        y += int(size * 0.75)


def load_asset(lang, name, trim=False, crop=None):
    if name.startswith("help:"):
        return Image.open(os.path.join(HELP_IMG, name[5:])).convert("RGBA")
    im = Image.open(os.path.join(ASSETS, lang, name)).convert("RGBA")
    if crop:
        im = im.crop(tuple(crop))
    if trim:  # drop the white margins (print layouts)
        from PIL import ImageChops
        bg = Image.new("RGB", im.size, (255, 255, 255))
        box = ImageChops.difference(im.convert("RGB"), bg).getbbox()
        if box:
            m = 20
            im = im.crop((max(0, box[0] - m), max(0, box[1] - m), min(im.width, box[2] + m),
                          min(im.height, box[3] + m)))
    return im


def load_json(lang, name):
    with open(os.path.join(ASSETS, lang, name), encoding="utf-8") as fh:
        return json.load(fh)


def table(img, lang, header, rows, box, widths, size=26, colors=None):
    """Draw a table with wrapped cells into *box*; *widths* are column fractions; colors: {(row, col): rgb}."""
    d = ImageDraw.Draw(img)
    x0, y0, x1, _ = box
    tw = x1 - x0
    xs = [x0]
    for w in widths:
        xs.append(xs[-1] + int(tw * w))
    pad = 12
    lh = int(size * 1.35)
    y = y0
    all_rows = ([header] if header else []) + rows
    for ri, row in enumerate(all_rows):
        is_head = bool(header) and ri == 0
        cells = []
        for ci, val in enumerate(row):
            txt = "" if val is None else str(val)
            fnt = font(size, is_head or ci == 0, txt, lang)
            cells.append((wrap(d, txt, fnt, xs[ci + 1] - xs[ci] - 2 * pad), fnt))
        h = max(len(c[0]) for c in cells) * lh + 2 * pad
        fill = HEADER if is_head else ((255, 255, 255) if ri % 2 else (251, 247, 240))
        d.rectangle((x0, y, x1, y + h), fill=fill)
        for ci, (lines, fnt) in enumerate(cells):
            col = HEADER_TXT if is_head else (colors or {}).get((ri - (1 if header else 0), ci), TEXT)
            ty = y + pad
            for ln in lines:
                d.text((xs[ci] + pad, ty), ln, font=fnt, fill=col)
                ty += lh
        d.line((x0, y + h, x1, y + h), fill=(220, 210, 195), width=2)
        y += h
    return y


def dot(d, x, y, r, col):
    d.ellipse((x - r, y - r, x + r, y + r), fill=col, outline=(0, 0, 0), width=2)


def render_static(scene, lang, idx, total):
    v = scene["visual"]
    c = scene[lang]
    t = v["type"]
    if t == "title":
        return title_slide(lang)
    if t == "end":
        return end_slide(lang, c["title"], idx, total)
    img = base_slide(lang, c.get("title", ""), idx, total)
    d = ImageDraw.Draw(img)
    if t == "image":
        if v.get("trim"):
            card(img, (60, 160, W - 60, H - 70), load_asset(lang, v["src"], trim=True))
        elif v.get("files"):
            card(img, (60, 160, 1250, H - 60), load_asset(lang, v["src"]))
            files = json.load(open(os.path.join(ASSETS, lang, "model_files.json"), encoding="utf-8"))
            bullets(img, lang, files, (1300, 230, W - 50, H - 80), size=30)
        elif v.get("wide") or not c.get("bullets"):
            card(img, (60, 160, W - 60, H - 70), load_asset(lang, v["src"], crop=v.get("crop")))
        else:
            card(img, (60, 160, 1150, H - 60), load_asset(lang, v["src"]))
            bullets(img, lang, c["bullets"], (1220, 250, W - 70, H - 80))
    elif t == "two":
        ratio = v.get("ratio", 0.5)
        mid = int(60 + (W - 120) * ratio)
        boxes = [(60, 170, mid - 20, H - 130), (mid + 20, 170, W - 60, H - 130)]
        for side, box, cap in zip(("left", "right"), boxes, c["captions"]):
            src = load_asset(lang, v[side], crop=v.get("crop"))
            sc = v.get(side + "_scale")
            if sc:
                src = src.resize((int(src.width * sc), int(src.height * sc)), Image.LANCZOS)
            r = card(img, box, src)
            fnt = font(34, True, cap, lang)
            d.text(((box[0] + box[2]) // 2, min(r[3] + 52, H - 70)), cap, font=fnt, fill=TEXT, anchor="mm")
    elif t in ("workflow", "workflow5"):
        maps = v.get("maps") or ["map_base.png", "map_trace.png", "map_edited.png", "map_geology.png"]
        n = len(c["steps"])
        gap = 60 if n <= 4 else 44
        bw = (W - 120 - (n - 1) * gap) // n
        oy = 290 - 180  # vertical centring offset
        for i, (label, m) in enumerate(zip(c["steps"], maps)):
            x = 60 + i * (bw + gap)
            d.rounded_rectangle((x, 180 + oy, x + bw, 330 + oy), 18, fill=(255, 255, 255), outline=ACCENT, width=4)
            d.ellipse((x + 20, 205 + oy, x + 90, 275 + oy), fill=ACCENT)
            num = str(i + (0 if t == "workflow5" else 1))
            d.text((x + 55, 240 + oy), num, font=font(44, True), fill=(255, 255, 255), anchor="mm")
            fs = (34 if lang == "zh_TW" else 30) if n <= 4 else (30 if lang == "zh_TW" else 26)
            fnt = font(fs, True, label, lang)
            lines = wrap(d, label, fnt, bw - 120)
            ty = 255 + oy - (len(lines) - 1) * 20
            for ln in lines:
                d.text((x + 110, ty), ln, font=fnt, fill=TEXT, anchor="lm")
                ty += 42
            if i < n - 1:
                ax = x + bw + 6
                d.polygon([(ax, 235 + oy), (ax + gap - 12, 255 + oy), (ax, 275 + oy)], fill=ACCENT)
            src = load_asset(lang, m.split("@")[0])
            if m.endswith("@model"):  # 3D viewer screenshot: keep the model, drop the side panel
                src = src.crop((340, 170, 1400, 1000))
            card(img, (x, 360 + oy, x + bw, 360 + oy + bw), src, pad=8)
    elif t in ("steps", "recap"):
        y, step, fs = (250, 170, 50) if t == "steps" else (215, 150, 46)
        x = 260 if t == "steps" else 220
        for i, s_ in enumerate(c["steps"]):
            d.ellipse((x, y - 6, x + 80, y + 74), fill=ACCENT)
            mark = str(i + 1)
            d.text((x + 40, y + 34), mark, font=font(46, True), fill=(255, 255, 255), anchor="mm")
            d.text((x + 120, y + 34), s_, font=font(fs, False, s_, lang), fill=TEXT, anchor="lm")
            y += step
    elif t == "layers":
        sz = 42 if lang == "zh_TW" else 36
        table(img, lang, None, c["rows"], (110, 200, W - 110, H - 80), [0.32, 0.68], size=sz,
              colors={(r, 0): ACCENT for r in range(len(c["rows"]))})
    elif t == "points":
        card(img, (60, 160, 900, H - 60), load_asset(lang, "map_points.png"))
        x0 = 960
        y = 200
        for code, txt in c["legend"]:
            dot(d, x0 + 22, y + 22, 18, CONTACT_COL[code])
            d.text((x0 + 60, y + 22), code + "  " + txt, font=font(34, True, txt, lang), fill=TEXT, anchor="lm")
            y += 66
        rows = load_json(lang, "points_rows.json")
        table(img, lang, c["header"], rows, (x0, y + 40, W - 60, H - 80), [0.09, 0.2, 0.2, 0.17, 0.15, 0.19],
              size=25)
    elif t == "planted":
        rows = load_json(lang, "planted.json")
        table(img, lang, c["header"], rows, (90, 260, 1040, H - 80), [0.16, 0.84], size=38)
        card(img, (1100, 160, W - 60, H - 60), load_asset(lang, "map_points.png"))
    elif t == "issues":
        card(img, (60, 160, 800, H - 60), load_asset(lang, "map_check.png"))
        rows = load_json(lang, "issues_rows.json")
        cols = {(r, 2): SEVERITY_COL.get(row[2], TEXT) for r, row in enumerate(rows)}
        table(img, lang, c["header"], rows, (850, 190, W - 50, H - 80), [0.08, 0.1, 0.1, 0.52, 0.2], size=26,
              colors=cols)
    return img


def title_slide(lang):
    img = Image.new("RGBA", (W, H), BG + (255,))
    geo = Image.open(os.path.join(ASSETS, lang, "map_trace.png")).convert("RGBA").resize((1000, 1000), Image.LANCZOS)
    mask = Image.new("L", geo.size, 0)
    md = ImageDraw.Draw(mask)
    for i in range(300):
        md.line((i, 0, i, geo.height), fill=int(255 * i / 300))
    md.rectangle((300, 0, geo.width, geo.height), fill=255)
    img.paste(geo, (W - 1000, 40), mask)
    d = ImageDraw.Draw(img)
    d.rectangle((0, 0, W, 40), fill=HEADER)
    d.rectangle((0, H - 40, W, H), fill=HEADER)
    icon = Image.open(os.path.join(ASSETS, "icon512.png")).resize((200, 200), Image.LANCZOS)
    img.alpha_composite(icon, (110, 250))
    t1, t2 = S.TITLE[lang]
    size = 96 if lang == "zh_TW" else 72
    y = 510
    for ln in wrap(d, t1, font(size, True, t1, lang), 860):
        d.text((110, y), ln, font=font(size, True, t1, lang), fill=HEADER, anchor="lm")
        y += int(size * 1.15)
    d.rectangle((110, y - 10, 330, y - 2), fill=ACCENT)
    d.text((110, y + 50), t2, font=font(44, False, t2, lang), fill=TEXT, anchor="lm")
    d.text((110, y + 120), "QGIS 3.22+ · QGIS 4", font=font(34), fill=MUTED, anchor="lm")
    return img


def end_slide(lang, title, idx, total):
    img = base_slide(lang, "", idx, total)
    d = ImageDraw.Draw(img)
    icon = Image.open(os.path.join(ASSETS, "icon512.png")).resize((240, 240), Image.LANCZOS)
    img.alpha_composite(icon, ((W - 240) // 2, 200))
    d.text((W // 2, 540), title, font=font(84, True, title, lang), fill=HEADER, anchor="mm")
    items = [("QGIS Plugins", S.PLUGINS), ("GitHub", S.GITHUB)]
    y = 680
    for k, v in items:
        d.text((W // 2 - 20, y), k, font=font(42, True), fill=ACCENT, anchor="rm")
        d.text((W // 2 + 20, y), v, font=font(42), fill=TEXT, anchor="lm")
        y += 90
    return img


# ----------------------------------------------------------------------------- growth animation
def anim_frames(scene, lang, idx, total, nframes):
    c = scene[lang]
    bg = base_slide(lang, c["title"], idx, total)
    bullets(bg, lang, c["bullets"], (1220, 250, W - 70, H - 80))
    geom = json.load(open(os.path.join(ASSETS, "geom.json"), encoding="utf-8"))
    base_map = Image.open(os.path.join(ASSETS, lang, "map_dem_only.png")).convert("RGBA")
    box = (60, 160, 1150, H - 60)
    rect = card(bg, box, base_map)
    size = rect[2] - rect[0]
    SS = 2  # supersampling for smooth lines
    x0e, y0e, x1e, y1e = geom["extent"]

    def px(x, y):
        return ((x - x0e) / (x1e - x0e) * size * SS, (y1e - y) / (y1e - y0e) * size * SS)

    pts_by_id = {p["id"]: p for p in geom["points"]}
    lines = []
    for ln in geom["lines"]:
        pts = [px(*p) for p in ln["pts"]]
        cum = [0.0]
        for a, b in zip(pts[:-1], pts[1:]):
            cum.append(cum[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
        seed = 0.0
        if ln["pt_ids"]:
            sp = pts_by_id.get(ln["pt_ids"][0])
            if sp:
                q = px(sp["x"], sp["y"])
                k = min(range(len(pts)), key=lambda i: (pts[i][0] - q[0]) ** 2 + (pts[i][1] - q[1]) ** 2)
                seed = cum[k]
        col = geom.get("colors", {}).get(ln["unit_u"])
        col = tuple(int(col[i:i + 2], 16) for i in (1, 3, 5)) if col else UNIT_COL.get(ln["unit_u"], (0, 0, 0))
        lines.append((pts, cum, seed, col))

    def sub(pts, cum, a, b):
        out = []
        for i in range(len(pts) - 1):
            if cum[i + 1] < a or cum[i] > b:
                continue
            p, q = pts[i], pts[i + 1]
            seg = cum[i + 1] - cum[i] or 1
            ta, tb = max(0, (a - cum[i]) / seg), min(1, (b - cum[i]) / seg)
            pa = (p[0] + (q[0] - p[0]) * ta, p[1] + (q[1] - p[1]) * ta)
            pb = (p[0] + (q[0] - p[0]) * tb, p[1] + (q[1] - p[1]) * tb)
            if not out:
                out.append(pa)
            out.append(pb)
        return out

    grow = int(nframes * 0.8)
    for f in range(nframes):
        t = min(1.0, f / max(1, grow))
        t = 1 - (1 - t) ** 2  # ease out
        layer = Image.new("RGBA", (size * SS, size * SS), (0, 0, 0, 0))
        ld = ImageDraw.Draw(layer)
        for fl in geom["faults"]:
            ld.line([px(*p) for p in fl], fill=(17, 17, 17, 255), width=7 * SS, joint="curve")
        for pts, cum, seed, col in lines:
            seg = sub(pts, cum, seed * (1 - t), seed + (cum[-1] - seed) * t)
            if len(seg) >= 2:
                ld.line(seg, fill=col + (255,), width=6 * SS, joint="curve")
        for p in geom["points"]:
            x, y = px(p["x"], p["y"])
            r = 9 * SS
            pc = CONTACT_COL.get(p.get("c"), (255, 212, 0)) + (255,)
            ld.ellipse((x - r, y - r, x + r, y + r), fill=pc, outline=(0, 0, 0, 255), width=2 * SS)
        layer = layer.resize((size, size), Image.LANCZOS)
        frame = bg.copy()
        frame.alpha_composite(layer, (rect[0], rect[1]))
        yield frame.convert("RGB")


# ----------------------------------------------------------------------------- video
def encode_static(png, nframes, out):
    fade_out = max(0.0, nframes / FPS - 0.3)
    run([FFMPEG, "-y", "-loop", "1", "-framerate", str(FPS), "-i", png, "-frames:v", str(nframes),
         "-vf", "fade=t=in:st=0:d=0.3:color=0xF6F1E7,fade=t=out:st=%.3f:d=0.3:color=0xF6F1E7,format=yuv420p" % fade_out,
         "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-r", str(FPS), out])


def encode_frames(frames, nframes, out):
    fade_out = max(0.0, nframes / FPS - 0.3)
    p = subprocess.Popen(
        [FFMPEG, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (W, H), "-r", str(FPS), "-i", "-",
         "-vf", "fade=t=in:st=0:d=0.3:color=0xF6F1E7,fade=t=out:st=%.3f:d=0.3:color=0xF6F1E7,format=yuv420p" % fade_out,
         "-c:v", "libx264", "-preset", "medium", "-crf", "18", "-r", str(FPS), out],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for fr in frames:
        p.stdin.write(fr.tobytes())
    p.stdin.close()
    if p.wait() != 0:
        raise SystemExit("ffmpeg (frames) failed")


def build(lang):
    print("==", lang)
    tag = "zh-TW" if lang == "zh_TW" else "en"
    work = os.path.join(BUILD, lang)
    os.makedirs(work, exist_ok=True)
    total = len(S.SCENES)
    audio = bytearray()
    cues, chapters, clips = [], [], []
    t_scene = 0.0
    for i, scene in enumerate(S.SCENES):
        c = scene[lang]
        seg = bytearray(b"\x00\x00" * int(LEAD * SR))
        t = LEAD
        for j, line in enumerate(c["lines"]):
            sub_text, tts_text = line_pair(line)
            pcm = wav_frames(synth(lang, tts_text))
            dur = len(pcm) / 2 / SR
            chunks = split_chunks(sub_text, lang)
            weights = [max(1, len(re.sub(r"\s", "", ch))) for ch in chunks]
            acc = 0.0
            for ch, wgt in zip(chunks, weights):
                d_ = dur * wgt / sum(weights)
                cues.append((t_scene + t + acc, t_scene + t + acc + d_, ch))
                acc += d_
            seg += pcm
            t += dur
            if j < len(c["lines"]) - 1:
                seg += b"\x00\x00" * int(GAP * SR)
                t += GAP
        t += TAIL
        nframes = int(math.ceil(t * FPS))
        dur_exact = nframes / FPS
        seg += b"\x00\x00" * (int(round(dur_exact * SR)) - len(seg) // 2)
        audio += seg
        chapters.append((t_scene, c.get("title") or S.TITLE[lang][0]))
        clip = os.path.join(work, "clip%02d.mp4" % i)
        if scene["visual"]["type"] == "anim":
            encode_frames(anim_frames(scene, lang, i, total, nframes), nframes, clip)
        else:
            png = os.path.join(work, "slide%02d.png" % i)
            render_static(scene, lang, i, total).convert("RGB").save(png)
            encode_static(png, nframes, clip)
        clips.append(clip)
        print("  scene %2d  %5.1fs  %s" % (i, dur_exact, c.get("title", "")))
        t_scene += dur_exact

    wav_path = os.path.join(work, "narration.wav")
    with wave.open(wav_path, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(bytes(audio))
    lst = os.path.join(work, "clips.txt")
    with open(lst, "w", encoding="utf-8") as fh:
        for cl in clips:
            fh.write("file '%s'\n" % cl.replace("\\", "/"))
    silent = os.path.join(work, "video_noaudio.mp4")
    run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", silent])
    out_mp4 = os.path.join(OUTDIR, "%s_%s.mp4" % (OUT_NAME, tag))
    run([FFMPEG, "-y", "-i", silent, "-i", wav_path, "-map", "0:v", "-map", "1:a", "-c:v", "copy",
         "-c:a", "aac", "-b:a", "192k", "-ar", str(SR), "-ac", "2",
         "-metadata:s:a:0", "language=%s" % ("zho" if lang == "zh_TW" else "eng"),
         "-shortest", "-movflags", "+faststart", out_mp4])

    with open(os.path.join(OUTDIR, "%s_%s.srt" % (OUT_NAME, tag)), "w", encoding="utf-8-sig") as fh:
        for n, (a, b, txt) in enumerate(cues, 1):
            fh.write("%d\n%s --> %s\n%s\n\n" % (n, srt_time(a), srt_time(b - 0.02), txt))
    thumbnail(lang, os.path.join(OUTDIR, "%s_%s_thumbnail.png" % (OUT_NAME, tag)))
    description(lang, chapters, t_scene, os.path.join(OUTDIR, "%s_%s_youtube.txt" % (OUT_NAME, tag)))
    print("  total %.1fs -> %s" % (t_scene, out_mp4))


# ----------------------------------------------------------------------------- thumbnail & description
THUMB = {
    "zh_TW": ("地層邊界", "自動追蹤", "QGIS 外掛｜自動預判 → 地質圖 → 3D 模型"),
    "en": ("Auto-Trace", "Geologic Boundaries", "QGIS plugin · dips + DEM → map → 3D model"),
}


THUMB_NAME = {"zh_TW": "地層邊界自動追蹤 AutoTrace Stratigraphic Boundary",
              "en": "AutoTrace Stratigraphic Boundary · QGIS plugin"}


def plugin_version():
    """Version shown on the thumbnail: VERSION of the script module, else the plugin's metadata.txt."""
    v = getattr(S, "VERSION", None)
    if v:
        return v
    with open(os.path.join(ROOT, "autotrace_strat_boundary", "metadata.txt"), encoding="utf-8") as fh:
        for ln in fh:
            if ln.startswith("version="):
                return ln.split("=", 1)[1].strip()
    return ""


def thumbnail(lang, out):
    TW, TH = 1280, 720
    img = Image.new("RGBA", (TW, TH), (40, 28, 20, 255))
    mp = Image.open(os.path.join(ASSETS, lang, "map_trace.png")).convert("RGBA").resize((760, 760), Image.LANCZOS)
    img.alpha_composite(mp, (TW - 740, -20))
    grad = Image.new("RGBA", (TW, TH), (0, 0, 0, 0))
    gd = ImageDraw.Draw(grad)
    for x in range(TW):
        a = 255 if x < 520 else max(0, int(255 * (1 - (x - 520) / 300)))
        gd.line((x, 0, x, TH), fill=(40, 28, 20, a))
    img.alpha_composite(grad)
    d = ImageDraw.Draw(img)
    l1, l2, l3 = getattr(S, "THUMB", THUMB)[lang]
    big = 150 if lang == "zh_TW" else 104
    f1 = font(big, True, l1, lang)
    f2 = font(big if lang == "zh_TW" else 78, True, l2, lang)
    # plugin name and version on top
    name = getattr(S, "THUMB_NAME", THUMB_NAME)[lang]
    ver = "v" + plugin_version()
    fn = font(34, True, name, lang)
    d.text((60, 52), name, font=fn, fill=(255, 246, 229), anchor="lm", stroke_width=3, stroke_fill=(20, 12, 8))
    fv = font(34, True, ver)
    xv = 60 + d.textlength(name, font=fn) + 20
    d.rounded_rectangle((xv, 28, xv + d.textlength(ver, font=fv) + 32, 78), 12, fill=ACCENT)
    d.text((xv + 16, 52), ver, font=fv, fill=(255, 255, 255), anchor="lm")
    y1 = 190
    d.text((60, y1), l1, font=f1, fill=(255, 255, 255), anchor="lm", stroke_width=4, stroke_fill=(20, 12, 8))
    d.text((60, y1 + int(big * 1.12)), l2, font=f2, fill=(255, 196, 60), anchor="lm", stroke_width=4,
           stroke_fill=(20, 12, 8))
    d.rounded_rectangle((60, 550, 60 + d.textlength(l3, font=font(40, True, l3, lang)) + 50, 630), 14, fill=ACCENT)
    d.text((85, 590), l3, font=font(40, True, l3, lang), fill=(255, 255, 255), anchor="lm")
    icon = Image.open(os.path.join(ASSETS, "icon512.png")).resize((150, 150), Image.LANCZOS)
    img.alpha_composite(icon, (TW - 180, TH - 180))
    img.convert("RGB").save(out)


from youtube_text import DESC  # noqa: E402


def description(lang, chapters, total, out):
    D = getattr(S, "DESC", DESC)[lang]
    lines = ["TITLE:", D["title"], "", "DESCRIPTION:", D["body"], D["chapters"] + ":"]
    for t, name in chapters:
        s = int(t)
        lines.append("%d:%02d %s" % (s // 60, s % 60, name))
    lines += ["", D["tags"]]
    with open(out, "w", encoding="utf-8") as fh:
        fh.write("\n".join(lines) + "\n")


if __name__ == "__main__":
    for lg in ARGS or ["zh_TW", "en"]:
        if THUMBS_ONLY:
            tag = "zh-TW" if lg == "zh_TW" else "en"
            thumbnail(lg, os.path.join(OUTDIR, "%s_%s_thumbnail.png" % (OUT_NAME, tag)))
        else:
            build(lg)
