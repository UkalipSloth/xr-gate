"""
07. Middleware — Human-in-the-loop

본선 에이전트
  도구: 01과 동일
  04에서 붙인 것 유지 → checkpointer= + cfg(thread_id)
  이번 절 → middleware에 HumanInTheLoopMiddleware

실행 전: Ollama + llama3.1

학습 순서
A : 조회 — 중단 없음
B : 발송 — 중단(__interrupt__), content '' 정상 (주석 해제)
C : approve 재개 (주석 해제, B와 함께)
"""

from typing import Dict, List

from langchain.agents import create_agent
from langchain.agents.middleware import HumanInTheLoopMiddleware, LLMToolEmulator
from langchain.tools import tool
from langchain_ollama import ChatOllama
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.types import Command

MODEL = "llama3.1"

model = ChatOllama(model=MODEL, temperature=0.0, num_ctx=2048)
emulator_model = ChatOllama(model=MODEL, temperature=0.0, num_ctx=2048)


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

agent = create_agent(
    model,
    tools=tools,
    checkpointer=InMemorySaver(),
    middleware=[
        LLMToolEmulator(model=emulator_model),
        HumanInTheLoopMiddleware(
            interrupt_on={
                "send_email_tool": {
                    "allowed_decisions": ["approve", "edit", "reject"]
                },
                "read_email_tool": False,
            }
        ),
    ],
)

cfg = {"configurable": {"thread_id": "1"}}


# ---------------------------------------------------------------------------
# A. 조회
# ---------------------------------------------------------------------------
print("=== A. 조회 ===")
response = agent.invoke(
    {"messages": [{"role": "user", "content": "무슨 메일 왔는지 확인해줘"}]},
    cfg,
)
print(response["messages"][-1].content)


# ---------------------------------------------------------------------------
# B. 발송 중단 (선택)
# ---------------------------------------------------------------------------
# print("\n=== B. 발송 중단 ===")
# result = agent.invoke(
#     {
#         "messages": [
#             {
#                 "role": "user",
#                 "content": "교수님한테 내일 찾아뵙겠다는 메일 작성해서 보내줘.",
#             }
#         ]
#     },
#     cfg,
# )
# print("__interrupt__ 존재:", "__interrupt__" in result)
# print("마지막 content:", repr(result["messages"][-1].content))
# print("interrupt:", result.get("__interrupt__"))


# ---------------------------------------------------------------------------
# C. approve 재개 (선택, B와 함께)
# ---------------------------------------------------------------------------
# print("\n=== C. approve 재개 ===")
# resumed = agent.invoke(
#     Command(resume={"decisions": [{"type": "approve"}]}),
#     cfg,
# )
# print(resumed["messages"][-1].content)
