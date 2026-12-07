"""Animated ASCII section divider: a dim dashed line that a bright blade-cut
races across once per loop, leaving a fading trail. Pure SMIL, ~3 KB."""
from pathlib import Path

W, H = 1080, 22
CW = 6.0
FONT = "'JetBrains Mono','Cascadia Mono',Consolas,Menlo,monospace"
LOOP = 4.0          # seconds per loop
CUT = 0.9           # seconds the cut takes to cross
BLADE = 260         # width of the visible bright streak


def build(out: Path):
    n = int(W / CW)
    base = ("- " * n)[:n]
    blade = "=" * n
    start, end = -BLADE, W + BLADE
    k = CUT / LOOP
    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
<style>text{{font-family:{FONT};font-size:10px;white-space:pre}}</style>
<defs>
  <linearGradient id="g" x1="0" x2="1">
    <stop offset="0" stop-color="#fff" stop-opacity="0"/>
    <stop offset="0.78" stop-color="#fff" stop-opacity="0.55"/>
    <stop offset="0.97" stop-color="#fff" stop-opacity="1"/>
    <stop offset="1" stop-color="#fff" stop-opacity="0"/>
  </linearGradient>
  <mask id="m"><rect y="0" width="{BLADE}" height="{H}" fill="url(#g)" x="{start}">
    <animate attributeName="x" values="{start};{end};{end}" keyTimes="0;{k:.4f};1" dur="{LOOP}s" repeatCount="indefinite"
      calcMode="spline" keySplines="0.7 0 0.2 1;0 0 1 1"/>
  </rect></mask>
</defs>
<text x="0" y="14" fill="#2f2f2f" textLength="{W}" lengthAdjust="spacingAndGlyphs" xml:space="preserve">{base}</text>
<text x="0" y="14" fill="#f2f2f2" textLength="{W}" lengthAdjust="spacingAndGlyphs" xml:space="preserve" mask="url(#m)">{blade}</text>
</svg>'''
    out.write_text(svg, encoding="utf-8")
    print(f"  {out.name}: {len(svg)} bytes")


if __name__ == "__main__":
    build(Path(__file__).resolve().parent.parent / "assets" / "divider.svg")
