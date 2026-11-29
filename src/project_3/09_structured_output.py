"""
09. Structured Output — response_format=ToolStrategy

본선 에이전트
  도구: 01과 동일
  04에서 붙인 것 유지 → checkpointer= + cfg(thread_id)
  이번 절 → response_format=ToolStrategy(EmailAnalysis)

실행 전: Ollama + llama3.1

학습 순서
A : structured_response
B : model_dump + 분기 (선택)

조회는 실제 샘플, 발송만 Emulator (3-4 범위 지정).
"""

from typing import Dict, List, Literal

from langchain.agents import create_agent
from langchain.agents.middleware import LLMToolEmulator
from langchain.agents.structured_output import ToolStrategy
from langchain.tools import tool
from langchain_ollama import ChatOllama
from langgraph.checkpoint.memory import InMemorySaver
from pydantic import BaseModel, Field

MODEL = "llama3.1"

model = ChatOllama(model=MODEL, temperature=0.0, num_ctx=2048)
emulator_model = ChatOllama(model=MODEL, temperature=0.0, num_ctx=2048)

cfg = {"configurable": {"thread_id": "1"}}


class EmailAnalysis(BaseModel):
    """이메일 내용을 분석한 결과 구조."""

    intent: Literal["complaint", "inquiry", "confirmation", "other"] = Field(
        description="이메일의 주요 의도 (complaint=불만, inquiry=문의, confirmation=확인, other=기타)"
    )
    sentiment: Literal["positive", "negative", "neutral"] = Field(
        description="고객의 감정 상태"
    )
    summary: str = Field(description="이메일의 핵심 내용을 1~2문장으로 짧게 요약")
    next_action: str = Field(
        description="담당자가 취해야 할 다음 단계 (예: 환불 부서 이관, 매뉴얼 링크 발송 등)"
    )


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
    model=model,
    tools=tools,
    checkpointer=InMemorySaver(),
    response_format=ToolStrategy(EmailAnalysis),
    middleware=[
        LLMToolEmulator(tools=["send_email_tool"], model=emulator_model),
    ],
)


# ---------------------------------------------------------------------------
# A. + response_format=ToolStrategy(EmailAnalysis)
# ---------------------------------------------------------------------------
print("=== A. structured_response ===")
response = agent.invoke(
    {
        "messages": [
            {
                "role": "user",
                "content": (
                    "최근 온 메일을 읽고, 고객의 의도와 감정, 요약, "
                    "그리고 필요한 다음 조치를 분석해줘."
                ),
            }
        ]
    },
    cfg,
)
analysis = response["structured_response"]
print(analysis)


# ---------------------------------------------------------------------------
# B. 후처리 분기 (선택)
# ---------------------------------------------------------------------------
# print("\n=== B. model_dump + 분기 ===")
# data_for_db = analysis.model_dump()
# print(data_for_db)
#
# if data_for_db["intent"] == "complaint" and data_for_db["sentiment"] == "negative":
#     print("🚨 [긴급] 불만 접수! CS팀에 즉시 알림을 전송합니다.")
#     print(f"요약: {data_for_db['summary']}")
# elif data_for_db["intent"] == "inquiry":
#     print("ℹ️ 일반 문의 접수. 자동 회신 프로세스를 시작합니다.")
