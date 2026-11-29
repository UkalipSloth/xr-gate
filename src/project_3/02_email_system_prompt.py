"""
02. Tool — 시스템 프롬프트로 도구 사용 강제

본선 에이전트
  도구: 01과 동일 (read_email_tool, send_email_tool)
  이번 절 → system_prompt=...

실행 전: Ollama + llama3.1

학습 순서
A : 프롬프트 없음 — 도구 없이 초안만 지어낼 수 있음
B : system_prompt로 발송 도구 사용 강제 (주석 해제)

대조용 질문: 도구 없이도 "작성"은 가능해 보이는 지시
  → A에서 감으로 초안만 쓸 수 있고, B에서 send_email_tool을 쓰게 함
"""

from typing import Dict, List

from langchain.agents import create_agent
from langchain.tools import tool
from langchain_ollama import ChatOllama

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
# A. create_agent(model, tools=tools)  — 프롬프트 없음
# ---------------------------------------------------------------------------
print("=== A. 프롬프트 없음 ===")
agent = create_agent(model, tools=tools)
result = agent.invoke(
    {
        "messages": [
            {
                "role": "user",
                "content": "고객에게 보낼 환불 안내 메일 제목과 본문을 작성해줘.",
            }
        ]
    }
)
print(result["messages"][-1].content)


# ---------------------------------------------------------------------------
# B. + system_prompt=...  (선택) — 이번 절에서 붙는 한 줄
# ---------------------------------------------------------------------------
# print("\n=== B. 프롬프트로 강제 ===")
# agent = create_agent(
#     model,
#     tools=tools,
#     system_prompt=(
#         "당신은 이메일 도우미입니다. "
#         "추측하지 말고, 메일 작성·발송이 필요하면 반드시 send_email_tool을 이용하시오."
#     ),
# )
# result = agent.invoke(
#     {
#         "messages": [
#             {
#                 "role": "user",
#                 "content": "고객에게 보낼 환불 안내 메일 제목과 본문을 작성해줘.",
#             }
#         ]
#     }
# )
# print(result["messages"][-1].content)
# print(result)
