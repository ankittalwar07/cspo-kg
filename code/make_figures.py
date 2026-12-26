"""Figures for the paper, from the result files. Usage: python3 make_figures.py <root>"""
import json, sys, os
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

root = sys.argv[1]
os.makedirs(os.path.join(root, "figures"), exist_ok=True)
abcd = json.load(open(os.path.join(root, "results/conformance_summary_v3.json")))
star = json.load(open(os.path.join(root, "results/star_conformance_v2.json")))["conformance"]

plt.rcParams.update({"font.family": "serif", "font.size": 8, "axes.edgecolor": "#8a8a8a",
                     "axes.linewidth": 0.6, "xtick.color": "#555555", "ytick.color": "#222222"})
PASS, FLAG = "#257de0", "#f47230"

def panel(ax, rows, total, title):
    names = [r[0] for r in rows][::-1]; vals = [r[1] for r in rows][::-1]
    cols = [PASS if r[2] else FLAG for r in rows][::-1]
    ax.barh(names, vals, color=cols, height=0.62, edgecolor="white", linewidth=1)
    for y, v in enumerate(vals):
        ax.text(v + total * 0.01, y, f"{v:,} ({100 * v / total:.0f}%)", va="center", fontsize=7, color="#222222")
    ax.set_xlim(0, max(vals) * 1.45); ax.set_title(title, fontsize=8, loc="left")
    ax.spines[["top", "right"]].set_visible(False); ax.xaxis.grid(True, color="#e6e6e6", linewidth=0.5)
    ax.set_axisbelow(True); ax.tick_params(axis="both", length=0)

g = abcd["graph"]; n = abcd["conversations_checked"]
rows_a = [("conformant", g["conformant"], True), ("conformant via a branch", g["conformant_branch"], True),
          ("extra action only", g["extra_action"], False), ("out of order", g["out_of_order"], False),
          ("missing after a branch", g["missing_after_branch"], False),
          ("missing required step", g["missing_required"], False)]
m = star["checked"]
rows_s = [("follows the flowchart", star["edge_valid"], True), ("consistent order", star["order_consistent"], True),
          ("deviation", star["deviation"], False), ("off-schema reply", star["off_schema_label"], False)]

fig, axs = plt.subplots(1, 2, figsize=(4.8 * 1.45, 1.9), gridspec_kw={"width_ratios": [1.15, 1]})
panel(axs[0], rows_a, n, f"(a) ABCD, {n:,} conversations")
panel(axs[1], rows_s, m, f"(b) STAR, {m:,} dialogues")
fig.tight_layout(w_pad=1.5)
fig.savefig(os.path.join(root, "figures/conformance.pdf"), bbox_inches="tight")
fig.savefig(os.path.join(root, "figures/conformance.png"), dpi=200, bbox_inches="tight")
print("ok", n, m)
