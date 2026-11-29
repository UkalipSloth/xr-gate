"""
6장 응용 코드 — 나만의 '메시지 응대 그래프' (AI와 함께 바꾸는 실습용)

ch6_langgraph.py 블록 D를 한 파일로 정리한 것. 지금은 한빛몰 CS 메일 응대로 동작함
  흐름: 분석 → (사람에게 넘길 조건이면 넘김 | 문서 검색 → 답장 ⇄ 검수 → 사람 승인)
  - [바꿀 자리] 설정 칸만 바꾸면 다른 서비스의 응대 그래프가 됨
  - 이 파일을 AI에게 첨부하고 원고 6-5의 프롬프트로 바꿔 달라고 함
  - 그래프 모양(노드 · 엣지)은 바꾸지 않음 — 바뀌는 것은 '무엇을 판단하고, 무엇을 지키나'

실행 전: .env (Vertex AI 키), DOC_FILES의 파일이 data/ 폴더에
"""

from pathlib import Path
from typing import Literal
from typing_extensions import TypedDict

from dotenv import load_dotenv
from langchain_community.document_loaders import PyMuPDFLoader, TextLoader
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel, Field, create_model

# ===========================================================================
# [바꿀 자리] 서비스 설정
# ===========================================================================
SERVICE = "한빛몰 CS 상담원"  # 답장을 쓰는 역할
USER = "고객"  # 메시지를 보내는 사람
DOC_FILES = ["data/cs_policy_manual.pdf"]  # 답장 근거 문서

EMOTIONS = ["분노", "불안", "슬픔", "중립", "만족"]  # 분석할 감정 목록

HANDOFF_SIGNAL = "소송 · 변호사 · 고소 · 신고 등 법적 조치를 언급하면 true"  # 사람에게 넘길 신호 (모델이 판단)
HANDOFF_TO = "담당 상담원"  # 넘길 곳
HANDOFF_MESSAGE = "(자동 답장 보류) 담당 상담원에게 이관되었습니다."  # 넘길 때 남기는 글

REPLY_RULES = [  # 답장 작성 규칙
    "감정이 분노 · 불안 · 슬픔이면 공감 한 문장을 먼저 쓴다.",
    "다섯 문장 이내로 쓴다.",
    "환불 · 보상은 확정하지 말고 '승인 후 안내'로 쓴다.",
]
REVIEW_CRITERIA = [  # 검수 기준 (검수 노드가 확인)
    "감정이 강하면 첫 문장에서 공감한다",
    "고객 탓 · 책임 회피 표현이 없다",
    "환불이나 쿠폰을 확정 · 약속하지 않는다",
    "다섯 문장 이하로 짧다",
]
MAX_TRIES = 2

TEST_MESSAGES = [  # ① 평범한 문의 ② 사람에게 넘겨야 하는 메시지 ③ 감정이 강한 메시지
    "지난주에 주문한 필터가 아직 안 왔어요. 언제 오나요?",
    "세 번째 파손입니다. 해결 안 되면 소비자원에 신고하고 변호사와 상의하겠습니다.",
    "어제 받은 머그컵이 또 깨져서 왔어요. 벌써 두 번째예요. 너무 속상해요.",
]
# ===========================================================================

# 보조 안전장치: 그래프 실행 슈퍼스텝 상한. MAX_TRIES(최대 작성 횟수)와 다름
GRAPH_RECURSION_LIMIT = 20

load_dotenv()
model = ChatGoogleGenerativeAI(model="gemini-3.8-flash", temperature=0.0)

# 문서 검색 준비 (5장)
_docs = [d for p in DOC_FILES for d in (PyMuPDFLoader(p).load() if p.endswith(".pdf") else TextLoader(p, encoding="utf-8").load())]
_chunks = RecursiveCharacterTextSplitter(chunk_size=200, chunk_overlap=40).split_documents(_docs)
_store = InMemoryVectorStore.from_documents(_chunks, embedding=GoogleGenerativeAIEmbeddings(model="gemini-embedding-001"))


def search_docs(query: str) -> str:
    return "\n\n".join(f"[{Path(d.metadata['source']).stem}] {d.page_content}" for d in _store.similarity_search(query, k=3))


class State(TypedDict):
    message: str
    emotion: str
    handoff: bool
    docs: str
    reply: str
    feedback: str
    passed: bool
    tries: int
    status: str


