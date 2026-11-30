"""계획서 2-1 그림: XR-Gate 시스템 구성 + LangGraph 흐름 (설계 v0.4 기준 초안).

실행: python make_plan_figure.py  →  같은 폴더에 fig_plan_system.png 생성
구현이 끝나면 graph.get_graph().draw_mermaid() 결과와 대조해 다시 그린다.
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

BLUE = "#1f6fd1"
RED, RED_BG = "#d62828", "#fde7ea"
GREEN, GREEN_BG = "#1f9d55", "#eaf7ee"
GRAY, DARK = "#6b7280", "#2f3a48"
ORANGE, ORANGE_BG = "#d97706", "#fff4e0"

fig, ax = plt.subplots(figsize=(16, 10), dpi=200)
ax.set_xlim(0, 160)
ax.set_ylim(-22, 100)
ax.axis("off")


def box(x, y, w, h, title, sub="", edge=BLUE, face="white", tsize=12, ssize=9, mono=True):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - h / 2), w, h, boxstyle="round,pad=0.3,rounding_size=1.2",
                                ec=edge, fc=face, lw=2.2, zorder=3))
    fam = MONO if mono else MALGUN
    if sub:
        ax.text(x, y + h * 0.2, title, ha="center", va="center", fontsize=tsize, fontweight="bold", zorder=4, family=fam)
        ax.text(x, y - h * 0.18, sub, ha="center", va="center", fontsize=ssize, color="#333", zorder=4)
    else:
        ax.text(x, y, title, ha="center", va="center", fontsize=tsize, fontweight="bold", zorder=4, family=fam)


def term(x, y, label="END", w=9):
    ax.add_patch(FancyBboxPatch((x - w / 2, y - 3), w, 6, boxstyle="round,pad=0.2,rounding_size=1", ec=DARK, fc=DARK, zorder=3))
    ax.text(x, y, label, ha="center", va="center", fontsize=10.5, color="white", fontweight="bold", zorder=4)


def arrow(p, q, color="#4b5563", lw=1.8, ls="-", rad=0.0, style="-|>", conn=None):
    cs = conn or f"arc3,rad={rad}"
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=14, color=color, lw=lw, linestyle=ls,
                                 connectionstyle=cs, zorder=2))


def label(x, y, text, color="#4b5563", size=8.8, bold=False):
    ax.text(x, y, text, fontsize=size, color=color, ha="center", va="center", zorder=6,
            fontweight="bold" if bold else "normal", bbox=dict(fc="white", ec="none", pad=0.5, alpha=0.95))


# ---------------- 바깥 프레임 ----------------
ax.add_patch(FancyBboxPatch((1, 7), 158, 91, boxstyle="round,pad=0.3,rounding_size=2", ec=BLUE, fc="#f7fbff", lw=2.5, zorder=0))
ax.text(3, 96, "build_graph = StateGraph(State) · checkpointer = InMemorySaver()   — 바깥 업무 흐름과 갈림길은 코드(조건부 엣지)가 정함",
        fontsize=10.5, color=BLUE, family=MONO, va="center")

# ---------------- 1행: 분석 → 갈래 → 판정 확인 ----------------
Y1 = 59
term(6.5, Y1, "START", w=10)
box(23, Y1, 20, 13, "analyze", "감정·각성·통제 추정\n의도·빌드·플랫폼·영역")
box(45, Y1, 14, 10, "dispatch", "다음 검사 영역")

ax.add_patch(FancyBboxPatch((57, 40), 36, 38, boxstyle="round,pad=0.3,rounding_size=1.5", ec=ORANGE, fc=ORANGE_BG, lw=2, zorder=1))
ax.text(75, 75.3, "검사 갈래 = 시스템 워커(MCP) · 영역별 도구 1개", fontsize=9.3, color=ORANGE, ha="center", fontweight="bold")
box(75, 67, 31, 8, "area_perf", "① 성능·안정성 (프레임 · 크래시)", edge=ORANGE, tsize=10.5, ssize=8.5)
box(75, 57.5, 31, 8, "area_visual", "② 시각 안전 (플래시 빈도 · 경고)", edge=ORANGE, tsize=10.5, ssize=8.5)
box(75, 48, 31, 8, "area_comfort", "③ 편안함 (카메라 회전 · 이동 방식)", edge=ORANGE, tsize=10.5, ssize=8.5)
ax.text(75, 42, "판정: PASS · WARN · FAIL · CRITICAL · NEED_EVIDENCE", fontsize=7.8, color="#7c4a03", ha="center")

box(110, Y1, 17, 13, "verify", "서버 판정표 대조\n누락 영역 재검사")

arrow((11.7, Y1), (12.8, Y1))
arrow((33.3, Y1), (37.8, Y1), color=BLUE)
label(35.5, Y1 + 3, "build_check", BLUE, 8)
for yy in (67, 57.5, 48):
    arrow((52.2, Y1), (59.3, yy))
arrow((59, 41), (45, 53.8), rad=-0.35, ls="--", color=ORANGE, lw=1.4)
label(49, 44, "영역마다 복귀(반복)", ORANGE, 8)
arrow((93.3, 57.5), (101.3, Y1), color=BLUE)
label(97.3, 62.3, "완료", BLUE, 8)
arrow((106, 65.6), (46, 64.2), rad=0.5, ls="--", lw=1.3)
label(38.5, 71, "누락 영역\n1회 재검사", "#4b5563", 8)

# ---------------- 위: 이관·정보 요청 ----------------
YT = 90
box(37, YT, 19, 7.5, "handoff", "요청 단계 이관(사람)", edge=RED, face=RED_BG, tsize=10.5, ssize=8.3)
term(53, YT)
box(83, YT, 19, 7.5, "ask_info", "빌드 ID·자료 요청", edge=GRAY, face="#f3f4f6", tsize=10.5, ssize=8.3)
term(99, YT)
box(128, YT, 22, 7.5, "escalate", "CRITICAL → 출시 책임자 이관", edge=RED, face=RED_BG, tsize=10.5, ssize=8.3)
term(149, YT)
arrow((46.7, YT), (48.4, YT), color=RED)
arrow((92.7, YT), (94.4, YT), color=GRAY)
arrow((139.3, YT), (144.4, YT), color=RED)

arrow((20, 65.8), (31, 86.1), color=RED)
label(22.5, 77, "이관 신호", RED, 8.5)
arrow((27, 65.8), (75, 86.1), rad=-0.12, color=GRAY)
label(56, 82.5, "정보 부족", GRAY, 8.5)
arrow((108, 65.8), (88, 86.1), color=GRAY)
label(100.5, 76, "NEED_EVIDENCE", GRAY, 8)
arrow((114, 65.8), (124, 86.1), color=RED)
label(121.5, 76, "CRITICAL", RED, 8.5, True)

# ---------------- 2행: 조사 → 응대 선택 → 작성 → 승인 (오른쪽 → 왼쪽) ----------------
Y2 = 21
ax.add_patch(FancyBboxPatch((103, 9), 54, 24, boxstyle="round,pad=0.3,rounding_size=1.5", ec=GREEN, fc=GREEN_BG, lw=2.2, zorder=1))
ax.text(130, 30.5, "research = 오케스트레이터-워커", fontsize=9.5, color=GREEN, ha="center", fontweight="bold")
box(111, 19, 11, 9, "감독", "워커 선택", edge=GREEN, tsize=11, ssize=8.5, mono=False)
box(128, 19, 16, 9, "문서 워커", "RAG · 조항 검색", edge=GREEN, tsize=11, ssize=8.5, mono=False)
box(147, 19, 15, 9, "시스템 워커", "MCP · 이력·마감", edge=GREEN, tsize=11, ssize=8.5, mono=False)
arrow((116.8, 19), (119.7, 19), style="<|-|>", color=GREEN)
arrow((114, 14.2), (141, 14.2), style="<|-|>", color=GREEN, rad=0.22)

arrow((110, 52.2), (110, 33.5), color=BLUE)
label(118.5, 43, "일반 판정\n(PASS·WARN·FAIL)", BLUE, 8)
ax.plot([23, 23, 100.5], [52.2, 35.5, 35.5], color=BLUE, lw=1.8, zorder=2)
arrow((100.5, 35.5), (104.5, 31.5), color=BLUE)
label(23, 43, "문서만 · 시스템만", BLUE, 8.5)

box(88, Y2, 17, 12, "select_style", "감정 축 + 마감 임박도\n+ 제출 횟수 → 응대 지침", edge=RED, face=RED_BG, tsize=10, ssize=8)
box(66, Y2, 19, 12, "write", "판정표 + 근거 + 응대 지침\n응답 후 규칙 가드레일", tsize=11, ssize=8)
box(44, Y2, 15, 12, "approve", "안내문 승인\ninterrupt()", edge=RED, face=RED_BG, tsize=11, ssize=8.5)
term(20, Y2)
arrow((102.7, Y2), (96.8, Y2))
arrow((79.2, Y2), (75.8, Y2))
arrow((56.2, Y2), (51.8, Y2))
arrow((36.2, Y2), (24.6, Y2))
label(30.5, Y2 + 3.3, "approve / reject\n(모사)", "#4b5563", 7.8)

# ---------------- 외부: MCP 서버 · 벡터 저장소 ----------------
YB = -2
box(66, YB, 66, 8, "mcp_server.py — 별도 MCP 서버 (stdio · 가상 빌드 DB)",
    "check_performance · check_visual_safety · check_comfort · get_submission_info · get_check_report",
    edge=RED, face=RED_BG, tsize=9.8, ssize=7.8)
box(136, YB, 34, 8, "벡터 저장소 ← rag_tools.py", "xr_release_guide.txt (Quest·Android XR·WCAG 조항)", edge=GRAY, tsize=9.8, ssize=7.8)
arrow((128, 14.2), (130, 2.4), ls="--", color=GRAY)
arrow((147, 14.2), (99.6, -1), ls="--", color=RED, rad=-0.08)
label(122, 5.5, "MCPAdapter", RED, 7.8)
arrow((77.5, 40), (77.5, 2.4), ls="--", color=RED)
label(77.5, 31.5, "검사 도구 호출", RED, 7.8)
arrow((100.5, 52.2), (97.5, 2.4), ls="--", color=RED)
label(96.5, 30.3, "get_check_report\n(코드 직접)", RED, 7.6)

# ---------------- State ----------------
ax.text(2.5, -15.5, "State\n(공책)", fontsize=10, fontweight="bold", va="center")
fields = [("message", False), ("emotion·valence\narousal·control", True), ("intent·build_id\nplatform·areas", False),
          ("checks", False), ("days_left\nsubmission_count", True), ("style", True), ("facts", False), ("reply", False), ("status", False)]
x0 = 11
for name, hot in fields:
    w = 17 if "\n" in name else 10.5
    ax.add_patch(FancyBboxPatch((x0, -19.3), w, 7.5, boxstyle="round,pad=0.2,rounding_size=0.8",
                                ec=RED if hot else "#c7cfe0", fc=RED_BG if hot else "#e6e9f2", lw=2 if hot else 1, zorder=3))
    ax.text(x0 + w / 2, -15.55, name, ha="center", va="center", fontsize=7.6, family=MONO, zorder=4)
    x0 += w + 1.1
ax.text(x0 + 0.3, -15.5, "빨강 = 감성 응대에 쓰는 칸\n(analyze·verify가 채우고\n select_style·write가 읽음)", fontsize=7.6, color=RED, va="center")

out = Path(__file__).with_name("fig_plan_system.png")
fig.savefig(out, bbox_inches="tight", facecolor="white")
print("saved", out)
