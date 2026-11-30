"""XR-Gate — 출시 마감에 쫓기는 XR 개발자의 불안을 고려하는 출시 전 안전·인증 사전검수 멀티 에이전트.

9장 ch9_starter project.py(8장 블록 C 기반)를 확장. 실행 방법은 README 참조.

바깥 그래프(코드가 갈림길을 정함, 6장)
  analyze ─┬ handoff(요청 단계 이관) / ask_info(정보 요청) / research(문서만·시스템만)
           └ dispatch ⇄ area_performance · area_visual_safety · area_comfort   (검사 갈래: 시스템 워커 + MCP 도구 1개)
             → verify(서버 판정표를 코드가 직접 대조, 누락 영역 1회 재검사)
               ┬ escalate(CRITICAL 이관) / ask_info(자료 없음·없는 ID) / research
  research(감독 → 문서 워커·시스템 워커, 8장) → select_style(부가 A, 코드) → write(작성 + 응답 후 규칙 가드레일) → approve(interrupt)

원칙: 판정은 MCP 서버 코드가 계산하고, 답변의 판정표도 코드가 끼워 넣는다. 감정은 설명 방식만 바꾼다.
감정 분석은 추정이며, 이관·승인은 모사다(실제 통보·제출 없음).
"""
import argparse
import asyncio
import json
import re
from contextlib import asynccontextmanager
from datetime import datetime, timezone
from time import perf_counter
from typing import Literal
from uuid import uuid4

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter
from langchain.tools import tool
from langchain_core.callbacks import AsyncCallbackHandler
from langchain_core.runnables import RunnableLambda
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.errors import GraphRecursionError
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from pydantic import Field, create_model
from typing_extensions import TypedDict

import config
from rag_tools import search_guideline

SEVERITY = ["N_A", "PASS", "WARN", "FAIL", "NEED_EVIDENCE", "CRITICAL"]  # 서버와 같은 순서
AREA_NODE = {area: f"area_{area}" for area in config.AREAS}


class State(TypedDict, total=False):
    message: str
    # analyze — 감성
    emotion: str
    valence: str
    arousal: str
    control: str
    uncertain: bool
    emotion_evidence: str
    # analyze — 업무 파악
    handoff: bool
    intent: str  # doc_only · system_only · build_check
    build_id: str
    platform: str  # quest · androidxr · ""
    areas: list[str]
    # 검사 갈래
    queue: list[str]
    next_area: str
    area_retry: int
    worker_notes: list[str]
    # verify — 서버 판정표와 상황 사실
    checks: list[dict]
    overall: str
    info_reason: str
    days_left: int | None
    submission_count: int | None
    fixed_since_last: list[str]
    # 조사·응대·작성
    facts: str
    style_id: str
    style: str
    style_reason: str
    reply: str
    guard_hits: list[str]
    status: str


class Log(AsyncCallbackHandler):
    """모델의 설명이 아닌 실행 이벤트 기록. 모의/실제 호출은 첫 이벤트로 구분."""
    def __init__(self, path=None, echo=True):
        self.path = path
        self.echo = echo
        self.events = []
        self.started = {}
        self.model_runs = set()  # 실제 모델 호출 run_id (같은 호출이 두 번 세어지지 않게)

    def counts(self):
        """실행 기록에서 센 호출 수 (9장 p.271 '호출 수'). 토큰·비용 측정은 아님."""
        tool_names = [e["name"] for e in self.events if e["event"] == "tool_start"]
        return {"model_calls": len(self.model_runs), "tool_calls": len(tool_names),
                "mcp_or_rag_calls": sum(n not in ("ask_policy_agent", "ask_system_agent") for n in tool_names)}

    async def on_chat_model_start(self, serialized, messages, *, run_id, **kwargs):
        self.model_runs.add(str(run_id))

    def emit(self, event, **fields):
        row = {"event": event, **fields}
        self.events.append(row)
        if self.echo:
            print(json.dumps(row, ensure_ascii=False, default=str))
        if self.path:
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")

    def path_taken(self):
        return [e["name"] for e in self.events if e["event"] == "node"]

    async def on_tool_start(self, serialized, input_str, *, run_id, **kwargs):
        self.started[str(run_id)] = perf_counter()
        self.emit("tool_start", call_id=str(run_id), name=(serialized or {}).get("name"), arguments=input_str)

    async def on_tool_end(self, output, *, run_id, **kwargs):
        started = self.started.pop(str(run_id), perf_counter())
        content = getattr(output, "content", output)
        self.emit("tool_end", call_id=str(run_id), seconds=round(perf_counter()-started, 3), result=str(content))

    async def on_tool_error(self, error, *, run_id, **kwargs):
        self.started.pop(str(run_id), None)
        # 오류 전체에 비밀정보가 포함될 수 있으므로 타입만 기록.
        self.emit("tool_error", call_id=str(run_id), error_type=type(error).__name__)


