"""그림: 같은 빌드 XR-002의 항목별 서버 판정 (T03, T03-2, T03-3).
값: docs/evidence (run1_17cases_summary.json의 T03-3, run2_T03-2_T07_summary.json의 T03-2) 와 T03_first_run.jsonl."""
from pathlib import Path
from matplotlib.patches import Rectangle
from common import *
OUT = Path(__file__).resolve().parent / "v2"
items = ["1.1 프레임레이트", "1.2 크래시", "2.1 점멸 빈도", "2.2 점멸 경고", "3.1 강제 회전", "3.2 이동 선택지", "종합 판정"]
cols = ["T03\nQuest\n65 fps", "T03-2\nQuest\n75 fps (값 변경)", "T03-3\nAndroid XR\n65 fps"]
V = [["FAIL", "PASS", "PASS", "PASS", "WARN", "PASS", "FAIL"],
     ["PASS", "PASS", "PASS", "PASS", "WARN", "PASS", "WARN"],
     ["FAIL", "PASS", "PASS", "PASS", "FAIL", "N_A", "FAIL"]]
CONC = ["출시 불가", "수정 권장", "출시 불가"]
C = {"PASS": "#d9efdc", "WARN": "#fff0c2", "FAIL": "#f8d0cc", "N_A": "#eceff1"}
fig, ax = plt.subplots(figsize=(3.4, 2.6), dpi=300)
ax.set_xlim(-1.75, 3); ax.set_ylim(-0.05, len(items) + 0.9); ax.axis("off")
for j, c in enumerate(cols):
    ax.text(j + 0.5, len(items) + 0.0, c, ha="center", va="bottom", fontsize=5.4, color=INK, weight="bold", linespacing=1.15)
for i, it in enumerate(items):
    y = len(items) - 1 - i
    ax.text(-0.08, y + 0.5, it, ha="right", va="center", fontsize=5.8, color=INK, weight="bold" if it == "종합 판정" else "normal")
    for j in range(3):
        v = V[j][i]
        ax.add_patch(Rectangle((j + 0.04, y + 0.06), 0.92, 0.88, fc=C[v], ec="white", lw=0.6))
        lab = v + ("\n" + CONC[j] if it == "종합 판정" else "")
        ax.text(j + 0.5, y + 0.5, lab, ha="center", linespacing=1.1, va="center", fontsize=6, color=INK, weight="bold" if v in ("FAIL", "WARN") else "normal")
ax.plot([-1.7, 3], [1, 1], color="#5f6b76", lw=0.6)
fig.savefig(OUT / "fig_value.png", bbox_inches="tight", pad_inches=0.03); print("value")
