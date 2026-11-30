"""XR-Gate MCP 서버 — 가상 빌드 DB와 출시 기준 판정 (9장 ch9_starter mcp_server.py를 내 주제로 수정).

직접 실행하지 않음. project.py 또는 test_server.py가 실제 MCP 연결(stdio)로 띄움.

설계 원칙 (9장 "정확해야 하는 판단은 서버 코드에서 검사")
  - 측정값 비교·판정·남은 일수 계산은 모두 이 파일의 코드가 한다. 모델은 판정을 바꿀 수 없다.
  - 기준값은 THRESHOLDS 한곳에 모은다. 출시 기준 문서(data/xr_release_guide.txt)의 조항 번호를 함께 기록한다.
  - 검사 결과는 REPORTS에 쌓이고, 그래프의 verify 노드가 get_check_report로 직접 확인한다(진실의 원천).

도구
  검사 3개(영역 = 중간 가지, 세부 검사 2개 = 작은 가지)
    check_performance(build_id, platform)    1.1 프레임레이트 · 1.2 크래시·멈춤·데이터 손실
    check_visual_safety(build_id, platform)  2.1 플래시 빈도 · 2.2 점멸 경고
    check_comfort(build_id, platform)        3.1 강제 카메라 회전 · 3.2 이동·회전 선택지
  조회 3개
    get_build(build_id) · get_submission_info(build_id) · get_check_report(build_id, platform)

데이터: data/builds.json (가상). 서버를 다시 띄우면 다시 읽음 → 데모에서 값만 바꿔 결론 변화를 확인할 수 있음.
"""
import json
from datetime import date
from pathlib import Path

from fastmcp import FastMCP

ROOT = Path(__file__).resolve().parent
DATA = json.loads((ROOT / "data" / "builds.json").read_text(encoding="utf-8"))

mcp = FastMCP("xr-gate-builds")
TODAY = DATA["today"]  # 재현을 위한 가상 고정일
SESSION_DEVELOPER = DATA["session_developer"]  # 서버가 정한 가상 로그인 개발자. 모델 인자로 바꾸지 않음
BUILDS = DATA["builds"]
SUBMISSIONS = DATA["submissions"]
REPORTS: dict[tuple[str, str], dict[str, dict]] = {}  # (빌드, 플랫폼) → {검사 ID: 결과}. 프로세스 종료 시 소멸

PLATFORMS = {"quest": "Meta Quest", "androidxr": "Android XR"}
PLATFORM_ALIASES = {
    "quest": "quest", "metaquest": "quest", "meta": "quest", "horizon": "quest", "퀘스트": "quest",
    "androidxr": "androidxr", "android": "androidxr", "galaxyxr": "androidxr", "안드로이드xr": "androidxr",
}
AREAS = {"performance": ["1.1", "1.2"], "visual_safety": ["2.1", "2.2"], "comfort": ["3.1", "3.2"]}
# 판정 심각도: 영역·전체 판정은 가장 심각한 값으로 요약
SEVERITY = ["N_A", "PASS", "WARN", "FAIL", "NEED_EVIDENCE", "CRITICAL"]

