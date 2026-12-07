"""그림: 실제 LangGraph 그래프 (구조도.md의 draw_mermaid 출력). 노드 색 = 결정 주체, 굵은 점선 테두리 = 모사."""
import re, sys
from pathlib import Path
from matplotlib.patches import FancyBboxPatch, Patch
from common import *
REPO = Path(sys.argv[1]); OUT = Path(__file__).resolve().parent / "v2"
edges = re.findall(r"^\s*(\w+) (-->|-\.->) (\w+);", (REPO / "xr_gate/구조도.md").read_text(encoding="utf-8"), re.M)
POS = {"__start__": (4.2, 11), "analyze": (4.2, 10), "handoff": (0.8, 8.6), "dispatch": (4.2, 8.6),
       "research": (8.6, 7.1), "area_performance": (2.55, 7.1), "area_visual_safety": (4.2, 7.1),
       "area_comfort": (5.85, 7.1), "ask_info": (1.9, 5.7), "verify": (4.2, 5.7), "escalate": (3.3, 4.4),
       "select_style": (8.6, 5.7), "write": (8.6, 4.4), "approve": (8.6, 3.1), "__end__": (0.8, 3.1)}
LABEL = {"__start__": "시작", "__end__": "끝", "area_performance": "성능 워커", "area_visual_safety": "시각 안전 워커",
         "area_comfort": "편안함 워커", "research": "research"}
SUB = {"analyze": "감정·의도 추출", "dispatch": "다음 영역 선택", "verify": "판정표 대조", "select_style": "응대 지침 선택",
       "write": "안내문 작성", "approve": "담당자 승인", "handoff": "요청 이관", "escalate": "안전 이관", "ask_info": "정보 요청", "research": "문서·시스템 워커 조율"}
WHO = {"analyze": MODEL, "research": MODEL, "area_performance": MODEL, "area_visual_safety": MODEL, "area_comfort": MODEL,
       "write": MODEL, "dispatch": CODE, "verify": CODE, "select_style": CODE, "ask_info": CODE,
       "handoff": CODE, "escalate": CODE, "approve": HUMAN}
MOCK = {"approve", "handoff", "escalate"}
W, H = 1.5, 0.7
WD = {"area_performance": 1.32, "area_visual_safety": 1.32, "area_comfort": 1.32, "research": 1.85}
def wof(n): return WD.get(n, W)
fig, ax = plt.subplots(figsize=(6.4, 6.4), dpi=300)
ax.set_xlim(-0.2, 9.8); ax.set_ylim(1.9, 11.5); ax.axis("off")
def anchor(a, b):
    (x1, y1), (x2, y2) = POS[a], POS[b]; dx, dy = x2 - x1, y2 - y1
    s = min(wof(a)/2/abs(dx) if dx else 1e9, H/2/abs(dy) if dy else 1e9); return x1 + dx*s, y1 + dy*s
for a, kind, b in edges:
    p1, p2 = anchor(a, b), anchor(b, a)
    rad = 0.25 if (a, b) == ("analyze", "ask_info") or a.startswith("area_") or (a == "dispatch" and b.startswith("area_")) else 0
    if (a, b) == ("analyze", "ask_info"):   # 성능 워커 왼쪽으로 돌아가게
        ax.plot([3.55, 1.72], [9.65, 7.75], color=EDGE, lw=0.75, ls=(0, (3, 2)))
        ax.annotate("", xy=(1.85, POS["ask_info"][1] + H/2), xytext=(1.72, 7.75),
                    arrowprops=dict(arrowstyle="-|>", lw=0.75, color=EDGE, linestyle=(0, (3, 2)), shrinkA=0, shrinkB=1))
        continue
    if (a, b) == ("dispatch", "verify"):   # 시각 안전 워커와 편안함 워커 사이로 지나가게
        ax.annotate("", xy=(5.0, POS["verify"][1] + H/2), xytext=(5.0, POS["dispatch"][1] - H/2),
                    arrowprops=dict(arrowstyle="-|>", lw=0.75, color=EDGE, linestyle=(0, (3, 2)), shrinkA=0, shrinkB=1))
        continue
    if (a, b) == ("verify", "dispatch"):
        p1 = (POS["verify"][0] + W/2, POS["verify"][1]); p2 = (POS["dispatch"][0] + W/2, POS["dispatch"][1] - 0.1); rad = 1.6
    ax.annotate("", xy=p2, xytext=p1, arrowprops=dict(arrowstyle="-|>", lw=0.75, color=EDGE,
                linestyle=(0, (3, 2)) if kind == "-.->" else "-", shrinkA=0, shrinkB=1, connectionstyle=f"arc3,rad={rad}"))
for n, (x, y) in POS.items():
    term = n.startswith("__")
    w_ = wof(n)
    ax.add_patch(FancyBboxPatch((x - w_/2, y - H/2), w_, H, boxstyle=f"round,pad=0.02,rounding_size={0.3 if term else 0.08}",
                 fc=WHO.get(n, NEUTRAL), ec="#c2410c" if n in MOCK else "#8a96a3", lw=1.3 if n in MOCK else 0.8,
                 ls=(0, (3, 1.5)) if n in MOCK else "-"))
    if n in SUB:
        ax.text(x, y + 0.11, LABEL.get(n, n), ha="center", va="center", fontsize=6.8, color=INK, weight="bold")
        ax.text(x, y - 0.16, SUB[n] + (" · 모사" if n in MOCK else ""), ha="center", va="center", fontsize=5.6, color=MUTED)
    else:
        ax.text(x, y, LABEL.get(n, n), ha="center", va="center", fontsize=6.6, color=INK, weight="normal" if term else "bold")
handles = [Patch(fc=MODEL, ec="#8a96a3", label="모델이 판단·작성"), Patch(fc=CODE, ec="#8a96a3", label="코드가 결정"),
           Patch(fc=HUMAN, ec="#8a96a3", label="사람(담당자)"),
           Patch(fc="white", ec="#c2410c", ls=(0, (3, 1.5)), lw=1.3, label="모사 (실제 발송·통보 없음)")]
leg = ax.legend(handles=handles, loc="lower center", bbox_to_anchor=(0.5, -0.02), ncol=2, fontsize=6, frameon=False)
ax.plot([0.2, 0.8], [2.45, 2.45], color=EDGE, lw=0.75); ax.text(0.9, 2.45, "고정 엣지", fontsize=6, va="center")
ax.plot([2.4, 3.0], [2.45, 2.45], color=EDGE, lw=0.75, ls=(0, (3, 2))); ax.text(3.1, 2.45, "조건부 엣지 (코드가 다음 노드 결정)", fontsize=6, va="center")
fig.savefig(OUT / "fig_graph.png", bbox_inches="tight", pad_inches=0.03); print("graph", len(edges))
