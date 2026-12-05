"""3D ASCII contribution city -> assets/city.svg

Your last year of GitHub contributions as a field of 371 tiles (53 weeks x 7
days), ray-marched in 3D and drawn in characters. Days with contributions rise
as towers and glow; a scanning light sweeps across the year while the camera
drifts. Rebuilt daily by .github/workflows/city.yml.

Run locally:  python .gen/city.py            (uses `gh auth token`)
In Actions:   GITHUB_TOKEN / GH_TOKEN is read from the environment.
Needs only numpy.
"""
import json
import os
import subprocess
import sys
import urllib.request
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from svgascii import write_svg  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "city.svg"
USER = os.environ.get("CITY_USER", "HyperOnVR")

COLS, ROWS = 200, 27
CW, LH, FS = 5.4, 9.84, 8.9
N, FRAME_MS = 72, 60                       # 4.3 s loop
RAMP = " .,:;-=+*cxoaO#%@"
TONES = [(0.0, "#262626"), (0.16, "#3e3e3e"), (0.30, "#5c5c5c"), (0.46, "#828282"),
         (0.62, "#a9a9a9"), (0.78, "#d0d0d0"), (0.92, "#ffffff")]
TILE = 0.40                                # half width of a tile (cell pitch = 1)
FLOOR_H = 0.10                             # empty days are thin slabs
MAX_H = 4.2                                # tallest tower


# ---------------------------------------------------------------- data
def token():
    for k in ("GH_TOKEN", "GITHUB_TOKEN"):
        if os.environ.get(k):
            return os.environ[k]
    return subprocess.check_output(["gh", "auth", "token"], text=True).strip()


def contributions():
    q = {"query": 'query($u:String!){user(login:$u){contributionsCollection{contributionCalendar{'
                  'totalContributions weeks{contributionDays{contributionCount weekday}}}}}}',
         "variables": {"u": USER}}
    req = urllib.request.Request(
        "https://api.github.com/graphql", data=json.dumps(q).encode(),
        headers={"Authorization": f"bearer {token()}", "Content-Type": "application/json",
                 "User-Agent": "profile-city"})
    cal = json.load(urllib.request.urlopen(req))["data"]["user"]["contributionsCollection"]["contributionCalendar"]
    weeks = cal["weeks"][-53:]
    grid = np.full((53, 7), -1, dtype=int)            # -1 = day not in range (no tile)
    off = 53 - len(weeks)
    for w, week in enumerate(weeks):
        for d in week["contributionDays"]:
            grid[w + off, d["weekday"]] = d["contributionCount"]
    return grid, cal["totalContributions"]


# ---------------------------------------------------------------- scene
def level_of(grid):
    """0..1 per day. Scaled to the 90th percentile of active days so one huge
    day doesn't flatten everything else; log so small days still show."""
    active = grid[grid > 0]
    ref = max(np.percentile(active, 90) if active.size else 4, 4)
    return np.clip(np.log1p(np.maximum(grid, 0)) / np.log1p(ref), 0, 1)


def heights(grid):
    lvl = level_of(grid)
    h = np.where(grid > 0, 0.9 + (MAX_H - 0.9) * lvl, FLOOR_H)
    return np.where(grid < 0, 0.0, h)


def make_sdf(h):
    W, D = h.shape

    def sdf(p):
        x, y, z = p[..., 0], p[..., 1], p[..., 2]
        i = np.clip(np.floor(x).astype(int), 0, W - 1)
        j = np.clip(np.floor(z).astype(int), 0, D - 1)
        hh = h[i, j]
        cx, cz = i + 0.5, j + 0.5
        qx = np.abs(x - cx) - TILE
        qy = np.abs(y - hh / 2) - hh / 2
        qz = np.abs(z - cz) - TILE
        out = np.sqrt(np.maximum(qx, 0) ** 2 + np.maximum(qy, 0) ** 2 + np.maximum(qz, 0) ** 2)
        inside = np.minimum(np.maximum(qx, np.maximum(qy, qz)), 0)
        d = np.where(hh > 0, out + inside, 1.0)
        # outside the field: distance to its bounding box keeps rays moving
        bx = np.maximum(np.maximum(-x, x - W), 0)
        bz = np.maximum(np.maximum(-z, z - D), 0)
        d = np.where((bx > 0) | (bz > 0), np.hypot(bx, bz) + 0.05, d)
        return np.minimum(d, 0.45)                    # never step past a neighbouring tile

    return sdf


def look_at(cam, target):
    f = target - cam; f /= np.linalg.norm(f)
    r = np.cross(np.array([0.0, 1.0, 0.0]), f); r /= np.linalg.norm(r)
    u = np.cross(f, r)
    return r, u, f


