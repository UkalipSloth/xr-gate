"""
5장. RAG 기반 AI 에이전트 — 회사 규정을 찾아 근거를 들어 답하기

서비스: CS 이메일 도우미 (한빛몰)
  4장까지  에이전트가 회사 규정을 모름 → 그럴듯하게 지어냄
  5장      규정 PDF를 검색해서, 찾은 조각을 근거로 답함

블록 (위에서부터 차례로 쌓아 감 — 아래 블록은 위 블록에서 만든 것을 씀)
  A  연결 확인          모델 · 임베딩 모델이 동작하는지          5-1
  B  Load · Split       PDF → 글자 → 작은 조각                  5-2
  C  Embed · Retrieve   조각을 벡터로 저장, 뜻이 가까운 조각 찾기   5-3
  D  두 단계 RAG         찾은 조각을 프롬프트에 넣고 답하기         5-3
  E  Agentic RAG        검색을 도구로 — 에이전트가 필요할 때만 찾음  5-4

실행 방법: 맨 위 STEP을 실행할 블록 글자로 바꾸고 실행 (그 블록까지 실행하고 멈춤)
실행 전: .env (Vertex AI 키), data/cs_policy_manual.pdf
"""

from dotenv import load_dotenv
from langchain.agents import create_agent  # 4장과 같음
from langchain.tools import tool  # 4장과 같음
from langchain_community.document_loaders import PyMuPDFLoader  # PDF → Document
from langchain_core.vectorstores import InMemoryVectorStore  # 메모리 안 벡터 저장소
from langchain_google_genai import ChatGoogleGenerativeAI, GoogleGenerativeAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter  # 긴 글 → 조각

STEP = "E"  # 여기까지 실행: "A" ~ "E"

load_dotenv()
model = ChatGoogleGenerativeAI(model="gemini-3.8-flash", temperature=0.0)  # 답을 쓰는 모델
embeddings = GoogleGenerativeAIEmbeddings(model="gemini-embedding-001")  # 글자 → 벡터


def stop_after(block):
    """STEP에 적은 블록까지 실행했으면 멈춤"""
    if block == STEP:
        raise SystemExit(f"\n--- STEP '{STEP}'까지 실행함 ---")


# ===========================================================================
# A. 연결 확인 (5-1)
# ===========================================================================
print("=== A. 연결 확인 ===")
print("모델:", model.invoke("한 문장으로 인사해 주세요.").text)
print("임베딩 숫자 개수:", len(embeddings.embed_query("안녕하세요")))  # 3072 — 문장 하나가 숫자 3072개가 됨
stop_after("A")


# ===========================================================================
# B. Load · Split — PDF를 작은 조각으로 (5-2)
# ===========================================================================
print("\n=== B. Load · Split ===")
docs = PyMuPDFLoader("data/cs_policy_manual.pdf").load()  # 페이지 1장 = Document 1개
print("페이지 수:", len(docs))
print("1쪽 앞부분:", docs[0].page_content[:80])  # page_content = 본문, metadata = 출처 · 쪽

splitter = RecursiveCharacterTextSplitter(
    chunk_size=200,  # 조각 하나의 최대 글자 수
    chunk_overlap=40,  # 앞 조각 끝을 최대 40자까지 다음 조각에 겹침 (줄 · 단어 단위라 매번 겹치지는 않음)
)
chunks = splitter.split_documents(docs)
print("조각 수:", len(chunks))
print("조각 0:", chunks[0].page_content)
stop_after("B")


# ===========================================================================
# C. Embed · Store · Retrieve — 뜻이 가까운 조각 찾기 (5-3)
# ===========================================================================
print("\n=== C. 벡터 검색 ===")
vector_store = InMemoryVectorStore.from_documents(chunks, embedding=embeddings)  # 조각마다 벡터로 바꿔 저장

question = "물건이 또 깨져서 왔어요. 벌써 두 번째예요."  # '파손' · '반복'이라는 단어가 없음
for doc, score in vector_store.similarity_search_with_score(question, k=3):
    print(f"[{score:.3f}] {doc.page_content[:60]}...")  # 점수가 1에 가까울수록 뜻이 비슷
stop_after("C")


# ===========================================================================
# D. 두 단계 RAG — 찾고(Retrieve) 나서 답하기(Generate) (5-3)
# ===========================================================================
print("\n=== D. 두 단계 RAG ===")
question = "상품을 받은 지 10일 지났는데 환불되나요?"

print("RAG 없음:", model.invoke(question).text[:150])  # 비교용 — 규정 없이 물어봄

found = vector_store.similarity_search(question, k=3)  # 1단계: 찾기
context = "\n\n".join(d.page_content for d in found)
prompt = (  # 2단계: 찾은 조각을 질문과 함께 넣기
    "아래 [규정]을 근거로 [질문]에 짧게 답하세요. 관련 규정이 없으면 '규정에 없음'이라고 답하세요.\n\n"
    f"[규정]\n{context}\n\n[질문]\n{question}"
)
print("RAG 있음:", model.invoke(prompt).text)
stop_after("D")


# ===========================================================================
# E. Agentic RAG — 검색을 도구로 (5-4)
# ===========================================================================
print("\n=== E. Agentic RAG ===")


@tool
def search_policy(query: str) -> str:
    """CS 운영 매뉴얼에서 환불 · 교환 · 배송 · 응대 규정을 찾습니다. 규정이 필요한 답을 쓰기 전에 사용하세요."""
    found = vector_store.similarity_search(query, k=3)  # D의 1단계를 도구 안에 넣음
    return "\n\n".join(f"[매뉴얼 {d.metadata['page'] + 1}쪽] {d.page_content}" for d in found)  # 출처(쪽)도 함께


agent = create_agent(
    model,
    tools=[search_policy],
    system_prompt=(
        "당신은 한빛몰 CS 상담원입니다. 규정이 필요한 질문에 답하기 전에는 반드시 search_policy로 확인하고, "
        "[매뉴얼 N쪽]처럼 출처를 남기세요. 규정에 없는 내용은 약속하지 마세요. 짧게 답하세요."
    ),
)

for q in ["어제 받은 제품이 또 깨져서 왔어요. 벌써 두 번째예요.", "친절하게 답해 주셔서 고마워요!"]:
    result = agent.invoke({"messages": [{"role": "user", "content": q}]})
    calls = [c["name"] for m in result["messages"] for c in (getattr(m, "tool_calls", None) or [])]
    print(f"\n질문: {q}\n도구 호출: {calls or '없음'}")  # 감사 인사에는 검색하지 않는지 확인
    print("답:", result["messages"][-1].text)
stop_after("E")
