#!/usr/bin/env python3
"""One-page progress dashboard: four measured figures + the status table."""

from __future__ import annotations

import os
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

_FONTS = [os.environ.get("XDNA_DASHBOARD_FONT", ""),
          "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
          "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"]
FONT = next((f for f in _FONTS if f and os.path.exists(f)), None)
BG = (248, 248, 248)
FG = (28, 28, 28)
MUT = (110, 110, 110)
OK = (40, 130, 70)

W, H = 1640, 1400
PAD = 40
FIG_W, FIG_H = 760, 451
FIG_DIR = Path("docs/figures")

PANELS = [
    ("static_vs_measured.png", 0, 0),
    ("overhead_scaling.png", 1, 0),
    ("trace_coverage.png", 0, 1),
    ("pmode_ab.png", 1, 1),
]


def font(size: int) -> ImageFont.FreeTypeFont:
    if FONT is None:
        return ImageFont.load_default()
    return ImageFont.truetype(FONT, size)


def main() -> int:
    img = Image.new("RGB", (W, H), BG)
    d = ImageDraw.Draw(img)
    d.text((PAD, 28), "xdna-prof — M0/M1/M2 进度", font=font(30), fill=FG)
    d.text((PAD, 66), "36 tests · verify_m0/1/2 · 所有数字为本机实测或工具输出", font=font(15), fill=MUT)

    left = [
        ("M0 静态", "PASS", "schedule/VLIW/bubble/SOL · txn/asm/machine · 逐字节可复现"),
        ("M1 计数器", "PASS", "64 windows · 333.8 cycles/call · 回读 18.6–31 µs/read"),
        ("M2 trace", "PASS*", "1/2 worker 完整；8 worker 用 rotate 2×4 = 494–508/512"),
        ("pkexec", "PASS", "841→1786 MHz，wall 118.6→91.2 µs，cycles 不变"),
    ]
    y = 100
    for name, status, detail in left:
        d.text((PAD, y), name, font=font(16), fill=FG)
        d.text((PAD + 170, y), status, font=font(16), fill=OK if status == "PASS" else (170, 120, 20))
        d.text((PAD, y + 22), detail, font=font(12), fill=MUT)
        y += 58

    right = [
        ("trace run header", "64 B in BO", "magic/seq/t0/t1/clock；converter 剥离并注入"),
        ("视觉接口", "xdna.viz/v1", "timeline/flame/bars/line/histogram，给 JS 队友"),
        ("设备", "clean", "No hardware contexts；pmode 已回 default"),
        ("仓库", "xdna-prof", "commits 6578f4d…d966b68（+ artlite 362a59cb）"),
    ]
    y = 100
    for name, status, detail in right:
        d.text((860, y), name, font=font(16), fill=FG)
        d.text((1030, y), status, font=font(16), fill=FG)
        d.text((860, y + 22), detail, font=font(12), fill=MUT)
        y += 58

    d.text((PAD, 345), "* M2 的硬边界：单次 8-worker trace 仅 23%（≤4 南下流）；4-worker 捕获 97% 但 clean 配对低。",
           font=font(13), fill=(170, 90, 40))

    top = 380
    for name, col, row in PANELS:
        p = FIG_DIR / name
        if not p.exists():
            continue
        tile = Image.open(p).convert("RGB").resize((FIG_W, FIG_H), Image.LANCZOS)
        x = PAD + col * (FIG_W + 20)
        y = top + row * (FIG_H + 20)
        img.paste(tile, (x, y))
        d.rectangle([x, y, x + FIG_W, y + FIG_H], outline=(210, 210, 210))

    d.text((PAD, H - 40), "生成：scripts/dashboard.py ← docs/figures/*.png；复跑：scripts/verify_m0/1/2.sh + scripts/plot_results.py",
           font=font(13), fill=MUT)
    out = FIG_DIR / "dashboard.png"
    img.save(out)
    print(out)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
