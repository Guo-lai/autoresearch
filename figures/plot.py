"""Run with Python and Matplotlib to rebuild both figures. Chinese needs a CJK font."""
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
from matplotlib.patches import Rectangle

HERE = Path(__file__).resolve().parent
INK = "#213244"
HIT = "#205f99"
MISS = "#505a76"
BAND = "#c9e1f1"
MUTED = "#445463"
GRID = "#dae3ec"


def number(x):
    return f"{x:+.4f}".replace("-", "−")


def render(rows, lang):
    zh = lang == "zh"
    font = "DejaVu Sans"
    if zh:
        installed = set(font_manager.get_font_names())
        font = next((name for name in ("Microsoft YaHei", "Noto Sans CJK SC",
                                       "Source Han Sans SC", "SimHei") if name in installed), None)
        if font is None:
            raise RuntimeError("Install a Simplified Chinese font listed in plot.py")
    plt.rcParams.update({"font.family": font, "svg.fonttype": "path", "svg.hashsalt": "auc-plot"})
    fig = plt.figure(figsize=(11.4, 5.65), facecolor="white")
    gs = fig.add_gridspec(1, 3, left=.027, right=.99, bottom=.23, top=.88,
                          width_ratios=[2.72, 4.1, 2.85], wspace=.07)
    labels, ax, values = [fig.add_subplot(gs[0, col]) for col in range(3)]
    for panel in (labels, ax, values):
        panel.set_ylim(-.55, len(rows) - .45)
        panel.set_yticks([])
        for spine in panel.spines.values():
            spine.set_visible(False)
    for panel in (labels, values):
        panel.set_xlim(0, 1)
        panel.set_xticks([])
    for panel, name in zip((labels, ax, values),
                           (("数据集与管线", "各研究预登记的 AUC 差值", "实测差值 [区间]") if zh else
                            ("Dataset and pipeline", "Preregistered AUC contrast", "Observed difference [interval]"))):
        panel.text(0, 1.045, name, transform=panel.transAxes, color=INK, size=12, weight="bold")
    ax.set_xlim(-.025, .20)
    ax.set_xticks([0, .05, .10, .15, .20], ["0", "+0.05", "+0.10", "+0.15", "+0.20"])
    ax.tick_params(axis="x", colors=MUTED, length=0, labelsize=10)
    ax.grid(axis="x", color=GRID, linestyle=":", zorder=0)
    ax.axvline(0, color="#8192a3", linewidth=1.1, zorder=1)
    ax.set_xlabel("AUC 差值" if zh else "Difference in AUC", size=11, color=INK, labelpad=6)
    for idx, row in enumerate(rows):
        y = len(rows) - idx - 1
        hit = row["prediction_hit"]
        color = HIT if hit else MISS
        for panel in (labels, ax, values):
            panel.axhline(y - .50, color=GRID, linewidth=.6, zorder=0)
        labels.text(.01, y + .12, row[lang], va="center", color=INK, size=12)
        labels.text(.01, y - .23, row[f"detail_{lang}"], va="center", color=MUTED, size=10)
        if row["prediction"] is not None:
            a, b = row["prediction"]
            ax.add_patch(Rectangle((a, y - .17), b - a, .34, linewidth=0,
                                   facecolor=BAND, zorder=2))
        lo, hi, delta = (row[key] for key in ("lo", "hi", "delta"))
        ax.hlines(y, lo, hi, color=color, linewidth=2, zorder=3)
        ax.vlines([lo, hi], y - .10, y + .10, color=color, linewidth=1.3, zorder=3)
        ax.plot(delta, y, "o" if hit else "D", color=color,
                markerfacecolor=color if hit else "white", markersize=6, zorder=4)
        values.text(0, y + .12, f"{number(delta)}  [{number(lo)}, {number(hi)}]",
                    va="center", color=INK, size=11)
        status = ("预测命中" if hit else "预测未命中") if zh else ("Forecast hit" if hit else "Forecast miss")
        values.text(0, y - .23, status, va="center", color=color, size=10)
    fig.add_artist(Rectangle((.03, .087), .03, .022, transform=fig.transFigure,
                             facecolor=BAND, edgecolor="none"))
    fig.text(.068, .095, "事先预测范围（仅同单位的数值预测）" if zh else
             "Advance forecast range (numeric forecasts in AUC units only)",
             va="center", size=10, color=MUTED)
    fig.text(.03, .04, "ds004117 预测方向或大小不确定。运动想象预测虚高 1–6 个准确率百分点。"
             if zh else "ds004117 forecast: uncertain direction or size. Motor imagery forecast: 1–6 accuracy points.",
             va="center", size=10, color=MUTED)
    dest = HERE / f"predictions-{lang}.svg"
    fig.savefig(dest, metadata={"Date": None})
    plt.close(fig)
    lines = dest.read_text(encoding="utf-8").splitlines()
    dest.write_bytes(("\n".join(line.rstrip() for line in lines) + "\n").encode("utf-8"))


if __name__ == "__main__":
    data = json.loads((HERE / "chart-data.json").read_text(encoding="utf-8"))
    for language in ("en", "zh"):
        render(data["rows"], language)