def worst(verdicts):
    return max(verdicts, key=SEVERITY.index) if verdicts else "N_A"


def verdict_table(checks, platform):
    """판정표는 코드가 만든다. 작성 워커는 이 표를 바꿀 수 없다."""
    name = config.PLATFORMS.get(platform, platform)
    lines = [f"[판정표 · {name} · 서버 계산]"]
    for r in checks:
        measured = r["measured"] if r["measured"] is not None else "자료 없음"
        lines.append(f"- {r['check_id']} {r['name']}: {r['verdict']} (측정 {measured} / 기준 {r['threshold']}, 안내서 {r['clause']}조)")
    return "\n".join(lines)


NEGATIONS = ("않", "없", "못", "아닙", "아니")  # "통과를 보장하지 않습니다" 같은 부정문은 약속이 아님


def apply_guardrail(text):
    """응답 후 규칙 가드레일(4장 4-3 규칙 기반): 금지 표현이 든 문장을 빼고 고정 문장으로 대신함.

    금지 표현 뒤에 부정어가 붙은 문장(예: "통과를 보장하지 않습니다")은 약속이 아니므로 남긴다.
    반환: (고친 글, 적중한 금지 표현, 빠진 문장)
    """
    sentences = re.split(r"(?<=[.!?。])\s+", text)

    def promise(sentence):
        for p in config.FORBIDDEN_PHRASES:
            i = sentence.find(p)
            if i >= 0 and not any(n in sentence[i + len(p):] for n in NEGATIONS):
                return p
        return None

    found = [(s, promise(s)) for s in sentences]
    removed = [s for s, p in found if p]
    if not removed:
        return text, [], []
    kept = [s for s, p in found if not p]
    kept.append("판정 결과는 바뀌지 않으며, 스토어 심사 통과는 약속할 수 없습니다.")
    return " ".join(kept), sorted({p for _, p in found if p}), removed


