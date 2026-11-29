"""
4-4. 담당자 장기 기억

서비스: CS 이메일 도우미
  지금까지  맞춤 응대 · 보안 · 가드레일(앞·뒤)
  이번에    대화방을 바꿔도 선호·정책을 기억함

블록
  A  저장소에 직접 put / get (모델 없음)
  B  매 요청마다 기억을 참고하게 주입 (주석 해제)
  C  필요할 때만 도구로 저장·조회 (주석 해제)

보안
  - user_id를 도구 인자로 받지 않음

실행 전: Ollama + llama3.1
"""

import uuid  # Append 저장 시 항목이 안 겹치게 고유 key를 만들려고
from dataclasses import dataclass  # Context 스키마
from typing import Callable, Dict, List, TypedDict  # 타입 힌트

from langchain.agents import create_agent  # 에이전트 생성
from langchain.agents.middleware import ModelRequest, ModelResponse, wrap_model_call  # 기억 주입용
from langchain.tools import ToolRuntime, tool  # store/context를 도구 인자로 노출하지 않으려고
from langchain_ollama import ChatOllama  # Ollama
from langgraph.checkpoint.memory import InMemorySaver  # 한 thread 안의 단기 대화
from langgraph.store.memory import InMemoryStore  # thread를 넘는 장기 기록

MODEL = "llama3.1"  # 모델 이름
model = ChatOllama(model=MODEL, temperature=0.0, num_ctx=2048)  # 채팅 모델


@tool  # 메일 발송
def send_email_tool(to: str, subject: str, body: str) -> str:
    """지정한 주소로 이메일을 보내는 도구(프로토타입)."""
    return f"Email sent. to={to}, subject={subject}"


@tool  # 메일 조회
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


@dataclass  # Store namespace용 신원
class Context:
    user_id: str  # Store를 사용자별로 나누는 키
    app_name: str  # 같은 사용자라도 앱별로 기억을 분리하려고


class UserInfo(TypedDict):  # 도구가 아무 dict나 저장하지 못하게 필드를 고정
    personal_information: str  # 이름 등
    preference: str  # 응대 선호


store = InMemoryStore()  # 수업용 인메모리(프로세스 종료 시 사라짐)


# ---------------------------------------------------------------------------
# A. Store put / get — LLM 없이 저장소 API만 (같은 key면 덮어씀, 다른 key면 늘어남)
# ---------------------------------------------------------------------------
print("=== A. put / get ===")

namespace = ("user_001", "email_assistant")  # (user, app) 계층 — ID 충돌·혼선 방지
store.put(
    namespace,  # 어디에
    "memory_001",  # 항목 key
    {
        "facts": [
            "담당자는 고객 메일 회신 시 정중체를 선호함",
            "환불 안내는 승인 전 확정 문구를 쓰지 않음",
        ],
        "language": "Korean",
    },  # 무엇을
)
print("get:", store.get(namespace, "memory_001").value)  # 방금 넣은 값이 그대로 나오는지

store.put(
    namespace,
    "memory_002",  # key가 다르면 덮어쓰지 않고 항목이 늘어남
    {
        "facts": [
            "자주 쓰는 서명: CS팀 Jay",
            "우선 처리 키워드: 배송 파손, 환불",
        ]
    },
)
print("get:", store.get(namespace, "memory_002").value)  # memory_002 확인


# ---------------------------------------------------------------------------
# B. wrap_model_call 주입 — 매 요청마다 Store → system_prompt (주석 해제)
# ---------------------------------------------------------------------------
# print("\n=== B. wrap_model_call 주입 ===")
#
# @wrap_model_call  # 매 모델 호출 전 Store → 시스템 프롬프트
# def inject_memory(
#     request: ModelRequest,
#     handler: Callable[[ModelRequest], ModelResponse],
# ) -> ModelResponse:
#     ns = (request.runtime.context.user_id, request.runtime.context.app_name)  # namespace
#     memories = request.runtime.store.search(ns)  # 해당 사용자·앱 기억 검색
#     facts = []
#     for item in memories:
#         facts.extend(item.value.get("facts", []))  # facts만 모음
#     memory_text = "\n- ".join(facts) if facts else "기록된 정보 없음"  # 프롬프트용 문자열
#     base = request.system_prompt or ""  # 기존 시스템 프롬프트 유지
#     return handler(
#         request.override(
#             system_prompt=base + f"\n[장기 메모리]\n- {memory_text}"  # 매 요청 주입
#         )
#     )
#
# agent_inject = create_agent(
#     model,
#     tools=[read_email_tool, send_email_tool],
#     checkpointer=InMemorySaver(),
#     store=store,  # 안 넘기면 runtime.store가 비어 주입이 실패함
#     context_schema=Context,
#     middleware=[inject_memory],
# )
# r_b = agent_inject.invoke(
#     {"messages": [{"role": "user", "content": "나에 대해 알고 있는 응대 선호·정책 알려줘"}]},
#     config={"configurable": {"thread_id": "inject"}},
#     context=Context(user_id="user_001", app_name="email_assistant"),
# )
# print("B 최종:", r_b["messages"][-1].content)


# ---------------------------------------------------------------------------
# C. ToolRuntime save / get — 다른 thread_id로 조회 (주석 해제)
# ---------------------------------------------------------------------------
# print("\n=== C. ToolRuntime save / get ===")
#
# @tool
# def get_user_info(runtime: ToolRuntime) -> str:  # user_id는 인자로 받지 않음(타 사용자 공간 방지)
#     """현재 담당자의 저장된 이름·응대 선호를 조회합니다."""
#     memories = runtime.store.search(
#         (runtime.context.user_id, runtime.context.app_name)  # 신원은 Runtime에서만
#     )
#     if not memories:
#         return "기록된 정보 없음"
#     lines = []
#     for item in memories:
#         data = item.value
#         if "personal_information" in data:
#             lines.append(f"- 개인정보: {data['personal_information']}")
#         if "preference" in data:
#             lines.append(f"- 선호도: {data['preference']}")
#     return "\n".join(lines) if lines else "형식 불일치"
#
# @tool
# def save_user_info(user_info: UserInfo, runtime: ToolRuntime) -> str:
#     """담당자 이름·응대 선호를 장기 메모리에 저장합니다."""
#     key = str(uuid.uuid4())  # Append: 이력을 남기고 싶을 때
#     runtime.store.put(
#         (runtime.context.user_id, runtime.context.app_name),
#         key,
#         user_info,
#     )
#     return f"저장 완료 (ID: {key})"
#
# agent_tools = create_agent(
#     model,
#     tools=[read_email_tool, send_email_tool, get_user_info, save_user_info],
#     checkpointer=InMemorySaver(),
#     store=store,
#     context_schema=Context,
# )
# ctx = Context(user_id="user_001", app_name="email_assistant")
# agent_tools.invoke(  # thread=save 에서 저장
#     {
#         "messages": [
#             {
#                 "role": "user",
#                 "content": "내 담당자 이름은 Alice야. 정중체를 선호해. 저장해줘.",
#             }
#         ]
#     },
#     config={"configurable": {"thread_id": "save"}},
#     context=ctx,
# )
# r_c = agent_tools.invoke(  # thread=load 는 단기 State가 비어도 Store는 공유
#     {"messages": [{"role": "user", "content": "나에 대해 아는 정보 말해줘"}]},
#     config={"configurable": {"thread_id": "load"}},
#     context=ctx,
# )
# print("C 최종:", r_c["messages"][-1].content)
