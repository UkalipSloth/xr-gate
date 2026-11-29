"""
06. Middleware — TodoListMiddleware

본선 에이전트
  도구: 01과 동일
  04에서 붙인 것 유지 → checkpointer= + cfg(thread_id)
  이번 절 → middleware에 TodoListMiddleware() 추가

실행 전: Ollama + llama3.1

학습 순서
A : Emulator + TodoList
B : messages 로그 (선택)
"""

from typing import Dict, List

from langchain.agents import create_agent
from langchain.agents.middleware import LLMToolEmulator, TodoListMiddleware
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
# A. middleware=[Emulator, TodoListMiddleware()]
# ---------------------------------------------------------------------------
print("=== A. TodoList ===")
agent = create_agent(
    model,
    tools=tools,
    checkpointer=InMemorySaver(),
    middleware=[
        LLMToolEmulator(model=emulator_model),
        TodoListMiddleware(),
    ],
)
result = agent.invoke(
    {
        "messages": [
            {
                "role": "user",
                "content": (
                    "온 메일 다 확인한 뒤 요약해 보고해. "
                    "그 다음 답장 작성해 회신 보내줘. "
                    "마지막으로 어떻게 보냈는지 보고해."
                ),
            }
        ]
    },
    cfg,
)
print(result["messages"][-1].content)


# ---------------------------------------------------------------------------
# B. 실행 로그 (선택)
# ---------------------------------------------------------------------------
# print("\n=== B. messages 전체 ===")
# print(result)
