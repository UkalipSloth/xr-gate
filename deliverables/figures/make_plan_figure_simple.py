"""계획서 2-1용 단순화 그림 (인쇄 폭 약 16cm에서 글자 7.5pt 이상).

실행: python make_plan_figure_simple.py → fig_plan_simple.png
그림은 실제 인쇄 크기(7.0 x 4.4 inch, 16cm 인쇄 시 0.9배)로 그리므로 fontsize가 곧 인쇄 pt다.
상세판(fig_plan_system.png)은 논문 Ⅱ장용으로 보관.
"""
from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib import font_manager, rcParams
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

FONT = "C:/Windows/Fonts/malgun.ttf"
font_manager.fontManager.addfont(FONT)
MALGUN = font_manager.FontProperties(fname=FONT).get_name()
rcParams["font.family"] = MALGUN
MONO = ["Consolas", MALGUN]

BLUE, RED, RED_BG = "#1f6fd1", "#d62828", "#fde7ea"
GREEN, GREEN_BG, ORANGE, ORANGE_BG = "#1f9d55", "#eaf7ee", "#d97706", "#fff4e0"
GRAY, DARK = "#6b7280", "#2f3a48"

W, H = 70, 44
fig, ax = plt.subplots(figsize=(7.0, 4.4), dpi=300)
ax.set_xlim(0, W)
ax.set_ylim(0, H)
ax.axis("off")


def box(x, y, w, h, title, sub="", edge=BLUE, face="white", t=8.5, s=7.2, mono=True, lw=1.4):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.12,rounding_size=0.5",
                                ec=edge, fc=face, lw=lw, zorder=3))
    fam = MONO if mono else MALGUN
    if sub:
        ax.text(x, y + h * 0.2, title, ha="center", va="center", fontsize=t, fontweight="bold", family=fam, zorder=4)
        ax.text(x, y - h * 0.22, sub, ha="center", va="center", fontsize=s, color="#222", zorder=4, linespacing=1.1)
    else:
        ax.text(x, y, title, ha="center", va="center", fontsize=t, fontweight="bold", family=fam, zorder=4)


def term(x, y, label, w=5.2):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - 1.3), w, 2.6, boxstyle="round,pad=0.1,rounding_size=0.5", ec=DARK, fc=DARK, zorder=3))
    ax.text(x, y, label, ha="center", va="center", fontsize=7.5, color="white", fontweight="bold", zorder=4)


def arrow(p, q, color="#4b5563", ls="-", rad=0.0, lw=1.1):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle="-|>", mutation_scale=8, color=color, lw=lw, linestyle=ls,
                                 connectionstyle=f"arc3,rad={rad}", zorder=2))


def label(x, y, text, color="#4b5563", size=7.0, bold=False):
    ax.text(x, y, text, fontsize=size, color=color, ha="center", va="center", zorder=6,
            fontweight="bold" if bold else "normal", bbox=dict(fc="white", ec="none", pad=0.4, alpha=0.95))


# 바깥 프레임
ax.add_patch(FancyBboxPatch((0.3, 6.6), W - 0.6, H - 7.0, boxstyle="round,pad=0.1,rounding_size=1", ec=BLUE, fc="#f7fbff", lw=1.5, zorder=0))
ax.text(1.2, H - 1.3, "LangGraph StateGraph — 갈림길과 순서는 코드(조건부 엣지)가 정함", fontsize=7.5, color=BLUE, va="center", fontweight="bold")

# 위: 종료 갈래
YT = 36.5
box(20, YT, 18, 4.0, "handoff", "검사 우회·분쟁 → 담당자 이관", edge=RED, face=RED_BG, t=8, s=6.8)
box(40, YT, 17, 4.0, "ask_info", "빌드 ID·자료 요청 → 종료", edge=GRAY, face="#f3f4f6", t=8, s=6.8)
box(60, YT, 17, 4.0, "escalate", "CRITICAL → 담당자 이관", edge=RED, face=RED_BG, t=8, s=6.8)

# 가운데: 분석 → 검사 갈래 → 판정 확인
YM = 25
term(4, YM, "START", w=6.2)
box(15.5, YM, 13, 6.0, "analyze", "감정·각성·통제감\n의도·빌드·플랫폼")
box(29, YM, 9, 4.4, "dispatch", "영역 선택")
ax.add_patch(FancyBboxPatch((35, 17.6), 17.4, 13.6, boxstyle="round,pad=0.12,rounding_size=0.6", ec=ORANGE, fc=ORANGE_BG, lw=1.4, zorder=1))
ax.text(43.7, 30.0, "검사 갈래 (시스템 워커·MCP)", fontsize=7.0, color=ORANGE, ha="center", fontweight="bold", zorder=4)
for i, t in enumerate(["① 성능·안정성", "② 시각 안전(점멸)", "③ 편안함(멀미)"]):
    box(43.7, 27.3 - i * 2.75, 15.4, 2.3, t, edge=ORANGE, t=7.2, mono=False, lw=1.1)
