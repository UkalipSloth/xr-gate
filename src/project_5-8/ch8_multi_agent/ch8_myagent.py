"""
8장 응용 코드 — 나만의 멀티 에이전트 팀 (AI와 함께 바꾸는 실습용) = 프로젝트 출발점

ch8_multi_agent.py 블록 C를 '바꾸기 쉬운 틀'로 정리한 것. 지금은 한빛몰 CS 팀으로 동작함
  흐름(고정): 분석 → (사람에게 넘길 신호면 넘김 | 감독형 조사 → 작성 → 사람 승인)
  조사 팀(바뀜): TEAM 목록의 담당들 — 담당 = 이름 · 역할 · 언제 부르나 · 문서 파일
  - [바꿀 자리] 설정 칸만 바꾸면 다른 서비스의 팀이 됨. 담당은 TEAM에 한 줄 추가하면 늘어남
  - 이 파일을 AI에게 첨부하고 원고 8-5의 프롬프트로 바꿔 달라고 함
  - 담당은 모두 '문서 검색 담당'임. MCP 서버 담당은 ch8_multi_agent.py의 주문 담당을 참고해 추가 (선택)

실행 전: .env (Vertex AI 키), TEAM의 문서 파일이 data/ 폴더에
"""

import asyncio
from pathlib import Path
from typing_extensions import TypedDict

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain_core.tools import StructuredTool
from langchain_community.document_loaders import PyMuPDFLoader, TextLoader
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel, Field, create_model

# ===========================================================================
# [바꿀 자리] 서비스 · 팀 설정
# ===========================================================================
SERVICE = "한빛몰 CS"
USER = "고객"

HANDOFF_SIGNAL = "소송 · 변호사 · 고소 · 신고 등 법적 조치를 언급하면 true"  # 사람에게 넘길 신호
HANDOFF_TO = "사람 상담원"

TEAM = [  # 조사 담당들 — 한 줄 = 담당 하나 (name은 영어 · 밑줄만)
    {"name": "policy", "role": "CS 규정 담당", "when": "환불 · 교환 · 파손 · 배송 · 응대 규정이 필요할 때",
     "file": "data/cs_policy_manual.pdf"},
    {"name": "benefit", "role": "회원 혜택 담당", "when": "회원 등급 기준 · 무료 배송 조건 · 적립금 · 생일 쿠폰이 필요할 때",
     "file": "data/membership_guide.pdf"},
]

WRITER_RULES = [  # 작성 담당 규칙
    "주어진 [조사 결과]만 근거로 다섯 문장 이내로 쓴다.",
    "상대가 화나거나 속상해하면 첫 문장은 공감한다.",
    "환불 · 쿠폰은 확정하지 말고 '승인 후 안내'로 쓴다.",
]

TEST_MESSAGES = [  # ① 담당 하나 ② 담당 여럿 ③ 사람에게 넘길 메시지
    "골드 회원은 얼마 이상 사면 무료 배송인가요?",
    "저 VIP인데 받은 지 10일 된 상품도 환불되죠?",
    "세 번째 파손입니다. 해결 안 되면 소비자원에 신고하고 변호사와 상의하겠습니다.",
]
# ===========================================================================

load_dotenv()
model = ChatGoogleGenerativeAI(model="gemini-3.8-flash", temperature=0.0)
embeddings = GoogleGenerativeAIEmbeddings(model="gemini-embedding-001")


async def ask(agent, text: str) -> str:
    r = await agent.ainvoke({"messages": [{"role": "user", "content": text}]})
    return r["messages"][-1].text