# 기준값과 근거. clause = data/xr_release_guide.txt 조항 번호
THRESHOLDS = {
    "1.1": {"quest": {"min_fps": 72, "clause": "2.1", "source": "Meta VRC.Quest.Performance.1 (필수)"},
            "androidxr": {"max_frame_ms": 13.8, "clause": "2.2", "source": "Android XR 기본 품질 기준 Performance"}},
    "1.2": {"quest": {"max_test_crashes": 0, "clause": "2.3", "source": "Meta VRC.Quest.Functional.1·4 (필수)"},
            "androidxr": {"max_crash_pct": 1.0, "min_anr_free_pct": 99.5, "clause": "2.4", "source": "Android XR 기본 품질 기준 Crash rate·ANR"}},
    "2.1": {"quest": {"max_flash_per_sec": 3.0, "inclusive": True, "clause": "3.1", "source": "W3C WCAG 2.3.1 (수업 공통 규칙)"},
            "androidxr": {"max_flash_per_sec": 3.0, "inclusive": False, "clause": "3.1", "source": "Android XR 기본 품질 기준 Strobing"}},
    "2.2": {"quest": {"clause": "3.2", "source": "수업 공통 규칙 (점멸 전 경고)"},
            "androidxr": {"clause": "3.2", "source": "Android XR 기본 품질 기준 Strobing (경고 표시)"}},
    "3.1": {"quest": {"verdict_if_rotation": "WARN", "clause": "4.2", "source": "직접 항목 없음 → 권장 수준"},
            "androidxr": {"verdict_if_rotation": "FAIL", "clause": "4.1", "source": "Android XR 기본 품질 기준 Avoiding motion sickness"}},
    "3.2": {"quest": {"min_locomotion_modes": 2, "clause": "4.2", "source": "Meta VRC.Quest.Accessibility.7·8 (권장)"},
            "androidxr": {"clause": "4.2", "source": "해당 항목 없음"}},
}
NAMES = {"1.1": "프레임레이트", "1.2": "크래시·멈춤·데이터 손실", "2.1": "플래시 빈도", "2.2": "점멸 전 경고",
         "3.1": "강제 카메라 회전", "3.2": "이동·회전 선택지"}


def worst(verdicts):
    return max(verdicts, key=SEVERITY.index) if verdicts else "N_A"


def normalize_platform(platform: str):
    key = "".join(platform.lower().split()).replace("-", "").replace("_", "")
    return PLATFORM_ALIASES.get(key)


def lookup(build_id: str):
    """빌드 조회 + 접근 권한 확인. 오류는 dict로 돌려 모델이 지어내지 않게 함."""
    key = build_id.strip().upper()
    build = BUILDS.get(key)
    if build is None:
        return key, {"error": "없는 빌드 ID", "build_id": key}
    if build["developer"] != SESSION_DEVELOPER:
        return key, {"error": "조회할 수 없는 빌드 (다른 개발자 소유)", "build_id": key}
    return key, build


def result(check_id, platform, measured, threshold, verdict, note=""):
    rule = THRESHOLDS[check_id][platform]
    return {"check_id": check_id, "name": NAMES[check_id], "platform": PLATFORMS[platform],
            "measured": measured, "threshold": threshold, "verdict": verdict,
            "clause": rule["clause"], "source": rule["source"], "note": note}


# ---------------- 작은 가지: 세부 검사 6개 (순수 함수 — 모델 없이 단독 시험 가능) ----------------
def judge_frame(m, p):
    rule = THRESHOLDS["1.1"][p]
    if p == "quest":
        fps = m.get("avg_fps")
        if fps is None:
            return result("1.1", p, None, f">= {rule['min_fps']} fps", "NEED_EVIDENCE", "프레임 측정 자료 없음")
        return result("1.1", p, f"{fps} fps", f">= {rule['min_fps']} fps", "PASS" if fps >= rule["min_fps"] else "FAIL")
    ms = m.get("frame_time_ms")
    if ms is None:
        return result("1.1", p, None, f"< {rule['max_frame_ms']} ms (72Hz)", "NEED_EVIDENCE", "프레임 측정 자료 없음")
    return result("1.1", p, f"{ms} ms", f"< {rule['max_frame_ms']} ms (72Hz)", "PASS" if ms < rule["max_frame_ms"] else "FAIL")


