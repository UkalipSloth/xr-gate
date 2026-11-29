"""
5장에서 만든 규정 검색을 6 ~ 8장에서 다시 쓰기 위한 모듈

  build_vector_store()  5-2 · 5-3의 Load → Split → Embed → Store (시작할 때 한 번)
  search_policy_text()  5-3의 검색 — 그래프 노드에서 바로 부를 때
  search_policy         5-4의 검색 도구(@tool) — 에이전트에게 쥐여줄 때

6 ~ 8장 실습 파일은 이 파일을 import해서 씀. 새로 배우는 내용은 없음.
"""

from functools import lru_cache  # 벡터 저장소를 한 번만 만들려고

from dotenv import load_dotenv
from langchain.tools import tool
from langchain_community.document_loaders import PyMuPDFLoader
from langchain_core.vectorstores import InMemoryVectorStore
from langchain_google_genai import GoogleGenerativeAIEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter

load_dotenv()

EMBED_MODEL = "gemini-embedding-001"
PDF_PATH = "data/cs_policy_manual.pdf"


@lru_cache(maxsize=1)  # 처음 부를 때만 인덱싱하고, 그다음부터는 만든 것을 그대로 돌려줌
def build_vector_store() -> InMemoryVectorStore:
    docs = PyMuPDFLoader(PDF_PATH).load()  # 5-2 Load
    chunks = RecursiveCharacterTextSplitter(chunk_size=200, chunk_overlap=40).split_documents(docs)  # 5-2 Split
    embeddings = GoogleGenerativeAIEmbeddings(model=EMBED_MODEL)
    return InMemoryVectorStore.from_documents(chunks, embedding=embeddings)  # 5-3 Embed + Store


def search_policy_text(query: str, k: int = 3) -> str:
    """질문과 가까운 규정 조각 k개를 출처와 함께 한 덩어리 글로 돌려줌 (5-4 블록 E와 같은 형식)."""
    found = build_vector_store().similarity_search(query, k=k)  # 5-3 Retrieve
    return "\n\n".join(f"[매뉴얼 {d.metadata['page'] + 1}쪽] {d.page_content}" for d in found)


@tool
def search_policy(query: str) -> str:
    """CS 운영 매뉴얼에서 환불·교환·배송·응대 규정을 찾습니다. 규정이 필요한 답을 쓰기 전에 사용하세요."""
    return search_policy_text(query)
