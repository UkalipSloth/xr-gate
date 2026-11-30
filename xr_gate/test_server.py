"""XR-Gate MCP 서버 시험 — 실제 별도 MCP 서버에 연결. 모델·키·임베딩은 사용하지 않음.

1부: 실제 MCP 연결(stdio)로 도구 목록·영역 검사·조회·오류 처리 확인
2부: 판정 함수를 직접 불러 기준 경계값·플랫폼 차이·데이터 변경(T03-2)을 확인 (MCP 전송 시험과 구분)
"""
import asyncio
import copy
import json
from pathlib import Path

from langchain.mcp import MCPAdapter

EXPECTED_TOOLS = {"check_performance", "check_visual_safety", "check_comfort",
                  "get_build", "get_submission_info", "get_check_report"}


def unpack(result):
    if isinstance(result, dict):
        return result
    if isinstance(result, str):
        return json.loads(result)
    for block in result:
        if isinstance(block, dict) and block.get("type") == "text":
            return json.loads(block["text"])
    raise ValueError(f"도구 결과 형식 확인 필요: {type(result).__name__}")


def verdicts(area_out):
    return {r["check_id"]: r["verdict"] for r in area_out["results"]}


async def part1_real_mcp():
    async with MCPAdapter(Path(__file__).parent / "mcp_server.py") as adapter:
        tools = {t.name: t for t in await adapter.list_tools()}
        assert set(tools) == EXPECTED_TOOLS, sorted(tools)

        async def call(name, **kw):
            return unpack(await tools[name].ainvoke(kw))

        # XR-002: 같은 빌드, 플랫폼에 따라 다른 판정 (인지 기능의 핵심 예)
        q_perf = await call("check_performance", build_id="XR-002", platform="Meta Quest")
        a_perf = await call("check_performance", build_id="xr-002", platform="Galaxy XR")
        assert verdicts(q_perf) == {"1.1": "FAIL", "1.2": "PASS"}, q_perf
        assert verdicts(a_perf) == {"1.1": "FAIL", "1.2": "PASS"}, a_perf
        q_comf = await call("check_comfort", build_id="XR-002", platform="quest")
        a_comf = await call("check_comfort", build_id="XR-002", platform="androidxr")
        assert verdicts(q_comf) == {"3.1": "WARN", "3.2": "PASS"}, q_comf
        assert verdicts(a_comf) == {"3.1": "FAIL", "3.2": "N_A"}, a_comf

        # 판정표: 시각 안전을 아직 안 했으면 누락 영역으로 보고
        report = await call("get_check_report", build_id="XR-002", platform="quest")
        assert report["missing_areas"] == ["visual_safety"], report
        await call("check_visual_safety", build_id="XR-002", platform="quest")
        report = await call("get_check_report", build_id="XR-002", platform="quest")
        assert report["missing_areas"] == [] and report["overall"] == "FAIL", report
        assert report["fixed_since_last"] == ["1.2"], report  # 지난 제출(1.1·1.2·3.1 미통과) 대비 1.2만 새로 통과

        # 제출 정보: 남은 일수는 서버가 계산
        sub = await call("get_submission_info", build_id="XR-002")
        assert sub["submission_count"] == 3 and sub["days_left"] == 1, sub

        # CRITICAL과 자료 없음
        vis = await call("check_visual_safety", build_id="XR-003", platform="quest")
        assert verdicts(vis) == {"2.1": "CRITICAL", "2.2": "WARN"} and vis["area_verdict"] == "CRITICAL", vis
        perf4 = await call("check_performance", build_id="XR-004", platform="androidxr")
        assert verdicts(perf4) == {"1.1": "NEED_EVIDENCE", "1.2": "FAIL"} and perf4["area_verdict"] == "NEED_EVIDENCE", perf4
        build4 = await call("get_build", build_id="XR-004")
        assert set(build4["missing_items"]) == {"avg_fps", "frame_time_ms"}, build4

        # 오류: 없는 ID · 다른 개발자 빌드 · 지원하지 않는 플랫폼 (모델이 지어내지 않게 오류로 돌려줌)
        assert (await call("get_build", build_id="XR-999"))["error"] == "없는 빌드 ID"
        assert "다른 개발자" in (await call("check_performance", build_id="XR-101", platform="quest"))["error"]
        assert (await call("check_comfort", build_id="XR-001", platform="visionOS"))["error"] == "지원하지 않는 플랫폼"
    print("PASS 1부: 실제 MCP 도구 6개 · 플랫폼별 판정 차이 · 누락 영역 · 지난 제출 대비 변화 · 남은 일수 · CRITICAL · 자료 없음 · 오류 3종")


