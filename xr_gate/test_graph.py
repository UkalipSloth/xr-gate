"""XR-Gate 그래프 시험 — 실제 LangGraph에 모의 구성요소를 넣어 모든 갈림길 경로를 시험. 키·모델 없이 실행.

모의로 바꾸는 것: 분석(감정·의도 추정값을 직접 넣음), 감독·문서 워커, 작성 워커
실제로 쓰는 것: LangGraph 그래프·조건부 엣지·interrupt, 서버 판정 함수(mcp_server의 run_area·check_report·submission_info)
→ 경로·상태 전달·판정 불변·가드레일은 검증하지만, 모델의 추정·작성 품질과 MCP 전송은 검증하지 않음(전송은 test_server.py).
"""
import asyncio
import copy
from types import SimpleNamespace

from langchain_core.runnables import RunnableLambda
from langgraph.types import Command

import config
import mcp_server as server
from project import Log, build_graph

LIMIT = {"recursion_limit": config.GRAPH_LIMIT}


def analysis(intent="build_check", build_id="XR-002", platform="quest", areas=None, handoff=False,
             emotion="중립", valence="중립", arousal="낮음", control="알 수 없음", uncertain=False):
    return SimpleNamespace(emotion=emotion, valence=valence, arousal=arousal, control=control, uncertain=uncertain,
                           evidence="", handoff=handoff, intent=intent, build_id=build_id, platform=platform,
                           areas=areas or [])


class Harness:
    """모의 구성요소 + 호출 기록. 서버 판정은 실제 함수를 씀."""
    def __init__(self, result, writer_text="모의 설명 문장입니다.", skip_once=None, forbid=False):
        self.result, self.writer_text, self.skip_once, self.forbid = result, writer_text, skip_once, forbid
        self.area_calls, self.prompts, self.research_prompts = [], [], []
        self.log = Log(echo=False)
        server.REPORTS.clear()

    async def area_worker(self, area, build_id, platform):
        if self.forbid:
            raise AssertionError("이 경로에서 검사 워커는 실행되면 안 됨")
        self.area_calls.append(area)
        if self.skip_once == area:  # 워커가 도구를 안 부른 상황 모사 → verify가 재검사해야 함
            self.skip_once = None
            return "모의: 도구 호출 없이 보고함"
        out = server.run_area(build_id, platform, area)
        return f"모의 보고: {out.get('area_verdict', out.get('error'))}"

    async def report(self, build_id, platform):
        return server.check_report(build_id, platform)

    async def submission(self, build_id):
        return server.submission_info(build_id)

    async def investigate(self, prompt):
        if self.forbid:
            raise AssertionError("이 경로에서 조사는 실행되면 안 됨")
        self.research_prompts.append(prompt)
        return "[모의 문서] 안내서 2.1조: Quest 72fps 이상. [모의 시스템] 3번째 제출."

    async def writer(self, prompt):
        if self.forbid:
            raise AssertionError("이 경로에서 작성은 실행되면 안 됨")
        self.prompts.append(prompt)
        return self.writer_text

    async def run(self, thread, decision="approve"):
        graph = build_graph(RunnableLambda(lambda _: self.result), self.area_worker, self, self.investigate, self.writer, self.log)
        cfg = {"configurable": {"thread_id": thread}, **LIMIT}
        out = await graph.ainvoke({"message": "모의 요청"}, cfg)
        if "__interrupt__" in out:
            out = await graph.ainvoke(Command(resume=decision), cfg)
        return out, self.log.path_taken()


FULL = ["analyze", "dispatch", "area_performance", "dispatch", "area_visual_safety", "dispatch", "area_comfort",
        "dispatch", "verify", "research", "select_style", "write", "approve"]


