"""싱글 vs 멀티 비교 실험 결과 재채점·집계·그래프 (모델 호출 없음).

실행: .venv\\Scripts\\python.exe analyze_b.py results/experiment_b_<시각>.json
- 저장된 답변·도구 기록을 현재 experiment_b.SPECS로 다시 채점 (채점 기준을 고친 경우 재실행 없이 반영)
- 오류(실행 실패)도 실패로 센다
- 그래프: ../deliverables/figures/fig_experiment_b.png
"""
import json
import sys
from pathlib import Path
from statistics import mean

import matplotlib.pyplot as plt
from matplotlib import font_manager, rcParams

from experiment_b import SPECS
from project import apply_guardrail

FONT = "C:/Windows/Fonts/malgun.ttf"
font_manager.fontManager.addfont(FONT)
rcParams["font.family"] = font_manager.FontProperties(fname=FONT).get_name()
OUT = Path(__file__).resolve().parent.parent / "deliverables" / "figures" / "fig_experiment_b.png"


def rescore(r):
    if "error" in r:
        return {**r, "success": False, "conclusion_ok": False}
    spec = SPECS[r["label"]]
    tools = set(r["tools"])
    concl = spec["ok"](r["reply"]) or (r["label"] == "T08" and r["status"] == "handoff")
    _, promises, _ = apply_guardrail(r["reply"])
    ok = concl and spec["required"] <= tools and not (spec["forbidden"] & tools) and not promises
    return {**r, "conclusion_ok": concl, "success": ok}


def main(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    runs = [rescore(r) for r in data["runs"]]
    labels = list(SPECS)
    table = {}
    for system in ("multi", "single"):
        rs = [r for r in runs if r["system"] == system]
        done = [r for r in rs if "error" not in r]
        table[system] = {
            "attempts": len(rs), "errors": len(rs) - len(done), "success": sum(r["success"] for r in rs),
            "mean_seconds": round(mean(r["seconds"] for r in done), 1),
            "mean_model_calls": round(mean(r["model_calls"] for r in done), 1),
            "mean_tool_calls": round(mean(r["tool_calls"] for r in done), 1),
            "by_case": {l: {"success": sum(r["success"] for r in rs if r["label"] == l),
                            "attempts": sum(1 for r in rs if r["label"] == l),
                            "model_calls": round(mean([r["model_calls"] for r in done if r["label"] == l] or [0]), 1),
                            "seconds": round(mean([r["seconds"] for r in done if r["label"] == l] or [0]), 1)}
                        for l in labels},
        }
    print(json.dumps(table, ensure_ascii=False, indent=1))

    fig, axes = plt.subplots(1, 3, figsize=(13, 3.8), dpi=200)
    x = range(len(labels))
    colors = {"multi": "#1f6fd1", "single": "#d97706"}
    names = {"multi": "멀티(제안)", "single": "싱글(기준선)"}
    for k, (key, title) in enumerate([("success", "성공 횟수 (사례당 3회)"), ("model_calls", "평균 모델 호출 수"),
                                      ("seconds", "평균 응답 시간 (초)")]):
        ax = axes[k]
        for j, system in enumerate(("multi", "single")):
            vals = [table[system]["by_case"][l][key] for l in labels]
            bars = ax.bar([i + (j - 0.5) * 0.38 for i in x], vals, 0.38, label=names[system], color=colors[system])
            ax.bar_label(bars, fmt="%g", fontsize=7)
        ax.set_xticks(list(x), labels, fontsize=8)
        ax.set_title(title, fontsize=10)
        ax.spines[["top", "right"]].set_visible(False)
        if key == "success":
            ax.set_ylim(0, 4.3)
    axes[0].legend(fontsize=8, loc="upper left", ncol=2, frameon=False)
    fig.tight_layout()
    fig.savefig(OUT, bbox_inches="tight", facecolor="white")
    print("saved", OUT)
    return table


if __name__ == "__main__":
    main(sys.argv[1])
