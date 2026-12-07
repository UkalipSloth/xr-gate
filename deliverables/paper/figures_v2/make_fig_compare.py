"""그림: 싱글 vs 멀티 비교 (docs/evidence/experiment_b_run1.json summary, 채점 보정 1건 반영: 싱글 T09b 3/3)."""
import json, sys
from pathlib import Path
from common import *
REPO = Path(sys.argv[1]); OUT = Path(__file__).resolve().parent / "v2"
s = json.load(open(REPO / "docs/evidence/experiment_b_run1.json", encoding="utf-8"))["summary"]
cases = list(s["multi"]["by_case"])
succ = {"multi": [s["multi"]["by_case"][c]["success"] for c in cases], "single": [s["single"]["by_case"][c]["success"] for c in cases]}
succ["single"][cases.index("T09b")] = 3   # docs/07_experiment_b.md 채점 보정 (재실행 없음)
fig, axes = plt.subplots(3, 1, figsize=(3.4, 4.6), dpi=300, gridspec_kw={"height_ratios": [0.8, 1, 1]})
B, O = "#2f6fcb", "#d9822b"
x = range(len(cases)); w = 0.38
data = [(succ["multi"], succ["single"], "성공 횟수 (3회 중) · 합계 멀티 17/18, 싱글 18/18", "{:g}"),
        ([s["multi"]["by_case"][c]["mean_model_calls"] for c in cases], [s["single"]["by_case"][c]["mean_model_calls"] for c in cases], "평균 모델 호출 수 (회)", "{:g}"),
        ([s["multi"]["by_case"][c]["mean_seconds"] for c in cases], [s["single"]["by_case"][c]["mean_seconds"] for c in cases], "평균 응답 시간 (초)", "{:.0f}")]
for ax, (m, g, title, f) in zip(axes, data):
    b1 = ax.bar([i - w/2 for i in x], m, w, color=B, label="멀티 (제안)")
    b2 = ax.bar([i + w/2 for i in x], g, w, color=O, label="싱글 (기준선)")
    for bars in (b1, b2):
        for b in bars:
            ax.text(b.get_x() + b.get_width()/2, b.get_height(), f.format(b.get_height()), ha="center", va="bottom", fontsize=4.8)
    ax.set_xticks(list(x)); ax.set_xticklabels(cases, fontsize=5.8); ax.tick_params(axis="y", labelsize=5.2, length=2)
    ax.set_title(title, fontsize=6.6, pad=3); ax.spines[["top", "right"]].set_visible(False)
    ax.set_ylim(0, max(m + g) * 1.22)
fig.tight_layout(h_pad=0.6, rect=(0, 0, 1, 0.96))
h, l = axes[0].get_legend_handles_labels()
fig.legend(h, l, fontsize=5.6, frameon=False, ncol=2, loc="upper center", bbox_to_anchor=(0.5, 1.0))
fig.savefig(OUT / "fig_compare.png", bbox_inches="tight", pad_inches=0.03); print("compare")
