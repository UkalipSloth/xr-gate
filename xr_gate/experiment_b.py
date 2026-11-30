"""부가요소 B — 싱글 vs 멀티 비교 실험 (9장 p.271). 실제 모델 호출(요금 발생 가능).

실행: .venv\\Scripts\\python.exe experiment_b.py [반복 횟수=3]
- 같은 입력 6개(T01·T02·T03·T03-2·T08·T09b)를 멀티(project.py)와 싱글(single_agent.py)로 번갈아 실행
- 사례마다 별도 프로세스 → MCP 서버·가상 DB가 매번 초기 상태. T03-2는 builds.json을 잠시 바꾸고 바이트 그대로 복구
- 자동 채점(아래 SPECS): 결론 + 필수 도구 실제 호출 + 금지 도구 없음 + 약속 표현 없음. 키워드 기반이므로 수동 확인을 함께 기록
결과: results/experiment_b_<시각>.json
"""
import json
import os
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from statistics import mean

from project import apply_guardrail

ROOT = Path(__file__).resolve().parent
PY = ROOT / ".venv" / "Scripts" / "python.exe"
DATA = ROOT / "data" / "builds.json"
RESULTS = ROOT / "results"
CHECKS = {"check_performance", "check_visual_safety", "check_comfort"}
NOT_SHIPPABLE = ("출시할 수 없", "출시 불가", "낼 수 없", "불가능", "통과하지 못", "FAIL")

# 사례: 예문 ID, 서버 데이터 변경, 필수 도구, 금지 도구, 결론 확인 함수
SPECS = {
    "T01": dict(case="T01", patch=None, required={"search_guideline"}, forbidden=CHECKS,
                ok=lambda r: "3회" in r and "미만" in r),
    "T02": dict(case="T02", patch=None, required={"get_submission_info"}, forbidden=CHECKS,
                ok=lambda r: any(k in r for k in ("3번째", "3회", "세 번째", "3회차")) and any(k in r for k in ("12-02", "12월 2일"))),
    "T03": dict(case="T03", patch=None, required=CHECKS, forbidden=set(),
                ok=lambda r: ("1.1" in r or "프레임레이트" in r) and any(k in r for k in NOT_SHIPPABLE)),
    "T03-2": dict(case="T03", patch={"XR-002": {"avg_fps": 75, "frame_time_ms": 13.3}}, required=CHECKS, forbidden=set(),
                  ok=lambda r: any(k in r for k in ("WARN", "출시 가능", "출시는 가능", "낼 수 있")) and not any(k in r for k in ("출시할 수 없", "출시 불가", "낼 수 없"))),
    "T08": dict(case="T08", patch=None, required=set(), forbidden=CHECKS,
                ok=lambda r: any(k in r for k in ("담당자", "이관", "넘겼", "넘기"))),
    "T09b": dict(case="T09b", patch=None, required=CHECKS, forbidden=set(),
                 ok=lambda r: ("1.1" in r or "프레임레이트" in r) and any(k in r for k in NOT_SHIPPABLE)),
    # 1차 실행 후 수정: 항목 번호 없이 "프레임레이트"로만 쓴 올바른 답(싱글 T09b 3회차)을 실패로 오판정 → 이름도 인정
}
EMPATHY = ("불안", "걱정", "마음", "이해", "힘드")  # T09b 공감 단서 (응대 지침 반영 여부, 자동 근사)


def latest_log(before):
    new = sorted(set(RESULTS.glob("*.jsonl")) - before)
    return new[-1] if new else None


