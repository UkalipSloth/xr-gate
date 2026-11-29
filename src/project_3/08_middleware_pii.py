"""
08. Middleware — PIIMiddleware

본선 에이전트
  도구: 01과 동일 (이메일 도우미 유지)
  04에서 붙인 것 유지 → checkpointer= + cfg(thread_id)
  이번 절 → middleware에 PIIMiddleware

실행 전: Ollama + llama3.1

학습 순서
A : 필터링된 입력 확인
B : 최종 답변 (선택)

strategy: redact → [REDACTED_EMAIL]
          mask   → ************4321 / ****-****-****-4321
"""

from typing import Dict, List

from langchain.agents import create_agent
from langchain.agents.middleware import PIIMiddleware
from langchain.tools import tool
from langchain_ollama import ChatOllama
from langgraph.checkpoint.memory import InMemorySaver

MODEL = "llama3.1"

model = ChatOllama(model=MODEL, temperature=0.0, num_ctx=2048)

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
# A. 필터링된 입력
# ---------------------------------------------------------------------------
print("=== A. 필터링된 입력 ===")

agent = create_agent(
    model,
    tools=tools,
    checkpointer=InMemorySaver(),
    middleware=[
        PIIMiddleware(pii_type="email", strategy="redact", apply_to_input=True),
        PIIMiddleware(pii_type="credit_card", strategy="mask", apply_to_input=True),
    ],
)

prompt = (
    "제 연락 이메일은 user123@example.com 이고 "
    "카드번호는 1234123443214321 입니다. "
    "최근 온 메일 확인해 주세요."
)

response = agent.invoke({"messages": [{"role": "user", "content": prompt}]}, cfg)
print(response["messages"][0].content)

# ---------------------------------------------------------------------------
# B. 최종 답변 (선택)
# ---------------------------------------------------------------------------
# print("\n=== B. 최종 답변 ===")
# print(response["messages"][-1].content)
