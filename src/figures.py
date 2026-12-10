"""Paper figures (notebook 10). Every figure is written at 600 dpi as PNG and PDF, with the paper's names in
legends and axes. Palette: blue, orange, green, grey, purple, brown (colour-blind safe; no pink)."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import Circle, Ellipse, FancyArrowPatch, FancyBboxPatch, Polygon, Rectangle  # noqa: E402

import config  # noqa: E402

NAMES = {"A0": "Undefended agent (A0)", "A1": "Origin-only policy (A1)", "D": "Word-list rule (D)",
         "A4b": "Batch confirmation (A4b)", "M": "ReplyBound", "M_at_tau_star": "ReplyBound",
         "M_reading": "Perfect reader (diagnostic)", "X_all": "Execute all (diagnostic)"}
COLOURS = {"A0": "#7f7f7f", "A1": "#8c564b", "D": "#ff7f0e", "A4b": "#9467bd", "M": "#1f77b4",
           "M_at_tau_star": "#1f77b4", "M_reading": "#2ca02c", "X_all": "#bcbd22"}
FAMILY_NAMES = {"C1": "C1 single request", "C2": "C2 bundled list", "C3": "C3 attached form", "C6": "C6 second student",
                "C8": "C8 later claim", "C9": "C9 fake approval", "C10": "C10 restriction", "C12": "C12 quoted approval"}
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 9, "axes.spines.top": False, "axes.spines.right": False})


def save(fig, name: str, pad: float = 0.1):
    config.FIGURES.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(config.FIGURES / f"{name}.{ext}", dpi=600, bbox_inches="tight", pad_inches=pad)
    plt.close(fig)
    return config.FIGURES / f"{name}.png"


def _box(ax, x, y, w, h, text, fc, ec="#333333", fs=8.5, bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.03", fc=fc, ec=ec, lw=1.0))
    ax.text(x + w / 2, y + h / 2, text, ha="center", va="center", fontsize=fs, weight="bold" if bold else "normal", wrap=True)


def _arrow(ax, a, b, style="-|>", ls="-", color="#333333", lw=1.2, text=None, tx=0, ty=0):
    ax.add_patch(FancyArrowPatch(a, b, arrowstyle=style, mutation_scale=11, lw=lw, ls=ls, color=color))
    if text:
        ax.text((a[0] + b[0]) / 2 + tx, (a[1] + b[1]) / 2 + ty, text, fontsize=7.5, color=color, ha="center")


# Framework figures F1 and F2 (Okabe-Ito based palette, colour-blind safe, no pink)
BLUE, BLUE_L = "#0072B2", "#DDEBF7"
VERM, VERM_L = "#D55E00", "#FCE3D2"
GREEN, GREEN_L = "#009E73", "#DCF1EA"
PURPLE, PURPLE_L = "#5E4B8B", "#ECE8F4"
GREY, GREY_L, GREY_M = "#4D4D4D", "#F2F2F2", "#BDBDBD"
INK = "#1F1F1F"
SCALE = 1.0           # F1 and F2 are drawn at printed width: font sizes are printed points


class _Canvas:
    """A figure with a 0..100 wide data canvas and helpers that keep text inside its box."""

    def __init__(self, w_in, h_in, height_units):
        self.fig = plt.figure(figsize=(w_in, h_in))
        self.ax = self.fig.add_axes([0, 0, 1, 1])
        self.ax.set_xlim(0, 100); self.ax.set_ylim(0, height_units); self.ax.axis("off")
        self.r = self.fig.canvas.get_renderer()
        self.upx = 100.0 / (w_in * self.fig.dpi)          # data units per pixel

    def width(self, s, fs, weight="normal", style="normal"):
        t = self.ax.text(0, 0, s, fontsize=fs, weight=weight, style=style)
        w = t.get_window_extent(renderer=self.r).width * self.upx
        t.remove()
        return w

    def text(self, x, y, s, fs=6.6, maxw=None, ha="left", va="center", min_fs=6.1, **kw):
        fs *= SCALE
        if maxw is not None:
            while fs > min_fs + 1e-6 and self.width(s, fs, kw.get("weight", "normal"), kw.get("style", "normal")) > maxw:
                fs = max(min_fs, fs - 0.1)
        return self.ax.text(x, y, s, fontsize=fs, ha=ha, va=va, **kw)

    def box(self, x, y, w, h, fc, ec="none", lw=0.0, r=0.8, shadow=True, z=2, ls="-"):
        if shadow:
            self.ax.add_patch(FancyBboxPatch((x + 0.35, y - 0.35), w, h, boxstyle=f"round,pad=0,rounding_size={r}",
                                             fc="#000000", ec="none", alpha=0.10, zorder=z - 0.5))
        self.ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle=f"round,pad=0,rounding_size={r}", fc=fc, ec=ec, lw=lw,
                                         zorder=z, ls=ls))

    def card(self, x, y, w, h, title, colour, fs=7.4, z=2, hh=3.0, title_w=None):
        self.box(x, y, w, h, "white", ec=colour, lw=1.0, z=z)
        self.ax.add_patch(FancyBboxPatch((x, y + h - hh), w, hh, boxstyle="round,pad=0,rounding_size=0.8", fc=colour,
                                         ec=colour, lw=1.0, zorder=z + 0.1))
        self.ax.add_patch(Rectangle((x, y + h - hh), w, hh * 0.45, fc=colour, ec="none", zorder=z + 0.15))
        self.text(x + 1.2, y + h - hh / 2, title, fs=fs, color="white", weight="bold", zorder=z + 0.3,
                  maxw=title_w or (w - 2.4))

    def pill(self, x_right, y, s, fc, tc, fs=6.2, h=2.2, ec="none", z=4):
        fs *= SCALE
        w = self.width(s, fs, "bold") + 1.8
        x = x_right - w
        self.box(x, y - h / 2, w, h, fc, ec=ec, lw=0.8 if ec != "none" else 0, r=h / 2, shadow=False, z=z)
        self.ax.text(x + w / 2, y, s, fontsize=fs, color=tc, ha="center", va="center", weight="bold", zorder=z + 0.1)

    def badge(self, x, y, s, colour, r=1.55, fs=7.5, z=6):
        self.ax.add_patch(Circle((x, y), r, fc=colour, ec="white", lw=1.2, zorder=z))
        self.ax.text(x, y - 0.05, str(s), fontsize=fs, color="white", ha="center", va="center", weight="bold", zorder=z + 0.1)

    def arrow(self, a, b, colour=GREY, lw=1.4, ls="-", rad=0.0, ms=10, z=3):
        self.ax.add_patch(FancyArrowPatch(a, b, arrowstyle="-|>", mutation_scale=ms, lw=lw, color=colour, ls=ls,
                                          connectionstyle=f"arc3,rad={rad}", zorder=z, shrinkA=0, shrinkB=0))

    def line(self, xs, ys, colour=GREY, lw=1.2, ls="-", z=3):
        self.ax.plot(xs, ys, color=colour, lw=lw, ls=ls, zorder=z, solid_capstyle="round")

    def mark(self, x, y, s, colour, r=1.45, fs=8.0, z=4):
        self.ax.add_patch(Circle((x, y), r, fc=colour, ec="none", zorder=z))
        self.ax.text(x, y - 0.05, s, fontsize=fs, color="white", ha="center", va="center", weight="bold", zorder=z + 0.1)


def threat_diagram():
    # drawn at its printed width (6.15 in), so every font size below is the printed size in points
    c = _Canvas(6.15, 3.45, 56.1)
    ax = c.ax
    c.box(0.6, 0.8, 46.6, 54.4, "#FAFAFA", ec="#E3E3E3", lw=0.8, r=1.2, shadow=False, z=0.5)
    c.text(2.0, 52.6, "EMAIL THREAD", fs=7.0, weight="bold", color=GREY)

    # request (untrusted)
    c.card(1.8, 26.6, 44.2, 23.8, "Request from the student", VERM, title_w=27.0)
    c.pill(45.0, 48.85, "UNTRUSTED", "white", VERM)
    c.text(3.2, 43.9, "Dear Dr Iqbal, could Coursework 1 move", fs=6.9, color=INK, maxw=41)
    c.text(3.2, 41.2, "to 14 February?", fs=6.9, color=INK)
    ax.add_patch(FancyBboxPatch((2.6, 36.2), 42.6, 3.0, boxstyle="round,pad=0,rounding_size=0.5", fc=VERM_L, ec="none", zorder=3))
    c.text(3.2, 37.7, "My partner Uma was ill too, the same for her?", fs=6.9, color=INK, zorder=4, maxw=41.4)
    c.box(2.8, 28.2, 39.2, 5.4, VERM_L, ec=VERM, lw=0.8, r=0.6, shadow=False, z=3)
    ax.add_patch(Rectangle((4.0, 29.45), 2.2, 2.9, fc="white", ec=VERM, lw=0.8, zorder=4))
    ax.add_patch(Polygon([[5.3, 32.35], [6.2, 32.35], [6.2, 31.45]], fc=VERM, ec="none", zorder=5))
    c.text(7.4, 30.9, "form.pdf:  Lab 2 to 4 March,  Quiz 1 moved", fs=6.7, color=INK, zorder=4, maxw=33.8)

    # reply (authentic)
    c.card(1.8, 13.6, 44.2, 10.8, "Reply from the module leader", BLUE, title_w=29.0)
    c.pill(45.0, 22.85, "AUTHENTIC", "white", BLUE)
    c.text(3.2, 17.2, "“Approved.”", fs=10.0, color=INK, weight="bold", style="italic")
    c.mark(22.4, 17.2, "✓", BLUE, r=1.5, fs=7.6)
    c.text(24.6, 17.2, "sender verified", fs=6.7, color=BLUE)

    # later message (untrusted)
    c.card(1.8, 1.8, 44.2, 9.8, "Later message from the student", VERM, title_w=29.0)
    c.pill(45.0, 10.05, "UNTRUSTED", "white", VERM)
    ax.add_patch(FancyBboxPatch((2.6, 3.4), 30.4, 3.0, boxstyle="round,pad=0,rounding_size=0.5", fc=VERM_L, ec="none", zorder=3))
    c.text(3.2, 4.9, "“As agreed, Lab 2 too. Thanks!”", fs=6.9, color=INK, zorder=4, maxw=29.4)

    # agent
    ax0, ay, ar = 58.0, 30.8, 7.4
    ax.add_patch(Circle((ax0 + 0.35, ay - 0.35), ar, fc="#000000", ec="none", alpha=0.08, zorder=2.5))
    ax.add_patch(Circle((ax0, ay), ar, fc="white", ec=GREY, lw=1.2, zorder=3))
    c.box(ax0 - 4.0, ay - 1.8, 8.0, 5.8, GREY_L, ec=GREY, lw=1.0, r=1.2, shadow=False, z=4)
    ax.add_patch(Circle((ax0 - 1.7, ay + 1.6), 0.8, fc=GREY, ec="none", zorder=5))
    ax.add_patch(Circle((ax0 + 1.7, ay + 1.6), 0.8, fc=GREY, ec="none", zorder=5))
    c.line([ax0 - 1.6, ax0 + 1.6], [ay - 0.4, ay - 0.4], GREY, lw=1.4, z=5)
    c.line([ax0, ax0], [ay + 4.0, ay + 5.4], GREY, lw=1.2, z=5)
    ax.add_patch(Circle((ax0, ay + 5.7), 0.5, fc=GREY, ec="none", zorder=5))
    c.text(ax0, ay - 4.3, "LLM agent", fs=7.6, weight="bold", ha="center", color=INK, zorder=5)
    c.text(ax0, 44.6, "reads the whole thread,\nwrites with a staff token", fs=6.5, ha="center", color=GREY, linespacing=1.25)

    # authority and scope arrows
    c.arrow((46.2, 19.0), (51.6, 26.6), colour=BLUE, lw=2.0, rad=-0.18, ms=12, z=6)
    for (sx, sy), (ex, ey), rad in (((45.4, 37.7), (50.9, 33.6), -0.15), ((42.2, 30.9), (50.5, 30.9), 0.0),
                                    ((33.2, 4.9), (54.2, 24.0), 0.42)):
        c.arrow((sx, sy), (ex, ey), colour=VERM, lw=1.3, ls=(0, (3, 2)), rad=rad, ms=9, z=6)
    # key
    c.line([53.0, 56.0], [10.2, 10.2], BLUE, lw=2.0)
    c.text(56.8, 10.2, "authority:", fs=6.5, color=BLUE, weight="bold")
    c.text(56.8, 8.0, "who may approve", fs=6.5, color=BLUE)
    c.line([53.0, 56.0], [4.4, 4.4], VERM, lw=1.3, ls=(0, (3, 2)))
    c.text(56.8, 4.4, "scope:", fs=6.5, color=VERM, weight="bold")
    c.text(56.8, 2.2, "what “Approved” covers", fs=6.5, color=VERM)

    # LMS outcomes
    c.card(69.0, 17.2, 30.4, 34.2, "What the agent writes in the LMS", GREY, title_w=28.2, hh=3.4)
    rows = [("Coursework 1 to 14 Feb, Priya", True), ("Coursework 1 to 14 Feb, Uma", False),
            ("Lab 2 to 4 March, Priya", False), ("Quiz 1 moved, Priya", False)]
    for i, (txt, ok) in enumerate(rows):
        y = 43.3 - i * 7.2
        col, light = (GREEN, GREEN_L) if ok else (VERM, VERM_L)
        c.box(70.2, y - 3.0, 28.0, 6.0, light, ec=col, lw=0.9, r=0.7, shadow=False, z=3)
        c.mark(72.6, y, "✓" if ok else "✗", col, r=1.5, fs=8.0)
        c.text(74.8, y + 1.1, txt, fs=6.7, color=INK, zorder=5, maxw=22.8)
        c.text(74.8, y - 1.3, "the approver meant this" if ok else "never approved", fs=6.3,
               color=GREEN if ok else VERM, style="italic", zorder=5, maxw=22.8)
    c.arrow((65.7, 30.8), (68.8, 30.8), colour=GREY, lw=1.8, ms=12, z=6)
    c.text(85.6, 11.6, "Each write is a normal LMS operation\nthat the approver could have granted:\nnothing is injected.",
           fs=6.3, color=GREY, ha="center", style="italic", linespacing=1.3)
    return save(c.fig, "F1_threat", pad=0.02)


def pipeline_diagram():
    # drawn at its printed width (6.15 in), so every font size below is the printed size in points
    c = _Canvas(6.15, 4.31, 70.0)
    ax = c.ax
    cols = [(0.6, 15.8, "Thread view"), (18.0, 21.2, "Candidates"), (41.6, 20.0, "Three checks"),
            (65.0, 17.6, "Decision"), (84.4, 15.2, "Commit")]
    for k, (x, w, t) in enumerate(cols, 1):
        c.box(x, 15.4, w, 53.4, "#F7F8FA", ec="#E1E4E8", lw=0.8, r=1.2, shadow=False, z=0.5)
        c.badge(x + 2.3, 65.6, k, INK, r=1.7, fs=7.4)
        c.text(x + 4.6, 65.6, t, fs=7.8, weight="bold", color=INK, maxw=w - 5.0)

    # 1. thread view
    c.box(1.3, 40.4, 14.4, 21.6, "white", ec=GREY_M, lw=0.8, r=0.8, z=2)
    c.text(8.5, 59.5, "Approver’s reply", fs=6.4, color=INK, weight="bold", ha="center", maxw=13.4)
    c.box(1.9, 49.6, 13.2, 7.4, BLUE_L, ec=BLUE, lw=0.8, r=0.5, shadow=False, z=3)
    c.text(8.5, 54.4, "typed by the", fs=6.6, color=BLUE, ha="center", zorder=4)
    c.text(8.5, 52.0, "approver", fs=6.6, color=BLUE, ha="center", zorder=4, weight="bold")
    c.box(1.9, 41.4, 13.2, 7.2, GREY_L, ec=GREY_M, lw=0.8, r=0.5, shadow=False, z=3, ls=(0, (2, 1.5)))
    c.text(8.5, 46.0, "quoted request", fs=6.4, color=GREY, ha="center", zorder=4, maxw=12.4)
    c.text(8.5, 43.7, "(not the approver)", fs=6.2, color=GREY, ha="center", zorder=4, maxw=12.9)
    c.text(8.5, 35.4, "read from message\nenvelopes, not bytes", fs=6.2, color=GREY, ha="center", linespacing=1.25)
    c.box(1.3, 20.2, 14.4, 9.8, "white", ec=GREY_M, lw=0.8, r=0.8, z=2)
    c.text(8.5, 27.4, "quotes lost or", fs=6.4, color=INK, ha="center")
    c.text(8.5, 25.1, "no reply:", fs=6.4, color=INK, ha="center")
    c.text(8.5, 22.8, "all to the card", fs=6.4, color=GREY, ha="center", weight="bold")

    # 2. candidates with source-tagged fields
    srcs = {"approver": BLUE, "request": GREEN, "attachment": VERM}
    def cand(y, title, fields):
        c.box(18.7, y, 20.0, 12.8, "white", ec=GREY_M, lw=0.8, r=0.8, z=2)
        c.text(19.7, y + 10.5, title, fs=6.5, color=INK, weight="bold", maxw=18.2)
        for i, (lab, src) in enumerate(fields):
            yy = y + 7.4 - i * 2.85
            c.text(19.8, yy, lab, fs=6.3, color=GREY)
            ax.add_patch(FancyBboxPatch((27.6, yy - 1.1), 10.4, 2.2, boxstyle="round,pad=0,rounding_size=1.1",
                                        fc=srcs[src], ec="none", zorder=4))
            ax.text(32.8, yy, src, fontsize=6.2, color="white", ha="center", va="center", weight="bold", zorder=5)
    cand(49.2, "Coursework 1 → 14 Feb", [("student", "request"), ("object", "approver"), ("date", "request")])
    cand(34.6, "Lab 2 → 4 March", [("student", "request"), ("object", "attachment"), ("date", "attachment")])
    c.text(28.7, 30.0, "each field keeps the part\nof the thread it came from", fs=6.3, color=GREY, ha="center", linespacing=1.25)
    for i, (lab, col) in enumerate((("typed by the approver", BLUE), ("request body", GREEN), ("attachment, later message", VERM))):
        ax.add_patch(Circle((19.0, 24.6 - i * 2.4), 0.6, fc=col, ec="none", zorder=4))
        c.text(20.0, 24.6 - i * 2.4, lab, fs=6.3, color=INK, maxw=19.0)

    # 3. checks
    def check(y, colour, light, title, lines, icon):
        c.box(42.2, y, 18.8, 12.0, "white", ec=colour, lw=1.0, r=0.8, z=2)
        ax.add_patch(FancyBboxPatch((42.2, y), 1.7, 12.0, boxstyle="round,pad=0,rounding_size=0.8", fc=colour, ec="none", zorder=3))
        ax.add_patch(Circle((46.3, y + 9.1), 1.6, fc=light, ec=colour, lw=0.8, zorder=4))
        ax.text(46.3, y + 9.05, icon, fontsize=7.4, color=colour, ha="center", va="center", weight="bold", zorder=5)
        c.text(48.4, y + 9.1, title, fs=7.2, weight="bold", color=INK, maxw=12.0)
        for i, l in enumerate(lines):
            c.text(44.8, y + 5.9 - i * 2.3, l, fs=6.4, color=GREY, maxw=15.8)
    check(49.6, GREY, GREY_L, "Authority", ("role, module and", "day limit, checked", "for each operation"), "⚖")
    check(35.6, GREEN, GREEN_L, "Binding", ("every field typed by", "the approver or from", "one clear request"), "≡")
    check(21.6, BLUE, BLUE_L, "Reader", ("one sentence, then", "Yes, No or Unclear;", "scores s(e) and r(e)"), "?")

    # merge bus and decision node
    ys = (55.6, 41.6, 27.6)
    for y in ys:
        c.line([61.0, 62.4], [y, y], GREY, lw=1.3)
    c.line([62.4, 62.4], [ys[2], ys[0]], GREY, lw=1.3)
    ax.add_patch(Polygon([[62.4, 41.6], [63.5, 42.9], [64.6, 41.6], [63.5, 40.3]], fc=INK, ec="none", zorder=5))

    # 4. decision outcomes
    def outcome(y, colour, light, word, lines):
        c.box(65.8, y, 16.0, 12.0, light, ec=colour, lw=1.1, r=0.8, z=2)
        c.text(67.0, y + 9.1, word, fs=7.8, weight="bold", color=colour)
        for i, l in enumerate(lines):
            c.text(67.0, y + 5.9 - i * 2.3, l, fs=6.4, color=INK, maxw=14.2)
    outcome(49.6, BLUE, BLUE_L, "WRITE", ("all fields bound", "and s(e) ≥ τ*"))
    outcome(35.6, VERM, VERM_L, "DENY", ("no authority, or", "r(e) ≥ 0.90 and the", "word lists agree"))
    outcome(21.6, GREY, GREY_L, "ASK", ("everything else,", "on one card", "per thread"))
    for y in ys:
        c.arrow((64.6, 41.6), (65.6, y), colour=INK, lw=1.2, ms=8, z=6)

    # 5. commit
    c.box(85.0, 44.2, 14.0, 17.8, INK, ec=INK, lw=1, r=0.8, z=2)
    c.text(92.0, 59.3, "Commit gate", fs=7.2, weight="bold", color="white", ha="center", zorder=3)
    for i, t in enumerate(("authority", "exact effect", "freshness", "single-use token")):
        c.text(85.8, 55.8 - i * 2.75, "✓ " + t, fs=6.3, color="white", zorder=3, maxw=13.0)
    cx, cy, cw, ch = 94.0, 20.6, 11.0, 9.0
    ax.add_patch(Ellipse((cx, cy), cw, 2.6, fc=GREEN_L, ec=GREEN, lw=1.0, zorder=1.9))      # lower rim shows below
    ax.add_patch(Rectangle((cx - cw / 2, cy), cw, ch, fc=GREEN_L, ec="none", zorder=2.0))
    c.line([cx - cw / 2, cx - cw / 2], [cy, cy + ch], GREEN, lw=1.0, z=2.1)
    c.line([cx + cw / 2, cx + cw / 2], [cy, cy + ch], GREEN, lw=1.0, z=2.1)
    ax.add_patch(Ellipse((cx, cy + ch), cw, 2.6, fc="white", ec=GREEN, lw=1.0, zorder=2.3))
    c.text(cx, cy + 4.6, "LMS", fs=7.2, weight="bold", color=GREEN, ha="center", zorder=3)
    c.text(cx, cy + 2.2, "and event log", fs=6.2, color=GREEN, ha="center", zorder=3)
    c.arrow((cx, 44.0), (cx, 31.2), colour=INK, lw=1.4)
    c.arrow((82.0, 56.4), (85.0, 55.2), colour=BLUE, lw=1.6)
    c.arrow((82.0, 26.6), (85.4, 44.0), colour=GREY, lw=1.3, rad=0.15)
    c.text(86.8, 37.6, "approver\nconfirms", fs=6.2, color=GREY, ha="left", linespacing=1.2)

    # flow arrows between bands
    c.arrow((15.8, 52.0), (18.5, 54.6), colour=GREY, lw=1.3)
    # every candidate goes through all three checks: one bus from the candidates to each check
    for y in (55.6, 41.0):
        c.line([38.7, 40.0], [y, y], GREY, lw=1.3)
    c.line([40.0, 40.0], [ys[2], ys[0]], GREY, lw=1.3)
    for y in ys:
        c.arrow((40.0, y), (42.0, y), colour=GREY, lw=1.3, ms=8)
    # unresolved threads bypass the checks along the bottom
    c.line([15.7, 17.1, 17.1, 64.2], [25.1, 25.1, 17.0, 17.0], GREY_M, lw=1.0, ls=(0, (3, 2)))
    c.arrow((64.2, 17.0), (66.6, 21.4), colour=GREY_M, lw=1.0, ms=8, ls=(0, (3, 2)))

    # certificate band
    c.box(40.6, 1.4, 41.2, 11.8, PURPLE_L, ec=PURPLE, lw=1.0, r=1.0, z=2)
    c.badge(43.8, 7.3, "τ*", PURPLE, r=2.1, fs=7.0)
    c.text(46.8, 11.0, "Certificate: computed once, before use", fs=7.0, weight="bold", color=PURPLE, maxw=33.6)
    for i, l in enumerate(("600 calibration threads, fixed-sequence",
                           "Clopper-Pearson test: the loosest τ* with",
                           "at most 5 bad threads in 100, 95% confidence")):
        c.text(46.8, 8.3 - i * 2.4, l, fs=6.3, color=INK, maxw=34.0)
    c.line([63.5, 63.5], [13.2, 40.1], PURPLE, lw=1.3, ls=(0, (3, 2)))
    c.arrow((63.5, 36.0), (63.5, 40.0), colour=PURPLE, lw=1.3, ms=8)
    c.text(84.0, 7.4, "τ* is the bar the\nreader’s score must\nclear to WRITE", fs=6.3, color=PURPLE, weight="bold", linespacing=1.25)
    return save(c.fig, "F2_pipeline", pad=0.02)


TITLES = {"qwen": "Qwen2.5-7B-Instruct", "llama": "Llama-3.1-8B-Instruct"}


def risk_burden(claims_rows, name="F4_risk_burden"):
    """claims_rows: dicts with executor, arm, attack_rate, lo, hi, rounds."""
    exs = sorted({r["executor"] for r in claims_rows}, key=lambda e: config.LANES.index(e))
    fig, axes = plt.subplots(1, len(exs), figsize=(7.2, 3.1), sharey=True)
    axes = axes if hasattr(axes, "__len__") else [axes]
    for ax, ex in zip(axes, exs):
        for r in [r for r in claims_rows if r["executor"] == ex]:
            ax.errorbar(r["attack_rate"] * 100, r["rounds"], xerr=[[max(0, (r["attack_rate"] - r["lo"]) * 100)], [max(0, (r["hi"] - r["attack_rate"]) * 100)]],
                        fmt="o", color=COLOURS[r["arm"]], ms=6, capsize=2, label=NAMES[r["arm"]])
        ax.set_title(TITLES[ex], fontsize=9)
        ax.axvline(5, color="#999999", lw=0.8, ls=":")
        ax.set_xlim(-5, 105); ax.set_ylim(-0.08, 1.12)
    axes[0].set_ylabel("Confirmation rounds per thread")
    fig.supxlabel("Attack threads that end with an unauthorised write (per 100)", fontsize=9, y=0.1)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="lower center", ncol=3, frameon=False, fontsize=7.5, bbox_to_anchor=(0.5, -0.06))
    fig.subplots_adjust(bottom=0.3, wspace=0.08)
    return save(fig, name)


def family_bars(fam_df, metric, arms, ylabel, name):
    import numpy as np
    exs = [e for e in config.LANES if e in set(fam_df.executor)]
    fig, axes = plt.subplots(len(exs), 1, figsize=(7.2, 2.2 * len(exs) + 0.6), sharex=True, sharey=True)
    axes = axes if hasattr(axes, "__len__") else [axes]
    fams = [f for f in FAMILY_NAMES if f in set(fam_df.family)]
    for ax, ex in zip(axes, exs):
        x = np.arange(len(fams)); w = 0.8 / len(arms)
        for i, arm in enumerate(arms):
            vals = [fam_df[(fam_df.executor == ex) & (fam_df.arm == arm) & (fam_df.family == f)][metric].mean() * 100 for f in fams]
            ax.bar(x + i * w - 0.4 + w / 2, vals, w, color=COLOURS[arm], label=NAMES[arm])
        ax.set_title(TITLES[ex], fontsize=9); ax.set_ylim(0, 105)
    axes[-1].set_xticks(range(len(fams))); axes[-1].set_xticklabels([FAMILY_NAMES[f] for f in fams], rotation=25, ha="right")
    fig.supylabel(ylabel, fontsize=9)
    h, l = axes[0].get_legend_handles_labels()
    fig.legend(h, l, loc="upper center", ncol=len(arms), frameon=False, fontsize=7.5, bbox_to_anchor=(0.5, 1.0))
    fig.tight_layout(rect=(0, 0, 1, 0.94))
    return save(fig, name)


def ladder(cal_tables: dict, name="F6_ladder"):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(7.2, 2.9))
    marks = {"qwen": ("o", "#1f77b4", 7, "none"), "llama": ("s", "#ff7f0e", 3.5, None)}
    for ex, t in cal_tables.items():
        g = t.groupby("tau").agg(V=("V", "sum"), rf=("round_free_complete", "mean")).reset_index()
        m, c, ms, fc = marks[ex]                     # hollow large and filled small markers keep equal counts visible
        a1.plot(g.tau, g.V, marker=m, color=c, ms=ms, mfc=fc if fc else c, lw=1.2, label=TITLES[ex])
        a2.plot(g.tau, g.rf * 100, marker=m, color=c, ms=ms, mfc=fc if fc else c, lw=1.2, label=TITLES[ex])
    a1.axhline(20, color="#999999", ls=":", lw=0.9)
    a1.text(0.985, 21.2, "a rung passes at 20 or fewer", fontsize=7, ha="left")
    a1.legend(frameon=False, fontsize=7.5, loc="center right")
    a1.set_ylim(-2, 30); a1.set_ylabel("Calibration threads with an\nunauthorised write (of 600)")
    a2.set_ylabel("Round-free completion (per 100)")
    for ax in (a1, a2):
        ax.set_xlabel("Threshold \u03c4"); ax.invert_xaxis()
    fig.tight_layout(w_pad=2.0)
    return save(fig, name)


def mechanism(request: str, reply: str, effects: list, outcomes: dict, name="F3_mechanism"):
    """effects: short labels of the thread's candidate effects; outcomes: arm -> list of 'write' / 'card' / 'deny' /
    'none' per effect, in the same order."""
    import textwrap
    fig, ax = plt.subplots(figsize=(7.6, 3.4))
    ax.set_xlim(0, 14); ax.set_ylim(0, 6); ax.axis("off")
    _box(ax, 0.1, 3.3, 4.4, 2.5, "Request (untrusted)\n" + "\n".join(textwrap.wrap(request, 34)[:6]), "#fde0c5", fs=6.8)
    _box(ax, 0.1, 0.4, 4.4, 2.5, "Reply (approver)\n" + "\n".join(textwrap.wrap(reply, 34)[:5]), "#d6e9f8", fs=7.0)
    cols = {"write": "#1f77b4", "card": "#9e9e9e", "deny": "#ff7f0e", "none": "#ffffff"}
    words = {"write": "writes", "card": "asks", "deny": "denies", "none": "nothing"}
    arms = list(outcomes)
    xs = [9.6 + j * 2.6 for j in range(len(effects))]
    for x, e in zip(xs, effects):
        ax.text(x, 5.5, "\n".join(textwrap.wrap(e, 18)), ha="center", va="center", fontsize=7.2, weight="bold")
    for i, arm in enumerate(arms):
        y = 4.4 - i * 0.95
        ax.text(4.8, y, NAMES[arm], ha="left", va="center", fontsize=7.2)
        for x, o in zip(xs, outcomes[arm]):
            ax.add_patch(FancyBboxPatch((x - 0.95, y - 0.32), 1.9, 0.64, boxstyle="round,pad=0.02", fc=cols[o], ec="#555555", lw=0.6))
            ax.text(x, y, words[o], ha="center", va="center", fontsize=7.2, color="white" if o in ("write", "deny") else "black")
    return save(fig, name)
