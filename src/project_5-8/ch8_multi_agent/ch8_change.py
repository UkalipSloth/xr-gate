"""
8장 바꿔 보기 코드 — 담당 · 감독 · 흐름 설정을 바꿔 가며 협업이 어떻게 달라지는지 관찰하기

ch8_multi_agent.py 블록 C(분석 → 이관 | 감독형 조사 → 답장 → 사람 승인)와 동작은 같음
  - 바꿔 볼 값을 모두 맨 위 [바꿔 보기 설정]에 모아 둠. 아래 코드는 고치지 않음
  - 한 번에 하나만 바꿈. 실험 번호는 원고 8-5 표의 번호와 같음
  - 출력에서 볼 것: [감독이 부른 담당] · [조사 결과] · 최종 상태

실행 전: pip install "langchain[mcp]", .env (Vertex AI 키), order_server.py · policy_rag.py · data/ 가 같은 폴더에
"""

import asyncio
from pathlib import Path
from typing import Literal
from typing_extensions import TypedDict

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter
from langchain.tools import tool
from langchain_community.document_loaders import PyMuPDFLoader, TextLoader
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel, Field

from policy_rag import search_policy

# ===========================================================================
# [바꿔 보기 설정] — 이 칸만 고침. 한 번에 하나만 바꾸고, 끝나면 원래 값으로
# ===========================================================================
ORDER_TOOL_DESCRIPTION = ("주문 담당에게 주문 상태 · 배송 완료일 · 배송 후 지난 일수를 물어본다. "
                          "메일에 주문번호(예: A1002)가 있으면 반드시 쓰고, 함께 넘긴다.")  # [실험 1 · 블록 B] "주문 담당에게 물어본다."로

ORDER_AGENT_CAN_REFUND = False  # [실험 2 · 블록 B] True면 주문 담당에게 환불 접수 도구까지 줌 (권한 최소화 깨기)

USE_SUPERVISOR = True  # [실험 3 · 블록 A ↔ B] False면 감독 없이 규정 담당 → 주문 담당을 '항상' 차례로 부름 (고정 순서형)

# [실험 4 · 블록 C] 담당 추가 (그래프는 그대로) — 5장에서 만든 규정을 맡는 담당을 감독 팀에 넣음
NEW_POLICY_FILE = ""  # 예: "data/membership_guide.pdf" (연습용 완성 예시) / "data/my_policy.pdf" (5장에서 만든 내 규정)
NEW_POLICY_TOPICS = "회원 등급 기준 · 무료 배송 조건 · 적립금 · 생일 쿠폰"  # 감독이 언제 이 담당을 부를지 정하는 설명

TEST_EMAILS = [
    "A1002 머그컵 세트가 또 깨져서 왔어요. 벌써 두 번째네요. 정말 실망입니다.",  # 규정 + 주문
    "파손된 상품은 교환 신청할 때 뭘 준비해야 하나요?",  # 규정만
    "세 번째 파손입니다. 해결 안 되면 소비자원에 신고하고 변호사와 상의하겠습니다.",  # 이관
    # "골드 회원은 얼마 이상 사면 무료 배송인가요?",   # [실험 4] 새 담당만 (내 규정이면 그 규정의 질문으로)
]
# ===========================================================================

load_dotenv()
model = ChatGoogleGenerativeAI(model="gemini-3.8-flash", temperature=0.0)
SERVER = Path("order_server.py")


async def ask(agent, text: str) -> str:
    r = await agent.ainvoke({"messages": [{"role": "user", "content": text}]})
    return r["messages"][-1].text


def make_doc_search(path: str):
    """규정 파일 하나를 검색하는 도구를 만듦 (5장 Load → Split → Embed → Store). .pdf · .txt 모두 됨"""
    docs = PyMuPDFLoader(path).load() if path.endswith(".pdf") else TextLoader(path, encoding="utf-8").load()
    chunks = RecursiveCharacterTextSplitter(chunk_size=200, chunk_overlap=40).split_documents(docs)
    store = InMemoryVectorStore.from_documents(chunks, embedding=GoogleGenerativeAIEmbeddings(model="gemini-embedding-001"))
    label = Path(path).stem

    @tool
    def search_new_policy(query: str) -> str:
        """새 규정 문서를 검색합니다."""
        return "\n\n".join(f"[{label}] {d.page_content}" for d in store.similarity_search(query, k=3))
    return search_new_policy


policy_agent = create_agent(
    model, tools=[search_policy],
    system_prompt="당신은 CS 규정 담당입니다. search_policy로 규정을 찾아 [매뉴얼 N쪽] 출처와 함께 세 줄 이내로 보고하세요. 답장은 쓰지 마세요.",
)
writer_agent = create_agent(
    model, tools=[],
    system_prompt=("당신은 CS 답장 담당입니다. 주어진 [조사 결과]만 근거로 다섯 문장 이내의 답장을 쓰세요. "
                   "고객이 화나거나 속상해하면 첫 문장은 공감. 환불 · 쿠폰은 확정하지 말고 '승인 후 안내'로 쓰세요."),
)


class TeamState(TypedDict):
    email: str
    legal_threat: bool
    facts: str
    reply: str
    status: str


