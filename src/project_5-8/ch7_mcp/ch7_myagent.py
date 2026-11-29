"""
7장 응용 코드 — 나만의 MCP 에이전트 (AI와 함께 바꾸는 실습용)

my_server.py(내 서버)에 연결해 도구를 받고, 문서 검색(RAG)과 함께 쓰는 에이전트
  - [바꿀 자리] 역할 · 규칙 · 테스트 질문만 내 주제로 바꿈
  - 연결 · 도구 받기 코드는 그대로 — 서버에 도구를 추가하면 자동으로 받아 옴
  - 문서 검색이 필요 없는 주제면 USE_RAG = False

실행 전: pip install "langchain[mcp]", .env (Vertex AI 키), my_server.py · policy_rag.py · data/ 가 같은 폴더에
"""

import asyncio
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter
from langchain_google_genai import ChatGoogleGenerativeAI

from policy_rag import search_policy  # 문서 검색 — 문서를 바꾸려면 policy_rag.py의 PDF_PATH를 바꿈

# ===========================================================================
# [바꿀 자리] 에이전트 설정
# ===========================================================================
SERVER = Path("my_server.py")
USE_RAG = True
ROLE = "한빛몰 CS 상담원"
RULES = [
    "규정은 search_policy로, 주문 정보는 get_item으로 반드시 확인한다.",
    "환불 가능 여부는 규정의 기한과 days_passed를 비교해 판단하고, 환불을 확정하지 않는다.",
    "고객이 환불을 신청하면 submit_request로 접수만 한다.",
]
TEST_QUESTIONS = [  # ① 조회만 ② 문서 + 조회 ③ 요청 접수
    "A1003 청소기 지금 어디쯤 왔어요?",
    "A1002 머그컵 세트가 마음에 안 들어요. 환불 되나요?",
    "A1002 환불 신청해 주세요. 사이즈가 작아요.",
]
# ===========================================================================

load_dotenv()


def show(result):
    for m in result["messages"]:
        for c in getattr(m, "tool_calls", None) or []:
            print(f"  [도구] {c['name']}({c['args']})")
    print(f"  [답] {result['messages'][-1].text}")


async def main():
    async with MCPAdapter(SERVER) as adapter:
        mcp_tools = await adapter.list_tools()
        print("서버 도구:", [t.name for t in mcp_tools])
        model = ChatGoogleGenerativeAI(model="gemini-3.8-flash", temperature=0.0)
        agent = create_agent(model, tools=([search_policy] if USE_RAG else []) + mcp_tools,
                             system_prompt=f"당신은 {ROLE}입니다.\n" + "\n".join(f"- {r}" for r in RULES))
        for q in TEST_QUESTIONS:
            print(f"\n▶ {q}")
            show(await agent.ainvoke({"messages": [{"role": "user", "content": q}]}))


asyncio.run(main())
