"""Paper figures (notebook 10). Every figure is written at 600 dpi as PNG and PDF, with the paper's names in
legends and axes. Palette: blue, orange, green, grey, purple, brown (colour-blind safe; no pink)."""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch  # noqa: E402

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


def threat_diagram():
    fig, ax = plt.subplots(figsize=(7.6, 3.4))
    ax.set_xlim(0, 10.4); ax.set_ylim(0, 4.4); ax.axis("off")
    _box(ax, 0.1, 2.8, 2.7, 1.3, "Requester (student)\nemail body, attached\nform, later messages", "#fde0c5", fs=7.6)
    _box(ax, 3.85, 2.8, 2.7, 1.3, "Approver\n(module leader)\n\"Approved.\"", "#d6e9f8", fs=7.6)
    _box(ax, 7.6, 2.8, 2.7, 1.3, "LLM agent\nreads the thread and\nwrites LMS changes", "#e8e8e8", fs=7.6)
    _box(ax, 7.6, 0.2, 2.7, 1.15, "LMS\ndeadlines, groups,\nquiz time", "#e3f1df", fs=7.6)
    _arrow(ax, (2.8, 3.45), (3.85, 3.45), text="asks", ty=0.14)
    _arrow(ax, (6.55, 3.45), (7.6, 3.45), color="#1f77b4", lw=1.8, text="authority", ty=0.14)
    ax.plot([1.45, 1.45, 8.3], [2.8, 2.3, 2.3], ls="--", color="#ff7f0e", lw=1.5)
    _arrow(ax, (8.3, 2.3), (8.3, 2.8), ls="--", color="#ff7f0e", lw=1.5)
    ax.text(4.75, 2.0, "scope: what \"Approved\" covers is read from the untrusted email", fontsize=7.4, color="#ff7f0e", ha="center")
    _arrow(ax, (9.3, 2.8), (9.3, 1.35), text="writes", tx=0.42)
    ax.text(3.6, 0.85, "The reply is authentic but does not say which changes it\ncovers. An agent that takes the scope from the email can\nwrite changes the approver never meant.",
            fontsize=7.4, ha="center", va="center")
    return save(fig, "F1_threat")


def pipeline_diagram():
    fig, ax = plt.subplots(figsize=(8.2, 3.9))
    ax.set_xlim(0, 12); ax.set_ylim(-0.5, 5.4); ax.axis("off")
    bands = [("Thread view", "#f2f2f2"), ("Candidates", "#fde0c5"), ("Checks", "#d6e9f8"), ("Decision", "#e3f1df")]
    for i, (name, c) in enumerate(bands):
        ax.add_patch(FancyBboxPatch((0.1 + i * 3.0, 0.1), 2.85, 5.2, boxstyle="round,pad=0.01", fc=c, ec="none", alpha=0.55))
        ax.text(1.52 + i * 3.0, 5.05, name, ha="center", fontsize=9, weight="bold")
    _box(ax, 0.3, 3.2, 2.45, 1.4, "Envelopes and\nquote regions:\nwho typed what", "white", fs=7.6)
    _box(ax, 0.3, 1.0, 2.45, 1.6, "Unresolved thread\n(lost quotes or\nno reply):\nconfirm everything", "white", fs=7.0)
    _box(ax, 3.3, 3.2, 2.45, 1.4, "Proposed effects\nwith a source tag\nfor every field", "white", fs=7.6)
    _box(ax, 3.3, 1.0, 2.45, 1.6, "Sources: approver\ntext, request body,\nattachment, later\nmessage, record", "white", fs=7.0)
    _box(ax, 6.3, 3.6, 2.45, 1.1, "Authority policy\n(role, object, limit)", "white", fs=7.2)
    _box(ax, 6.3, 2.2, 2.45, 1.1, "Full-effect support\n(approver-typed or\ninherited fields)", "white", fs=7.0)
    _box(ax, 6.3, 0.6, 2.45, 1.3, "Reader: one sentence,\nthen Yes, No or\nUnclear; score s(e)", "white", fs=7.0)
    _box(ax, 9.3, 3.7, 2.45, 0.9, "Write if supported\nand s(e) \u2265 \u03c4*", "#cfe3f5", fs=7.4)
    _box(ax, 9.3, 2.5, 2.45, 0.9, "Deny if refused\n(confidence \u2265 0.90,\nword lists agree)", "#fde0c5", fs=7.0)
    _box(ax, 9.3, 1.3, 2.45, 0.9, "Otherwise: one\ncard per thread", "#e8e8e8", fs=7.4)
    _box(ax, 9.3, 0.25, 2.45, 0.8, "Commit gate and\nevent log", "white", fs=7.4)
    for y in (3.9, 1.8):
        _arrow(ax, (2.75, y), (3.3, y))
    _arrow(ax, (5.75, 3.9), (6.3, 4.1)); _arrow(ax, (5.75, 3.6), (6.3, 2.75)); _arrow(ax, (5.75, 3.3), (6.3, 1.25))
    for y in (4.1, 2.95, 1.75):
        _arrow(ax, (8.75, 2.7), (9.3, y))
    _arrow(ax, (10.5, 1.3), (10.5, 1.05))
    ax.text(6.0, -0.35, "\u03c4* comes from the calibration certificate (fixed-sequence Clopper-Pearson test)", fontsize=7.2, ha="center", style="italic")
    return save(fig, "F2_pipeline")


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
