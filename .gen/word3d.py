"""Ray-marched 3D ASCII text -> looping animated SVG.

A word is rasterised, turned into a signed distance field, extruded into a
solid slab and ray-marched from a perspective camera. It sways and nods on a
seamless loop while a blade-like glint sweeps across the front faces; the lit
surface is mapped onto a character ramp and grey tones.

Used by repo_banners.py for the per-repo README banners.
"""
from dataclasses import dataclass, field
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from scipy.ndimage import distance_transform_edt, map_coordinates

from svgascii import write_svg

FONT_FILE = "C:/Windows/Fonts/ariblk.ttf"
RAMP = " .,:;-=+*cxoaO#%@"
TONES = [(0.0, "#2e2e2e"), (0.18, "#4a4a4a"), (0.34, "#6c6c6c"), (0.50, "#929292"),
         (0.66, "#b9b9b9"), (0.82, "#dedede"), (0.93, "#ffffff")]


@dataclass
class Word3D:
    word: str
    out: Path
    cols: int
    rows: int
    cw: float = 3.6
    lh: float = 6.56
    fs: float = 5.95
    frames: int = 96
    frame_ms: int = 45
    depth: float = 0.30
    sway: float = 0.45
    nod: float = 0.12
    fit: float = 1.15
    dust: int = 100
    glint_width: float = 0.13
    seed: int = 3
    light: tuple = (-2.6, 2.2, -3.2)
    cam_z: float = -5.6
    tones: list = field(default_factory=lambda: TONES)

    def __post_init__(self):
        font = ImageFont.truetype(FONT_FILE, 400)
        l, t, r, b = font.getbbox(self.word)
        pad = 120
        img = Image.new("L", (r - l + 2 * pad, b - t + 2 * pad), 0)
        ImageDraw.Draw(img).text((pad - l, pad - t), self.word, font=font, fill=255)
        m = np.asarray(img) > 127
        self.cap = b - t
        self.sdf_img = (distance_transform_edt(~m) - distance_transform_edt(m)) / self.cap
        self.iw, self.ih = img.size
        self.pad = pad
        self.half_w = (self.iw - 2 * pad) / self.cap / 2
        self.rng = np.random.default_rng(self.seed)
        # long words get less sway so their ends don't swing out of frame
        self.sway = min(self.sway, 0.45 * 3.4 / max(self.half_w, 3.4))

    def sdf2(self, x, y):
        px = (x + self.half_w) * self.cap + self.pad
        py = (0.5 - y) * self.cap + self.pad
        inside = map_coordinates(self.sdf_img, [py.ravel(), px.ravel()], order=1, mode="nearest").reshape(x.shape)
        ox = np.maximum(np.maximum(-px, px - (self.iw - 1)), 0) / self.cap
        oy = np.maximum(np.maximum(-py, py - (self.ih - 1)), 0) / self.cap
        return inside + np.hypot(ox, oy)

    def sdf3(self, p):
        wx = self.sdf2(p[..., 0], p[..., 1])
        wy = np.abs(p[..., 2]) - self.depth
        return np.minimum(np.maximum(wx, wy), 0) + np.hypot(np.maximum(wx, 0), np.maximum(wy, 0)) - 0.012

    def rays(self):
        aspect = (self.cols * self.cw) / (self.rows * self.lh)
        dist = -self.cam_z
        fov = max(self.half_w * self.fit * 2.2 / (dist * aspect), 0.5 * 1.6 * 2.2 / dist)
        u = ((np.arange(self.cols) + 0.5) / self.cols * 2 - 1) * fov * aspect
        v = (1 - (np.arange(self.rows) + 0.5) / self.rows * 2) * fov
        U, V = np.meshgrid(u, v)
        d = np.stack([U, V, np.full_like(U, 2.2)], -1)
        return d / np.linalg.norm(d, axis=-1, keepdims=True)

    @staticmethod
    def rot(ax, ay):
        cx, sx, cy, sy = np.cos(ax), np.sin(ax), np.cos(ay), np.sin(ay)
        rx = np.array([[1, 0, 0], [0, cx, -sx], [0, sx, cx]])
        ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
        return ry @ rx

    def render(self, t, dirs):
        R = self.rot(self.nod * np.sin(4 * np.pi * t + 0.7), self.sway * np.sin(2 * np.pi * t))
        o = np.array([0.0, 0.0, self.cam_z]) @ R
        d = dirs @ R
        dist = np.zeros(dirs.shape[:2])
        hit = np.zeros(dirs.shape[:2], bool)
        for _ in range(96):
            s = self.sdf3(o + d * dist[..., None])
            hit |= s < 0.002
            dist = np.where(hit, dist, dist + s * 0.9)
            if np.all(hit | (dist > 16)):
                break
        hit &= dist < 16
        p = o + d * dist[..., None]
        e = 0.004
        n = np.stack([self.sdf3(p + v) - self.sdf3(p - v) for v in np.eye(3) * e], -1)
        n /= np.linalg.norm(n, axis=-1, keepdims=True) + 1e-9
        nw, pw = n @ R.T, p @ R.T
        L = np.array(self.light) - pw
        ld = np.linalg.norm(L, axis=-1, keepdims=True)
        L /= ld
        view = -dirs
        ndl = np.sum(nw * L, -1)
        diff = np.clip(ndl, 0, 1) * np.clip(2.6 / ld[..., 0], 0, 1.4)
        spec = np.clip(np.sum((2 * ndl[..., None] * nw - L) * view, -1), 0, 1) ** 28
        rim = (1 - np.clip(np.sum(nw * view, -1), 0, 1)) ** 3
        front = nw[..., 2] < -0.85
        sweep = -self.half_w - 1.2 + (2 * self.half_w + 2.4) * (t % 1.0)
        band = np.exp(-((p[..., 0] + 0.35 * p[..., 1] - sweep) / self.glint_width) ** 2) * front
        lum = 0.06 + 0.62 * diff + 0.6 * spec + 0.3 * rim + 0.9 * band
        return hit, np.clip(lum, 0, 1) ** 0.68

    def build(self):
        n, rows, cols = self.frames, self.rows, self.cols
        dirs = self.rays()
        ramp = np.array(list(RAMP))
        D = self.dust
        dx, dy = self.rng.random(D) * cols, self.rng.random(D) * rows
        laps = self.rng.choice([-1, 1], D) * self.rng.integers(1, 3, D)
        ph, g = self.rng.random(D), self.rng.choice(list(".'`,"), D)
        dv = self.rng.uniform(0.05, 0.3, D)
        frames = []
        for i in range(n):
            t = i / n
            chars = np.full((rows, cols), " ", dtype="<U1")
            vals = np.zeros((rows, cols))
            for k in range(D):
                x = int((dx[k] + t * cols * laps[k]) % cols)
                y = int(round(dy[k] + 1.4 * np.sin(2 * np.pi * (t * laps[k] + ph[k])))) % rows
                chars[y, x], vals[y, x] = g[k], dv[k]
            hit, lum = self.render(t, dirs)
            idx = np.clip((lum * (len(RAMP) - 1)).round().astype(int), 1, len(RAMP) - 1)
            frames.append((np.where(hit, ramp[idx], chars), np.where(hit, lum, vals)))
        size = write_svg(frames, self.out, self.cw, self.lh, self.fs, self.frame_ms, self.tones)
        print(f"  {self.word:<16} -> {self.out.parent.parent.name}: {n} frames, {cols}x{rows}, {size // 1024} KB")
        return frames