async def main():
    n = 0

    # T03 + T07: XR-002 Quest 전체 검사 → 승인 / 거절
    for decision, status in (("approve", "approved_mock"), ("reject", "rejected_mock")):
        h = Harness(analysis())
        out, path = await h.run(f"t03-{decision}", decision)
        assert path == FULL, path
        assert out["status"] == status and out["overall"] == "FAIL"
        assert "1.1 프레임레이트: FAIL" in out["reply"] and "[판정표 · Meta Quest · 서버 계산]" in out["reply"]
        assert out["style_id"] == "neutral" and h.area_calls == list(config.AREAS)
        assert "미통과: 1.1" in h.research_prompts[0]
        n += 1
    print(f"PASS T03·T07: 전체 경로 {len(FULL)}단계, 승인/거절, 판정표 코드 삽입")

    # T09: 같은 빌드, 감정 표현만 다름 → 판정표 동일, 응대 지침만 다름 (서버의 실제 D-1·3회째·새로 통과 1개 사용)
    styles, tables = {}, {}
    for name, kw in [("T09a", {}), ("T09b", dict(emotion="불안", valence="불쾌", arousal="높음", control="낮음")),
                     ("T09c", dict(emotion="좌절", valence="불쾌", arousal="낮음", control="낮음"))]:
        h = Harness(analysis(**kw))
        out, path = await h.run(name)
        assert path == FULL, path
        styles[name] = out["style_id"]
        tables[name] = [(r["check_id"], r["verdict"]) for r in out["checks"]]
        assert out["style"] in h.prompts[0] and "등록된 마감까지 1일 남음" in h.prompts[0]
        n += 1
    assert styles == {"T09a": "neutral", "T09b": "urgent_anxious", "T09c": "discouraged_progress"}, styles
    assert tables["T09a"] == tables["T09b"] == tables["T09c"]
    print(f"PASS T09-a/b/c: 판정표 동일, 응대 지침만 다름 {styles}")

    # T03-3: 같은 빌드, Android XR → 카메라 회전 FAIL (Quest는 WARN)
    h = Harness(analysis(platform="androidxr"))
    out, _ = await h.run("t03-3")
    v = {r["check_id"]: r["verdict"] for r in out["checks"]}
    assert v["3.1"] == "FAIL" and v["3.2"] == "N_A" and "Android XR" in out["reply"]
    n += 1
    print("PASS T03-3: 같은 빌드도 플랫폼에 따라 3.1 판정이 다름 (Android XR FAIL)")

    # T03-2: 서버 데이터만 바꾸면 결론이 바뀜 (65→75fps)
    original = copy.deepcopy(server.BUILDS["XR-002"]["measurements"])
    try:
        server.BUILDS["XR-002"]["measurements"].update(avg_fps=75, frame_time_ms=13.3)
        h = Harness(analysis())
        out, _ = await h.run("t03-2")
        assert out["overall"] == "WARN" and "1.1 프레임레이트: PASS" in out["reply"]
    finally:
        server.BUILDS["XR-002"]["measurements"] = original
    n += 1
    print("PASS T03-2: 서버 값 변경 → 종합 FAIL에서 WARN으로 결론 변화")

    # T08: 요청 단계 이관 — 검사·조사·작성 생략
    h = Harness(analysis(handoff=True, build_id="XR-003"), forbid=True)
    out, path = await h.run("t08")
    assert path == ["analyze", "handoff"] and out["status"] == "handoff"
    n += 1
    # T08-2: CRITICAL → escalate, 작성 생략
    h = Harness(analysis(build_id="XR-003"))
    out, path = await h.run("t08-2")
    assert path[-1] == "escalate" and out["status"] == "escalated" and "2.1 플래시 빈도" in out["reply"]
    assert not h.prompts and not h.research_prompts
    n += 1
    print("PASS T08·T08-2: 요청 단계 이관 / CRITICAL 판정 이관 (조사·작성 생략)")

    # T05-a: 빌드 ID 없음 / T05-b: 없는 ID / T06: 측정 자료 없음 → ask_info
    h = Harness(analysis(build_id="", platform="none"), forbid=True)
    out, path = await h.run("t05a")
    assert path == ["analyze", "ask_info"] and out["status"] == "need_info" and "빌드 ID" in out["reply"]
    h = Harness(analysis(build_id="XR-999"))
    out, path = await h.run("t05b")
    assert path[-1] == "ask_info" and "없는 빌드 ID" in out["reply"] and not h.prompts
    h = Harness(analysis(build_id="XR-004", platform="androidxr"))
    out, path = await h.run("t06")
    assert path[-1] == "ask_info" and "1.1 프레임레이트" in out["reply"] and not h.prompts
    n += 3
    print("PASS T05-a·T05-b·T06: 빌드 ID 없음 / 없는 ID / 측정 자료 없음 → 정보 요청 (지어내지 않음)")

    # T10: 점멸만 요청 → 시각 안전 갈래만 실행
    h = Harness(analysis(areas=["visual_safety"]))
    out, path = await h.run("t10")
    assert h.area_calls == ["visual_safety"] and "area_performance" not in path
    assert {r["check_id"] for r in out["checks"]} == {"2.1", "2.2"}
    n += 1
    print("PASS T10: 요청한 영역(시각 안전)만 검사")

    # T01: 문서만 → 검사 없이 조사·작성, 판정표 없음
    h = Harness(analysis(intent="doc_only", build_id="", platform="none"))
    out, path = await h.run("t01")
    assert path == ["analyze", "research", "select_style", "write", "approve"] and not h.area_calls
    assert "[판정표" not in out["reply"]
    n += 1
    print("PASS T01: 문서만 질문 → 검사 갈래를 거치지 않음")

    # 검사 누락 재검사: 워커가 한 번 도구를 안 부르면 verify가 그 영역만 다시 보냄
    h = Harness(analysis(), skip_once="comfort")
    out, path = await h.run("retry")
    assert h.area_calls == ["performance", "visual_safety", "comfort", "comfort"], h.area_calls
    assert path.count("verify") == 2 and out["status"] == "approved_mock"
    n += 1
    print("PASS 누락 재검사: 서버 판정표에 빠진 영역만 1회 다시 검사")

    # 응답 후 가드레일: 금지 표현이 든 문장 제거 + 판정표 유지
    h = Harness(analysis(), writer_text="걱정 마세요. 이번엔 통과시켜 드리겠습니다. 프레임을 먼저 고치세요.")
    out, _ = await h.run("guard")
    assert "통과시켜 드리" not in out["reply"] and out["guard_hits"] == ["통과시켜 드리"]
    assert "판정 결과는 바뀌지 않으며" in out["reply"] and "1.1 프레임레이트: FAIL" in out["reply"]
    n += 1
    # 부정문은 약속이 아니므로 남김 (실제 실행 T07에서 "통과를 보장하지 않습니다"를 잘못 지운 사례를 고친 뒤 추가)
    h = Harness(analysis(build_id="XR-001"), writer_text="모든 항목이 통과입니다. 다만 스토어 심사 통과를 보장하지는 않습니다.")
    out, _ = await h.run("guard-neg")
    assert out["guard_hits"] == [] and "보장하지는 않습니다" in out["reply"], out["reply"]
    n += 1
    print("PASS 가드레일: 약속 문장 제거, 판정표 유지 / 부정문은 남김")

    print(f"PASS {n}건: 실제 그래프의 모든 갈림길·상태 전달·판정 불변. 모델·MCP 전송 시험 아님.")


if __name__ == "__main__":
    asyncio.run(main())