ax.text(43.7, 19.0, "판정은 서버 코드가 계산", fontsize=6.5, color="#7c4a03", ha="center", zorder=4)
box(60, YM, 13, 6.0, "verify", "MCP 판정표 대조\n누락 영역 재검사")

arrow((7.1, YM), (8.8, YM))
arrow((22.2, YM), (24.3, YM), color=BLUE)
label(23.2, YM - 2.2, "검사", BLUE, 6.5)
arrow((33.7, YM), (36.0, YM))
arrow((52.6, YM), (53.3, YM), color=BLUE)
arrow((14, 28.2), (17.5, 34.3), color=RED)
label(12.6, 31.6, "이관 신호", RED, 6.5)
arrow((18.5, 28.2), (34.5, 34.4), rad=-0.12, color=GRAY)
label(27.5, 32.9, "정보 부족", GRAY, 6.5)
arrow((57.5, 28.2), (45.5, 34.4), rad=0.12, color=GRAY)
label(52.0, 32.9, "자료 없음", GRAY, 6.5)
arrow((63.5, 28.2), (63.5, 34.3), color=RED)
label(67.0, 31.4, "CRITICAL", RED, 6.4, True)

# 아래: 조사 → 응대 선택 → 작성 → 승인
YB = 11.2
ax.add_patch(FancyBboxPatch((1.2, 7.4), 29.0, 8.6, boxstyle="round,pad=0.12,rounding_size=0.6", ec=GREEN, fc=GREEN_BG, lw=1.4, zorder=1))
ax.text(15.7, 14.9, "research (감독 → 필요한 워커 호출)", fontsize=6.9, color=GREEN, ha="center", fontweight="bold", zorder=4)
box(5.2, 10.6, 6.8, 4.0, "감독", "워커 선택", edge=GREEN, t=7.6, s=6.4, mono=False, lw=1.1)
box(15.0, 10.6, 10.0, 4.0, "문서 워커", "RAG·조항 검색", edge=GREEN, t=7.6, s=6.4, mono=False, lw=1.1)
box(25.2, 10.6, 9.4, 4.0, "시스템 워커", "MCP·이력·마감", edge=GREEN, t=7.6, s=6.4, mono=False, lw=1.1)

box(38.0, YB, 12.6, 6.0, "select_style", "감정 + 실제 마감·\n제출 이력 → 응대 지침", edge=RED, face=RED_BG, t=7.6, s=6.4)
box(50.0, YB, 10.4, 6.0, "write", "판정표 + 근거\n+ 응대 지침", t=7.8, s=6.5)
box(61.0, YB, 9.0, 6.0, "approve", "담당자 승인\ninterrupt()", edge=RED, face=RED_BG, t=7.8, s=6.5)
term(67.6, YB, "END", w=3.8)

ax.plot([60, 60, 31.0], [21.8, 17.2, 17.2], color=BLUE, lw=1.1, zorder=2)
arrow((31.0, 17.2), (28.6, 16.1), color=BLUE)
label(56.5, 17.2, "일반 판정(PASS·WARN·FAIL)", BLUE, 6.4)
arrow((12.0, 21.8), (12.0, 16.3), color=BLUE)
label(6.8, 19.4, "문서만·시스템만", BLUE, 6.4)
arrow((30.4, YB), (31.6, YB))
arrow((44.4, YB), (44.7, YB))
arrow((55.4, YB), (56.3, YB))
arrow((65.7, YB), (65.6, YB))

# 외부 저장소·서버
box(15.0, 2.8, 28.0, 3.8, "벡터 저장소 · rag_tools.py", "출시 기준 문서 (Quest · Android XR · WCAG 조항)", edge=GRAY, t=7.4, s=6.4)
box(51.0, 2.8, 36.0, 3.8, "mcp_server.py (별도 MCP 서버, stdio)", "가상 빌드 DB · 영역 검사 · 제출 이력·마감 · 판정표", edge=RED, face=RED_BG, t=7.4, s=6.4)
arrow((15.0, 8.5), (15.0, 4.8), ls="--", color=GRAY)
arrow((25.2, 8.5), (34.0, 4.8), ls="--", color=RED)
label(31.0, 6.6, "MCPAdapter", RED, 6.2)

out = Path(__file__).with_name("fig_plan_simple.png")
fig.savefig(out, bbox_inches="tight", facecolor="white", pad_inches=0.03)
print("saved", out)