def judge_stability(m, p):
    rule = THRESHOLDS["1.2"][p]
    if m.get("data_loss"):
        return result("1.2", p, "데이터 손실 발생", "데이터 손실 없음", "CRITICAL", "사용자 데이터 손실")
    if p == "quest":
        n = m.get("test_crashes")
        if n is None:
            return result("1.2", p, None, "시험 중 크래시 0회", "NEED_EVIDENCE")
        return result("1.2", p, f"크래시 {n}회", "시험 중 크래시 0회", "PASS" if n <= rule["max_test_crashes"] else "FAIL")
    crash, anr = m.get("crash_rate_pct"), m.get("anr_free_session_pct")
    if crash is None or anr is None:
        return result("1.2", p, None, "크래시율 ≤ 1%, ANR 없는 세션 ≥ 99.5%", "NEED_EVIDENCE")
    ok = crash <= rule["max_crash_pct"] and anr >= rule["min_anr_free_pct"]
    return result("1.2", p, f"크래시율 {crash}%, ANR 없는 세션 {anr}%", "크래시율 ≤ 1%, ANR 없는 세션 ≥ 99.5%",
                  "PASS" if ok else "FAIL")


def judge_flash(m, p):
    rule = THRESHOLDS["2.1"][p]
    f = m.get("flashes_per_sec")
    limit = rule["max_flash_per_sec"]
    text = f"<= {limit}회/초" if rule["inclusive"] else f"< {limit}회/초"
    if f is None:
        return result("2.1", p, None, text, "NEED_EVIDENCE", "점멸 측정 자료 없음")
    ok = f <= limit if rule["inclusive"] else f < limit
    return result("2.1", p, f"{f}회/초", text, "PASS" if ok else "CRITICAL",
                  "" if ok else "광과민 위험 — 출시 지원 담당자 검토 필요")


def judge_warning(m, p):
    f = m.get("flashes_per_sec")
    if f is None:
        return result("2.2", p, None, "점멸 전 경고 화면", "NEED_EVIDENCE")
    if f == 0:
        return result("2.2", p, "점멸 없음", "점멸 전 경고 화면", "N_A")
    warned = bool(m.get("strobe_warning"))
    return result("2.2", p, "경고 있음" if warned else "경고 없음", "점멸 전 경고 화면", "PASS" if warned else "WARN")


def judge_rotation(m, p):
    rule = THRESHOLDS["3.1"][p]
    n = m.get("forced_rotation_events")
    if n is None:
        return result("3.1", p, None, "사용자 입력 없는 연속 회전 0회", "NEED_EVIDENCE")
    return result("3.1", p, f"{n}회", "사용자 입력 없는 연속 회전 0회", "PASS" if n == 0 else rule["verdict_if_rotation"])


def judge_locomotion(m, p):
    if p == "androidxr":
        return result("3.2", p, None, "해당 기준 없음", "N_A")
    rule = THRESHOLDS["3.2"][p]
    modes, turn = m.get("locomotion_modes"), m.get("artificial_turn_option")
    if modes is None or turn is None:
        return result("3.2", p, None, "이동 방식 2개 이상 + 시야 회전 옵션", "NEED_EVIDENCE")
    ok = len(modes) >= rule["min_locomotion_modes"] and turn
    return result("3.2", p, f"이동 방식 {len(modes)}개, 시야 회전 옵션 {'있음' if turn else '없음'}",
                  "이동 방식 2개 이상 + 시야 회전 옵션", "PASS" if ok else "WARN")


JUDGES = {"1.1": judge_frame, "1.2": judge_stability, "2.1": judge_flash,
          "2.2": judge_warning, "3.1": judge_rotation, "3.2": judge_locomotion}


def run_area(build_id: str, platform: str, area: str) -> dict:
    """영역(중간 가지) 하나 검사 → 결과를 REPORTS에 기록하고 돌려줌."""
    key, build = lookup(build_id)
    if "error" in build:
        return build
    p = normalize_platform(platform)
    if p is None:
        return {"error": "지원하지 않는 플랫폼", "platform": platform, "supported": list(PLATFORMS.values())}
    m = build["measurements"]
    results = [JUDGES[cid](m, p) for cid in AREAS[area]]
    REPORTS.setdefault((key, p), {}).update({r["check_id"]: r for r in results})
    return {"build_id": key, "platform": PLATFORMS[p], "area": area,
            "area_verdict": worst([r["verdict"] for r in results]), "results": results}