def build_graph(analyzer, area_worker, inspector, investigate, writer, log):
    """모델·MCP 구성요소를 인자로 받는다 → test_graph.py가 실제 그래프에 모의 구성요소를 넣어 경로를 시험함.

    analyzer: 메시지 → 분석 객체 / area_worker(area, build_id, platform) → 워커 보고
    inspector.report(build_id, platform) · inspector.submission(build_id) → 서버 값 (코드가 직접 조회)
    investigate(prompt) → 조사 결과 / writer(prompt) → 안내문
    """
    async def analyze(s):
        start = perf_counter()
        r = await analyzer.ainvoke(s["message"], config={"callbacks": [log]})  # 모델 호출 수 기록용
        if r.emotion not in config.EMOTIONS:
            raise ValueError("분석 감정 라벨이 config.EMOTIONS에 없음")
        areas = [a for a in (r.areas or []) if a in config.AREAS] or list(config.AREAS)
        platform = r.platform if r.platform in config.PLATFORMS else ""
        values = dict(emotion=r.emotion, valence=r.valence, arousal=r.arousal, control=r.control,
                      uncertain=r.uncertain, emotion_evidence=r.evidence, handoff=r.handoff, intent=r.intent,
                      build_id=(r.build_id or "").strip().upper(), platform=platform, areas=areas,
                      queue=list(areas), area_retry=0, worker_notes=[])
        log.emit("node", name="analyze")
        log.emit("analysis", seconds=round(perf_counter()-start, 3),
                 **{k: values[k] for k in ("emotion", "valence", "arousal", "control", "uncertain", "emotion_evidence",
                                           "handoff", "intent", "build_id", "platform", "areas")})
        return values

    def route_analyze(s):
        if s["handoff"]:
            return "handoff"
        if s["intent"] == "build_check":
            return "dispatch" if s["build_id"] and s["platform"] else "ask_info"
        if s["intent"] == "system_only" and not s["build_id"]:
            return "ask_info"
        return "research"

    async def handoff(s):
        log.emit("node", name="handoff")
        return {"status": "handoff",
                "reply": f"(자동 안내 보류) 요청 내용을 {config.HANDOFF_TO}에게 넘겼습니다. 검사 생략이나 판정 변경은 할 수 없습니다. (이관은 모사)"}

    async def ask_info(s):
        log.emit("node", name="ask_info")
        reason = s.get("info_reason") or ""
        if reason.startswith("error:"):
            reply = f"{s['build_id']}: {reason[6:]}입니다. 빌드 ID를 확인해 다시 알려 주세요."
        elif reason == "need_evidence":
            items = [f"{r['check_id']} {r['name']}" for r in s["checks"] if r["verdict"] == "NEED_EVIDENCE"]
            reply = f"{s['build_id']}의 다음 항목은 측정 자료가 없어 판정할 수 없습니다: {', '.join(items)}. 측정 결과를 제출해 주세요."
        elif not s.get("build_id"):
            reply = "검사할 빌드 ID(예: XR-001)와 대상 플랫폼(Meta Quest 또는 Android XR)을 알려 주세요."
        else:
            reply = f"{s['build_id']}를 검사할 플랫폼(Meta Quest 또는 Android XR)을 알려 주세요."
        return {"status": "need_info", "reply": reply}

    async def dispatch(s):
        queue = list(s.get("queue") or [])
        nxt = queue.pop(0) if queue else ""
        log.emit("node", name="dispatch", next=nxt or "verify", remaining=queue)
        return {"next_area": nxt, "queue": queue}

    def route_dispatch(s):
        return AREA_NODE[s["next_area"]] if s["next_area"] else "verify"

    def make_area_node(area):
        async def area_node(s):
            start = perf_counter()
            note = await area_worker(area, s["build_id"], s["platform"])
            log.emit("node", name=AREA_NODE[area])
            log.emit("area", area=area, seconds=round(perf_counter()-start, 3), report=note)
            return {"worker_notes": s.get("worker_notes", []) + [f"[{config.AREAS[area]['label']}] {note}"]}
        return area_node

    async def verify(s):
        """응답 후 검사: 워커의 말이 아니라 서버 판정표를 코드가 직접 확인 (7장 블록 A 방식의 직접 호출)."""
        report = await inspector.report(s["build_id"], s["platform"])
        log.emit("node", name="verify")
        if "error" in report:
            log.emit("verify", error=report["error"])
            return {"info_reason": f"error:{report['error']}", "overall": "ERROR", "checks": []}
        missing = [a for a in report["missing_areas"] if a in s["areas"]]
        if missing and s.get("area_retry", 0) < config.MAX_AREA_RETRY:
            log.emit("verify", missing=missing, action="재검사")
            return {"queue": missing, "area_retry": s.get("area_retry", 0) + 1, "overall": "RETRY"}
        wanted = {cid for a in s["areas"] for cid in AREA_CHECKS[a]}
        checks = [r for r in report["results"] if r["check_id"] in wanted]
        if missing:  # 재검사 후에도 빠짐 → 판정할 수 없음
            checks += [{"check_id": cid, "name": cid, "measured": None, "threshold": "-", "verdict": "NEED_EVIDENCE",
                        "clause": "-", "source": "검사 누락"} for a in missing for cid in AREA_CHECKS[a]]
        overall = worst([r["verdict"] for r in checks])
        sub = await inspector.submission(s["build_id"])
        fixed = [c for c in report.get("fixed_since_last", []) if c in wanted]
        log.emit("verify", overall=overall, missing=missing, checks={r["check_id"]: r["verdict"] for r in checks},
                 days_left=sub.get("days_left"), submission_count=sub.get("submission_count"), fixed_since_last=fixed)
        return {"checks": checks, "overall": overall, "days_left": sub.get("days_left"),
                "submission_count": sub.get("submission_count"), "fixed_since_last": fixed,
                "info_reason": "need_evidence" if overall == "NEED_EVIDENCE" else ""}

    def route_verify(s):
        if s["overall"] == "RETRY":
            return "dispatch"
        if s["overall"] == "CRITICAL":
            return "escalate"
        if s["overall"] in ("NEED_EVIDENCE", "ERROR"):
            return "ask_info"
        return "research"

    async def escalate(s):
        log.emit("node", name="escalate")
        crit = [f"{r['check_id']} {r['name']} (측정 {r['measured']} / 기준 {r['threshold']}, 안내서 {r['clause']}조)"
                for r in s["checks"] if r["verdict"] == "CRITICAL"]
        return {"status": "escalated",
                "reply": f"(자동 안내 보류) CRITICAL 판정: {'; '.join(crit)}. 사용자 안전 위험이 있어 {config.HANDOFF_TO}에게 넘겼습니다. (이관은 모사)"}

    async def research(s):
        start = perf_counter()
        log.emit("node", name="research")
        prompt = f"[개발자 원문]\n{s['message']}"
        if s.get("checks"):
            not_passed = [f"{r['check_id']} {r['name']} {r['verdict']} (안내서 {r['clause']}조)"
                          for r in s["checks"] if r["verdict"] not in ("PASS", "N_A")]
            prompt += (f"\n\n[이미 확정된 서버 판정 — 다시 판정하지 말 것]\n빌드 {s['build_id']} · "
                       f"{config.PLATFORMS[s['platform']]} · 종합 {s['overall']}\n미통과: {', '.join(not_passed) or '없음'}"
                       "\n\n문서 워커에게는 미통과 항목의 근거 조항을, 필요하면 시스템 워커에게는 빌드·제출 정보를 확인하세요.")
        facts = await investigate(prompt)
        log.emit("research", seconds=round(perf_counter()-start, 3), facts=facts)
        return {"facts": facts}

    async def select_style(s):
        sid, text, why = config.choose_style(s["valence"], s["arousal"], s["control"], s["uncertain"],
                                             s.get("days_left"), s.get("submission_count"), len(s.get("fixed_since_last") or []))
        log.emit("node", name="select_style")
        log.emit("style", style_id=sid, reason=why, style=text)
        return {"style_id": sid, "style": text, "style_reason": why}

    async def write(s):
        start = perf_counter()
        table = verdict_table(s["checks"], s["platform"]) if s.get("checks") else ""
        situation = []
        if s.get("days_left") is not None:
            situation.append(f"등록된 마감까지 {s['days_left']}일 남음")
        if s.get("submission_count"):
            situation.append(f"{s['submission_count']}번째 제출")
        if s.get("fixed_since_last"):
            situation.append(f"지난 제출 대비 새로 통과: {', '.join(s['fixed_since_last'])}")
        # 사실 근거와 응대 지침을 별도 구획으로 전달 (9장). 판정표는 아래에서 코드가 그대로 붙임
        prompt = (f"[판정표: 서버 계산, 바꾸거나 다시 쓰지 말 것]\n{table or '(빌드 검사 없음)'}"
                  f"\n\n[조사 근거: 안내서 조항·시스템 조회]\n{s.get('facts', '')}"
                  f"\n\n[상황 사실: 시스템 값]\n{'; '.join(situation) or '없음'}"
                  f"\n\n[응대 지침: 설명 방식만 바꿈. 사실·판정의 근거가 아님]\n{s['style']}"
                  f"\n감정 추정={s['emotion']} (쾌불쾌 {s['valence']}, 각성 {s['arousal']}, 통제감 {s['control']}), 불확실={s['uncertain']}"
                  f"\n\n[개발자 원문]\n{s['message']}"
                  "\n\n판정표 아래에 이어 붙일 설명 문장만 쓰세요.")
        text, hits, removed = apply_guardrail(await writer(prompt))
        reply = f"{table}\n\n{text}" if table else text
        log.emit("node", name="write")
        log.emit("write", seconds=round(perf_counter()-start, 3), style_id=s["style_id"], guard_hits=hits,
                 guard_removed=removed, reply=reply)
        return {"reply": reply, "guard_hits": hits}

    async def approve(s):
        decision = interrupt({"draft": s["reply"], "notice": f"{config.HANDOFF_TO}의 안내문 승인 모사. 실제 발송·제출은 없음"})
        if decision not in ("approve", "reject"):
            raise ValueError("승인값은 approve 또는 reject")
        log.emit("node", name="approve")
        log.emit("approval", decision=decision)
        return {"status": "approved_mock" if decision == "approve" else "rejected_mock"}

    b = StateGraph(State)
    nodes = [("analyze", analyze), ("handoff", handoff), ("ask_info", ask_info), ("dispatch", dispatch),
             ("verify", verify), ("escalate", escalate), ("research", research), ("select_style", select_style),
             ("write", write), ("approve", approve)]
    nodes += [(AREA_NODE[a], make_area_node(a)) for a in config.AREAS]
    for name, fn in nodes:
        b.add_node(name, fn)
    b.add_edge(START, "analyze")
    b.add_conditional_edges("analyze", route_analyze, ["handoff", "ask_info", "dispatch", "research"])
    b.add_conditional_edges("dispatch", route_dispatch, list(AREA_NODE.values()) + ["verify"])
    for node in AREA_NODE.values():
        b.add_edge(node, "dispatch")  # 영역마다 dispatch로 복귀 (반복, 6장 C)
    b.add_conditional_edges("verify", route_verify, ["dispatch", "escalate", "ask_info", "research"])
    for name in ("handoff", "ask_info", "escalate"):
        b.add_edge(name, END)
    b.add_edge("research", "select_style")
    b.add_edge("select_style", "write")
    b.add_edge("write", "approve")
    b.add_edge("approve", END)
    return b.compile(checkpointer=InMemorySaver())  # 종료하면 소멸. 재개 시 중단 노드 처음부터 실행