class Analysis(BaseModel):
    emotion: Literal["분노", "불안", "슬픔", "중립", "만족"] = Field(description="가장 강한 감정")
    legal_threat: bool = Field(description="소송 · 변호사 · 고소 · 신고 등 법적 조치를 언급하면 true")


analyzer = model.with_structured_output(Analysis)


async def main():
    async with MCPAdapter(SERVER) as adapter:
        all_tools = await adapter.list_tools()
        order_tools = all_tools if ORDER_AGENT_CAN_REFUND else [t for t in all_tools if t.name != "request_refund"]
        print("주문 담당의 도구:", [t.name for t in order_tools])
        order_agent = create_agent(
            model, tools=order_tools,
            system_prompt="당신은 주문 조회 담당입니다. 도구로 주문 상태 · 배송 완료일 · 배송 후 지난 일수를 확인해 두 줄 이내로 보고하세요.",
        )

        @tool
        async def ask_policy_agent(request: str) -> str:
            """규정 담당에게 환불 · 교환 · 파손 · 배송 · 응대 규정을 물어본다."""
            return await ask(policy_agent, request)

        async def _ask_order(request: str) -> str:
            return await ask(order_agent, request)
        ask_order_agent = tool("ask_order_agent", description=ORDER_TOOL_DESCRIPTION)(_ask_order)  # [실험 2] 설명을 설정 값으로

        team = [ask_policy_agent, ask_order_agent]
        rules = ["직접 추측하지 말고 필요한 담당에게만 물어보세요.",
                 "주문번호가 있으면 반드시 ask_order_agent에게도 물어보세요.",
                 "답장은 쓰지 말고, 마지막에 '규정:'과 '주문:' 두 줄로 조사 결과를 정리하세요."]  # ch8_multi_agent.py 블록 B와 같음
        if NEW_POLICY_FILE:  # [실험 4]
            new_agent = create_agent(
                model, tools=[make_doc_search(NEW_POLICY_FILE)],
                system_prompt="당신은 새 규정 담당입니다. 찾은 내용을 출처와 함께 두 줄 이내로 보고하세요. 답장은 쓰지 마세요.",
            )

            async def _ask_new(request: str) -> str:
                return await ask(new_agent, request)
            team.append(tool("ask_new_policy_agent", description=f"새 규정 담당에게 {NEW_POLICY_TOPICS}을(를) 물어본다.")(_ask_new))
            rules.append("새 규정 질문은 ask_new_policy_agent에게 물어보고, 정리에 '새 규정:' 줄을 추가하세요.")
            print("감독 팀:", [t.name for t in team])
        supervisor = create_agent(model, tools=team, system_prompt="당신은 CS 조사 감독입니다.\n" + "\n".join(f"- {r}" for r in rules))

        async def research(state: TeamState) -> dict:
            if not USE_SUPERVISOR:  # [실험 6] 고정 순서형 — 필요 없어도 둘 다 부름
                facts = f"규정: {await ask(policy_agent, state['email'])}\n주문: {await ask(order_agent, state['email'])}"
                print("  [고정 순서] 규정 담당 → 주문 담당 (항상)")
            else:
                r = await supervisor.ainvoke({"messages": [{"role": "user", "content": state["email"]}]})
                called = [c["name"] for m in r["messages"] for c in (getattr(m, "tool_calls", None) or [])]
                print(f"  [감독이 부른 담당] {called or '없음'}")
                facts = r["messages"][-1].text
            print(f"  [조사 결과] {facts}")
            return {"facts": facts}

        async def analyze(state: TeamState) -> dict:
            r = await analyzer.ainvoke(f"다음 고객 메일을 분석하세요.\n\n{state['email']}")
            print(f"  [분석] {r.emotion}, 법적 언급={r.legal_threat}")
            return {"legal_threat": r.legal_threat}

        async def escalate(state: TeamState) -> dict:
            print("  [이관] 사람 상담원에게 넘김 — 감독 · 담당은 부르지 않음")
            return {"status": "escalated"}

        async def write(state: TeamState) -> dict:
            reply = await ask(writer_agent, f"[조사 결과]\n{state['facts']}\n\n[고객 메일]\n{state['email']}")
            print(f"  [답장 담당] {reply[:100]}...")
            return {"reply": reply}

        async def approve(state: TeamState) -> dict:
            decision = interrupt({"draft": state["reply"]})
            return {"status": "sent" if decision == "approve" else "rejected"}

        b = StateGraph(TeamState)
        for name, fn in [("analyze", analyze), ("escalate", escalate), ("research", research),
                         ("write", write), ("approve", approve)]:
            b.add_node(name, fn)
        b.add_edge(START, "analyze")
        b.add_conditional_edges("analyze", lambda s: "escalate" if s["legal_threat"] else "research", ["escalate", "research"])
        b.add_edge("escalate", END)
        b.add_edge("research", "write")
        b.add_edge("write", "approve")
        b.add_edge("approve", END)
        graph = b.compile(checkpointer=InMemorySaver())

        for i, email in enumerate(TEST_EMAILS):
            print(f"\n▶ {email}")
            config = {"configurable": {"thread_id": f"change-{i}"}}
            out = await graph.ainvoke({"email": email}, config=config)
            if "__interrupt__" in out:
                out = await graph.ainvoke(Command(resume="approve"), config=config)
            print("  최종 상태:", out["status"])


asyncio.run(main())
