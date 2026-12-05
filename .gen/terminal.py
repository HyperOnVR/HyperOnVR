"""Animated fake-terminal SVG for the profile README -> assets/terminal.svg

Commands type out character by character, their output appears after a short
beat, and a block cursor blinks at the end. Plays once per page load (SMIL,
which GitHub renders inside <img> SVGs), then holds the final state.

Run:  python .gen/terminal.py
"""
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "terminal.svg"

W = 1080
PAD_X, TOP = 28, 62
LH, FS, CW = 22, 14, 8.43          # line height, font size, approx monospace advance
TYPE_MS, CMD_PAUSE, OUT_PAUSE = 55, 350, 160

PROMPT = [("hyper", "#e6e6e6"), ("@", "#5c5c5c"), ("katana", "#9a9a9a"), (" ~ ", "#5c5c5c"), ("$ ", "#e6e6e6")]

SCRIPT = [
    ("whoami", [
        [("hyper", "#f0f0f0"), ("  //  ", "#4a4a4a"), ("uk", "#9a9a9a"), ("  //  ", "#4a4a4a"),
         ("quiet code, sharp edges", "#9a9a9a")],
    ]),
    ("cat about.txt", [
        [("I take things apart until I understand every piece,", "#bdbdbd")],
        [("then put them back together sharper than they were.", "#bdbdbd")],
    ]),
    ("ls ./focus", [
        [("proxies/", "#f0f0f0"), ("    ", ""), ("api-tooling/", "#f0f0f0"), ("    ", ""),
         ("automation/", "#f0f0f0"), ("    ", ""), ("vr-mods/", "#f0f0f0"), ("    ", ""),
         ("reverse-engineering/", "#f0f0f0")],
    ]),
    ("cat stack.txt", [
        [("python", "#9a9a9a"), ("  ·  ", "#4a4a4a"), ("javascript", "#9a9a9a"), ("  ·  ", "#4a4a4a"),
         ("lua", "#9a9a9a"), ("  ·  ", "#4a4a4a"), ("c#", "#9a9a9a"), ("  ·  ", "#4a4a4a"),
         ("unity", "#9a9a9a"), ("  ·  ", "#4a4a4a"), ("html", "#9a9a9a")],
    ]),
    ("uptime", [
        [("up since 2025", "#bdbdbd"), ("  ·  ", "#4a4a4a"), ("most blades stay sheathed", "#6e6e6e")],
    ]),
]


def tspans(parts):
    return "".join(
        f'<tspan fill="{c or "#000"}">{escape(t)}</tspan>' if c else escape(t) for t, c in parts
    )


def main():
    n_lines = sum(1 + len(o) for _, o in SCRIPT) + 1
    H = TOP + n_lines * LH + 26
    prompt_len = sum(len(t) for t, _ in PROMPT)

    body, defs = [], []
    t = 600                        # ms: start after the window "opens"
    row = 0
    for ci, (cmd, outputs) in enumerate(SCRIPT):
        y = TOP + row * LH
        # prompt appears instantly
        body.append(
            f'<text x="{PAD_X}" y="{y}" opacity="0">{tspans(PROMPT)}'
            f'<set attributeName="opacity" to="1" begin="{t}ms" fill="freeze"/></text>'
        )
        # command types out behind a clip rect stepping one char at a time
        x0 = PAD_X + prompt_len * CW
        steps = len(cmd)
        widths = ";".join(f"{k * CW:.2f}" for k in range(steps + 1))
        times = ";".join(f"{k / steps:.4f}" for k in range(steps + 1))
        dur = steps * TYPE_MS
        defs.append(
            f'<clipPath id="c{ci}"><rect x="{x0 - 1:.1f}" y="{y - LH + 5}" width="0" height="{LH}">'
            f'<animate attributeName="width" values="{widths}" keyTimes="{times}" calcMode="discrete" '
            f'dur="{dur}ms" begin="{t + 120}ms" fill="freeze"/></rect></clipPath>'
        )
        body.append(
            f'<text x="{x0:.1f}" y="{y}" fill="#f0f0f0" clip-path="url(#c{ci})">{escape(cmd)}</text>'
        )
        t += 120 + dur + CMD_PAUSE
        row += 1
        for out in outputs:
            y = TOP + row * LH
            body.append(
                f'<text x="{PAD_X}" y="{y}" opacity="0">{tspans(out)}'
                f'<set attributeName="opacity" to="1" begin="{t}ms" fill="freeze"/></text>'
            )
            t += OUT_PAUSE
            row += 1
        t += 250

    # final prompt + blinking block cursor
    y = TOP + row * LH
    cx = PAD_X + prompt_len * CW
    body.append(
        f'<text x="{PAD_X}" y="{y}" opacity="0">{tspans(PROMPT)}'
        f'<set attributeName="opacity" to="1" begin="{t}ms" fill="freeze"/></text>'
    )
    body.append(
        f'<rect x="{cx:.1f}" y="{y - FS + 2}" width="{CW:.1f}" height="{FS + 3}" fill="#e6e6e6" opacity="0">'
        f'<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;0.5;0.5;1" dur="1s" '
        f'begin="{t}ms" repeatCount="indefinite"/></rect>'
    )

    svg = f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">
<style>text{{font-family:'JetBrains Mono','Cascadia Mono',Consolas,Menlo,'DejaVu Sans Mono',monospace;font-size:{FS}px;white-space:pre}}</style>
<defs>{"".join(defs)}</defs>
<rect x="0.5" y="0.5" width="{W - 1}" height="{H - 1}" rx="10" fill="#0b0b0b" stroke="#262626"/>
<path d="M0.5 36 H{W - 0.5}" stroke="#1e1e1e"/>
<circle cx="22" cy="18" r="5.5" fill="#3a3a3a"/><circle cx="40" cy="18" r="5.5" fill="#2c2c2c"/><circle cx="58" cy="18" r="5.5" fill="#1f1f1f"/>
<text x="{W / 2}" y="22" fill="#5c5c5c" font-size="12" text-anchor="middle">hyper@katana: ~</text>
{chr(10).join(body)}
</svg>'''
    OUT.write_text(svg, encoding="utf-8")
    print(f"{OUT.name}: {W}x{H}, plays in {t / 1000:.1f}s, {len(svg) // 1024} KB")


if __name__ == "__main__":
    main()
