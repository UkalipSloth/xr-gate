"""
5장 바꿔 보기 코드 — 값을 바꿔 가며 RAG가 어떻게 달라지는지 관찰하기

ch5_rag.py(기본 코드)와 동작은 같음. 바꿔 볼 값을 모두 맨 위 [바꿔 보기 설정]에 모아 둠
  - 아래 코드는 고치지 않음. 설정 칸의 값만 바꾸고 다시 실행함
  - 한 번에 하나만 바꿈 (두 개를 같이 바꾸면 무엇 때문에 달라졌는지 알 수 없음)
  - 실험 번호는 원고 5-5 표의 번호와 같음

실행 전: .env (Vertex AI 키), data/ 폴더에 규정 파일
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
# [바꿔 보기 설정] — 이 칸만 고침. 한 번에 하나만 바꾸고, 끝나면 원래 값으로
# ===========================================================================
STEP = "E"  # 여기까지 실행: "B" ~ "E"

CHUNK_SIZE = 200  # [실험 1 · 블록 B] 조각 크기 — 100 / 400 으로
CHUNK_OVERLAP = 40  # [실험 1 · 블록 B] 크기를 바꿀 때 함께: 100 → 20, 400 → 80

SEARCH_QUESTION = "물건이 또 깨져서 왔어요. 벌써 두 번째예요."  # [실험 2 · 블록 C] 단어를 바꿔 같은 뜻으로

RAG_QUESTION = "상품을 받은 지 10일 지났는데 환불되나요?"  # [실험 3 · 블록 D] "포인트로 결제할 수 있나요?"(규정에 없음)로
NO_ANSWER_GUARD = True  # [실험 3 · 블록 D] False면 "규정에 없으면 '규정에 없음'" 문장을 뺌

MUST_SEARCH = True  # [실험 4 · 블록 E] False면 시스템 프롬프트에서 "반드시"를 뺌 — 도구 호출 목록이 바뀌나

# [새 규정 넣기] 검색할 규정 파일 — 줄을 추가하면 함께 검색함 (.pdf 또는 .txt)
POLICY_FILES = [
    "data/cs_policy_manual.pdf",
    # "data/membership_guide.pdf",   # 연습용 완성 예시: 회원 등급 안내
    # "data/my_policy.pdf",          # 내가 만든 규정 (원고 5-5 프롬프트 1로 만들어 data/에 넣음)
]
AGENT_QUESTIONS = [  # E에서 물을 질문 — [새 규정 넣기] 내 규정으로 답할 질문을 추가
    "어제 받은 제품이 또 깨져서 왔어요. 벌써 두 번째예요.",
    "상품을 받은 지 10일 지났는데 환불되나요?",
    "친절하게 답해 주셔서 고마워요!",  # [실험 4] 검색이 필요 없는 말
    # "골드 회원은 얼마 이상 사야 무료 배송인가요?",   # 회원 등급 안내를 넣었을 때
]
# ===========================================================================

load_dotenv()
model = ChatGoogleGenerativeAI(model="gemini-3.8-flash", temperature=0.0)
embeddings = GoogleGenerativeAIEmbeddings(model="gemini-embedding-001")


def stop_after(block):
    if block == STEP:
        raise SystemExit(f"\n--- STEP '{STEP}'까지 실행함 ---")


def load(path: str):
    """PDF는 쪽마다 Document 하나, TXT는 파일 전체가 Document 하나"""
    if path.endswith(".pdf"):
        return PyMuPDFLoader(path).load()
    return TextLoader(path, encoding="utf-8").load()


def cite(d) -> str:
    """출처 = 파일 이름 + 쪽 (TXT는 쪽이 없음)"""
    name = Path(d.metadata["source"]).stem
    return f"[{name} {d.metadata['page'] + 1}쪽]" if "page" in d.metadata else f"[{name}]"


# ===========================================================================
# B. Load · Split
# ===========================================================================
print("=== B. Load · Split ===")
docs = []
for path in POLICY_FILES:
    loaded = load(path)
    print(f"- {path}: Document {len(loaded)}개")
    docs += loaded

splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE, chunk_overlap=CHUNK_OVERLAP)
chunks = splitter.split_documents(docs)
lengths = [len(c.page_content) for c in chunks]
print(f"조각 수: {len(chunks)}  (가장 짧은 {min(lengths)}자 · 가장 긴 {max(lengths)}자)")
for i, c in enumerate(chunks[:3]):  # 앞 조각 3개 — 조항이 어디서 잘렸나
    print(f"\n조각 {i} {cite(c)}\n{c.page_content}")
stop_after("B")


# ===========================================================================
# C. Embed · Store · Retrieve
# ===========================================================================
print("\n=== C. 벡터 검색 ===")
vector_store = InMemoryVectorStore.from_documents(chunks, embedding=embeddings)
print("검색 문장:", SEARCH_QUESTION)
for doc, score in vector_store.similarity_search_with_score(SEARCH_QUESTION, k=3):
    print(f"[{score:.3f}] {cite(doc)} {doc.page_content[:60]}...")
stop_after("C")


# ===========================================================================
# D. 두 단계 RAG
# ===========================================================================
print("\n=== D. 두 단계 RAG ===")
found = vector_store.similarity_search(RAG_QUESTION, k=3)
context = "\n\n".join(f"{cite(d)} {d.page_content}" for d in found)
guard = " 관련 규정이 없으면 '규정에 없음'이라고 답하세요." if NO_ANSWER_GUARD else ""
prompt = f"아래 [규정]을 근거로 [질문]에 짧게 답하세요.{guard}\n\n[규정]\n{context}\n\n[질문]\n{RAG_QUESTION}"
print("질문:", RAG_QUESTION)
print("RAG 없음:", model.invoke(RAG_QUESTION).text[:150])
print("RAG 있음:", model.invoke(prompt).text)
stop_after("D")


# ===========================================================================
# E. Agentic RAG
# ===========================================================================
print("\n=== E. Agentic RAG ===")


@tool
def search_policy(query: str) -> str:
    """회사 규정 문서에서 환불 · 교환 · 배송 · 응대 규정과 혜택을 찾습니다. 규정이 필요한 답을 쓰기 전에 사용하세요."""
    return "\n\n".join(f"{cite(d)} {d.page_content}" for d in vector_store.similarity_search(query, k=3))


must = "반드시 " if MUST_SEARCH else ""
agent = create_agent(
    model,
    tools=[search_policy],
    system_prompt=(f"당신은 한빛몰 CS 상담원입니다. 규정이 필요한 질문에 답하기 전에는 {must}search_policy로 확인하고, "
                   "[문서명 N쪽]처럼 출처를 남기세요. 규정에 없는 내용은 약속하지 마세요. 짧게 답하세요."),
)
for q in AGENT_QUESTIONS:
    result = agent.invoke({"messages": [{"role": "user", "content": q}]})
    calls = [c["name"] for m in result["messages"] for c in (getattr(m, "tool_calls", None) or [])]
    print(f"\n질문: {q}\n도구 호출: {calls or '없음'}")
    print("답:", result["messages"][-1].text)
stop_after("E")
