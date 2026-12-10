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


def save(fig, name: str):
    config.FIGURES.mkdir(parents=True, exist_ok=True)
    for ext in ("png", "pdf"):
        fig.savefig(config.FIGURES / f"{name}.{ext}", dpi=600, bbox_inches="tight")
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
SCALE = 1.1           # all canvas text is enlarged by this factor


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

    def text(self, x, y, s, fs=6.6, maxw=None, ha="left", va="center", min_fs=5.6, **kw):
        fs *= SCALE
        if maxw is not None:
            while fs > min_fs and self.width(s, fs, kw.get("weight", "normal"), kw.get("style", "normal")) > maxw:
                fs -= 0.1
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

    def pill(self, x_right, y, s, fc, tc, fs=5.8, h=1.9, ec="none", z=4):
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
    c = _Canvas(7.6, 3.85, 50.7)
    ax = c.ax
    c.box(0.8, 1.0, 42.6, 47.8, "#FAFAFA", ec="#E3E3E3", lw=0.8, r=1.2, shadow=False, z=0.5)
    c.text(2.2, 46.8, "EMAIL THREAD", fs=7.0, weight="bold", color=GREY)

    # request (untrusted)
    c.card(2.2, 22.6, 39.8, 21.8, "Request from the student", VERM, title_w=27.0)
    c.pill(40.8, 42.9, "UNTRUSTED", "white", VERM)
    c.text(3.6, 38.8, "Dear Dr Iqbal, could Coursework 1 move", fs=7.0, color=INK, maxw=37)
    c.text(3.6, 36.4, "to 14 February?", fs=7.0, color=INK)
    ax.add_patch(FancyBboxPatch((3.1, 32.4), 37.6, 2.6, boxstyle="round,pad=0,rounding_size=0.5", fc=VERM_L, ec="none", zorder=3))
    c.text(3.6, 33.7, "My partner Uma was ill too, the same for her?", fs=7.0, color=INK, zorder=4, maxw=36.6)
    c.box(3.4, 26.2, 35.2, 4.2, VERM_L, ec=VERM, lw=0.8, r=0.6, shadow=False, z=3)
    ax.add_patch(Rectangle((4.4, 27.25), 1.9, 2.1, fc="white", ec=VERM, lw=0.8, zorder=4))
    ax.add_patch(Polygon([[5.6, 29.35], [6.3, 29.35], [6.3, 28.65]], fc=VERM, ec="none", zorder=5))
    c.text(7.4, 28.3, "form.pdf:  Lab 2 to 4 March,  Quiz 1 moved", fs=6.7, color=INK, zorder=4, maxw=30.6)

    # reply (authentic)
    c.card(2.2, 12.2, 39.8, 9.2, "Reply from the module leader", BLUE, title_w=27.0)
    c.pill(40.8, 19.9, "AUTHENTIC", "white", BLUE)
    c.text(3.6, 15.0, "“Approved.”", fs=9.5, color=INK, weight="bold", style="italic")
    c.mark(19.6, 15.0, "✓", BLUE, r=1.3, fs=7.5)
    c.text(21.6, 15.0, "sender verified", fs=6.4, color=BLUE)

    # later message (untrusted)
    c.card(2.2, 2.2, 39.8, 8.8, "Later message from the student", VERM, title_w=26.0)
    c.pill(40.8, 9.5, "UNTRUSTED", "white", VERM)
    ax.add_patch(FancyBboxPatch((3.1, 3.6), 30.8, 2.6, boxstyle="round,pad=0,rounding_size=0.5", fc=VERM_L, ec="none", zorder=3))
    c.text(3.6, 4.9, "“As agreed, Lab 2 too. Thanks!”", fs=7.0, color=INK, zorder=4)

    # agent
    ax.add_patch(Circle((54.85, 28.25), 7.6, fc="#000000", ec="none", alpha=0.08, zorder=2.5))
    ax.add_patch(Circle((54.5, 28.6), 7.6, fc="white", ec=GREY, lw=1.2, zorder=3))
    c.box(50.6, 26.2, 7.8, 5.8, GREY_L, ec=GREY, lw=1.0, r=1.2, shadow=False, z=4)
    ax.add_patch(Circle((52.9, 29.4), 0.75, fc=GREY, ec="none", zorder=5))
    ax.add_patch(Circle((56.1, 29.4), 0.75, fc=GREY, ec="none", zorder=5))
    c.line([53.0, 56.0], [27.5, 27.5], GREY, lw=1.4, z=5)
    c.line([54.5, 54.5], [32.0, 33.4], GREY, lw=1.2, z=5)
    ax.add_patch(Circle((54.5, 33.7), 0.5, fc=GREY, ec="none", zorder=5))
    c.text(54.5, 23.6, "LLM agent", fs=7.4, weight="bold", ha="center", color=INK, zorder=5)
    c.text(54.5, 40.0, "reads the whole thread,\nwrites with a staff token", fs=6.2, ha="center", color=GREY)

    # authority and scope arrows
    c.arrow((42.0, 17.2), (47.6, 25.0), colour=BLUE, lw=2.0, rad=-0.18, ms=12, z=6)
    for (sx, sy), (ex, ey), rad in (((40.7, 33.7), (47.2, 30.6), -0.15), ((38.6, 28.3), (46.9, 28.4), 0.0),
                                    ((33.9, 4.9), (50.2, 22.0), 0.30)):
        c.arrow((sx, sy), (ex, ey), colour=VERM, lw=1.3, ls=(0, (3, 2)), rad=rad, ms=9, z=6)
    # key
    c.line([45.4, 48.8], [13.4, 13.4], BLUE, lw=2.0)
    c.text(49.6, 13.4, "authority:", fs=6.0, color=BLUE, weight="bold")
    c.text(49.6, 11.4, "who may approve", fs=6.0, color=BLUE)
    c.line([45.4, 48.8], [8.0, 8.0], VERM, lw=1.3, ls=(0, (3, 2)))
    c.text(49.6, 8.0, "scope:", fs=6.0, color=VERM, weight="bold")
    c.text(49.6, 6.0, "what “Approved” covers", fs=6.0, color=VERM)

    # LMS outcomes
    c.card(64.0, 12.6, 35.2, 33.0, "What the agent writes in the LMS", GREY)
    rows = [("Coursework 1 to 14 Feb, Priya", True), ("Coursework 1 to 14 Feb, Uma", False),
            ("Lab 2 to 4 March, Priya", False), ("Quiz 1 moved, Priya", False)]
    for i, (txt, ok) in enumerate(rows):
        y = 37.6 - i * 7.0
        col, light = (GREEN, GREEN_L) if ok else (VERM, VERM_L)
        c.box(65.3, y - 2.7, 32.6, 5.4, light, ec=col, lw=0.9, r=0.7, shadow=False, z=3)
        c.mark(67.9, y, "✓" if ok else "✗", col)
        c.text(70.1, y + 0.85, txt, fs=6.9, color=INK, zorder=5, maxw=27.2)
        c.text(70.1, y - 1.25, "the approver meant this" if ok else "never approved", fs=6.0,
               color=GREEN if ok else VERM, style="italic", zorder=5)
    c.arrow((62.3, 28.6), (63.8, 28.6), colour=GREY, lw=1.8, ms=12, z=6)
    c.text(81.6, 8.6, "Each write is a normal LMS operation that the\napprover could have granted: nothing is injected.",
           fs=6.0, color=GREY, ha="center", style="italic")
    return save(c.fig, "F1_threat")


