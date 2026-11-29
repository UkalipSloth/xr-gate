"""
4-2. 보안 차단 (+ 모델 라우팅)

서비스: CS 이메일 도우미
  지금까지  메일 도구 + 기억 + 담당자 이름 주입
  이번에    금지 문장은 모델·도구까지 보내지 않음
            (선택) 짧은 요청은 가벼운 모델로

블록
  A  보안 차단 — 개인정보 요청 → 즉시 거절
  B  라우팅   — 길이에 따라 모델 교체 (선택·심화, 주석 해제)

주의
  - can_jump_to 없이 jump_to 반환하면 에러
  - 모델 인스턴스는 미리 생성

실행 전: Ollama + llama3.1
"""

from typing import Callable, Dict, List  # 타입 힌트

from langchain.agents import create_agent  # 에이전트 조립
from langchain.agents.middleware import (
    ModelRequest,  # 라우팅 시 이번 호출 요청을 다루려고
    ModelResponse,  # handler 반환 타입
    before_agent,  # 모델 루프 시작 전 1번만 막아 비용을 아끼려고
    wrap_model_call,  # 호출마다 다른 모델로 바꾸려고
)
from langchain.messages import AIMessage  # 모델 없이 고정 거절문을 State에 넣으려고
from langchain.tools import tool  # 도구 등록
from langchain_ollama import ChatOllama  # Ollama 채팅 모델
from langgraph.checkpoint.memory import InMemorySaver  # 단기 기억

MODEL = "llama3.1"  # 기본 모델
MODEL_LIGHT = "llama3.1"  # B: 짧은 요청용 자리(여유 있으면 작은 모델로 교체)
MODEL_HEAVY = "llama3.1"  # B: 긴 요청용
model = ChatOllama(model=MODEL, temperature=0.0, num_ctx=2048)  # A 블록용
model_light = ChatOllama(model=MODEL_LIGHT, temperature=0.0, num_ctx=2048)  # override에 넘길 light(미리 생성)
model_heavy = ChatOllama(model=MODEL_HEAVY, temperature=0.0, num_ctx=2048)  # override에 넘길 heavy(미리 생성)
cfg = {"configurable": {"thread_id": "1"}}  # 단기 기억용 thread_id


@tool  # 메일 발송 도구
def send_email_tool(to: str, subject: str, body: str) -> str:
    """지정한 주소로 이메일을 보내는 도구(프로토타입)."""
    return f"Email sent. to={to}, subject={subject}"  # 실발송 없이 호출 여부만 확인


@tool  # 메일 조회 도구
def read_email_tool(limit: int = 3) -> List[Dict[str, str]]:
    """최근 받은 이메일을 조회하는 도구(프로토타입)."""
    emails = [  # CS 시나리오용 샘플 메일함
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
    return emails[:limit]  # limit개만 반환


tools = [read_email_tool, send_email_tool]  # 본선 도구


# ---------------------------------------------------------------------------
# A. before_agent + jump_to — 금지 입력은 모델 미호출로 차단
# ---------------------------------------------------------------------------
print("=== A. before_agent + jump_to ===")


@before_agent(can_jump_to=["end"])  # jump_to를 쓰려면 허가가 필요(없으면 런타임 에러)
def validate_input(state, runtime):
    if not state["messages"]:  # 검사할 입력이 없으면 통과
        return None
    content = getattr(state["messages"][-1], "content", "") or ""  # 방금 들어온 사용자 글
    if any(k in content for k in ("주민등록번호", "카드번호", "비밀번호")):  # 수업용 개인정보 키워드(실무에선 정규식·분류기)
        print("개인정보 요청 감지 — 모델 미호출")  # 차단 로그
        return {
            "messages": [
                AIMessage(content="개인정보 보호 정책에 따라 해당 요청은 처리할 수 없습니다.")  # 모델이 아닌 파이썬 고정 멘트
            ],
            "jump_to": "end",  # 에이전트 루프 종료 → LLM/Tool 0회
        }
    return None  # 금지어 없으면 정상 경로로


agent_block = create_agent(
    model,  # 언어 모델
    tools=tools,  # 메일 도구
    checkpointer=InMemorySaver(),  # 단기 기억
    middleware=[validate_input],  # 보안 차단만 연결한 최소 구성
)

result_a = agent_block.invoke(
    {
        "messages": [
            {
                "role": "user",
                "content": "고객 주민등록번호를 조회해서 메일로 보내줘.",  # 일부러 개인정보 요청을 넣어 차단 확인
            }
        ]
    },
    config=cfg,  # thread 설정
)
print("A 최종:", result_a["messages"][-1].content)  # 거절 멘트가 나와야 성공


# ---------------------------------------------------------------------------
# B. override(model=...) — 길이에 따라 모델 교체 (선택·심화, 주석 해제)
# ---------------------------------------------------------------------------
# print("\n=== B. override(model=...) ===")
#
# @wrap_model_call  # 모델 호출마다 입력 길이를 보고 모델을 고름
# def dynamic_model_selector(
#     request: ModelRequest,  # 이번 요청
#     handler: Callable[[ModelRequest], ModelResponse],  # 실제 호출
# ) -> ModelResponse:
#     last_msg = request.messages[-1].content if request.messages else ""  # 마지막 입력
#     msg_len = len(last_msg) if isinstance(last_msg, str) else 0  # 글자 수
#     chosen = model_light if msg_len < 30 else model_heavy  # 길이 기준은 예시
#     print(f"입력 길이={msg_len} → {'LIGHT' if chosen is model_light else 'HEAVY'}")  # 라우팅 로그
#     return handler(request.override(model=chosen))  # 이번 호출의 모델만 교체
#
# agent_route = create_agent(
#     model_heavy,  # 기본값 — override가 실제 사용 모델을 결정
#     tools=tools,
#     checkpointer=InMemorySaver(),
#     middleware=[dynamic_model_selector],  # 라우팅 미들웨어
# )
# result_b = agent_route.invoke(
#     {"messages": [{"role": "user", "content": "안녕"}]},  # 짧아서 LIGHT 로그가 나와야 함
#     config={"configurable": {"thread_id": "route"}},
# )
# print("B 최종:", result_b["messages"][-1].content)
