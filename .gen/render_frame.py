"""Rasterise one frame of assets/hero.svg to a PNG so it can be eyeballed."""
import re
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
frame = int(sys.argv[1]) if len(sys.argv) > 1 else 0
s = (ROOT / "assets" / "hero.svg").read_text(encoding="utf-8")
w, h = map(float, re.search(r'viewBox="0 0 ([\d.]+) ([\d.]+)"', s).groups())
col = dict(re.findall(r"\.t(\d)\{fill:(#\w+)\}", s))
font = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", 10)
img = Image.new("RGB", (int(w), int(h)), "#0d1117")
d = ImageDraw.Draw(img)
g = s.split(f'<g class="f f{frame}">')[1].split("</g>")[0]
for m in re.finditer(r'<text x="0" y="([\d.]+)" textLength="([\d.]+)"[^>]*>(.*?)</text>', g):
    y, tl, body = float(m.group(1)), float(m.group(2)), m.group(3)
    spans = re.findall(r'<tspan class="t(\d)">(.*?)</tspan>', body)
    n = sum(len(t) for _, t in spans)
    step = tl / max(n, 1)
    x = 0.0
    for c, txt in spans:
        for ch in txt:
            d.text((x, y - 8), ch, fill=col[c], font=font)
            x += step
out = ROOT / ".gen" / f"frame{frame}.png"
img.save(out)
print(out)
