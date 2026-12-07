"""Render a matching 3D ASCII banner for each repo -> <repo>/.github/banner.svg

    python .gen/repo_banners.py <checkout-root> [repo ...]
"""
import sys
from pathlib import Path

from word3d import Word3D

TITLES = {
    "Hey-Its-Me-Its-Verity": "VERITY",
    "Keyify": "KEYIFY",
    "Proxies": "PROXIES",
    "Autoclaw2-API": "AUTOCLAW2",
    "Railway-Proxy": "RAILWAY",
    "Anvil": "ANVIL",
    "444-JSON-Maker": "444 JSON",
    "DPH-Toolkit": "DPH TOOLKIT",
    "444-Name-Generator": "444 NAMES",
    "Playfab-Manager": "PLAYFAB",
    "PizzaRouter": "PIZZAROUTER",
}


def main():
    root = Path(sys.argv[1])
    for repo in (sys.argv[2:] or TITLES):
        out = root / repo / ".github" / "banner.svg"
        out.parent.mkdir(parents=True, exist_ok=True)
        # same look as the profile hero, a little shorter and lighter
        Word3D(TITLES[repo], out, cols=260, rows=40, cw=4.15, lh=7.57, fs=6.85,
               frames=72, frame_ms=60, dust=70, seed=len(repo)).build()


if __name__ == "__main__":
    main()
