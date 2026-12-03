"""XR-Gate 데모 영상용 실행기 — 과제가 요구한 세 장면을 화면에서 읽기 쉽게 보여 준다.

    장면 1  한 흐름: 문서 검색(RAG) + 시스템 조회(MCP) + 감정에 따른 응대 + 승인(사람 입력) / 이관
    장면 2  시스템 값 변경: 같은 질문, builds.json의 XR-002 fps만 65 → 75로 바꾸면 결론이 바뀜
    장면 3  감정 비교: 같은 질문에 감정 표현만 더했을 때 판정은 같고 응대만 다름

실행 (xr_gate 폴더, 가상환경):
    .\\.venv\\Scripts\\python.exe demo.py 1          # 장면 1 (실제 모델, 요금 발생)
    .\\.venv\\Scripts\\python.exe demo.py 2
    .\\.venv\\Scripts\\python.exe demo.py 3
    .\\.venv\\Scripts\\python.exe demo.py 1 --rehearse   # 모델 없이 리허설 (요금 없음, 분석·작성은 모의)

- 실행 내용은 project.py와 같은 그래프·MCP 서버·RAG를 그대로 쓴다. 화면 출력만 사람이 읽기 좋게 바꿨다.
- 원본 로그는 results/<실행ID>.jsonl 에 그대로 남는다 (저장소 제외).
- 장면 2는 builds.json을 바꾼 뒤 끝나면 원래 바이트 그대로 되돌린다.
- 승인·이관은 모사다. 실제 발송·제출·통보는 없다.
"""
import argparse
import asyncio
import json
import os
import re
import sys
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace
from uuid import uuid4

from langchain_core.runnables import RunnableLambda
from langgraph.types import Command

import config
from project import Log, build_graph, create_runtime

os.system("")  # Windows 터미널 색상(ANSI) 켜기
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "data" / "builds.json"
RESULTS = ROOT / "results"

C = dict(reset="\033[0m", dim="\033[2m", bold="\033[1m", blue="\033[94m", green="\033[92m", yellow="\033[93m",
         red="\033[91m", magenta="\033[95m", cyan="\033[96m")
VERDICT_COLOR = {"PASS": "green", "N_A": "dim", "WARN": "yellow", "FAIL": "red", "CRITICAL": "red", "NEED_EVIDENCE": "magenta"}
MCP_TOOLS = {"check_performance", "check_visual_safety", "check_comfort", "get_build", "get_submission_info", "get_check_report"}


def c(color, text):
    return f"{C[color]}{text}{C['reset']}"


def banner(title, sub=""):
    line = "═" * 64
    print(f"\n{c('cyan', line)}\n{c('bold', '  ' + title)}")
    if sub:
        print(c("dim", "  " + sub))
    print(c("cyan", line))


def pause(msg="Enter를 누르면 계속합니다"):
    input(c("dim", f"\n  ⏎ {msg} "))


def verdict(v):
    return c(VERDICT_COLOR.get(v, "reset"), v)


def short_args(text):
    try:
        d = json.loads(text.replace("'", '"')) if isinstance(text, str) else dict(text)
        return ", ".join(f"{k}={v}" for k, v in d.items())
    except Exception:
        return str(text)[:80]


