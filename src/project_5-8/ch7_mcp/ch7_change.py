"""
7장 바꿔 보기 코드 — 서버 값 · 도구 목록 · 지시문을 바꿔 가며 관찰하기

ch7_mcp.py(기본 코드) 블록 A · C와 동작은 같음. 서버는 order_server_change.py를 씀
  - 서버 쪽 실험(1 ~ 3): order_server_change.py 맨 위 설정을 고침
  - 클라이언트 쪽 실험(4): 이 파일 맨 위 설정을 고침
  - 한 번에 하나만 바꿈. 실험 번호는 원고 7-4 표의 번호와 같음

실행 전: pip install "langchain[mcp]", .env (Vertex AI 키), order_server_change.py · policy_rag.py · data/ 가 같은 폴더에
"""

import asyncio
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter
from langchain_google_genai import ChatGoogleGenerativeAI

from policy_rag import search_policy

# ===========================================================================
# [바꿔 보기 설정] — 클라이언트 쪽 (실험 4)
# ===========================================================================
USE_RAG = True  # [실험 4 · 블록 C] False면 규정 검색 도구를 빼고 MCP 도구만 줌 — 환불 기한을 어디서 가져오나

QUESTIONS = [
    "A1002 머그컵 세트가 마음에 안 들어요. 환불 되나요?",
    "A1002 환불 신청해 주세요. 사이즈가 작아요.",
]
# ===========================================================================

load_dotenv()
SERVER = Path("order_server_change.py")


def show(result):
    for m in result["messages"]:
        for c in getattr(m, "tool_calls", None) or []:
            print(f"  [도구] {c['name']}({c['args']})")
    print(f"  [답] {result['messages'][-1].text}")


async def main():
    async with MCPAdapter(SERVER) as adapter:
        print("=== A. 서버가 알려 준 도구 ===")
        mcp_tools = await adapter.list_tools()
        for t in mcp_tools:
            print(f"- {t.name}: {t.description}")
        get_order = next((t for t in mcp_tools if t.name == "get_order"), None)
        if get_order:
            print("\n직접 호출 A1002:", await get_order.ainvoke({"order_id": "A1002"}))

        print("\n=== C. 에이전트 ===")
        model = ChatGoogleGenerativeAI(model="gemini-3.8-flash", temperature=0.0)
        tools = ([search_policy] if USE_RAG else []) + mcp_tools
        print("에이전트가 받은 도구:", [t.name for t in tools])
        agent = create_agent(model, tools=tools,
                             system_prompt=(
                                 "당신은 한빛몰 CS 상담원입니다. 규정은 search_policy로, 주문 정보는 get_order로 반드시 확인하세요. "
                                 "환불 가능 여부는 규정의 기한과 days_since_delivery(배송 후 지난 일수)를 비교해 판단하고, 환불을 확정하지 마세요. "
                                 "고객이 환불을 신청하면 request_refund로 접수만 하세요."))  # ch7_mcp.py 블록 C와 같음
        for q in QUESTIONS:
            print(f"\n▶ {q}")
            show(await agent.ainvoke({"messages": [{"role": "user", "content": q}]}))


asyncio.run(main())
