"""Animated ASCII-art hero for the GitHub profile README -> assets/hero.svg

The sky (moon, halo, drifting fog, stars, wind-blown petals) is generated
procedurally; the cliff, trees and samurai are cut out of the original
banner GIF as a silhouette mask and punched out of the sky as empty space.
Every moving layer is periodic over the frame count, so the loop is seamless.

Run:  python .gen/ascii_hero.py
"""
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "assets" / "hyper-header.gif"
OUT = ROOT / "assets" / "hero.svg"

COLS, ROWS = 200, 36
CW, LH, FS = 5.4, 10.5, 9.0          # svg cell width, line height, font size
N, FRAME_MS = 40, 120                # frames per loop, ms per frame
RAMP = " .`':-~=+*cxo%#@"            # dark -> bright
TONES = [(0.0, "#3a3a3a"), (0.30, "#6a6a6a"), (0.55, "#a4a4a4"), (0.80, "#f0f0f0")]
MASK_T = 65                          # source pixels darker than this = silhouette
MOON = (440.0, 104.0, 80.0)           # centre x, centre y, radius in source pixels

rng = np.random.default_rng(11)


def silhouette():
    src = np.asarray(Image.open(SRC).convert("L"), dtype=np.float32)
    h, w = src.shape
    m = (src < MASK_T).astype(np.float32)
    m[:45, 470:] = 0                                   # dark sky corner, not scenery
    cell = Image.fromarray((m * 255).astype(np.uint8)).resize((COLS, ROWS), Image.BOX)
    return np.asarray(cell, dtype=np.float32) / 255 > 0.42, w, h


def periodic_noise(cells_x, cells_y):
    """Smooth value noise over the grid that tiles seamlessly in x."""
    g = rng.random((cells_y + 1, cells_x))
    xs = np.linspace(0, cells_x, COLS, endpoint=False)
    ys = np.linspace(0, cells_y, ROWS)
    x0 = np.floor(xs).astype(int); fx = xs - x0; x1 = (x0 + 1) % cells_x
    y0 = np.minimum(np.floor(ys).astype(int), cells_y - 1); fy = ys - y0; y1 = y0 + 1
    fx = fx * fx * (3 - 2 * fx); fy = (fy * fy * (3 - 2 * fy))[:, None]
    a = g[y0][:, x0] * (1 - fx) + g[y0][:, x1] * fx
    b = g[y1][:, x0] * (1 - fx) + g[y1][:, x1] * fx
    return a * (1 - fy) + b * fy


def main():
    mask, sw, sh = silhouette()
    X = (np.arange(COLS) + 0.5) / COLS * sw
    Y = (np.arange(ROWS) + 0.5) / ROWS * sh
    XX, YY = np.meshgrid(X, Y)
    mx, my, mr = MOON
    d = np.hypot(XX - mx, YY - my) / mr

    craters = periodic_noise(9, 5) * 0.6 + periodic_noise(23, 11) * 0.4
    moon = np.where(d < 1, 0.66 + 0.24 * np.sqrt(np.clip(1 - d * d, 0, 1)) - 0.45 * (craters - 0.5), 0)
    halo = np.where(d >= 1, 0.30 * np.exp(-(d - 1) * 2.6), 0)
    sky = 0.20 + 0.10 * (YY / sh)

    fog = 0.6 * periodic_noise(5, 3) + 0.4 * periodic_noise(13, 6)
    fog_w = (0.25 + 0.35 * np.clip(YY / sh, 0, 1))

    S = 55                                              # stars, top of sky only
    sx = rng.integers(0, COLS, S); sy = rng.integers(0, int(ROWS * 0.45), S)
    sph = rng.integers(0, N, S); slen = rng.integers(N // 3, N, S)

    P = 22                                              # wind-blown petals
    px = rng.random(P) * COLS; py = rng.random(P) * ROWS * 0.8
    laps = rng.integers(1, 3, P); bob = rng.random(P) * 2 * np.pi
    pg = rng.choice(list("',`."), P)

    frames = []
    for i in range(N):
        t = i / N
        f = np.roll(fog, int(round(t * COLS)), axis=1)
        outside = sky + halo + fog_w * (f - 0.25)
        inside = moon + 0.12 * (f - 0.5)               # moon replaces the sky, faint fog over it
        v = np.clip(np.where(d < 1, inside, outside), 0, 1)
        idx = np.minimum((v * len(RAMP)).astype(int), len(RAMP) - 1)
        chars = np.array(list(RAMP))[idx]
        for k in range(S):                              # twinkle
            if (i - sph[k]) % N < slen[k] and not mask[sy[k], sx[k]] and d[sy[k], sx[k]] > 1.25:
                chars[sy[k], sx[k]] = "+" if (i + k) % 9 == 0 else "."
                v[sy[k], sx[k]] = 0.6 if chars[sy[k], sx[k]] == "+" else 0.35
        chars[mask] = " "
        for k in range(P):                              # petals drift over everything
            x = int((px[k] + t * COLS * laps[k]) % COLS)
            y = int(round(py[k] + 1.6 * np.sin(2 * np.pi * t * laps[k] + bob[k]))) % ROWS
            chars[y, x] = pg[k]; v[y, x] = 0.85
        frames.append((chars, v))

    write_svg(frames)


def tone(x):
    out = 0
    for ti, (lo, _) in enumerate(TONES):
        if x >= lo:
            out = ti
    return out


def write_svg(frames):
    W, H = COLS * CW, ROWS * LH + 4
    dur = N * FRAME_MS / 1000
    css = [
        "text{font-family:'JetBrains Mono','Cascadia Mono',Consolas,Menlo,'DejaVu Sans Mono',monospace;"
        f"font-size:{FS}px;white-space:pre}}",
        f".f{{opacity:0;animation:k {dur:.2f}s step-end infinite}}",
        f"@keyframes k{{0%{{opacity:1}}{100 / N:.4f}%{{opacity:0}}}}",
        *[f".t{ti}{{fill:{c}}}" for ti, (_, c) in enumerate(TONES)],
        *[f".f{i}{{animation-delay:{i * FRAME_MS / 1000 - dur:.2f}s}}" for i in range(N)],
    ]
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W:.0f} {H:.0f}" width="{W:.0f}" height="{H:.0f}">',
        "<style>" + "".join(css) + "</style>",
    ]
    for i, (chars, v) in enumerate(frames):
        out.append(f'<g class="f f{i}">')
        for r in range(ROWS):
            line = chars[r]
            if not "".join(line).strip():
                continue
            spans, cur, buf = [], 0, ""
            for ch, x in zip(line, v[r]):
                t = cur if ch == " " else tone(x)
                if t != cur and buf:
                    spans.append((cur, buf)); buf = ""
                cur = t
                buf += ch
            spans.append((cur, buf.rstrip()))
            inner = "".join(f'<tspan class="t{c}">{s}</tspan>' for c, s in spans if s)
            used = len("".join(s for _, s in spans))
            out.append(
                f'<text x="0" y="{(r + 1) * LH:.1f}" textLength="{used * CW:.1f}" '
                f'lengthAdjust="spacingAndGlyphs" xml:space="preserve">{inner}</text>'
            )
        out.append("</g>")
    out.append("</svg>")
    svg = "\n".join(out)
    OUT.write_text(svg, encoding="utf-8")
    print(f"{OUT.name}: {N} frames, {COLS}x{ROWS}, {len(svg) // 1024} KB")


if __name__ == "__main__":
    main()