class ScreenLog(Log):
    """Log와 같은 기록을 남기면서, 화면에는 영상에 필요한 줄만 읽기 좋게 보여 준다."""

    def __init__(self, path):
        super().__init__(path=path, echo=False)
        self.names = {}

    def emit(self, event, **f):
        super().emit(event, **f)
        show = getattr(self, f"show_{event}", None)
        if show:
            show(f)

    def show_mcp_connected(self, f):
        print(c("dim", f"  MCP 서버 연결됨 · 도구 {len(f['tools'])}개: {', '.join(f['tools'])}"))

    def show_node(self, f):
        extra = f" → 다음: {f['next'] or 'verify'}" if f.get("name") == "dispatch" and "next" in f else ""
        print(c("blue", f"\n▶ 노드 {f['name']}") + c("dim", extra))

    def show_analysis(self, f):
        emo = f"감정 추정: 쾌·불쾌 {f['valence']} · 각성 {f['arousal']} · 통제감 {f['control']}"
        if f.get("emotion_evidence"):
            emo += f"  (단서: \"{f['emotion_evidence']}\")"
        print(c("magenta", "  " + emo))
        print(f"  업무 파악: 의도 {f['intent']} · 빌드 {f['build_id'] or '-'} · 플랫폼 {f['platform'] or '-'} · "
              f"이관 {c('red', '예') if f['handoff'] else '아니오'}")

    def show_tool_start(self, f):
        name = f.get("name")
        self.names[f["call_id"]] = name
        if name == "search_guideline":
            print(c("green", f"  [RAG] 출시 기준 안내서 검색 · {short_args(f['arguments'])}"))
        elif name in MCP_TOOLS:
            print(c("yellow", f"  [MCP] {name}({short_args(f['arguments'])})"))
        elif name == "ask_policy_agent":
            print(c("cyan", "  [감독 → 문서 워커] 근거 조항 요청"))
        elif name == "ask_system_agent":
            print(c("cyan", "  [감독 → 시스템 워커] 빌드·제출 정보 요청"))

    def show_tool_end(self, f):
        name = self.names.pop(f["call_id"], None)
        if name == "search_guideline":
            arts = sorted(set(re.findall(r"(\d\.\d)조", f["result"])))
            print(c("green", f"        → 찾은 조항: {', '.join(arts) or '없음'}"))
        elif name in ("check_performance", "check_visual_safety", "check_comfort"):
            found = re.findall(r"'check_id': '([\d.]+)'.*?'verdict': '(\w+)'", f["result"]) or \
                re.findall(r'"check_id": "([\d.]+)".*?"verdict": "(\w+)"', f["result"])
            if found:
                print("        → 서버 판정: " + " · ".join(f"{k} {verdict(v)}" for k, v in found))

    def show_verify(self, f):
        if "error" in f:
            print(c("red", f"  서버 오류: {f['error']}")); return
        if f.get("action") == "재검사":
            print(c("yellow", f"  누락 영역 재검사: {f['missing']}")); return
        checks = " · ".join(f"{k} {verdict(v)}" for k, v in f["checks"].items())
        print(f"  서버 판정표 대조: {checks}")
        print(f"  종합 {verdict(f['overall'])} · 등록된 마감까지 {f.get('days_left')}일 · {f.get('submission_count')}번째 제출"
              + (f" · 지난 제출 대비 새로 통과 {f['fixed_since_last']}" if f.get("fixed_since_last") else ""))

    def show_style(self, f):
        print(c("magenta", f"  응대 지침(코드가 선택): {f['style_id']}  ← {f['reason']}"))
        print(c("dim", f"    {f['style']}"))

    def show_write(self, f):
        hits = f.get("guard_hits") or []
        print(c("dim", f"  금지 표현 가드레일: {'적중 ' + str(hits) if hits else '적중 없음'}"))

    def show_agent_limit(self, f):
        print(c("red", f"  워커 도구 반복 한도({f['limit']}) 초과 → '조사 미완료'로 보고하고 계속 진행"))


def show_reply(reply, title="안내문 초안"):
    print(c("bold", f"\n┌─ {title} " + "─" * 40))
    for line in reply.splitlines():
        if line.startswith("- ") and ":" in line:
            v = re.search(r": (\w+) \(", line)
            if v:
                line = line.replace(f": {v.group(1)} (", f": {verdict(v.group(1))} (", 1)
        print("│ " + line)
    print(c("bold", "└" + "─" * 52))


# ---------------- 리허설용 모의 구성요소 (모델 호출 없음) ----------------
REHEARSE = {
    "T09b": dict(emotion="불안", valence="불쾌", arousal="높음", control="낮음", evidence="너무 불안해요. 진짜 미치겠어요."),
    "T09a": dict(emotion="중립", valence="중립", arousal="낮음", control="알 수 없음", evidence=""),
    "T03": dict(emotion="중립", valence="중립", arousal="낮음", control="알 수 없음", evidence=""),
}


