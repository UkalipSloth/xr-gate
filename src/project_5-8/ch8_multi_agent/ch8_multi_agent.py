"""
8장. 인지감성 멀티 AI 에이전트 시스템 — 역할을 나눈 에이전트들이 협업

서비스: CS 이메일 도우미 (한빛몰)
  7장까지  에이전트 하나가 규정 검색 · 주문 조회 · 답장을 다 함 → 지시가 길어지고 놓침
  8장      담당을 나눔: 규정 담당(5장 RAG) · 주문 담당(7장 MCP) · 답장 담당, 흐름은 6장 LangGraph

블록 (위에서부터 차례로 쌓아 감)
  A  고정 순서형   노드 안에 에이전트: 규정 담당 → 답장 담당 (순서는 코드가 정함)     8-2
  B  감독형       감독이 규정 담당 · 주문 담당을 '도구'로 골라 부름                 8-3
  C  통합         분석 → (법적 언급이면 이관) → 감독형 조사 → 답장 → 사람 승인       8-4
                  = 프로젝트 기본 틀

실행 방법: 맨 위 STEP을 실행할 블록 글자로 바꾸고 실행 (그 블록까지 실행하고 멈춤)
실행 전: pip install "langchain[mcp]", .env (Vertex AI 키), order_server.py · policy_rag.py · data/ 가 같은 폴더에
"""

import asyncio
from pathlib import Path
from typing import Literal
from typing_extensions import TypedDict

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter  # 7장
from langchain.tools import tool
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import InMemorySaver  # 6장 D
from langgraph.graph import END, START, StateGraph  # 6장
from langgraph.types import Command, interrupt  # 6장 D
from pydantic import BaseModel, Field

from policy_rag import search_policy  # 5장 RAG 도구

STEP = "C"  # 여기까지 실행: "A" ~ "C"

load_dotenv()
model = ChatGoogleGenerativeAI(model="gemini-3.8-flash", temperature=0.0)
SERVER = Path("order_server.py")


def stop_after(block):
    if block == STEP:
        raise SystemExit(f"\n--- STEP '{STEP}'까지 실행함 ---")


async def ask(agent, text: str) -> str:
    """에이전트에게 한 번 묻고 마지막 답만 돌려줌 — 담당 안의 도구 호출 과정은 밖에 안 보임"""
    r = await agent.ainvoke({"messages": [{"role": "user", "content": text}]})
    return r["messages"][-1].text


# ---------------------------------------------------------------------------
# 담당 에이전트 — 각자 짧은 지시 · 자기 도구만 (A · B · C가 함께 씀)
# ---------------------------------------------------------------------------
policy_agent = create_agent(
    model, tools=[search_policy],
    system_prompt="당신은 CS 규정 담당입니다. search_policy로 규정을 찾아 [매뉴얼 N쪽] 출처와 함께 세 줄 이내로 보고하세요. 답장은 쓰지 마세요.",
)
writer_agent = create_agent(
    model, tools=[],
    system_prompt=(
        "당신은 CS 답장 담당입니다. 주어진 [조사 결과]만 근거로 다섯 문장 이내의 답장을 쓰세요. "
        "고객이 화나거나 속상해하면 첫 문장은 공감. 환불 · 쿠폰은 확정하지 말고 '승인 후 안내'로 쓰세요."
    ),
)


class TeamState(TypedDict):  # 담당끼리 결과를 넘기는 공책 (= 전달 방식)
    email: str
    legal_threat: bool  # C
    facts: str  # 조사 결과
    reply: str
    status: str  # C: sent / rejected / escalated


async def write(state: TeamState) -> dict:
    reply = await ask(writer_agent, f"[조사 결과]\n{state['facts']}\n\n[고객 메일]\n{state['email']}")
    print(f"  [답장 담당] {reply[:80]}...")
    return {"reply": reply}


