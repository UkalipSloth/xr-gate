"""
01. Tool — 이메일 도우미에 도구 붙이기

본선 에이전트 (3-2 ~ 3-5 관통)
  도구: read_email_tool, send_email_tool
  이번 절 → tools=[...]

실행 전: Ollama + llama3.1

학습 순서
A : tools=[] — 도구 없으면 메일함에 접근 못 함
B : tools=[read, send] — 같은 질문, 도구만 추가 (주석 해제)
C : 실행 로그 (주석 해제, B와 함께)
"""

from typing import Dict, List

from langchain.agents import create_agent
from langchain.tools import tool
from langchain_ollama import ChatOllama

MODEL = "llama3.1"

model = ChatOllama(model=MODEL, temperature=0.0, num_ctx=2048)


# ---------------------------------------------------------------------------
# 본선 도구 (02~09와 동일)
# ---------------------------------------------------------------------------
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
# A. create_agent(model, tools=[])
# ---------------------------------------------------------------------------
print("=== A. 도구 없음 ===")
agent = create_agent(model, tools=[])
result = agent.invoke(
    {"messages": [{"role": "user", "content": "최근 온 메일 확인해줘."}]}
)
print(result["messages"][-1].content)


# ---------------------------------------------------------------------------
# B. create_agent(model, tools=tools)  (선택) — 바뀐 것은 tools= 한 줄
# ---------------------------------------------------------------------------
# print("\n=== B. 도구 있음 ===")
# agent = create_agent(model, tools=tools)
# result = agent.invoke(
#     {"messages": [{"role": "user", "content": "최근 온 메일 확인해줘."}]}
# )
# print(result["messages"][-1].content)


# ---------------------------------------------------------------------------
# C. 실행 로그 (선택) — B의 result 사용
# ---------------------------------------------------------------------------
# print("\n=== C. messages 전체 ===")
# print(result)