def render(t, sdf, h, grid):
    W, D = h.shape
    centre = np.array([W / 2, 0.6, D / 2])
    yaw = 0.022 * np.sin(2 * np.pi * t)
    pitch = np.radians(40 + 3 * np.sin(4 * np.pi * t))
    dist = 40.0
    cam = centre + dist * np.array([np.sin(yaw) * np.cos(pitch), np.sin(pitch), -np.cos(yaw) * np.cos(pitch)])
    r, u, f = look_at(cam, centre + np.array([0, 1.0, 0]))

    aspect = (COLS * CW) / (ROWS * LH)
    fov = 0.175
    sx = ((np.arange(COLS) + 0.5) / COLS * 2 - 1) * fov * aspect
    sy = (1 - (np.arange(ROWS) + 0.5) / ROWS * 2) * fov
    SX, SY = np.meshgrid(sx, sy)
    d = SX[..., None] * r + SY[..., None] * u + 1.0 * f
    d /= np.linalg.norm(d, axis=-1, keepdims=True)

    # start rays at the field's bounding box (fast skip of empty space)
    tmin = np.zeros(SX.shape)
    with np.errstate(divide="ignore", invalid="ignore"):
        ty = (MAX_H + 0.2 - cam[1]) / d[..., 1]
    tmin = np.where(ty > 0, ty, 0)
    s = tmin.copy()
    hit = np.zeros(SX.shape, bool)
    for _ in range(160):
        p = cam + d * s[..., None]
        dd = sdf(p)
        hit |= dd < 0.003
        s = np.where(hit, s, s + dd)
        if np.all(hit | (s > 90) | (p[..., 1] < -0.5)):
            break
    p = cam + d * s[..., None]
    hit &= (s < 90) & (p[..., 1] > -0.2)

    e = 0.003
    n = np.stack([sdf(p + v) - sdf(p - v) for v in np.eye(3) * e], -1)
    n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9

    sun = np.array([-0.45, 0.8, -0.4]); sun /= np.linalg.norm(sun)
    diff = np.clip(n @ sun, 0, 1)
    view = -d
    spec = np.clip(np.sum((2 * (n @ sun)[..., None] * n - sun) * view, -1), 0, 1) ** 20

    # scanning light: a soft vertical band sweeping across the weeks once per loop
    scan_x = -6 + (W + 12) * t
    scan = np.exp(-((p[..., 0] - scan_x) / 2.2) ** 2)

    # towers glow from their contribution level; tops brightest
    i = np.clip(np.floor(p[..., 0]).astype(int), 0, W - 1)
    j = np.clip(np.floor(p[..., 2]).astype(int), 0, D - 1)
    level = LEVEL[i, j]
    top = n[..., 1] > 0.9
    glow = level * (0.55 + 0.35 * top)

    lum = 0.14 + 0.45 * diff + 0.35 * spec + 1.1 * glow + 0.6 * scan * (0.35 + level)
    lum = np.where(level > 0, lum, lum * 0.85)          # empty days sit back
    return hit, np.clip(lum, 0, 1) ** 0.62


def main():
    global LEVEL
    grid, total = contributions()
    LEVEL = level_of(grid)
    h = heights(grid)
    sdf = make_sdf(h)
    ramp = np.array(list(RAMP))
    frames = []
    for k in range(N):
        hit, lum = render(k / N, sdf, h, grid)
        idx = np.clip((lum * (len(RAMP) - 1)).round().astype(int), 1, len(RAMP) - 1)
        frames.append((np.where(hit, ramp[idx], " "), np.where(hit, lum, 0.0)))
        print(f"\rframe {k + 1}/{N}", end="", flush=True)
    size = write_svg(frames, OUT, CW, LH, FS, FRAME_MS, TONES)
    print(f"\n{OUT.name}: {total} contributions, {N} frames, {COLS}x{ROWS}, {size // 1024} KB")
    if "--png" in sys.argv:
        preview(frames[int(sys.argv[sys.argv.index("--png") + 1])])


def preview(frame):
    from PIL import Image, ImageDraw, ImageFont
    chars, vals = frame
    S = 2
    font = ImageFont.truetype("C:/Windows/Fonts/consola.ttf", int(FS * S * 1.05))
    img = Image.new("RGB", (int(COLS * CW * S), int(ROWS * LH * S + 10)), "#0d1117")
    dr = ImageDraw.Draw(img)
    lo = np.array([t for t, _ in TONES])
    for r in range(ROWS):
        for c in range(COLS):
            if chars[r, c] != " ":
                dr.text((c * CW * S, r * LH * S), chars[r, c],
                        fill=TONES[int(np.searchsorted(lo, vals[r, c], side="right") - 1)][1], font=font)
    path = ROOT / ".gen" / "city_preview.png"
    img.save(path)
    print(path)


if __name__ == "__main__":
    main()
