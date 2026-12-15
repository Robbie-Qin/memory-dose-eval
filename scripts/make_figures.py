#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate aggregate figures for README / RESULTS_AGGREGATE from public aggregate numbers only."""
from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "figures"
OUT.mkdir(parents=True, exist_ok=True)
S = 2  # supersampling factor

BLUE = "#257de0"
ORANGE = "#f47230"
AQUA = "#00b894"
TEXT = "#191919"
SECOND = "#666666"
GRID = "#e6e6e6"
AXIS = "#b3b3b3"
SURFACE = "#ffffff"

FONT_REG = r"C:\Windows\Fonts\segoeui.ttf"
FONT_BOLD = r"C:\Windows\Fonts\segoeuib.ttf"


def font(size, bold=False):
    return ImageFont.truetype(FONT_BOLD if bold else FONT_REG, int(round(size * S)))


def canvas(w, h, bg=SURFACE):
    img = Image.new("RGB", (w * S, h * S), bg)
    return img, ImageDraw.Draw(img)


def p(*vals):
    return tuple(int(round(v * S)) for v in vals)


def finish(img, name):
    w, h = img.size
    img = img.resize((w // S, h // S), Image.LANCZOS)
    path = OUT / name
    img.save(path, optimize=True)
    print("wrote", path, img.size)


def text(d, xy, s, size=12, fill=TEXT, bold=False, anchor="la"):
    d.text(p(*xy), s, font=font(size, bold), fill=fill, anchor=anchor)


# ---------------------------------------------------------------------------
# Figure 1: main dose-response curves (small multiples: DeepSeek, Qwen)
# ---------------------------------------------------------------------------
def fig_main():
    W, H = 1200, 590
    img, d = canvas(W, H)
    text(d, (44, 24), "Memory retrieval dose response: rule hard_pass", 22, TEXT, True)
    text(d, (44, 58), "50 clean probes × 5 dose levels × 3 seeds per point (n=150); total prompt budget 12K tokens",
         12.5, SECOND)

    # legend (global)
    lx, ly = 46, 92
    d.line(p(lx, ly, lx + 28, ly), fill=BLUE, width=int(2.2 * S))
    d.ellipse(p(lx + 14 - 4, ly - 4, lx + 14 + 4, ly + 4), fill=BLUE, outline=SURFACE, width=int(2 * S))
    text(d, (lx + 36, ly), "Lexical (bigram + importance)", 12, TEXT, anchor="lm")
    lx2 = 300
    d.line(p(lx2, ly, lx2 + 28, ly), fill=ORANGE, width=int(2.2 * S))
    d.ellipse(p(lx2 + 14 - 4, ly - 4, lx2 + 14 + 4, ly + 4), fill=ORANGE, outline=SURFACE, width=int(2 * S))
    text(d, (lx2 + 36, ly), "Semantic (text-embedding-v4, 1024-d)", 12, TEXT, anchor="lm")

    panels = [
        ("DeepSeek-V4.1-Flash (1214)",
         {"Lexical": [0.053, 0.500, 0.527, 0.507, 0.553],
          "Semantic": [0.060, 0.493, 0.553, 0.520, 0.527]}),
        ("Qwen4-max",
         {"Lexical": [0.020, 0.520, 0.520, 0.500, 0.513],
          "Semantic": [0.013, 0.500, 0.540, 0.520, 0.560]}),
    ]
    doses = ["0", "1K", "2K", "4K", "8K"]
    x0 = 44
    gap = 54
    pw = (W - 88 - gap) / 2
    top, bottom = 150, 520
    ymax = 0.65

    for pi, (title, series) in enumerate(panels):
        left = x0 + pi * (pw + gap)
        right = left + pw
        text(d, (left, 124), title, 14, TEXT, True)
        pl, pr = left + 44, right - 66
        # grid + y labels
        for val in [0.0, 0.2, 0.4, 0.6]:
            yy = bottom - (val / ymax) * (bottom - top)
            d.line(p(left, yy, right, yy), fill=GRID, width=S)
            if pi == 0:
                text(d, (left - 8, yy), f"{val:.1f}", 10.5, SECOND, anchor="rm")
        d.line(p(left, bottom, right, bottom), fill=AXIS, width=int(1.2 * S))
        # x labels
        n = len(doses)
        xs = [pl + i * (pr - pl) / (n - 1) for i in range(n)]
        for xx, lab in zip(xs, doses):
            text(d, (xx, bottom + 12), lab, 11, SECOND, anchor="ma")
        text(d, ((left + right) / 2, bottom + 36), "memory token target", 11, SECOND, anchor="ma")
        # lines
        end_vals = {name: series[name][-1] for name in ("Lexical", "Semantic")}
        higher = "Lexical" if end_vals["Lexical"] >= end_vals["Semantic"] else "Semantic"
        for name, color in [("Lexical", BLUE), ("Semantic", ORANGE)]:
            vals = series[name]
            pts = [(xs[i], bottom - (vals[i] / ymax) * (bottom - top)) for i in range(n)]
            d.line([p(x, y) for x, y in pts], fill=color, width=int(2.4 * S), joint="curve")
            for x, y in pts:
                r = 4.2
                d.ellipse(p(x - r - 2, y - r - 2, x + r + 2, y + r + 2), fill=SURFACE)
                d.ellipse(p(x - r, y - r, x + r, y + r), fill=color)
            # selective direct labels at last point, offset away from the other series
            xlast, ylast = pts[-1]
            dy = -12 if name == higher else 12
            text(d, (xlast + 10, ylast + dy), f"{vals[-1]:.3f}", 11.5, TEXT, True, anchor="lm")

    finish(img, "main_dose_response.png")


# ---------------------------------------------------------------------------
# Figure 2: baseline / control comparison (horizontal bars)
# ---------------------------------------------------------------------------
def fig_baselines():
    rows = [
        ("Dose · 2K semantic", "Dose", 0.553),
        ("Dose · 8K lexical", "Dose", 0.553),
        ("Dose · 2K lexical", "Dose", 0.527),
        ("Full-context · ~25K", "Baseline", 0.507),
        ("Dose · 1K lexical", "Dose", 0.500),
        ("Top-20 · lexical 1.6K", "Baseline", 0.500),
        ("Top-10 · semantic 463", "Baseline", 0.493),
        ("Random · 8K", "Control", 0.300),
        ("Summary · 2.3K", "Baseline", 0.233),
        ("Random · 2K", "Control", 0.120),
        ("No memory · 0K", "Control", 0.053),
    ]
    colors = {"Dose": BLUE, "Baseline": ORANGE, "Control": AQUA}
    W, H = 1200, 610
    img, d = canvas(W, H)
    text(d, (44, 24), "Rule hard_pass by condition", 22, TEXT, True)
    text(d, (44, 58), "DeepSeek-V4.1-Flash (1214), same 50 clean probes; memory tokens shown in labels", 12.5, SECOND)
    # legend
    lx = 44
    for label, key in [("Dose (main grid)", "Dose"), ("Baseline", "Baseline"), ("Control / random", "Control")]:
        d.ellipse(p(lx, 92, lx + 10, 102), fill=colors[key])
        text(d, (lx + 16, 97), label, 11.5, TEXT, anchor="lm")
        lx += 168
    left, right = 330, 1110
    top = 145
    row_h = 37
    bar_h = 20
    xmax = 0.6
    # vertical grid + x labels
    for val in [0.0, 0.1, 0.2, 0.3, 0.4, 0.5, 0.6]:
        xx = left + (val / xmax) * (right - left)
        d.line(p(xx, top - 8, xx, top + len(rows) * row_h - 8), fill=GRID, width=S)
        text(d, (xx, top + len(rows) * row_h + 6), f"{val:.1f}", 10.5, SECOND, anchor="ma")
    for i, (label, kind, val) in enumerate(rows):
        cy = top + i * row_h + bar_h / 2 - 4
        y0 = cy - bar_h / 2
        y1 = cy + bar_h / 2
        x1 = left + (val / xmax) * (right - left)
        radius = 4
        if x1 > left + 1:
            d.rounded_rectangle(p(left, y0, x1, y1), radius=int(radius * S), fill=colors[kind])
            d.rectangle(p(left, y0, left + radius, y1), fill=colors[kind])
        text(d, (left - 14, cy), label, 12, TEXT, anchor="rm")
        text(d, (x1 + 8, cy), f"{val:.3f}", 11.5, TEXT, True, anchor="lm")
    text(d, (44, H - 26), "Rule hard_pass: all must_include hits and no must_not hit. Random uses seed 1; other non-dose rows use 3 seeds.",
         10, SECOND)
    finish(img, "baseline_comparison.png")


# ---------------------------------------------------------------------------
# Figure 3: multi-LLM judge correctness agreement heatmap
# ---------------------------------------------------------------------------
def interp_ramp(t):
    stops = [
        (0.50, (0xcc, 0xe3, 0xfd)),
        (0.60, (0x9d, 0xc8, 0xf7)),
        (0.70, (0x6a, 0xab, 0xf1)),
        (0.78, (0x33, 0x8c, 0xed)),
        (0.86, (0x23, 0x70, 0xcd)),
        (0.93, (0x17, 0x57, 0xac)),
        (1.00, (0x0e, 0x3d, 0x7e)),
    ]
    t = max(0.50, min(1.0, t))
    for (a, ca), (b, cb) in zip(stops, stops[1:]):
        if a <= t <= b:
            u = (t - a) / (b - a)
            return tuple(int(round(ca[i] + (cb[i] - ca[i]) * u)) for i in range(3))
    return stops[-1][1]


def fig_panel():
    names = ["DeepSeek", "Qwen", "GPT-6.3", "Opus 5.5", "Fable 5.2"]
    R = [
        [1.00, 0.64, 0.65, 0.73, 0.77],
        [0.64, 1.00, 0.81, 0.79, 0.79],
        [0.65, 0.81, 1.00, 0.69, 0.77],
        [0.73, 0.79, 0.69, 1.00, 0.84],
        [0.77, 0.79, 0.77, 0.84, 1.00],
    ]
    W, H = 760, 760
    img, d = canvas(W, H)
    text(d, (40, 24), "Judge panel agreement on correctness", 22, TEXT, True)
    text(d, (40, 58), "Pairwise Pearson r · 40-item disagreement-enriched sample (n=40)", 12.5, SECOND)
    text(d, (40, 80), "Full v3 main grid (n=3,000): r ≈ 0.91–0.92 between DeepSeek and Qwen judges", 11.5, SECOND)

    cell = 88
    gap = 3
    left, top = 156, 190
    size = len(names) * cell + (len(names) - 1) * gap
    for j, name in enumerate(names):
        cx = left + j * (cell + gap) + cell / 2
        text(d, (cx, top - 16), name, 12, TEXT, True, anchor="mm")
    for i, name in enumerate(names):
        cy = top + i * (cell + gap) + cell / 2
        text(d, (left - 16, cy), name, 12, TEXT, True, anchor="rm")
    for i in range(len(names)):
        for j in range(len(names)):
            r = R[i][j]
            x0 = left + j * (cell + gap)
            y0 = top + i * (cell + gap)
            col = interp_ramp(r)
            d.rounded_rectangle(p(x0, y0, x0 + cell, y0 + cell), radius=int(4 * S), fill=col)
            txt_col = "#ffffff" if r >= 0.80 else TEXT
            text(d, (x0 + cell / 2, y0 + cell / 2), f"{r:.2f}", 15.5, txt_col, True, anchor="mm")

    # sequential legend bar
    lx, ly = left, top + size + 34
    bar_w, bar_h = 240, 10
    for k in range(bar_w):
        r = 0.50 + 0.50 * k / (bar_w - 1)
        d.line(p(lx + k, ly, lx + k, ly + bar_h), fill=interp_ramp(r))
    text(d, (lx, ly - 12), "Pearson r", 10.5, SECOND)
    text(d, (lx, ly + bar_h + 6), "0.50", 10, SECOND, anchor="la")
    text(d, (lx + bar_w / 2, ly + bar_h + 6), "0.75", 10, SECOND, anchor="ma")
    text(d, (lx + bar_w, ly + bar_h + 6), "1.00", 10, SECOND, anchor="ra")
    text(d, (40, H - 26), "Sample is enriched for judge disagreements; not an unbiased accuracy estimate. Values in cells; diagonal = 1.00.",
         10, SECOND)
    finish(img, "judge_panel_agreement.png")


if __name__ == "__main__":
    fig_main()
    fig_baselines()
    fig_panel()
