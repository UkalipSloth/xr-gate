"""
5장 응용 코드 — 나만의 문서 검색 에이전트 (AI와 함께 바꾸는 실습용)

ch5_rag.py 블록 E(Agentic RAG)를 한 파일로 정리한 것. 지금은 한빛몰 CS 상담원으로 동작함
  - [바꿀 자리] 표시가 있는 설정 칸만 바꾸면 다른 에이전트가 됨
  - 이 파일을 AI(ChatGPT · Gemini · Claude 등)에게 첨부하고 원고 5-5의 프롬프트로 바꿔 달라고 함
  - 구조(Load → Split → Embed → Store → 검색 도구 → 에이전트)는 바꾸지 않음

실행 전: .env (Vertex AI 키), DOC_FILES의 파일이 data/ 폴더에
"""

from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.tools import tool
from langchain_community.document_loaders import PyMuPDFLoader, TextLoader
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

# ===========================================================================
# [바꿀 자리] 에이전트 설정 — 다른 에이전트로 바꿀 때 이 칸만 고침
# ===========================================================================
AGENT_ROLE = "한빛몰 CS 상담원"  # 에이전트의 역할

DOC_FILES = ["data/cs_policy_manual.pdf"]  # 검색할 문서 (.pdf 또는 .txt). 여러 개 가능

TOOL_NAME_HINT = "회사 규정"  # 도구 설명에 들어갈 문서 종류
TOOL_TOPICS = "환불 · 교환 · 배송 · 응대 규정"  # 문서에 들어 있는 주제 — 모델은 이 설명을 보고 도구를 고름

RULES = [  # 에이전트가 지킬 규칙 (시스템 프롬프트가 됨)
    "규정이 필요한 질문에 답하기 전에는 반드시 search_docs로 확인한다.",
    "[문서명 N쪽]처럼 출처를 남긴다.",
    "문서에 없는 내용은 약속하지 않는다.",
    "짧게 답한다.",
]

TEST_QUESTIONS = [  # 확인용 질문 — ① 문서로 답할 질문 ② 문서에 없는 질문 ③ 검색이 필요 없는 말
    "상품을 받은 지 10일 지났는데 환불되나요?",
    "포인트로 결제할 수 있나요?",
    "친절하게 답해 주셔서 고마워요!",
]

CHUNK_SIZE, CHUNK_OVERLAP, TOP_K = 200, 40, 3  # 문서 문단이 길면 CHUNK_SIZE를 키움
# ===========================================================================

load_dotenv()
model = ChatGoogleGenerativeAI(model="gemini-3.8-flash", temperature=0.0)
embeddings = GoogleGenerativeAIEmbeddings(model="gemini-embedding-001")


def load(path: str):
    return PyMuPDFLoader(path).load() if path.endswith(".pdf") else TextLoader(path, encoding="utf-8").load()


def cite(d) -> str:
    name = Path(d.metadata["source"]).stem
    return f"[{name} {d.metadata['page'] + 1}쪽]" if "page" in d.metadata else f"[{name}]"


# 문서 → 조각 → 벡터 저장소 (5-2 · 5-3)
docs = [d for path in DOC_FILES for d in load(path)]
chunks = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP).split_documents(docs)
vector_store = InMemoryVectorStore.from_documents(chunks, embedding=embeddings)
print(f"문서 {len(DOC_FILES)}개 → 조각 {len(chunks)}개")


@tool
def search_docs(query: str) -> str:
    """문서 검색 도구 — 설명은 아래에서 설정 값으로 채움"""
    return "\n\n".join(f"{cite(d)} {d.page_content}" for d in vector_store.similarity_search(query, k=TOP_K))


search_docs.description = f"{TOOL_NAME_HINT} 문서에서 {TOOL_TOPICS}을(를) 찾습니다. 문서 근거가 필요한 답을 쓰기 전에 사용하세요."

agent = create_agent(
    model,
    tools=[search_docs],
    system_prompt=f"당신은 {AGENT_ROLE}입니다.\n" + "\n".join(f"- {r}" for r in RULES),
)

for q in TEST_QUESTIONS:
    result = agent.invoke({"messages": [{"role": "user", "content": q}]})
    calls = [c["name"] for m in result["messages"] for c in (getattr(m, "tool_calls", None) or [])]
    print(f"\n질문: {q}\n도구 호출: {calls or '없음'}")
    print("답:", result["messages"][-1].text)
