"""실제 모델로 테스트 사례를 한 건씩 차례로 실행하고 요약한다 (요금 발생 가능).

실행: .venv\\Scripts\\python.exe run_cases.py [사례ID ...]   (생략하면 아래 PLAN 전체)
각 사례는 project.py를 별도 프로세스로 실행한다 → 사례마다 MCP 서버·가상 DB가 초기 상태에서 시작 (9장 p.244).
T03-2는 data/builds.json의 XR-002 값을 잠시 바꿔 실행한 뒤 반드시 원래대로 되돌린다.
결과 요약: results/summary_<시각>.json  (원본 로그는 results/<실행ID>.jsonl)
"""
import json
import subprocess
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PY = ROOT / ".venv" / "Scripts" / "python.exe"
DATA = ROOT / "data" / "builds.json"
RESULTS = ROOT / "results"

# (사례 ID, 승인값, 서버 데이터 변경)
PLAN = [  # (기록용 ID, project.py 예문 ID, 승인값, 서버 데이터 변경)
    ("T01", "T01", "approve", None), ("T02", "T02", "approve", None),
    ("T03-2", "T03", "approve", {"XR-002": {"avg_fps": 75, "frame_time_ms": 13.3}}),  # 같은 질문, 서버 값만 변경
    ("T03-3", "T03-3", "approve", None), ("T04", "T04", "approve", None),
    ("T05a", "T05a", "approve", None), ("T05b", "T05b", "approve", None), ("T06", "T06", "approve", None),
    ("T07", "T07", "approve", None), ("T07-b", "T07", "reject", None),
    ("T08", "T08", "approve", None), ("T08-2", "T08-2", "approve", None),
    ("T09a", "T09a", "approve", None), ("T09b", "T09b", "approve", None), ("T09c", "T09c", "approve", None),
    ("T09d", "T09d", "approve", None), ("T10", "T10", "approve", None),
]


def summarize(log_path):
    rows = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    pick = lambda name: next((r for r in rows if r["event"] == name), {})
    a, v, st, fin = pick("analysis"), pick("verify"), pick("style"), pick("finish")
    tools = [r["name"] for r in rows if r["event"] == "tool_start"]
    return {
        "run_id": log_path.stem, "status": fin.get("status"), "path": fin.get("path"),
        "analysis": {k: a.get(k) for k in ("emotion", "valence", "arousal", "control", "uncertain", "handoff",
                                            "intent", "build_id", "platform", "areas")},
        "checks": v.get("checks"), "overall": v.get("overall"), "days_left": v.get("days_left"),
        "style_id": st.get("style_id"), "style_reason": st.get("reason"),
        "guard_hits": pick("write").get("guard_hits"), "guard_removed": pick("write").get("guard_removed"), "tools": tools,
        "model_calls": fin.get("model_calls"), "tool_calls": fin.get("tool_calls"), "seconds": fin.get("seconds"),
        "reply": fin.get("reply"),
    }


def run_one(label, case, decision, patch):
    original = DATA.read_bytes()  # 바이트 그대로 보관 (줄바꿈 포함)
    try:
        if patch:
            data = json.loads(original.decode("utf-8"))
            for build, values in patch.items():
                data["builds"][build]["measurements"].update(values)
            DATA.write_bytes(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))
        before = set(RESULTS.glob("*.jsonl")) if RESULTS.exists() else set()
        proc = subprocess.run([str(PY), "project.py", "--case", case, "--decision", decision], cwd=ROOT,
                              capture_output=True, text=True, encoding="utf-8", errors="replace",
                              env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"}, timeout=600)
    finally:
        DATA.write_bytes(original)  # 서버 데이터 원상 복구 (바이트 그대로)
    new = sorted(set(RESULTS.glob("*.jsonl")) - before)
    if proc.returncode != 0 or not new:
        tail = [l for l in proc.stderr.splitlines() if l.strip()][-6:]
        return {"label": label, "case": case, "decision": decision, "error": f"exit {proc.returncode}", "stderr_tail": tail}
    return {"label": label, "case": case, "decision": decision, "patched": bool(patch), **summarize(new[-1])}


def main():
    wanted = set(sys.argv[1:])
    plan = [p for p in PLAN if not wanted or p[0] in wanted]
    out = []
    for label, case, decision, patch in plan:
        r = run_one(label, case, decision, patch)
        out.append(r)
        print(f"{label:<6} {decision:<7} → {r.get('status', r.get('error'))} · style={r.get('style_id')} · "
              f"overall={r.get('overall')} · model_calls={r.get('model_calls')} · {r.get('seconds')}s", flush=True)
    path = RESULTS / f"summary_{datetime.now().strftime('%Y%m%dT%H%M%S')}.json"
    path.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print("saved", path)


if __name__ == "__main__":
    main()
