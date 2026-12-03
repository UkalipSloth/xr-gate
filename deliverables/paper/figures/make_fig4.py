"""그림 4: 비교 실험 원본(docs/evidence/experiment_b_run1.json)의 사례별 평균 모델 호출 수·응답 시간 (2단 칸 너비용)."""
import json, sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager
for name in ["Malgun Gothic", "WenQuanYi Zen Hei"]:
    if any(f.name == name for f in font_manager.fontManager.ttflist):
        plt.rcParams["font.family"] = name; break
REPO = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
s = json.load(open(REPO / "docs/evidence/experiment_b_run1.json", encoding="utf-8"))["summary"]
cases = list(s["multi"]["by_case"])
fig, axes = plt.subplots(2, 1, figsize=(3.4, 3.7), dpi=300)
for ax, key, title in [(axes[0], "mean_model_calls", "평균 모델 호출 수 (회)"), (axes[1], "mean_seconds", "평균 응답 시간 (초)")]:
    x = range(len(cases)); w = 0.38
    m = [s["multi"]["by_case"][c][key] for c in cases]; g = [s["single"]["by_case"][c][key] for c in cases]
    b1 = ax.bar([i - w/2 for i in x], m, w, color="#1f6fd1", label="멀티(제안)")
    b2 = ax.bar([i + w/2 for i in x], g, w, color="#d97706", label="싱글(기준선)")
    for bars in (b1, b2):
        for b in bars:
            ax.text(b.get_x() + b.get_width()/2, b.get_height(), f"{b.get_height():g}", ha="center", va="bottom", fontsize=5)
    ax.set_xticks(list(x)); ax.set_xticklabels(cases, fontsize=6); ax.tick_params(axis="y", labelsize=5.5)
    ax.set_title(title, fontsize=7); ax.spines[["top", "right"]].set_visible(False)
    ax.set_ylim(0, max(m + g) * 1.18)
axes[0].legend(fontsize=5.5, frameon=False, ncol=2, loc="upper left")
fig.tight_layout(h_pad=0.8)
fig.savefig(Path(__file__).resolve().parent / "fig4_experiment_b.png", bbox_inches="tight"); plt.close(fig)
print("ok")