Analysis = create_model(  # 설정 값으로 구조화 출력 양식을 만듦 (6-2)
    "Analysis",
    emotion=(Literal[tuple(EMOTIONS)], Field(description="가장 강한 감정")),
    handoff=(bool, Field(description=HANDOFF_SIGNAL)),
)
analyzer = model.with_structured_output(Analysis)


class Review(BaseModel):
    passed: bool = Field(description="모든 기준을 지키면 true")
    feedback: str = Field(description="어긴 기준 번호와 고칠 점. 통과면 빈 문자열")


reviewer = model.with_structured_output(Review)


def analyze(s: State) -> dict:
    r = analyzer.invoke(f"다음 {USER}의 메시지를 분석하세요.\n\n{s['message']}")
    print(f"  [분석] {r.emotion}, 사람에게 넘김={r.handoff}")
    return {"emotion": r.emotion, "handoff": r.handoff}


def handoff(s: State) -> dict:
    print(f"  [넘김] {HANDOFF_TO}")
    return {"reply": HANDOFF_MESSAGE, "status": "handoff"}


def retrieve(s: State) -> dict:
    return {"docs": search_docs(s["message"])}


def write(s: State) -> dict:
    prompt = (f"당신은 {SERVICE}입니다. {USER}의 감정은 '{s['emotion']}'입니다. 아래 규칙을 지켜 답장하세요.\n"
              + "\n".join(f"- {r}" for r in REPLY_RULES)
              + f"\n\n[문서]\n{s['docs']}\n\n[{USER} 메시지]\n{s['message']}")
    if s.get("feedback"):
        prompt += f"\n\n[이전 답장]\n{s['reply']}\n[검수 피드백 — 반드시 반영]\n{s['feedback']}"
    tries = s.get("tries", 0) + 1
    reply = model.invoke(prompt).text
    print(f"  [답장 {tries}번째] {reply[:80]}...")
    return {"reply": reply, "tries": tries}


def review(s: State) -> dict:
    crit = "\n".join(f"{i}. {c}" for i, c in enumerate(REVIEW_CRITERIA, 1))
    # 원문과 감정을 함께 전달함. 응용 코드에는 강도 필드가 없으므로 추가하지 않음
    r = reviewer.invoke(
        f"아래 기준으로 답장을 평가하세요.\n\n[원문 메시지]\n{s['message']}"
        f"\n\n[감정]\n{s['emotion']}\n\n[기준]\n{crit}\n\n[답장]\n{s['reply']}"
    )
    print(f"  [검수] {'통과' if r.passed else '반려: ' + r.feedback}")
    return {"passed": r.passed, "feedback": r.feedback}


def approve(s: State) -> dict:
    """승인 절차 모사: sent는 상태값이며 실제 메일은 발송하지 않음"""
    decision = interrupt({"draft": s["reply"]})
    return {"status": "sent" if decision == "approve" else "rejected"}


b = StateGraph(State)
for name, fn in [("analyze", analyze), ("handoff", handoff), ("retrieve", retrieve),
                 ("write", write), ("review", review), ("approve", approve)]:
    b.add_node(name, fn)
b.add_edge(START, "analyze")
b.add_conditional_edges("analyze", lambda s: "handoff" if s["handoff"] else "retrieve", ["handoff", "retrieve"])
b.add_edge("handoff", END)
b.add_edge("retrieve", "write")
b.add_edge("write", "review")
b.add_conditional_edges("review", lambda s: "next" if s["passed"] or s["tries"] >= MAX_TRIES else "write",
                        {"write": "write", "next": "approve"})
b.add_edge("approve", END)
# 메모리 체크포인트는 프로세스 종료 시 사라짐. 재개 시 중단된 노드 처음부터 실행함
graph = b.compile(checkpointer=InMemorySaver())

for i, msg in enumerate(TEST_MESSAGES):
    print(f"\n▶ {msg}")
    config = {"configurable": {"thread_id": f"my-{i}"}, "recursion_limit": GRAPH_RECURSION_LIMIT}
    out = graph.invoke({"message": msg}, config=config)
    # DECISION 또는 approve를 코드로 전달하는 모사이며, 사람 입력 UI는 없음
    if "__interrupt__" in out:
        out = graph.invoke(Command(resume="approve"), config=config)
    print(f"  결과: {out['status']}")