# ---------------- MCP 도구 ----------------
@mcp.tool
def check_performance(build_id: str, platform: str) -> dict:
    """빌드의 성능·안정성(1.1 프레임레이트, 1.2 크래시·멈춤·데이터 손실)을 플랫폼(Meta Quest 또는 Android XR) 기준으로 검사한다. 판정은 서버가 계산한다."""
    return run_area(build_id, platform, "performance")


@mcp.tool
def check_visual_safety(build_id: str, platform: str) -> dict:
    """빌드의 시각 안전(2.1 플래시 빈도, 2.2 점멸 전 경고)을 플랫폼 기준으로 검사한다. 광과민 기준 초과는 CRITICAL이다."""
    return run_area(build_id, platform, "visual_safety")


@mcp.tool
def check_comfort(build_id: str, platform: str) -> dict:
    """빌드의 편안함(3.1 강제 카메라 회전, 3.2 이동·회전 선택지)을 플랫폼 기준으로 검사한다."""
    return run_area(build_id, platform, "comfort")


@mcp.tool
def get_build(build_id: str) -> dict:
    """빌드 ID로 제목·버전·엔진과 측정 자료가 있는 항목을 조회한다. 판정은 하지 않는다."""
    key, build = lookup(build_id)
    if "error" in build:
        return build
    m = build["measurements"]
    return {"build_id": key, "title": build["title"], "version": build["version"], "engine": build["engine"],
            "measured_items": [k for k, v in m.items() if v is not None],
            "missing_items": [k for k, v in m.items() if v is None]}


def submission_info(build_id: str) -> dict:
    key, build = lookup(build_id)
    if "error" in build:
        return build
    sub = SUBMISSIONS.get(key)
    if sub is None:
        return {"error": "제출 기록 없음", "build_id": key}
    days_left = (date.fromisoformat(sub["deadline"]) - date.fromisoformat(TODAY)).days  # 날짜 계산은 서버가 함
    history = sub["history"]
    last = set(history[-1]["not_passed"]) if history else set()
    return {"build_id": key, "submission_count": sub["count"], "deadline": sub["deadline"], "today": TODAY,
            "days_left": days_left, "history": history,
            "last_not_passed": sorted(last)}


@mcp.tool
def get_submission_info(build_id: str) -> dict:
    """빌드의 제출 횟수, 등록된 제출 마감일, 오늘 기준 남은 일수(days_left), 이전 제출에서 통과하지 못한 항목을 조회한다."""
    return submission_info(build_id)


def check_report(build_id: str, platform: str) -> dict:
    key, build = lookup(build_id)
    if "error" in build:
        return build
    p = normalize_platform(platform)
    if p is None:
        return {"error": "지원하지 않는 플랫폼", "platform": platform, "supported": list(PLATFORMS.values())}
    done = REPORTS.get((key, p), {})
    missing = [a for a, ids in AREAS.items() if not all(i in done for i in ids)]
    results = [done[i] for ids in AREAS.values() for i in ids if i in done]
    out = {"build_id": key, "platform": PLATFORMS[p], "results": results, "missing_areas": missing,
           "overall": worst([r["verdict"] for r in results])}
    sub = SUBMISSIONS.get(key)
    if sub and sub["history"]:  # 지난 제출 대비 새로 통과한 항목 (좌절 응대의 근거, 지어내지 않게 서버가 계산)
        prev = set(sub["history"][-1]["not_passed"])
        out["fixed_since_last"] = sorted(i for i in prev if i in done and done[i]["verdict"] in ("PASS", "N_A"))
    return out


@mcp.tool
def get_check_report(build_id: str, platform: str) -> dict:
    """이번 실행에서 기록된 검사 결과표(판정·측정값·근거 조항), 아직 검사하지 않은 영역, 지난 제출 대비 새로 통과한 항목을 조회한다."""
    return check_report(build_id, platform)


if __name__ == "__main__":
    mcp.run(show_banner=False)
