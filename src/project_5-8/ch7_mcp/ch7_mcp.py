"""
7장. MCP — 에이전트를 회사 시스템(주문 DB)에 연결하기

서비스: CS 이메일 도우미 (한빛몰)
  6장까지  규정(문서)은 찾지만, "A1002는 언제 배송됐나?" 같은 시스템 정보는 모름
  7장      주문 DB를 MCP 서버로 만들고(order_server.py), 에이전트에 연결함
           RAG = 문서에서 근거 찾기 / MCP = 시스템에서 정확한 값 가져오기

블록
  A  연결          서버에 연결 → 도구 목록 → 모델 없이 직접 호출   7-2
  B  MCP 에이전트   MCP 도구를 에이전트에게 줌                    7-3
  C  RAG + MCP     규정(7일) + 주문 정보(3일 지남) → 환불 판단      7-3

실행 방법: 맨 위 STEP을 블록 글자로 바꾸고 실행 (A는 모델을 쓰지 않아 .env 없이도 됨)
실행 전: pip install "langchain[mcp]", .env (Vertex AI 키), order_server.py · policy_rag.py · data/ 가 같은 폴더에

MCP는 비동기(async)로 동작함 — 원고 7장 부록 A 참고.
  핵심: async def 안에서 await를 붙여 부르고, 맨 아래 asyncio.run(main())으로 실행
"""

import asyncio
from pathlib import Path

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter  # MCP 서버의 도구 → LangChain 도구
from langchain_google_genai import ChatGoogleGenerativeAI

from policy_rag import search_policy  # 5장 RAG 도구

STEP = "C"  # 여기까지 실행: "A" ~ "C"

load_dotenv()
SERVER = Path("order_server.py")  # Path로 주면 '이 파일을 띄워 stdio로 연결'한다는 뜻


def stop_after(block):
    if block == STEP:
        raise SystemExit(f"\n--- STEP '{STEP}'까지 실행함 ---")


def show(result):
    """어떤 도구를 불렀는지와 최종 답"""
    for m in result["messages"]:
        for c in getattr(m, "tool_calls", None) or []:
            print(f"  [도구] {c['name']}({c['args']})")
    print(f"  [답] {result['messages'][-1].text}")


async def main():
    async with MCPAdapter(SERVER) as adapter:  # 서버를 띄우고 연결 (블록이 끝나면 정리)

        # ===================================================================
        # A. 연결 — 도구 목록 · 직접 호출 (7-2)
        # ===================================================================
        print("=== A. 서버가 알려 준 도구 ===")
        mcp_tools = await adapter.list_tools()
        for t in mcp_tools:
            print(f"- {t.name}: {t.description}")  # 서버 코드의 함수 이름 · docstring 그대로

        get_order = next(t for t in mcp_tools if t.name == "get_order")
        print("\n직접 호출:", await get_order.ainvoke({"order_id": "A1002"}))  # MCP 도구는 ainvoke만 됨
        stop_after("A")

        model = ChatGoogleGenerativeAI(model="gemini-3.8-flash", temperature=0.0)

        # ===================================================================
        # B. MCP 도구를 에이전트에게 (7-3)
        # ===================================================================
        print("\n=== B. MCP 에이전트 ===")
        order_agent = create_agent(
            model,
            tools=mcp_tools,  # @tool 함수와 똑같이 넣음
            system_prompt="당신은 한빛몰 CS 상담원입니다. 주문 정보는 반드시 도구로 확인하고 짧게 답하세요.",
        )
        show(await order_agent.ainvoke({"messages": [{"role": "user", "content": "A1003 청소기 지금 어디쯤 왔어요?"}]}))
        stop_after("B")

        # ===================================================================
        # C. RAG + MCP — 문서와 시스템을 함께 (7-3)
        # ===================================================================
        print("\n=== C. RAG + MCP ===")
        cs_agent = create_agent(
            model,
            tools=[search_policy, *mcp_tools],  # 5장 RAG 도구 + 7장 MCP 도구
            system_prompt=(
                "당신은 한빛몰 CS 상담원입니다. 규정은 search_policy로, 주문 정보는 get_order로 반드시 확인하세요. "
                "환불 가능 여부는 규정의 기한과 days_since_delivery(배송 후 지난 일수)를 비교해 판단하고, 환불을 확정하지 마세요. "
                "고객이 환불을 신청하면 request_refund로 접수만 하세요."
            ),
        )
        show(await cs_agent.ainvoke({"messages": [{"role": "user", "content": "A1002 머그컵 세트가 마음에 안 들어요. 환불 되나요?"}]}))
        show(await cs_agent.ainvoke({"messages": [{"role": "user", "content": "A1002 환불 신청해 주세요. 사이즈가 작아요."}]}))
        stop_after("C")


asyncio.run(main())