def part2_rules():
    import mcp_server as server

    def m(**kw):
        base = copy.deepcopy(server.BUILDS["XR-001"]["measurements"])
        base.update(kw)
        return base

    # 기준 경계값
    assert server.judge_frame(m(avg_fps=72), "quest")["verdict"] == "PASS"
    assert server.judge_frame(m(avg_fps=71), "quest")["verdict"] == "FAIL"
    assert server.judge_frame(m(frame_time_ms=13.8), "androidxr")["verdict"] == "FAIL"  # "13.8ms 미만"
    assert server.judge_frame(m(frame_time_ms=13.79), "androidxr")["verdict"] == "PASS"
    # 같은 3.0회/초: WCAG(3회 이하)는 통과, Android XR(3회 미만)은 CRITICAL
    assert server.judge_flash(m(flashes_per_sec=3.0), "quest")["verdict"] == "PASS"
    assert server.judge_flash(m(flashes_per_sec=3.0), "androidxr")["verdict"] == "CRITICAL"
    assert server.judge_flash(m(flashes_per_sec=3.1), "quest")["verdict"] == "CRITICAL"
    # 데이터 손실은 플랫폼과 관계없이 CRITICAL
    for p in ("quest", "androidxr"):
        assert server.judge_stability(m(data_loss=True), p)["verdict"] == "CRITICAL"
    # 점멸이 없으면 경고 검사는 해당 없음
    assert server.judge_warning(m(flashes_per_sec=0.0), "quest")["verdict"] == "N_A"
    # 이동 방식 1개면 Quest 권고(WARN)
    assert server.judge_locomotion(m(locomotion_modes=["teleport"]), "quest")["verdict"] == "WARN"
    print("PASS 2부-1: 기준 경계값 10건 (72fps · 13.8ms · 3.0회/초 플랫폼 차이 · 데이터 손실 · 해당 없음 · 권고)")

    # T03-2 모사: 서버 데이터만 65→75fps, 15.4→13.3ms로 바꾸면 결론이 바뀌어야 함
    original = copy.deepcopy(server.BUILDS["XR-002"]["measurements"])
    try:
        server.REPORTS.clear()
        server.BUILDS["XR-002"]["measurements"].update(avg_fps=75, frame_time_ms=13.3)
        for area in server.AREAS:
            server.run_area("XR-002", "quest", area)
            server.run_area("XR-002", "androidxr", area)
        quest = server.check_report("XR-002", "quest")
        axr = server.check_report("XR-002", "androidxr")
        assert quest["overall"] == "WARN", quest      # Quest: 프레임 통과, 카메라 회전 권고만 남음
        assert axr["overall"] == "FAIL", axr          # Android XR: 카메라 회전 FAIL은 그대로
        assert {r["check_id"]: r["verdict"] for r in axr["results"]}["1.1"] == "PASS"
    finally:
        server.BUILDS["XR-002"]["measurements"] = original
        server.REPORTS.clear()
    print("PASS 2부-2: 서버 값 변경(T03-2 모사) → Quest FAIL→WARN, Android XR은 회전 FAIL 유지. 모델 시험 아님.")


if __name__ == "__main__":
    asyncio.run(part1_real_mcp())
    part2_rules()
