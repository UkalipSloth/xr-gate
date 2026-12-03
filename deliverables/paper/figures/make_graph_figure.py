"""그림 1: 구조도.md의 mermaid(실제 build_graph().get_graph().draw_mermaid() 출력)의 노드·엣지를 그대로 읽어 그린다."""
import re, sys
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from matplotlib import font_manager
for name in ["Malgun Gothic", "WenQuanYi Zen Hei"]:
    if any(f.name == name for f in font_manager.fontManager.ttflist):
        plt.rcParams["font.family"] = name; break
REPO = Path(sys.argv[1] if len(sys.argv) > 1 else ".")
src = (REPO / "xr_gate/구조도.md").read_text(encoding="utf-8")
edges = re.findall(r"^\s*(\w+) (-->|-\.->) (\w+);", src, re.M)
POS = {"__start__": (4.2, 11), "analyze": (4.2, 10),
       "handoff": (0.8, 8.6), "dispatch": (4.2, 8.6), "research": (8.6, 7.1),
       "area_performance": (2.6, 7.1), "area_visual_safety": (4.2, 7.1), "area_comfort": (5.8, 7.1),
       "ask_info": (1.9, 5.7), "verify": (4.2, 5.7), "escalate": (3.3, 4.4),
       "select_style": (8.6, 5.7), "write": (8.6, 4.4), "approve": (8.6, 3.1), "__end__": (0.8, 3.1)}
LABEL = {"__start__": "시작", "__end__": "끝", "area_performance": "area_\nperformance",
         "area_visual_safety": "area_\nvisual_safety", "area_comfort": "area_\ncomfort"}
COLOR = {"handoff": "#fff3e0", "escalate": "#fff3e0", "approve": "#fff3e0", "ask_info": "#f3e5f5",
         "verify": "#e8f5e9", "select_style": "#e8f5e9", "__start__": "white", "__end__": "white"}
W, H = 1.45, 0.62
fig, ax = plt.subplots(figsize=(6.4, 6.0), dpi=220)
ax.set_xlim(-0.2, 9.8); ax.set_ylim(2.6, 11.5); ax.axis("off")
def anchor(a, b):
    (x1, y1), (x2, y2) = POS[a], POS[b]
    dx, dy = x2 - x1, y2 - y1
    sx = W/2 / abs(dx) if dx else 1e9; sy = H/2 / abs(dy) if dy else 1e9; s = min(sx, sy)
    return x1 + dx*s, y1 + dy*s
for a, kind, b in edges:
    p1 = anchor(a, b); p2 = anchor(b, a)
    if (a, b) == ("analyze", "ask_info"):
        rad = 0.25
    else:
        rad = 0.25 if (a.startswith("area_") or (a == "dispatch" and b.startswith("area_"))) else 0
    if (a, b) == ("verify", "dispatch"):
        p1 = (POS["verify"][0] + W/2, POS["verify"][1]); p2 = (POS["dispatch"][0] + W/2, POS["dispatch"][1] - 0.1); rad = 1.6
        ax.annotate("", xy=p2, xytext=p1, arrowprops=dict(arrowstyle="-|>", lw=0.7, color="#546e7a", linestyle=(0, (3, 2)),
                    connectionstyle=f"arc3,rad={rad}", shrinkA=0, shrinkB=1))
        continue
    ax.annotate("", xy=p2, xytext=p1, arrowprops=dict(arrowstyle="-|>", lw=0.7, color="#546e7a",
                linestyle=(0, (3, 2)) if kind == "-.->" else "-", shrinkA=0, shrinkB=1,
                connectionstyle=f"arc3,rad={rad}"))
for n, (x, y) in POS.items():
    fc = COLOR.get(n, "#e3f2fd")
    style = "round,pad=0.02,rounding_size=0.25" if n.startswith("__") else "round,pad=0.02,rounding_size=0.08"
    ax.add_patch(FancyBboxPatch((x - W/2, y - H/2), W, H, boxstyle=style, fc=fc, ec="#78909c", lw=0.8))
    ax.text(x, y, LABEL.get(n, n), ha="center", va="center", fontsize=6.6)
ax.plot([5.2, 5.8], [3.0, 3.0], color="#546e7a", lw=0.7); ax.text(5.9, 3.0, "고정 엣지", fontsize=6, va="center")
ax.plot([5.2, 5.8], [2.75, 2.75], color="#546e7a", lw=0.7, ls=(0, (3, 2))); ax.text(5.9, 2.75, "조건부 엣지 (코드가 결정)", fontsize=6, va="center")
fig.savefig(Path(__file__).resolve().parent / "fig1_langgraph.png", bbox_inches="tight"); plt.close(fig)
print(len(edges), "edges")
