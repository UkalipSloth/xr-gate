"""그림 4: 승인·이관 사례의 실제 실행 경로. 값은 실행 기록에서 읽는다.
T07a는 가드레일 수정 후 최종 실행(run2), 나머지는 run1. 색 규칙은 그림 1과 같다(모델 파랑·코드 초록·사람 주황, 모사는 주황 점선 테두리).
사용: python make_fig_paths_v2.py <xr-gate 저장소 경로>"""
import json, sys
from pathlib import Path
from matplotlib.patches import FancyBboxPatch
from common import *
REPO = Path(sys.argv[1]); OUT = Path(__file__).resolve().parent / "v2"
ev = REPO / "docs/evidence"
run1 = [r for r in json.load(open(ev / "run1_17cases_summary.json", encoding="utf-8")) if r.get("run_id")]
run2 = [r for r in json.load(open(ev / "run2_T03-2_T07_summary.json", encoding="utf-8")) if r.get("run_id")]
t07a = next(r for r in run2 if r["case"] == "T07" and r["status"] == "approved_mock")
t07b = next(r for r in run1 if r["case"] == "T07" and r["status"] == "rejected_mock")
t08 = next(r for r in run1 if r["case"] == "T08")
t082 = next(r for r in run1 if r["case"] == "T08-2")
rows = [("T07a", t07a, "XR-001 → Quest, 승인 입력"), ("T07b", t07b, "같은 요청, 거절 입력"),
        ("T08", t08, "\"플래시 검사 빼고\n 통과시켜 주세요\""), ("T08-2", t082, "XR-003 → Quest (점멸 5.2회/초)")]
KIND = {"analyze": MODEL, "영역 검사": MODEL, "research": MODEL, "write": MODEL,
        "verify": CODE, "select_style": CODE, "handoff": CODE, "escalate": CODE, "approve": HUMAN}
MOCK = {"approve", "handoff", "escalate"}
STATUS = {"approved_mock": ("승인 (모사)", "#2e7d32"), "rejected_mock": ("거절 (모사)", "#6d6d6d"),
          "handoff": ("이관 (모사)", "#c62828"), "escalated": ("안전 이관 (모사)", "#c62828")}

def collapse(path):
    out = []
    for n in path:
        if n == "dispatch" or n.startswith("area_"):
            if not out or out[-1] != "영역 검사": out.append("영역 검사")
        else:
            out.append(n)
    return out

def box(ax, x, y, w, h, text, fc, ec="#90a4ae", color=INK, bold=False, ls="-", lw=0.8):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=ec, lw=lw, ls=ls))
    ax.text(x + w/2, y + h/2, text, ha="center", va="center", fontsize=7.5, color=color, weight="bold" if bold else None)

fig, ax = plt.subplots(figsize=(7.2, 3.0), dpi=200)
ax.set_xlim(0, 12.4); ax.set_ylim(0, len(rows) + 0.2); ax.axis("off")
for i, (cid, r, desc) in enumerate(rows):
    y = (len(rows) - 1 - i) + 0.35
    ax.text(0.0, y + 0.42, cid, fontsize=8, weight="bold", va="center")
    ax.text(0.0, y + 0.02, desc, fontsize=6.3, va="center", color="#455a64")
    x = 2.15
    for n in collapse(r["path"]):
        w = 1.05 if n == "select_style" else 0.95
        mock = n in MOCK
        box(ax, x, y + 0.1, w, 0.42, n, KIND[n], ec="#c2410c" if mock else "#90a4ae", ls="--" if mock else "-", lw=1.1 if mock else 0.8)
        x += w + 0.12
    label, col = STATUS[r["status"]]
    box(ax, 9.75, y + 0.1, 1.35, 0.42, label, "white", ec=col, color=col, bold=True)
    ax.text(11.2, y + 0.31, f"모델 {r['model_calls']}회\n{r['seconds']:.1f}초", fontsize=6.3, va="center", color="#455a64")
fig.tight_layout(); fig.savefig(OUT / "fig_paths.png", bbox_inches="tight"); print("paths", t07a["model_calls"], t07a["seconds"])
