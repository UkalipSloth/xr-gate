"""
04. Memory — 단기 메모리 (checkpointer + thread_id)

본선 에이전트
  도구: 01과 동일 (read_email_tool, send_email_tool)
  이번 절 → checkpointer=InMemorySaver()

실행 전: Ollama + llama3.1

학습 순서
A : checkpointer 없음 — 이름을 잊음
B : + checkpointer, 같은 thread_id (주석 해제)
C : 다른 thread_id (주석 해제, B와 함께)
D : thread_id=1 메시지 전체 (주석 해제, B와 함께)
"""

from typing import Dict, List

from langchain.agents import create_agent
from langchain.tools import tool
from langchain_ollama import ChatOllama
from langgraph.checkpoint.memory import InMemorySaver

MODEL = "llama3.1"

model = ChatOllama(model=MODEL, temperature=0.0, num_ctx=2048)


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
# A. create_agent(model, tools=tools)  — 메모리 없음
# ---------------------------------------------------------------------------
print("=== A. 메모리 없음 ===")
agent = create_agent(model, tools=tools)
agent.invoke(
    {"messages": [{"role": "user", "content": "저는 Jay 입니다. 메일 도우미로 도와주세요."}]}
)
result = agent.invoke(
    {"messages": [{"role": "user", "content": "방금 제 이름을 뭐라고 했죠?"}]}
)
print(result["messages"][-1].content)


# ---------------------------------------------------------------------------
# B. + checkpointer=InMemorySaver()  (선택) — 이번 절에서 붙는 한 줄
# ---------------------------------------------------------------------------
# print("\n=== B. 같은 thread_id ===")
# agent = create_agent(
#     model,
#     tools=tools,
#     checkpointer=InMemorySaver(),
# )
# cfg = {"configurable": {"thread_id": "1"}}
#
# response = agent.invoke(
#     {"messages": [{"role": "user", "content": "안녕하세요! 저는 Jay 입니다."}]},
#     cfg,
# )
# print("[첫 턴]", response["messages"][-1].content)
#
# response = agent.invoke(
#     {"messages": [{"role": "user", "content": "방금 제가 제 이름을 뭐라고 했죠?"}]},
#     cfg,
# )
# print("[둘째 턴]", response["messages"][-1].content)


# ---------------------------------------------------------------------------
# C. 다른 thread_id (선택) — B의 agent 필요
# ---------------------------------------------------------------------------
# print("\n=== C. 다른 thread_id ===")
# response = agent.invoke(
#     {"messages": [{"role": "user", "content": "지금까지 우리가 무슨 얘기를 나눴죠?"}]},
#     {"configurable": {"thread_id": "2"}},
# )
# print(response["messages"][-1].content)


# ---------------------------------------------------------------------------
# D. 디버깅 (선택) — B의 agent 필요
# ---------------------------------------------------------------------------
# print("\n=== D. thread_id=1 전체 메시지 ===")
# response = agent.invoke(
#     {"messages": [{"role": "user", "content": "지금까지 무슨 얘기 나눴죠?"}]},
#     {"configurable": {"thread_id": "1"}},
# )
# for i, msg in enumerate(response["messages"], start=1):
#     print(f"--- Message {i} ({msg.type}) ---")
#     print(msg.content)
#     print()
