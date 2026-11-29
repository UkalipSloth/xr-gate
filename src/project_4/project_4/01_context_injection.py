"""
4-1. 담당자 맞춤 응대

서비스: CS 이메일 도우미
  3장까지   메일 읽고 쓰기 + 대화 기억
  이번에    담당자 이름을 알고 답하게 함

블록
  A  관측만 — Runtime에 이름은 넣었지만 모델에는 안 옮김
  B  적용   — Runtime에 넣은 뒤, wrap으로 모델 입력에 옮김 (주석 해제)

실행 전: Ollama + llama3.1
"""

from dataclasses import dataclass  # Context처럼 필드만 적는 설정 객체를 만들려고
from typing import Callable, Dict, List  # 도구·미들웨어 타입을 명확히 하려고

from langchain.agents import create_agent  # Tool+Memory+Middleware를 한 에이전트로 묶으려고
from langchain.agents.middleware import (
    ModelRequest,  # wrap_model_call에서 이번에 모델이 받을 입력을 다루려고
    ModelResponse,  # handler 반환 타입을 맞추려고
    before_model,  # 모델 직전 훅 — return None(관측) 또는 dict(State 업데이트) 가능
    wrap_model_call,  # 이번 모델 호출 request만 override (State messages는 안 쌓음)
)
from langchain.tools import tool  # 일반 함수를 에이전트가 호출하는 Tool로 등록하려고
from langchain_ollama import ChatOllama  # 수업 환경(로컬 Ollama)에 맞추려고
from langgraph.checkpoint.memory import InMemorySaver  # 같은 대화(thread)를 이어가게 하려고

MODEL = "llama3.1"  # 실습에서 통일해서 쓰는 로컬 모델명
model = ChatOllama(model=MODEL, temperature=0.0, num_ctx=2048)  # temperature=0으로 답을 안정화, num_ctx는 컨텍스트 상한
cfg = {"configurable": {"thread_id": "1"}}  # thread_id가 같으면 checkpointer가 이전 messages를 불러옴


@tool  # 데코레이터를 붙여야 모델이 '보낼 수 있는 행동'으로 인식함
def send_email_tool(to: str, subject: str, body: str) -> str:
    """지정한 주소로 이메일을 보내는 도구(프로토타입)."""
    return f"Email sent. to={to}, subject={subject}"  # 실제 SMTP 없이 호출 여부만 확인하려고


@tool  # 메일 조회 도구 등록
def read_email_tool(limit: int = 3) -> List[Dict[str, str]]:
    """최근 받은 이메일을 조회하는 도구(프로토타입)."""
    emails = [  # 외부 메일함 대신 CS 시나리오(파손·환불)용 고정 샘플
        {
            "from": "customer@example.com",  # 보낸 사람
            "subject": "배송 파손 및 환불 문의",  # 제목
            "body": "어제 구매한 제품이 완전히 파손돼서 도착했어요. 당장 환불 가능한가요?",  # 본문
        },
        {
            "from": "hr@example.com",  # 두 번째 샘플 발신자
            "subject": "정책 안내",  # 제목
            "body": "이번 주 금요일 팀 미팅이 있습니다.",  # 본문
        },
    ]
    return emails[:limit]  # limit를 넘겨도 샘플 범위를 넘지 않게

tools = [read_email_tool, send_email_tool]  # create_agent에 한 번에 넘길 목록

@dataclass  # Runtime에 넣을 고정 정보 스키마
class Context:
    user_name: str  # invoke마다 고정되는 '누가 쓰는지'(모델이 자동으로 아는 값 아님)

# ---------------------------------------------------------------------------
# A. Runtime에만 넣음 — context= 로 넣었지만 모델에는 아직 안 옮김
# ---------------------------------------------------------------------------
print("=== A. before_model 관측 (주입 전) ===")

@before_model  # 모델 호출 직전마다 실행 (도구 루프면 N번)
def log_before_model(state, runtime):
    print(f"(step1) state:\n{state}")  # 지금까지 쌓인 messages 등(누적 데이터)
    print(f"(step2) runtime:\n{runtime}")  # 이번 실행 환경(context가 여기 붙음)
    print(f"(step3) user_name: {runtime.context.user_name}")  # Runtime엔 이름이 있어도 모델 입력에 안 넣으면 모름
    return None  # 관측만. return {"messages": [...]} 로 State 업데이트도 가능하지만,
    # 모델 호출/실행마다 "담당자는 Jay Park" 같은 문구가 messages에 중복 쌓일 수 있음 → A는 None으로 둠


agent_observe = create_agent(
    model,  # 사용할 언어 모델
    tools=tools,  # 3장과 동일한 메일 도구 유지
    checkpointer=InMemorySaver(),  # 3장 단기 기억 유지
    middleware=[log_before_model],  # 관측만 — 아직 이름을 프롬프트에 안 넣음
    context_schema=Context,  # context=Context(...) 형태를 타입으로 고정·검증
)

result_a = agent_observe.invoke(
    {"messages": [{"role": "user", "content": "제 이름이 뭐죠?"}]},  # 이름 주입 여부를 바로 확인하는 질문
    config=cfg,  # thread_id 설정
    context=Context(user_name="Jay Park"),  # Runtime에는 넣지만 A에서는 모델 입력으로 안 옮김
)
print("A 최종:", result_a["messages"][-1].content)  # Jay Park을 모를 수 있음 → Runtime ≠ 모델이 본 컨텍스트


# ---------------------------------------------------------------------------
# B. Runtime에 넣은 이름 → wrap_model_call로 모델에 적용 (주석 해제)
#    1) invoke(..., context=Context(...))  ← A와 같이 Runtime에 넣음
#    2) wrap_model_call이 runtime.context에서 꺼내 system_prompt에 넣음
# ---------------------------------------------------------------------------
# print("\n=== B. Runtime 넣기 + 모델에 적용 ===")
#
# @wrap_model_call  # before_model(State 쌓기)과 다름 — 이번 request만 바꾸고 State는 안 남김
# def inject_user_name(
#     request: ModelRequest,  # 이번에 모델이 받을 요청
#     handler: Callable[[ModelRequest], ModelResponse],  # 실제 모델 호출 함수
# ) -> ModelResponse:
#     user_name = request.runtime.context.user_name  # ① Runtime에 넣어 둔 이름을 꺼냄 (고정값은 context=)
#     print(f"(B) Runtime에서 꺼낸 user_name: {user_name}")  # 적용 전에 Runtime 값을 확인
#     if user_name:  # 이름이 있을 때만
#         request = request.override(  # ② 이번 호출 system_prompt에만 적용 (messages State에 안 쌓음)
#             system_prompt=(
#                 f"당신은 이메일 도우미입니다. 담당자 이름은 {user_name}입니다. "
#                 "한국어로 짧게 답하세요."
#             )
#         )
#     return handler(request)  # 적용된 요청으로 모델 호출
#
# agent_inject = create_agent(
#     model,
#     tools=tools,
#     checkpointer=InMemorySaver(),
#     middleware=[inject_user_name],  # Runtime → 모델 적용 미들웨어
#     context_schema=Context,
# )
# result_b = agent_inject.invoke(
#     {"messages": [{"role": "user", "content": "제 이름이 뭐죠?"}]},
#     config={"configurable": {"thread_id": "inject"}},
#     context=Context(user_name="Jay Park"),  # A와 동일: 먼저 Runtime에 넣음
# )
# print("B 최종:", result_b["messages"][-1].content)  # 적용 후라 Jay Park으로 답해야 함
