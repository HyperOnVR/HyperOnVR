"""Build every rendered asset for the profile README.

    python .gen/build.py            # hero + headers + divider
    python .gen/build.py hero       # just one group
"""
import sys
from pathlib import Path

from word3d import Word3D

ASSETS = Path(__file__).resolve().parent.parent / "assets"


def hero():
    # 30 fps: 129 frames over a 4.3 s loop
    Word3D("HYPER", ASSETS / "hero.svg", cols=300, rows=50, frames=129, frame_ms=33).build()


HEADERS = {"about": "ABOUT", "craft": "WHAT I DO", "arsenal": "STACK", "activity": "ACTIVITY"}


def headers():
    for slug, word in HEADERS.items():
        Word3D(
            word, ASSETS / f"h-{slug}.svg",
            cols=230, rows=17, cw=3.6, lh=6.56, fs=5.95,
            frames=60, frame_ms=50,                 # 3 s loop, glint sweeps once
            depth=0.24, sway=0.22, nod=0.06, fit=1.04,
            align="left", dust=0, seed=len(word),
        ).build()


def divider():
    from divider import build
    build(ASSETS / "divider.svg")


GROUPS = {"hero": hero, "headers": headers, "divider": divider}

if __name__ == "__main__":
    for name in (sys.argv[1:] or GROUPS):
        GROUPS[name]()
