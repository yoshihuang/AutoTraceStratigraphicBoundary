"""Compose help figure 8 (c21 / c22: truth, 1.4, 1.5) and figure 9 (c21 section). System Python + Pillow.

usage: make_fig_unconformity_pil.py <c21 1.4 %> <c21 1.5 %> <c22 1.4 %> <c22 1.5 %>
"""
import os
import sys

from PIL import Image, ImageDraw, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUTD = os.path.join(HERE, "out")
IMG = os.path.join(os.path.dirname(HERE), "autotrace_strat_boundary", "help", "img")
FONT = "C:/Windows/Fonts/msjh.ttc"
pc = (sys.argv[1:] + ["?"] * 4)[:4]
TITLES = {("c21", "truth"): "(a) c21 geology (workbench)", ("c21", "nocontact"): "(b) 1.4, no contact type: %s %%" % pc[0],
          ("c21", "contact"): "(c) 1.5, contact types: %s %%" % pc[1],
          ("c22", "truth"): "(d) c22 geology + alluvium Qa", ("c22", "nocontact"): "(e) 1.4, no contact type: %s %%" % pc[2],
          ("c22", "contact"): "(f) 1.5, contact types: %s %%" % pc[3]}

f_t = ImageFont.truetype(FONT, 19)
f_s = ImageFont.truetype(FONT, 17)
S = 400
W = S * 3 + 40
out = Image.new("RGB", (W, 2 * (S + 40) + 40), "white")
d = ImageDraw.Draw(out)
for r, case in enumerate(("c21", "c22")):
    for k, tag in enumerate(("truth", "nocontact", "contact")):
        x, y = 10 + k * (S + 10), r * (S + 40)
        p = Image.open(os.path.join(OUTD, "fig8_%s_%s.png" % (case, tag))).convert("RGB").resize((S, S), Image.LANCZOS)
        out.paste(p, (x, y + 32))
        d.rectangle([x, y + 32, x + S - 1, y + 32 + S - 1], outline="#444444")
        d.text((x, y + 6), TITLES[(case, tag)], font=f_t, fill="black")
y = 2 * (S + 40) + 8
x = 10
for lab, c, wdt in (("C conformable", "#1f78b4", 170), ("U overlap unconformity", "#e31a1c", 240),
                    ("I inset unconformity (Qa, c22)", "#ff7f00", 300)):
    d.ellipse([x, y + 1, x + 16, y + 17], fill=c, outline="black")
    d.text((x + 22, y - 2), lab, font=f_s, fill="black")
    x += wdt
d.text((x, y - 2), "% = area with the same unit as the reference map", font=f_s, fill="#333333")
out.save(os.path.join(IMG, "fig8_unconformity.png"), optimize=True)
print("fig8", out.size)

sec = Image.open(os.path.join(OUTD, "sec_c21.png")).convert("RGB")
w, h = sec.size
crop = sec.crop((int(w * 0.04), int(h * 0.11), int(w * 0.83), int(h * 0.50)))
crop.save(os.path.join(IMG, "fig9_unconformity_section.png"), optimize=True)
print("fig9", crop.size)