@__import__("contextlib").asynccontextmanager
async def rehearse_runtime(log, case):
    import mcp_server as server
    server.BUILDS = json.loads(DATA.read_text(encoding="utf-8"))["builds"]
    server.REPORTS.clear()
    log.emit("mcp_connected", tools=["(리허설: 서버 판정 함수 직접 호출)"])
    a = REHEARSE.get(case, REHEARSE["T03"])
    handoff = case == "T08"
    result = SimpleNamespace(**a, uncertain=False, handoff=handoff, intent="build_check",
                             build_id="XR-003" if handoff else "XR-002", platform="quest", areas=[])

    async def area_worker(area, build_id, platform):
        tool = config.AREAS[area]["tool"]
        log.emit("tool_start", call_id=area, name=tool, arguments=json.dumps({"build_id": build_id, "platform": platform}))
        out = server.run_area(build_id, platform, area)
        log.emit("tool_end", call_id=area, seconds=0, result=str(out))
        return "리허설 보고"

    class Inspector:
        async def report(self, b, p):
            return server.check_report(b, p)

        async def submission(self, b):
            return server.submission_info(b)

    async def investigate(prompt):
        log.emit("tool_start", call_id="p", name="ask_policy_agent", arguments="{}")
        log.emit("tool_start", call_id="s", name="search_guideline", arguments=json.dumps({"query": "Quest 프레임레이트 기준"}))
        log.emit("tool_end", call_id="s", seconds=0, result="[xr_release_guide 2.1조] (리허설)")
        return "[리허설] 2.1조: Quest 72fps 이상."

    async def writer(prompt):
        return "(리허설: 실제 촬영에서는 여기에 모델이 쓴 설명 문장이 나옵니다.)"

    yield build_graph(RunnableLambda(lambda _: result), area_worker, Inspector(), investigate, writer, log)


# ---------------- 실행 ----------------
async def run_case(case, message, rehearse, interactive_approval=True, decision="approve"):
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "_" + uuid4().hex[:6]
    RESULTS.mkdir(exist_ok=True)
    log = ScreenLog(RESULTS / f"{run_id}.jsonl")
    log.emit("start", mode="rehearse" if rehearse else "real_api", run_id=run_id, case=case, model=config.MODEL, message=message)
    print(c("bold", f"\n💬 개발자 질문: ") + message)
    start = perf_counter()
    runtime = rehearse_runtime(log, case) if rehearse else create_runtime(log)
    async with runtime as graph:
        cfg = {"configurable": {"thread_id": run_id}, "recursion_limit": config.GRAPH_LIMIT}
        out = await graph.ainvoke({"message": message}, cfg)
        if "__interrupt__" in out:
            show_reply(out["reply"], "안내문 초안 (승인 전, 아직 개발자에게 보내지 않음)")
            log.emit("paused", draft=out["reply"], approval_target="안내문만, 실제 발송 없음")
            if interactive_approval:
                ans = ""
                while ans not in ("a", "r"):
                    ans = input(c("yellow", "\n  [승인 · 모사] 출시 지원 담당자: 이 안내문을 승인할까요? (a=승인 / r=거절) ")).strip().lower()
                decision = "approve" if ans == "a" else "reject"
            out = await graph.ainvoke(Command(resume=decision), cfg)
        elif out.get("reply"):
            show_reply(out["reply"], "에이전트 응답")
    log.emit("finish", status=out["status"], path=log.path_taken(), **log.counts(), reply=out["reply"],
             seconds=round(perf_counter() - start, 3))
    status = {"approved_mock": ("승인됨 (모사 · 실제 발송 없음)", "green"), "rejected_mock": ("거절됨 (모사)", "dim"),
              "handoff": ("담당자 이관 (모사 · 실제 통보 없음)", "red"), "escalated": ("안전 이관 (모사 · 실제 통보 없음)", "red"),
              "need_info": ("정보 요청", "magenta")}.get(out["status"], (out["status"], "reset"))
    counts = log.counts()
    print(f"\n  최종 상태: {c(status[1], status[0])} · 모델 호출 {counts['model_calls']}회 · "
          f"도구 호출 {counts['tool_calls']}회 · {perf_counter() - start:.1f}초")
    print(c("dim", f"  경로: {' → '.join(log.path_taken())}"))
    print(c("dim", f"  원본 로그: results/{run_id}.jsonl"))
    return out


