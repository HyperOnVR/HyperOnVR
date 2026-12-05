"""3D ASCII hero: the word HYPER as a solid, extruded, ray-marched object that
sways in space while a blade-like glint sweeps across its face. Rendered to
characters and written as a looping animated SVG -> assets/hero.svg

Run:  python .gen/hero3d.py            (needs numpy, pillow, scipy)
      python .gen/hero3d.py --png 12   (also dump frame 12 as a PNG to eyeball)
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt, map_coordinates

from svgascii import write_svg

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "hero.svg"

WORD = "HYPER"
FONT_FILE = "C:/Windows/Fonts/ariblk.ttf"
COLS, ROWS = 300, 50
CW, LH, FS = 3.6, 6.56, 5.95                 # svg cell width / line height / font size
N, FRAME_MS = 96, 45                       # 4.3 s loop, ~22 fps
DEPTH = 0.30                               # half thickness of the extrusion
RAMP = " .,:;-=+*cxoaO#%@"
BG_RAMP = " .'`"
TONES = [(0.0, "#2e2e2e"), (0.18, "#4a4a4a"), (0.34, "#6c6c6c"), (0.50, "#929292"),
         (0.66, "#b9b9b9"), (0.82, "#dedede"), (0.93, "#ffffff")]

rng = np.random.default_rng(3)
LIGHT_POS = np.array([-2.6, 2.2, -3.2])


# ---------------------------------------------------------------- text SDF
def text_sdf():
    """Signed distance field of the word, in units where cap height == 1."""
    font = ImageFont.truetype(FONT_FILE, 400)
    l, t, r, b = font.getbbox(WORD)
    pad = 120
    img = Image.new("L", (r - l + 2 * pad, b - t + 2 * pad), 0)
    ImageDraw.Draw(img).text((pad - l, pad - t), WORD, font=font, fill=255)
    m = np.asarray(img) > 127
    d = distance_transform_edt(~m) - distance_transform_edt(m)
    cap = (b - t)
    return d / cap, cap, img.size, pad


SDF2, CAP, (IW, IH), PAD = text_sdf()
HALF_W = (IW - 2 * PAD) / CAP / 2          # half-width of the word in cap units


def sdf2(x, y):
    """Sample the 2D SDF at word-space coords (origin at centre, y up)."""
    px = (x + HALF_W) * CAP + PAD
    py = (0.5 - y) * CAP + PAD
    inside = map_coordinates(SDF2, [py.ravel(), px.ravel()], order=1, mode="nearest").reshape(x.shape)
    # outside the baked image, fall back to distance to its border
    ox = np.maximum(np.maximum(-px, px - (IW - 1)), 0) / CAP
    oy = np.maximum(np.maximum(-py, py - (IH - 1)), 0) / CAP
    return inside + np.hypot(ox, oy)


def sdf3(p):
    d2 = sdf2(p[..., 0], p[..., 1])
    dz = np.abs(p[..., 2]) - DEPTH
    wx, wy = d2, dz
    return np.minimum(np.maximum(wx, wy), 0) + np.hypot(np.maximum(wx, 0), np.maximum(wy, 0)) - 0.012


def rot(ax, ay):
    cx, sx, cy, sy = np.cos(ax), np.sin(ax), np.cos(ay), np.sin(ay)
    rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    return ry @ rx


# ---------------------------------------------------------------- render
def render(t):
    # camera: perspective, looking down +z at the origin
    aspect = (COLS * CW) / (ROWS * LH)
    fov = 0.47
    u = ((np.arange(COLS) + 0.5) / COLS * 2 - 1) * fov * aspect
    v = (1 - (np.arange(ROWS) + 0.5) / ROWS * 2) * fov
    U, V = np.meshgrid(u, v)
    cam = np.array([0.0, 0.0, -5.6])
    dirs = np.stack([U, V, np.full_like(U, 2.2)], -1)
    dirs /= np.linalg.norm(dirs, axis=-1, keepdims=True)

    # object motion (periodic in t): a slow sway plus a little nod
    ay = 0.45 * np.sin(2 * np.pi * t)
    ax = 0.12 * np.sin(4 * np.pi * t + 0.7)
    R = rot(ax, ay)
    Rinv = R.T
    o = cam @ Rinv.T
    d = dirs @ Rinv.T

    dist = np.zeros(U.shape)
    hit = np.zeros(U.shape, bool)
    for _ in range(90):
        p = o + d * dist[..., None]
        s = sdf3(p)
        hit |= s < 0.002
        dist = np.where(hit, dist, dist + s * 0.9)
        if np.all(hit | (dist > 14)):
            break
    hit &= dist < 14
    p = o + d * dist[..., None]

    e = 0.004
    n = np.stack([
        sdf3(p + [e, 0, 0]) - sdf3(p - [e, 0, 0]),
        sdf3(p + [0, e, 0]) - sdf3(p - [0, e, 0]),
        sdf3(p + [0, 0, e]) - sdf3(p - [0, 0, e]),
    ], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
    nw = n @ R.T                                     # normals back in world space

    pw = p @ R.T                                     # hit points in world space
    L = LIGHT_POS - pw
    ldist = np.linalg.norm(L, axis=-1, keepdims=True)
    light = L / ldist
    atten = np.clip(2.6 / ldist[..., 0], 0, 1.4)
    view = -dirs
    ndl = np.sum(nw * light, -1)
    diff = np.clip(ndl, 0, 1) * atten
    refl = 2 * ndl[..., None] * nw - light
    spec = np.clip(np.sum(refl * view, -1), 0, 1) ** 28
    rim = (1 - np.clip(np.sum(nw * view, -1), 0, 1)) ** 3

    # the glint: a narrow diagonal band sweeping across the front face once per loop
    front = nw[..., 2] < -0.85
    sweep = -HALF_W - 1.2 + (2 * HALF_W + 2.4) * ((t * 1.0) % 1.0)
    band = np.exp(-((p[..., 0] + 0.35 * p[..., 1] - sweep) / 0.13) ** 2) * front

    lum = 0.06 + 0.62 * diff + 0.6 * spec + 0.3 * rim + 0.9 * band
    lum = np.clip(lum, 0, 1) ** 0.68
    return hit, lum


def background(i):
    """Faint drifting dust behind the word; periodic over the loop."""
    chars = np.full((ROWS, COLS), " ", dtype="<U1")
    vals = np.zeros((ROWS, COLS))
    t = i / N
    for k in range(len(DUST_X)):
        x = int((DUST_X[k] + t * COLS * DUST_LAPS[k]) % COLS)
        y = int(round(DUST_Y[k] + 1.4 * np.sin(2 * np.pi * (t * DUST_LAPS[k] + DUST_PH[k])))) % ROWS
        chars[y, x] = DUST_G[k]
        vals[y, x] = DUST_V[k]
    return chars, vals


DUST = 100
DUST_X = rng.random(DUST) * COLS
DUST_Y = rng.random(DUST) * ROWS
DUST_LAPS = rng.choice([-1, 1], DUST) * rng.integers(1, 3, DUST)
DUST_PH = rng.random(DUST)
DUST_G = rng.choice(list(".'`,"), DUST)
DUST_V = rng.uniform(0.05, 0.3, DUST)


def main():
    ramp = np.array(list(RAMP))
    frames = []
    for i in range(N):
        hit, lum = render(i / N)
        chars, vals = background(i)
        idx = np.clip((lum * (len(RAMP) - 1)).round().astype(int), 1, len(RAMP) - 1)
        chars = np.where(hit, ramp[idx], chars)
        vals = np.where(hit, lum, vals)
        frames.append((chars, vals))
        print(f"\rframe {i + 1}/{N}", end="", flush=True)
    size = write_svg(frames, OUT, CW, LH, FS, FRAME_MS, TONES)
    print(f"\n{OUT.name}: {N} frames, {COLS}x{ROWS}, {size // 1024} KB")

    if "--png" in sys.argv:
        k = int(sys.argv[sys.argv.index("--png") + 1])
        preview(frames[k], ROOT / ".gen" / f"hero3d_{k}.png")


def preview(frame, path):
    chars, vals = frame
    S = 2
    font = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", int(FS * S * 1.05))
    img = Image.new("RGB", (int(COLS * CW * S), int(ROWS * LH * S + 10)), "#0d1117")
    dr = ImageDraw.Draw(img)
    lo = np.array([t for t, _ in TONES])
    for r in range(ROWS):
        for c in range(COLS):
            if chars[r, c] != " ":
                col = TONES[int(np.searchsorted(lo, vals[r, c], side="right") - 1)][1]
                dr.text((c * CW * S, r * LH * S), chars[r, c], fill=col, font=font)
    img.save(path)
    print(path)


if __name__ == "__main__":
    main()
