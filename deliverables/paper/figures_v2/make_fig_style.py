"""그림: 응대 지침 선택 규칙. xr_gate/config.py의 choose_style() 분기를 위에서부터 그대로 옮겼다."""
from pathlib import Path
from matplotlib.patches import FancyBboxPatch
from common import *
OUT = Path(__file__).resolve().parent / "v2"
fig, ax = plt.subplots(figsize=(6.4, 5.0), dpi=300); ax.set_xlim(0, 10); ax.set_ylim(-0.1, 7.6); ax.axis("off")
Q = "#eef1f4"
def box(x, y, w, h, t, fc, fs=6.2, bold=False):
    ax.add_patch(FancyBboxPatch((x - w/2, y - h/2), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec="#8a96a3", lw=0.8))
    ax.text(x, y, t, ha="center", va="center", fontsize=fs, color=INK, weight="bold" if bold else "normal", linespacing=1.3)
def arrow(p, q, label=None, dx=0, dy=0):
    ax.annotate("", xy=q, xytext=p, arrowprops=dict(arrowstyle="-|>", lw=0.7, color=EDGE, shrinkA=0, shrinkB=1))
    if label: ax.text((p[0]+q[0])/2 + dx, (p[1]+q[1])/2 + dy, label, fontsize=5.6, color=MUTED, ha="center", va="center")
box(2.6, 7.2, 4.6, 0.55, "질문 표현에서 추정 (모델)\n쾌·불쾌 · 각성 · 통제감 · 불확실 여부", MODEL, 6)
box(7.45, 7.2, 4.8, 0.55, "MCP 서버에서 조회 (코드)\n실제 남은 일수 · 제출 횟수 · 새로 통과한 항목", CODE, 6)
arrow((2.6, 6.92), (2.15, 6.42)); arrow((7.45, 6.92), (2.6, 6.42))
qx, rx = 2.15, 7.0
ax.text(rx, 6.6, "'예'일 때 고르는 응대 지침", ha="center", fontsize=5.8, color=MUTED)
ys = [6.1, 5.3, 4.45, 3.6, 2.6, 1.6]
qs = ["① 추정이 불확실한가", "② 유쾌한가", "③ 중립인가", "④ 각성↑ · 통제감↑ 인가", "⑤ 각성↑ (통제감↓) 인가", "⑥ 제출 3회↑ + 새 통과 항목인가"]
rs = ["uncertain — 감정 단정 없이 업무 근거 중심", "positive — 결과 확인 + 남은 권고만", "neutral — 심각도 순 표준 안내",
      "angry_evidence — 근거(조항·측정값) 먼저, 재검사 절차",
      "남은 일수 ≤ 2일 → urgent_anxious (공감 → 막는 항목 1개 → 할 일)\n남은 일수 여유 → anxious_not_urgent (실제 마감일 안내)\n마감 정보 없음 → anxious_generic (핵심 결론 + 다음 단계)",
      "discouraged_progress — 새로 통과한 항목 먼저, 남은 수"]
for i, (y, q, r) in enumerate(zip(ys, qs, rs)):
    box(qx, y, 3.3, 0.5, q, Q, 6.3, True)
    h = 0.95 if i == 4 else 0.5
    box(rx, y, 5.6, h, r, "#fff6ea", 5.8)
    arrow((qx + 1.65, y), (rx - 2.8, y))
    if i < len(ys) - 1:
        arrow((qx, y - 0.25), (qx, ys[i+1] + 0.25), "아니오", 0.42)
box(qx + 1.15, 0.65, 5.6, 0.5, "discouraged_first — 나아진 점을 지어내지 않고 쉬운 순서로", "#fff6ea", 5.8)
arrow((qx, ys[-1] - 0.25), (qx, 0.9), "아니오", 0.42)
ax.text(9.95, 0.05, "조건은 위에서부터 차례로 검사한다. 모든 지침은 설명 순서·길이·다음 행동만 바꾸며 판정표는 바꾸지 않는다.", fontsize=5.6, color=MUTED, ha="right")
fig.savefig(OUT / "fig_style.png", bbox_inches="tight", pad_inches=0.03); print("style")