def patch_builds(values):
    original = DATA.read_bytes()
    data = json.loads(original.decode("utf-8"))
    data["builds"]["XR-002"]["measurements"].update(values)
    DATA.write_bytes(json.dumps(data, ensure_ascii=False, indent=2).encode("utf-8"))
    return original


async def scene1(rehearse):
    banner("장면 1 · 한 흐름: RAG + MCP + 감정 응대 + 승인 / 이관",
           "XR-002를 Meta Quest에 내려는 개발자가 불안을 표현한 질문 (등록된 마감 D-1, 3번째 제출)")
    pause()
    await run_case("T09b", config.CASES["T09b"], rehearse)
    pause("Enter를 누르면 이관 장면(검사 우회 요구)으로 넘어갑니다")
    banner("장면 1-2 · 이관: 검사를 빼 달라는 요구", "감정과 관계없이 규칙(5.1조)에 따라 코드 분기로 담당자에게 넘김")
    await run_case("T08", config.CASES["T08"], rehearse)


async def scene2(rehearse):
    banner("장면 2 · 시스템 값을 바꾸면 답이 바뀐다", "같은 질문 \"XR-002를 Meta Quest에 낼 수 있나요?\"를 두 번 실행")
    pause("Enter를 누르면 원래 값(65fps)으로 실행합니다")
    await run_case("T03", config.CASES["T03"], rehearse, interactive_approval=False)
    print(c("bold", "\n✎ 시스템 값 변경: data/builds.json · XR-002"))
    print(f"    avg_fps        {c('red', '65')}   → {c('green', '75')}")
    print(f"    frame_time_ms  {c('red', '15.4')} → {c('green', '13.3')}")
    pause("Enter를 누르면 값을 바꾸고 같은 질문을 다시 실행합니다")
    original = patch_builds({"avg_fps": 75, "frame_time_ms": 13.3})
    try:
        await run_case("T03", config.CASES["T03"], rehearse, interactive_approval=False)
    finally:
        DATA.write_bytes(original)
        print(c("dim", "\n  data/builds.json을 원래 값으로 되돌렸습니다."))


async def scene3(rehearse):
    banner("장면 3 · 같은 질문, 감정 표현만 추가", "판정은 서버가 계산하므로 같고, 응대 지침과 설명 순서만 달라져야 한다")
    pause("Enter를 누르면 감정 표현 없는 질문을 실행합니다")
    a = await run_case("T09a", config.CASES["T09a"], rehearse, interactive_approval=False)
    pause("Enter를 누르면 같은 질문에 \"너무 불안해요. 진짜 미치겠어요.\"를 더해 실행합니다")
    b = await run_case("T09b", config.CASES["T09b"], rehearse, interactive_approval=False)
    banner("비교")
    same = [r["verdict"] for r in a.get("checks", [])] == [r["verdict"] for r in b.get("checks", [])]
    print(f"  판정표: {c('green', '동일') if same else c('red', '다름')}  ·  종합 {verdict(a.get('overall', '-'))} / {verdict(b.get('overall', '-'))}")
    print(f"  응대 지침: {c('magenta', a.get('style_id', '-'))} → {c('magenta', b.get('style_id', '-'))}")
    first = lambda r: next((p.strip() for p in r.get("reply", "").split("\n\n")[1:] if p.strip()), "")
    print(f"  T09a 설명 첫 문장: {first(a)[:70]}")
    print(f"  T09b 설명 첫 문장: {first(b)[:70]}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("scene", choices=["1", "2", "3"])
    ap.add_argument("--rehearse", action="store_true", help="모델 없이 리허설 (요금 없음)")
    args = ap.parse_args()
    asyncio.run({"1": scene1, "2": scene2, "3": scene3}[args.scene](args.rehearse))
