"""
05. Middleware — LLM Tool Emulator

본선 에이전트
  도구: 01과 동일
  04에서 붙인 것 유지 → checkpointer= + cfg(thread_id)
  이번 절 → middleware=[LLMToolEmulator(...)]

실행 전: Ollama + llama3.1

학습 순서
A : 모든 도구 에뮬레이션
B : 발송만 에뮬레이션 (주석 해제)

tools= None → 전부 / ["send_email_tool"] → 지정만 / [] → 없음
"""

from typing import Dict, List

from langchain.agents import create_agent
from langchain.agents.middleware import LLMToolEmulator
from langchain.tools import tool
from langchain_ollama import ChatOllama
from langgraph.checkpoint.memory import InMemorySaver

MODEL = "llama3.1"

model = ChatOllama(model=MODEL, temperature=0.0, num_ctx=2048)
emulator_model = ChatOllama(model=MODEL, temperature=0.0, num_ctx=2048)

cfg = {"configurable": {"thread_id": "1"}}


@tool
def send_email_tool(to: str, subject: str, body: str) -> str:
    """지정한 주소로 이메일을 보내는 도구(프로토타입)."""
    return f"Email sent. to={to}, subject={subject}"


@tool
def read_email_tool(limit: int = 3) -> List[Dict[str, str]]:
    """최근 받은 이메일을 조회하는 도구(프로토타입)."""
    emails = [
        {
            "from": "customer@example.com",
            "subject": "배송 파손 및 환불 문의",
            "body": "어제 구매한 제품이 완전히 파손돼서 도착했어요. 당장 환불 가능한가요?",
        },
        {
            "from": "hr@example.com",
            "subject": "정책 안내",
            "body": "이번 주 금요일 팀 미팅이 있습니다.",
        },
    ]
    return emails[:limit]


tools = [read_email_tool, send_email_tool]


# ---------------------------------------------------------------------------
# A. + middleware=[LLMToolEmulator(...)]  (checkpointer는 04에서 유지)
# ---------------------------------------------------------------------------
print("=== A. 전부 에뮬레이션 ===")
agent = create_agent(
    model,
    tools=tools,
    checkpointer=InMemorySaver(),
    middleware=[
        LLMToolEmulator(model=emulator_model),
    ],
)
response = agent.invoke(
    {"messages": [{"role": "user", "content": "최근 온 메일 확인하고 알아서 답장해줘."}]},
    cfg,
)
print(response["messages"][-1].content)


# ---------------------------------------------------------------------------
# B. 발송만 에뮬레이션 (선택)
# ---------------------------------------------------------------------------
# print("\n=== B. 발송만 에뮬레이션 ===")
# agent = create_agent(
#     model,
#     tools=tools,
#     checkpointer=InMemorySaver(),
#     middleware=[
#         LLMToolEmulator(tools=["send_email_tool"], model=emulator_model),
#     ],
# )
# response = agent.invoke(
#     {"messages": [{"role": "user", "content": "최근 온 메일 확인하고 알아서 답장해줘."}]},
#     cfg,
# )
# print(response["messages"][-1].content)
