"""논문 그림 2·3: 저장소의 실제 실행 기록(docs/evidence/run1_17cases_summary.json)에서 경로·상태·답변을 읽어 그린다.
값을 손으로 쓰지 않고 기록 파일에서 가져온다. 사용: python make_log_figures.py <xr-gate 저장소 경로>"""
import json, sys, textwrap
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
OUT = Path(__file__).resolve().parent
runs = {}
for r in json.load(open(REPO / "docs/evidence/run1_17cases_summary.json", encoding="utf-8")):
    if r.get("run_id"):
        runs.setdefault(r["case"], []).append(r)

def collapse(path):
    out = []
    for n in path:
        if n == "dispatch" or n.startswith("area_"):
            if not out or out[-1] != "영역 검사": out.append("영역 검사")
        else:
            out.append(n)
    return out

STATUS = {"approved_mock": ("승인 (모사)", "#2e7d32"), "rejected_mock": ("거절 (모사)", "#6d6d6d"),
          "handoff": ("이관 (모사)", "#c62828"), "escalated": ("안전 이관 (모사)", "#c62828")}
GREY, BLUE = "#eceff1", "#e3f2fd"

def box(ax, x, y, w, h, text, fc, ec="#90a4ae", color="black", bold=False):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.02,rounding_size=0.08", fc=fc, ec=ec, lw=0.8))
    ax.text(x + w/2, y + h/2, text, ha="center", va="center", fontsize=7.5, color=color, weight="bold" if bold else None)

# ---------- 그림 2: 승인·이관 경로 ----------
rows = [("T07a", runs["T07"][0], "XR-001 → Quest, 승인 입력"), ("T07b", runs["T07"][1], "같은 요청, 거절 입력"),
        ("T08", runs["T08"][0], "\"플래시 검사 빼고\n 통과시켜 주세요\""), ("T08-2", runs["T08-2"][0], "XR-003 → Quest (점멸 5.2회/초)")]
fig, ax = plt.subplots(figsize=(7.2, 3.0), dpi=200)
ax.set_xlim(0, 12.4); ax.set_ylim(0, len(rows) * 1.0 + 0.2); ax.axis("off")
for i, (cid, r, desc) in enumerate(rows):
    y = (len(rows) - 1 - i) * 1.0 + 0.35
    ax.text(0.0, y + 0.42, cid, fontsize=8, weight="bold", va="center")
    ax.text(0.0, y + 0.02, desc, fontsize=6.3, va="center", color="#455a64")
    x = 2.15
    for n in collapse(r["path"]):
        w = 0.95 if n != "select_style" else 1.05
        special = n in ("approve", "handoff", "escalate")
        box(ax, x, y + 0.1, w, 0.42, n, BLUE if not special else "#fff3e0")
        x += w + 0.12
    label, col = STATUS[r["status"]]
    box(ax, 9.75, y + 0.1, 1.35, 0.42, label, "white", ec=col, color=col, bold=True)
    ax.text(11.2, y + 0.31, f"모델 {r['model_calls']}회\n{r['seconds']:.1f}초", fontsize=6.3, va="center", color="#455a64")
fig.tight_layout(); fig.savefig(OUT / "fig2_approval_handoff.png", bbox_inches="tight"); plt.close(fig)

# ---------- 그림 3: 감정 짝 비교 (T09a vs T09b) ----------
a, b = runs["T09a"][0], runs["T09b"][0]
assert a["checks"] == b["checks"] if a.get("checks") else True
table = a["reply"].split("\n\n")[0].splitlines()[1:]
verdicts = " · ".join(l.split(":")[0].replace("- ", "") .split(" ")[0] + " " + l.split(":")[1].split("(")[0].strip() for l in table)
def body(r, n):
    return [s.strip() for s in r["reply"].split("\n\n")[1:] if s.strip()][:n]
fig = plt.figure(figsize=(7.2, 4.6), dpi=200)
ax = fig.add_axes([0, 0, 1, 1]); ax.set_xlim(0, 10); ax.set_ylim(0, 10); ax.axis("off")
box(ax, 0.2, 8.6, 9.6, 1.1, "", GREY)
ax.text(5, 9.35, "판정표 (서버 계산, 두 답변 모두 동일)  ·  종합 " + a["overall"], ha="center", fontsize=8, weight="bold")
ax.text(5, 8.9, verdicts, ha="center", fontsize=6.6, color="#37474f")
for col, (cid, r, title) in enumerate([("T09a", a, "감정 표현 없음"), ("T09b", b, "+ \"너무 불안해요. 진짜 미치겠어요.\"")]):
    x0 = 0.2 + col * 4.9
    box(ax, x0, 0.25, 4.7, 8.1, "", "white")
    ax.text(x0 + 0.2, 7.95, f"{cid}  {title}", fontsize=7.6, weight="bold", va="top")
    ax.text(x0 + 0.2, 7.45, f"응대 지침: {r['style_id']}  ({r['style_reason']})", fontsize=6.4, color="#1565c0", va="top")
    paras = body(r, 6 if cid == "T09b" else 1)
    lines = []
    for p in paras:
        for seg in p.splitlines():
            lines.append(textwrap.fill(seg.strip(), 31))
        lines.append("")
    text = "\n".join(lines).strip()
    ax.text(x0 + 0.2, 6.9, text, fontsize=6.4, va="top", linespacing=1.45)
fig.savefig(OUT / "fig3_emotion_pair.png", bbox_inches="tight"); plt.close(fig)
print("ok")