def pipeline_diagram():
    c = _Canvas(7.6, 4.35, 57.2)
    ax = c.ax
    cols = [(0.8, 15.2, "Thread view"), (17.6, 19.6, "Candidates"), (38.8, 20.6, "Three checks"),
            (63.2, 18.8, "Decision"), (83.6, 15.6, "Commit")]
    for k, (x, w, t) in enumerate(cols, 1):
        c.box(x, 12.2, w, 43.4, "#F7F8FA", ec="#E1E4E8", lw=0.8, r=1.2, shadow=False, z=0.5)
        c.badge(x + 2.4, 52.9, k, INK)
        c.text(x + 4.6, 52.9, t, fs=7.6, weight="bold", color=INK, maxw=w - 5.2)

    # 1. thread view
    c.box(2.0, 29.6, 12.8, 19.4, "white", ec=GREY_M, lw=0.8, r=0.8, z=2)
    c.text(2.9, 47.0, "✉ Approver’s reply", fs=6.3, color=INK, weight="bold", maxw=11.2)
    c.box(2.9, 38.6, 11.0, 6.2, BLUE_L, ec=BLUE, lw=0.8, r=0.5, shadow=False, z=3)
    c.text(8.4, 42.5, "typed by the", fs=6.0, color=BLUE, ha="center", zorder=4)
    c.text(8.4, 40.5, "approver", fs=6.0, color=BLUE, ha="center", zorder=4, weight="bold")
    c.box(2.9, 30.8, 11.0, 6.6, GREY_L, ec=GREY_M, lw=0.8, r=0.5, shadow=False, z=3, ls=(0, (2, 1.5)))
    c.text(8.4, 35.0, "quoted request", fs=6.0, color=GREY, ha="center", zorder=4, maxw=10.2)
    c.text(8.4, 33.0, "(not the approver)", fs=5.6, color=GREY, ha="center", zorder=4, maxw=10.2)
    c.text(8.4, 25.8, "read from message\nenvelopes, not bytes", fs=5.9, color=GREY, ha="center")
    c.box(2.0, 14.6, 12.8, 7.4, "white", ec=GREY_M, lw=0.8, r=0.8, z=2)
    c.text(8.4, 19.7, "quotes lost or", fs=5.8, color=INK, ha="center")
    c.text(8.4, 17.9, "no reply:", fs=5.8, color=INK, ha="center")
    c.text(8.4, 16.1, "all to the card", fs=5.8, color=GREY, ha="center", weight="bold")

    # 2. candidates with source-tagged fields
    srcs = {"approver": BLUE, "request": GREEN, "attachment": VERM}
    def cand(y, title, fields):
        c.box(18.6, y, 17.6, 9.6, "white", ec=GREY_M, lw=0.8, r=0.8, z=2)
        c.text(19.5, y + 7.7, title, fs=6.3, color=INK, weight="bold", maxw=15.8)
        for i, (lab, src) in enumerate(fields):
            yy = y + 5.2 - i * 2.4
            c.text(19.7, yy, lab, fs=5.7, color=GREY)
            ax.add_patch(FancyBboxPatch((27.0, yy - 0.95), 8.4, 1.9, boxstyle="round,pad=0,rounding_size=0.9",
                                        fc=srcs[src], ec="none", zorder=4))
            ax.text(31.2, yy, src, fontsize=5.4, color="white", ha="center", va="center", weight="bold", zorder=5)
    cand(38.4, "Coursework 1 → 14 Feb", [("student", "request"), ("object", "approver"), ("date", "request")])
    cand(26.8, "Lab 2 → 4 March", [("student", "request"), ("object", "attachment"), ("date", "attachment")])
    c.text(27.4, 22.6, "each field keeps the part\nof the thread it came from", fs=5.8, color=GREY, ha="center")
    for i, (lab, col) in enumerate((("typed by the approver", BLUE), ("request body", GREEN), ("attachment or later message", VERM))):
        ax.add_patch(Circle((19.4, 18.4 - i * 1.9), 0.55, fc=col, ec="none", zorder=4))
        c.text(20.4, 18.4 - i * 1.9, lab, fs=5.6, color=INK, maxw=15.6)

    # 3. checks
    def check(y, colour, light, title, l1, l2, icon):
        c.box(39.8, y, 18.6, 10.4, "white", ec=colour, lw=1.0, r=0.8, z=2)
        ax.add_patch(FancyBboxPatch((39.8, y), 1.8, 10.4, boxstyle="round,pad=0,rounding_size=0.8", fc=colour, ec="none", zorder=3))
        ax.add_patch(Circle((44.2, y + 7.6), 1.5, fc=light, ec=colour, lw=0.8, zorder=4))
        ax.text(44.2, y + 7.55, icon, fontsize=7.2, color=colour, ha="center", va="center", weight="bold", zorder=5)
        c.text(46.3, y + 7.6, title, fs=6.6, weight="bold", color=INK, maxw=11.6)
        c.text(42.6, y + 4.4, l1, fs=5.8, color=GREY, maxw=15.4)
        c.text(42.6, y + 2.3, l2, fs=5.8, color=GREY, maxw=15.4)
    check(38.6, GREY, GREY_L, "Authority", "role, module, day limit,", "checked per operation", "⚖")
    check(26.6, GREEN, GREEN_L, "Binding", "fields typed by the approver", "or from one clear request", "≡")
    check(14.6, BLUE, BLUE_L, "Reader", "a sentence, then Yes, No or", "Unclear; scores s(e), r(e)", "?")

    # merge bus and decision node
    for y in (43.8, 31.8, 19.8):
        c.line([58.4, 60.6], [y, y], GREY, lw=1.3)
    c.line([60.6, 60.6], [19.8, 43.8], GREY, lw=1.3)
    ax.add_patch(Polygon([[61.4, 31.8], [62.6, 33.0], [63.8, 31.8], [62.6, 30.6]], fc=INK, ec="none", zorder=5))
    c.line([60.6, 61.4], [31.8, 31.8], GREY, lw=1.3)

    # 4. decision outcomes
    def outcome(y, colour, light, word, l1, l2):
        c.box(65.0, y, 15.8, 10.4, light, ec=colour, lw=1.1, r=0.8, z=2)
        c.text(66.2, y + 7.7, word, fs=7.8, weight="bold", color=colour)
        c.text(66.2, y + 4.5, l1, fs=5.8, color=INK, maxw=13.8)
        c.text(66.2, y + 2.4, l2, fs=5.8, color=INK, maxw=13.8)
    outcome(38.6, BLUE, BLUE_L, "WRITE", "all fields bound and", "s(e) ≥ τ*")
    outcome(26.6, VERM, VERM_L, "DENY", "no authority, or r(e) ≥ 0.90", "and the word lists agree")
    outcome(14.6, GREY, GREY_L, "ASK", "everything else, on one", "card per thread")
    for y in (43.8, 31.8, 19.8):
        c.arrow((63.8, 31.8), (64.8, y), colour=INK, lw=1.2, ms=8, z=6)

    # 5. commit
    c.box(84.6, 30.6, 13.6, 18.4, INK, ec=INK, lw=1, r=0.8, z=2)
    c.text(91.4, 46.0, "Commit gate", fs=6.9, weight="bold", color="white", ha="center", zorder=3)
    for i, t in enumerate(("authority", "exact effect", "freshness", "single-use token")):
        c.text(85.8, 42.6 - i * 2.6, "✓  " + t, fs=5.9, color="white", zorder=3, maxw=11.8)
    cx, cy, cw, ch = 91.4, 16.8, 9.6, 7.8
    ax.add_patch(Ellipse((cx, cy), cw, 2.4, fc=GREEN_L, ec=GREEN, lw=1.0, zorder=1.9))      # lower rim shows below
    ax.add_patch(Rectangle((cx - cw / 2, cy), cw, ch, fc=GREEN_L, ec="none", zorder=2.0))
    c.line([cx - cw / 2, cx - cw / 2], [cy, cy + ch], GREEN, lw=1.0, z=2.1)
    c.line([cx + cw / 2, cx + cw / 2], [cy, cy + ch], GREEN, lw=1.0, z=2.1)
    ax.add_patch(Ellipse((cx, cy + ch), cw, 2.4, fc="white", ec=GREEN, lw=1.0, zorder=2.3))
    c.text(cx, cy + 3.8, "LMS", fs=6.9, weight="bold", color=GREEN, ha="center", zorder=3)
    c.text(cx, cy + 1.8, "and event log", fs=5.6, color=GREEN, ha="center", zorder=3)
    c.arrow((91.4, 30.4), (91.4, 26.4), colour=INK, lw=1.4)
    c.arrow((81.0, 43.8), (84.4, 41.6), colour=BLUE, lw=1.6)
    c.arrow((81.0, 19.8), (84.4, 32.4), colour=GREY, lw=1.3, rad=0.3)
    c.text(85.4, 27.9, "approver\nconfirms", fs=5.4, color=GREY, ha="left")

    # flow arrows between bands
    c.arrow((14.9, 40.4), (18.4, 42.2), colour=GREY, lw=1.3)
    # every candidate goes through all three checks: one bus from the candidates to each check
    for y in (43.2, 31.6):
        c.line([36.3, 37.6], [y, y], GREY, lw=1.3)
    c.line([37.6, 37.6], [19.8, 43.8], GREY, lw=1.3)
    for y in (43.8, 31.8, 19.8):
        c.arrow((37.6, y), (39.6, y), colour=GREY, lw=1.3, ms=8)
    # unresolved threads bypass the checks along the bottom
    c.line([14.8, 16.2, 16.2, 63.8, 63.8], [18.3, 18.3, 13.3, 13.3, 13.3], GREY_M, lw=1.0, ls=(0, (3, 2)))
    c.arrow((63.8, 13.3), (66.4, 14.4), colour=GREY_M, lw=1.0, ms=8, ls=(0, (3, 2)))

    # certificate band
    c.box(38.8, 1.2, 43.2, 8.8, PURPLE_L, ec=PURPLE, lw=1.0, r=1.0, z=2)
    c.badge(41.6, 5.6, "τ*", PURPLE, r=1.8, fs=6.6)
    c.text(44.4, 7.6, "Certificate: computed once, before use", fs=6.6, weight="bold", color=PURPLE, maxw=36.8)
    c.text(44.4, 5.3, "600 calibration threads, fixed-sequence Clopper-Pearson test:", fs=5.8, color=INK, maxw=36.8)
    c.text(44.4, 3.2, "loosest τ* with at most 5 in 100 bad threads, 95% confidence", fs=5.8, color=INK, maxw=36.8)
    c.line([62.6, 62.6], [10.0, 30.4], PURPLE, lw=1.3, ls=(0, (3, 2)))
    c.arrow((62.6, 26.0), (62.6, 30.3), colour=PURPLE, lw=1.3, ms=8)
    c.text(84.0, 6.0, "τ* is the bar the\nreader’s score must\nclear to WRITE", fs=5.6, color=PURPLE, weight="bold")
    return save(c.fig, "F2_pipeline")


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