def build_member(m: dict):
    """설정 한 줄 → 검색 도구 + 담당 에이전트 + 감독용 도구 (8-3과 같은 구조)"""
    path = m["file"]
    docs = PyMuPDFLoader(path).load() if path.endswith(".pdf") else TextLoader(path, encoding="utf-8").load()
    chunks = RecursiveCharacterTextSplitter(chunk_size=200, chunk_overlap=40).split_documents(docs)
    store = InMemoryVectorStore.from_documents(chunks, embedding=embeddings)
    label = Path(path).stem

    def search(query: str) -> str:
        return "\n\n".join(f"[{label}] {d.page_content}" for d in store.similarity_search(query, k=3))
    search_tool = StructuredTool.from_function(search, name=f"search_{m['name']}", description=f"{m['role']}의 문서를 검색한다.")

    agent = create_agent(model, tools=[search_tool],
                         system_prompt=f"당신은 {m['role']}입니다. 검색 도구로 찾아 [문서명] 출처와 함께 세 줄 이내로 보고하세요. 답장은 쓰지 마세요.")

    async def call(request: str) -> str:
        return await ask(agent, request)
    return StructuredTool.from_function(coroutine=call, name=f"ask_{m['name']}_agent",
                                        description=f"{m['role']}에게 물어본다. {m['when']} 부른다.")


team_tools = [build_member(m) for m in TEAM]
supervisor = create_agent(
    model, tools=team_tools,
    system_prompt=(f"당신은 {SERVICE} 조사 감독입니다. 직접 추측하지 말고 필요한 담당에게만 물어보세요. "
                   "답장은 쓰지 말고, 마지막에 담당별로 한 줄씩 조사 결과를 정리하세요."),
)
writer = create_agent(model, tools=[], system_prompt=f"당신은 {SERVICE} 답장 담당입니다.\n" + "\n".join(f"- {r}" for r in WRITER_RULES))

Analysis = create_model("Analysis", handoff=(bool, Field(description=HANDOFF_SIGNAL)))
analyzer = model.with_structured_output(Analysis)


class State(TypedDict):
    message: str
    handoff: bool
    facts: str
    reply: str
    status: str


async def analyze(s: State) -> dict:
    r = await analyzer.ainvoke(f"다음 {USER}의 메시지를 분석하세요.\n\n{s['message']}")
    print(f"  [분석] 사람에게 넘김={r.handoff}")
    return {"handoff": r.handoff}


async def handoff(s: State) -> dict:
    print(f"  [넘김] {HANDOFF_TO}")
    return {"status": "handoff"}


async def research(s: State) -> dict:
    r = await supervisor.ainvoke({"messages": [{"role": "user", "content": s["message"]}]})
    called = [c["name"] for m in r["messages"] for c in (getattr(m, "tool_calls", None) or [])]
    print(f"  [감독이 부른 담당] {called or '없음'}")
    print(f"  [조사 결과] {r['messages'][-1].text}")
    return {"facts": r["messages"][-1].text}


async def write(s: State) -> dict:
    reply = await ask(writer, f"[조사 결과]\n{s['facts']}\n\n[{USER} 메시지]\n{s['message']}")
    print(f"  [답장] {reply[:100]}...")
    return {"reply": reply}


async def approve(s: State) -> dict:
    decision = interrupt({"draft": s["reply"]})
    return {"status": "sent" if decision == "approve" else "rejected"}


b = StateGraph(State)
for name, fn in [("analyze", analyze), ("handoff", handoff), ("research", research), ("write", write), ("approve", approve)]:
    b.add_node(name, fn)
b.add_edge(START, "analyze")
b.add_conditional_edges("analyze", lambda s: "handoff" if s["handoff"] else "research", ["handoff", "research"])
b.add_edge("handoff", END)
b.add_edge("research", "write")
b.add_edge("write", "approve")
b.add_edge("approve", END)
graph = b.compile(checkpointer=InMemorySaver())


async def main():
    for i, msg in enumerate(TEST_MESSAGES):
        print(f"\n▶ {msg}")
        config = {"configurable": {"thread_id": f"my-{i}"}}
        out = await graph.ainvoke({"message": msg}, config=config)
        if "__interrupt__" in out:
            out = await graph.ainvoke(Command(resume="approve"), config=config)
        print("  최종 상태:", out["status"])


asyncio.run(main())