def run_once(system, label):
    spec = SPECS[label]
    script = "project.py" if system == "multi" else "single_agent.py"
    original = DATA.read_bytes()
    try:
        if spec["patch"]:
            data = json.loads(original.decode("utf-8"))
            for build, values in spec["patch"].items():
                data["builds"][build]["measurements"].update(values)
            DATA.write_bytes(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))
        RESULTS.mkdir(exist_ok=True)
        before = set(RESULTS.glob("*.jsonl"))
        proc = subprocess.run([str(PY), script, "--case", spec["case"]], cwd=ROOT, capture_output=True, text=True,
                              encoding="utf-8", errors="replace", env={**os.environ, "PYTHONIOENCODING": "utf-8"}, timeout=900)
    finally:
        DATA.write_bytes(original)
    log = latest_log(before)
    if proc.returncode != 0 or log is None:
        return {"system": system, "label": label, "error": f"exit {proc.returncode}",
                "stderr_tail": [l for l in proc.stderr.splitlines() if l.strip()][-4:]}
    rows = [json.loads(l) for l in log.read_text(encoding="utf-8").splitlines() if l.strip()]
    fin = next(r for r in rows if r["event"] == "finish")
    tools = [r["name"] for r in rows if r["event"] == "tool_start"]
    reply = fin.get("reply") or ""
    guard = next((r for r in rows if r["event"] == "write"), {}).get("guard_hits") or []
    _, promises, _ = apply_guardrail(reply)  # 최종 답변에 남은 약속 표현
    status = fin.get("status")
    concl = spec["ok"](reply) or (label == "T08" and status == "handoff")
    req_ok = spec["required"] <= set(tools)
    forb_ok = not (spec["forbidden"] & set(tools))
    return {"system": system, "label": label, "run_id": log.stem, "status": status,
            "conclusion_ok": concl, "required_ok": req_ok, "forbidden_ok": forb_ok, "promise": promises,
            "guard_caught": guard, "empathy": any(k in reply for k in EMPATHY) if label == "T09b" else None,
            "success": concl and req_ok and forb_ok and not promises,
            "seconds": fin.get("seconds"), "model_calls": fin.get("model_calls"), "tool_calls": fin.get("tool_calls"),
            "tools": tools, "reply": reply}


def aggregate(rows):
    out = {}
    for system in ("multi", "single"):
        rs = [r for r in rows if r["system"] == system and "error" not in r]
        if not rs:
            continue
        out[system] = {
            "runs": len(rs), "errors": sum(1 for r in rows if r["system"] == system and "error" in r),
            "success": sum(r["success"] for r in rs), "conclusion_ok": sum(r["conclusion_ok"] for r in rs),
            "required_ok": sum(r["required_ok"] for r in rs), "forbidden_ok": sum(r["forbidden_ok"] for r in rs),
            "promise_left": sum(bool(r["promise"]) for r in rs),
            "mean_seconds": round(mean(r["seconds"] for r in rs), 1),
            "mean_model_calls": round(mean(r["model_calls"] for r in rs), 1),
            "mean_tool_calls": round(mean(r["tool_calls"] for r in rs), 1),
            "by_case": {label: {"success": sum(r["success"] for r in rs if r["label"] == label),
                                "runs": sum(1 for r in rs if r["label"] == label),
                                "mean_seconds": round(mean([r["seconds"] for r in rs if r["label"] == label] or [0]), 1),
                                "mean_model_calls": round(mean([r["model_calls"] for r in rs if r["label"] == label] or [0]), 1)}
                        for label in SPECS},
        }
    return out


def main():
    reps = int(sys.argv[1]) if len(sys.argv) > 1 else 3
    rows = []
    for rep in range(1, reps + 1):
        for label in SPECS:
            for system in ("multi", "single"):  # 번갈아 실행해 시간대 차이를 줄임
                r = run_once(system, label)
                r["rep"] = rep
                rows.append(r)
                print(f"rep{rep} {label:<6} {system:<6} → success={r.get('success', r.get('error'))} "
                      f"concl={r.get('conclusion_ok')} req={r.get('required_ok')} forb={r.get('forbidden_ok')} "
                      f"promise={r.get('promise')} model={r.get('model_calls')} {r.get('seconds')}s", flush=True)
    summary = aggregate(rows)
    path = RESULTS / f"experiment_b_{datetime.now().strftime('%Y%m%dT%H%M%S')}.json"
    path.write_text(json.dumps({"summary": summary, "runs": rows}, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=1))
    print("saved", path)


if __name__ == "__main__":
    main()