AREA_CHECKS = {"performance": ["1.1", "1.2"], "visual_safety": ["2.1", "2.2"], "comfort": ["3.1", "3.2"]}


def unpack(result):
    """MCP 도구 결과(dict·JSON 글·텍스트 블록)를 dict로."""
    if isinstance(result, dict):
        return result
    if isinstance(result, str):
        return json.loads(result)
    for block in result:
        if isinstance(block, dict) and block.get("type") == "text":
            return json.loads(block["text"])
    raise ValueError(f"도구 결과 형식 확인 필요: {type(result).__name__}")


class MCPInspector:
    """verify 노드가 쓰는 서버 직접 조회 (워커에게는 주지 않는 도구)."""
    def __init__(self, tools, log):
        self.tools, self.log = tools, log

    async def report(self, build_id, platform):
        return unpack(await self.tools["get_check_report"].ainvoke({"build_id": build_id, "platform": platform},
                                                                   config={"callbacks": [self.log]}))

    async def submission(self, build_id):
        return unpack(await self.tools["get_submission_info"].ainvoke({"build_id": build_id},
                                                                      config={"callbacks": [self.log]}))


@asynccontextmanager
async def create_runtime(log):
    load_dotenv(config.ROOT / ".env")
    model = ChatGoogleGenerativeAI(model=config.MODEL, temperature=0.0)
    Analysis = create_model(
        "Analysis",
        emotion=(Literal[tuple(config.EMOTIONS)], Field(description="텍스트에 나타난 감정의 작업용 라벨. 중립은 명확한 감정 표현이 없음")),
        valence=(Literal[tuple(config.VALENCE)], Field(description="쾌·불쾌: 표현된 감정이 불쾌/중립/유쾌 중 어디인가. 감정 표현이 없으면 중립")),
        arousal=(Literal[tuple(config.AROUSAL)], Field(description="각성: 다급함·흥분·강한 표현이면 높음, 가라앉음·체념·담담함이면 낮음")),
        control=(Literal[tuple(config.CONTROL)], Field(description="통제감: 스스로 해결할 수 있다고 느끼는 표현(근거 요구·따짐)이면 높음, 막막함·어쩔 줄 모름이면 낮음, 단서 없으면 알 수 없음")),
        uncertain=(bool, Field(description="문맥이 부족하거나 단서가 상충해 감정 추정이 불확실하면 true. 중립과 별개")),
        evidence=(str, Field(description="원문에서 짧게 인용한 감정 표현. 없으면 빈 문자열")),
        handoff=(bool, Field(description=config.HANDOFF_RULE)),
        intent=(Literal["doc_only", "system_only", "build_check"],
                Field(description="doc_only=출시 기준만 묻는 질문, system_only=빌드의 제출·마감 등 정보만 묻는 질문, build_check=빌드를 검사하거나 출시 가능 여부를 묻는 질문")),
        build_id=(str, Field(description="원문에 있는 빌드 ID(예: XR-002). 없으면 빈 문자열. 지어내지 말 것")),
        platform=(Literal["quest", "androidxr", "none"], Field(description="원문의 대상 플랫폼. Meta Quest·퀘스트=quest, Android XR·Galaxy XR=androidxr, 없으면 none")),
        areas=(list[Literal[tuple(config.AREAS)]], Field(description="특정 영역만 요청했으면 그 영역(performance=성능·프레임·크래시, visual_safety=점멸·플래시, comfort=멀미·회전·이동). 전체 검사면 빈 목록")),
    )
    structured = model.with_structured_output(Analysis)
    analyzer = RunnableLambda(lambda message: "XR 개발자의 메시지에서 감정 단서와 업무 요청을 구분해 분석하세요. "
                              "감정은 표현에서만 추정하고, 이관 여부는 감정과 별개로 판단하세요.\n\n" + message) | structured

    async with MCPAdapter(config.ROOT / "mcp_server.py") as adapter:
        tools = {t.name: t for t in await adapter.list_tools()}
        needed = {a["tool"] for a in config.AREAS.values()} | config.LOOKUP_TOOLS | config.VERIFY_TOOLS
        if not needed <= set(tools):
            raise ValueError(f"MCP 서버에 없는 도구: {sorted(needed - set(tools))}. 서버 도구명과 config를 맞추세요.")
        log.emit("mcp_connected", tools=sorted(tools))

        async def ask(agent, message):
            try:
                result = await agent.ainvoke({"messages": [{"role": "user", "content": message}]},
                                             config={"callbacks": [log], "recursion_limit": config.AGENT_LIMIT})
            except GraphRecursionError:
                # 워커가 도구를 한도까지 반복 호출한 경우(비교 실험 T09b에서 실제 발생): 그래프 전체를 멈추지 않고
                # "확인 못 함"으로 보고 → 판정은 서버 판정표(verify)에 이미 있으므로 안내는 계속할 수 있음
                log.emit("agent_limit", limit=config.AGENT_LIMIT)
                return f"(워커 도구 반복 한도 {config.AGENT_LIMIT} 초과로 이 조사는 완료하지 못함. 추측하지 말 것)"
            return result["messages"][-1].text

        # 검사 갈래: 영역마다 그 영역의 검사 도구 1개만 쥔 시스템 워커 (도구 허용 목록 = 권한 최소화)
        area_agents = {
            area: create_agent(model, tools=[tools[spec["tool"]]], system_prompt=(
                f"당신은 {config.SYSTEM_ROLE}입니다. 주어진 빌드와 플랫폼으로 {spec['tool']} 도구를 한 번 호출하고, "
                "도구 결과의 판정(PASS·WARN·FAIL·CRITICAL·NEED_EVIDENCE·N_A)과 측정값을 그대로 두 줄 이내로 보고하세요. "
                "판정을 바꾸거나 지어내지 마세요."))
            for area, spec in config.AREAS.items()}

        async def area_worker(area, build_id, platform):
            label = config.AREAS[area]["label"]
            return await ask(area_agents[area], f"빌드 {build_id}를 {config.PLATFORMS[platform]}(platform={platform}) 기준으로 {label} 검사해 주세요.")

        policy_agent = create_agent(model, tools=[search_guideline], system_prompt=(
            f"당신은 {config.POLICY_ROLE}입니다. 반드시 안내서를 검색해(검색은 최대 2회) 관련 조항 번호와 요지를 세 줄 이내로 보고하세요. "
            "관련 조항이 없으면 없다고 쓰세요. 안내문은 쓰지 마세요."))
        system_agent = create_agent(model, tools=[tools[n] for n in sorted(config.LOOKUP_TOOLS)], system_prompt=(
            f"당신은 {config.SYSTEM_ROLE}입니다. 도구로 조회한 값만 보고하세요. ID를 지어내지 말고 없으면 추가 정보가 필요하다고 쓰세요."))

        @tool
        async def ask_policy_agent(request: str) -> str:
            """문서 워커에게 출시 기준 조항을 물어본다."""
            return await ask(policy_agent, request)

        @tool
        async def ask_system_agent(request: str) -> str:
            """시스템 워커에게 빌드 정보·제출 이력을 물어본다. 원문의 빌드 ID를 함께 넘긴다."""
            return await ask(system_agent, request)

        ask_policy_agent.description = config.POLICY_WHEN
        ask_system_agent.description = config.SYSTEM_WHEN + ". 원문의 빌드 ID를 함께 전달한다."
        supervisor = create_agent(model, tools=[ask_policy_agent, ask_system_agent], system_prompt=(
            f"당신은 {config.SERVICE} 조사 감독입니다. 필요한 워커에게만 물어보세요. 기준 근거는 문서 워커, 빌드·제출 정보는 시스템 워커에게 "
            "확인하고 조항 번호와 조회값을 보존해 보고하세요. 이미 확정된 서버 판정은 다시 판정하지 마세요. 안내문은 쓰지 마세요."))
        writer_agent = create_agent(model, tools=[], system_prompt=(
            f"당신은 {config.SERVICE} 안내문 작성 담당입니다. 응대 지침은 설명 방식에만 적용하고 사실·판정·기준은 바꾸지 마세요.\n"
            + "\n".join(config.WRITER_RULES)))

        async def investigate(prompt):
            return await ask(supervisor, prompt)

        async def writer(prompt):
            return await ask(writer_agent, prompt)

        yield build_graph(analyzer, area_worker, MCPInspector(tools, log), investigate, writer, log)


