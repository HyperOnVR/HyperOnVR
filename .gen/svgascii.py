"""Shared writer: a list of (chars, values) character grids -> looping animated SVG."""
from pathlib import Path

import numpy as np

FONT = "'JetBrains Mono','Cascadia Mono',Consolas,Menlo,'DejaVu Sans Mono',monospace"


def write_svg(frames, out: Path, cw: float, lh: float, fs: float, frame_ms: int, tones):
    """frames: [(chars[rows, cols] of str, values[rows, cols] in 0..1)], tones: [(min_value, '#hex')]."""
    rows, cols = frames[0][0].shape
    n = len(frames)
    W, H = cols * cw, rows * lh + lh * 0.4
    dur = n * frame_ms / 1000
    lo = np.array([t for t, _ in tones])

    css = [
        f"text{{font-family:{FONT};font-size:{fs}px;white-space:pre}}",
        f".f{{opacity:0;animation:k {dur:.3f}s step-end infinite}}",
        f"@keyframes k{{0%{{opacity:1}}{100 / n:.4f}%{{opacity:0}}}}",
        *[f".t{i}{{fill:{c}}}" for i, (_, c) in enumerate(tones)],
        *[f".f{i}{{animation-delay:{i * frame_ms / 1000 - dur:.3f}s}}" for i in range(n)],
    ]
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.0f} {H:.0f}" width="{W:.0f}" height="{H:.0f}">',
        "<style>" + "".join(css) + "</style>",
    ]
    for i, (chars, vals) in enumerate(frames):
        tone_idx = np.searchsorted(lo, vals, side="right") - 1
        parts.append(f'<g class="f f{i}">')
        for r in range(rows):
            line = chars[r]
            last = max((c for c in range(cols) if line[c] != " "), default=-1)
            if last < 0:
                continue
            spans, cur, buf = [], None, ""
            for c in range(last + 1):
                ch = line[c]
                t = cur if (ch == " " and cur is not None) else int(tone_idx[r, c])
                if cur is not None and t != cur:
                    spans.append((cur, buf)); buf = ""
                cur = t
                buf += ch
            spans.append((cur, buf))
            inner = "".join(f'<tspan class="t{c}">{s}</tspan>' for c, s in spans)
            parts.append(
                f'<text x="0" y="{(r + 1) * lh:.2f}" textLength="{(last + 1) * cw:.2f}" '
                f'lengthAdjust="spacingAndGlyphs" xml:space="preserve">{inner}</text>'
            )
        parts.append("</g>")
    parts.append("</svg>")
    svg = "\n".join(parts)
    out.write_text(svg, encoding="utf-8")
    return len(svg)