async def main():
    # =======================================================================
    # A. 고정 순서형 — 노드 안에 에이전트 (8-2)
    # =======================================================================
    print("=== A. 고정 순서형: 규정 담당 → 답장 담당 ===")

    async def policy(state: TeamState) -> dict:
        note = await ask(policy_agent, state["email"])  # 노드 안에서 에이전트를 부름
        print(f"  [규정 담당] {note}")
        return {"facts": note}

    builder = StateGraph(TeamState)
    builder.add_node("policy", policy)
    builder.add_node("write", write)
    builder.add_edge(START, "policy")  # 순서는 코드(엣지)가 정함
    builder.add_edge("policy", "write")
    builder.add_edge("write", END)
    graph_a = builder.compile()
    await graph_a.ainvoke({"email": "받은 지 12일 된 전기포트가 작동을 안 해요. 환불 되나요?"})
    stop_after("A")

    async with MCPAdapter(SERVER) as adapter:  # 7장 MCP 서버 연결 (B · C에서 씀)
        order_tools = [t for t in await adapter.list_tools() if t.name != "request_refund"]  # 조회 도구만 (권한 최소화)
        order_agent = create_agent(
            model, tools=order_tools,
            system_prompt="당신은 주문 조회 담당입니다. 도구로 주문 상태 · 배송 완료일 · 배송 후 지난 일수를 확인해 두 줄 이내로 보고하세요.",
        )

        # ===================================================================
        # B. 감독형 — 담당 에이전트를 도구로 감싸 감독에게 (8-3)
        # ===================================================================
        @tool
        async def ask_policy_agent(request: str) -> str:
            """규정 담당에게 환불 · 교환 · 파손 · 배송 · 응대 규정을 물어본다."""
            return await ask(policy_agent, request)

        @tool
        async def ask_order_agent(request: str) -> str:
            """주문 담당에게 주문 상태 · 배송 완료일 · 배송 후 지난 일수를 물어본다. 메일에 주문번호(예: A1002)가 있으면 반드시 쓰고, 함께 넘긴다."""
            return await ask(order_agent, request)

        supervisor = create_agent(
            model, tools=[ask_policy_agent, ask_order_agent],  # 5장 Agentic RAG와 같은 구조 — 도구 자리에 '에이전트'
            system_prompt=(
                "당신은 CS 조사 감독입니다. 직접 추측하지 말고 필요한 담당에게만 물어보세요. "
                "주문번호가 있으면 반드시 ask_order_agent에게도 물어보세요. 답장은 쓰지 말고, "
                "마지막에 '규정:'과 '주문:' 두 줄로 조사 결과를 정리하세요."
            ),
        )

        async def research(state: TeamState) -> dict:
            r = await supervisor.ainvoke({"messages": [{"role": "user", "content": state["email"]}]})
            called = [c["name"] for m in r["messages"] for c in (getattr(m, "tool_calls", None) or [])]
            print(f"  [감독이 부른 담당] {called or '없음'}")
            print(f"  [조사 결과] {r['messages'][-1].text}")
            return {"facts": r["messages"][-1].text}

        print("\n=== B. 감독형: 감독이 담당을 고름 ===")
        for email in ["A1002로 산 머그컵 세트가 마음에 안 들어요. 환불 되나요?",  # 규정 + 주문
                      "파손된 상품은 교환 신청할 때 뭘 준비해야 하나요?"]:  # 규정만
            print(f"\n▶ {email}")
            await research({"email": email})
        stop_after("B")

        # ===================================================================
        # C. 통합 — 규칙은 고정 그래프, 조사는 감독형 (8-4)
        # ===================================================================
        class Analysis(BaseModel):
            emotion: Literal["분노", "불안", "슬픔", "중립", "만족"] = Field(description="가장 강한 감정")
            legal_threat: bool = Field(description="소송 · 변호사 · 고소 · 신고 등 법적 조치를 언급하면 true")

        analyzer = model.with_structured_output(Analysis)

        async def analyze(state: TeamState) -> dict:  # [감성] 6장 B
            r = await analyzer.ainvoke(f"다음 고객 메일을 분석하세요.\n\n{state['email']}")
            print(f"  [분석] {r.emotion}, 법적 언급={r.legal_threat}")
            return {"legal_threat": r.legal_threat}

        async def escalate(state: TeamState) -> dict:  # [감성 → 행동] 매뉴얼 4.3
            print("  [이관] 사람 상담원에게 넘김 — 감독 · 담당은 부르지 않음")
            return {"status": "escalated"}

        async def approve(state: TeamState) -> dict:  # 6장 D
            decision = interrupt({"draft": state["reply"]})
            return {"status": "sent" if decision == "approve" else "rejected"}

        builder = StateGraph(TeamState)
        for name, fn in [("analyze", analyze), ("escalate", escalate), ("research", research),
                         ("write", write), ("approve", approve)]:
            builder.add_node(name, fn)
        builder.add_edge(START, "analyze")
        builder.add_conditional_edges("analyze", lambda s: "escalate" if s["legal_threat"] else "research",
                                      ["escalate", "research"])  # 반드시 지킬 규칙 → 코드가 강제
        builder.add_edge("escalate", END)
        builder.add_edge("research", "write")  # research 노드 안 = 감독형 팀 (B)
        builder.add_edge("write", "approve")
        builder.add_edge("approve", END)
        graph_c = builder.compile(checkpointer=InMemorySaver())

        print("\n=== C. 통합 ===")
        for i, email in enumerate(["A1002 머그컵 세트가 또 깨져서 왔어요. 벌써 두 번째네요. 정말 실망입니다.",
                                   "세 번째 파손입니다. 해결 안 되면 소비자원에 신고하고 변호사와 상의하겠습니다."]):
            print(f"\n▶ {email}")
            config = {"configurable": {"thread_id": f"mail-{i}"}}
            out = await graph_c.ainvoke({"email": email}, config=config)
            if "__interrupt__" in out:  # 사람 승인 대기
                out = await graph_c.ainvoke(Command(resume="approve"), config=config)
            print("  최종 상태:", out["status"])
        stop_after("C")


asyncio.run(main())