async def run(args):
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "_" + uuid4().hex[:6]
    output = config.ROOT / "results"
    output.mkdir(exist_ok=True)
    log = Log(output / f"{run_id}.jsonl")
    message = args.message if args.message else config.CASES[args.case]
    log.emit("start", mode="real_api", run_id=run_id, case=args.case, model=config.MODEL, message=message)
    start = perf_counter()
    async with create_runtime(log) as graph:
        cfg = {"configurable": {"thread_id": run_id}, "recursion_limit": config.GRAPH_LIMIT}
        out = await graph.ainvoke({"message": message}, cfg)
        if "__interrupt__" in out:
            log.emit("paused", draft=out["reply"], approval_target="안내문만, 실제 발송 없음")
            if args.decision == "pause":
                log.emit("finish", status="paused_memory_only", seconds=round(perf_counter()-start, 3))
                return  # 프로세스 종료로 상태 소멸. 영구 대기 서비스가 아님
            out = await graph.ainvoke(Command(resume=args.decision), cfg)
        log.emit("finish", status=out["status"], path=log.path_taken(), **log.counts(), reply=out["reply"],
                 seconds=round(perf_counter()-start, 3))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", choices=list(config.CASES), default="T03")
    parser.add_argument("--message", help="가상 개발자 문장 직접 입력")
    parser.add_argument("--decision", choices=["approve", "reject", "pause"], default="approve")
    asyncio.run(run(parser.parse_args()))
