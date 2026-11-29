"""
03. 대화 맥락(메모리) 실습

실행 전: Ollama 실행 + 모델 pull. MODEL만 바꾸면 됩니다.
기본 실행: 메시지 객체로 이름 기억하기.
딕셔너리 / 슬라이딩 윈도우 / trim_messages 는 주석 해제 후 실행.

Qwen3: reasoning=True + print(response.content) 만 사용
  → print(response) 하면 reasoning_content 영어 사고까지 같이 보입니다.
"""

import re

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage
from langchain_core.messages.utils import count_tokens_approximately, trim_messages
from langchain_ollama import ChatOllama

MODEL = "llama3.1"


def clean_text(text: str) -> str:
    if not text:
        return text
    return re.sub(r"<think>[\s\S]*?</think>", "", text, flags=re.IGNORECASE).strip()


# ---------------------------------------------------------------------------
# [실습] 대화 메모리 장에서는 특히 num_ctx 를 바꿔 보세요.
# 메시지를 쌓아 둔 뒤 num_ctx 를 낮추면, 이름·시스템 규칙이 사라질 수 있습니다.
#
# num_ctx
#   512 / 1024 → 앞부분(이름, 시스템 메시지)이 잘리기 쉬움
#   2048       → 기본. 이 실습에 무난
#   4096       → 여유는 생기지만 4GB VRAM에서는 느려질 수 있음
#
# num_predict
#   50  → 답이 짧아지거나 끊김
#   256 → 기본
#
# temperature 는 01번 파일에서 먼저 비교하는 것을 권장합니다.
# ---------------------------------------------------------------------------
model = ChatOllama(
    model=MODEL,
    temperature=0.0,
    num_predict=256,   # ← 50 / 256 바꿔 보기
    num_ctx=2048,      # ← 512 / 1024 / 2048 / 4096 바꿔 보기
)


# ---------------------------------------------------------------------------
# A. 메시지 객체 — 페르소나 + 이전 대화 누적
# ---------------------------------------------------------------------------
print("=== A. 메시지 객체 ===")
messages = [
    SystemMessage("당신은 친절한 조교입니다. 한국어로만 짧게 답하세요."),
    HumanMessage("안녕하세요. 저는 Jay라고 합니다."),
    AIMessage("안녕하세요 Jay님, 반갑습니다. 무엇을 도와드릴까요?"),
    HumanMessage("제가 방금 제 이름을 뭐라고 했죠?"),
]
response = model.invoke(messages)
# print(response)  # 전체 AIMessage (영어 reasoning_content 포함)
print(clean_text(response.content))  # 답만


# ---------------------------------------------------------------------------
# B. 딕셔너리 메시지 (선택)
# ---------------------------------------------------------------------------
# print("\n=== B. 딕셔너리 ===")
# messages = [
#     {"role": "system", "content": "당신은 유능한 로켓 전문가입니다. 한국어로만 답하세요."},
#     {"role": "human", "content": "안녕하세요. 궁금한 게 있어요!"},
#     {"role": "ai", "content": "로켓 관련 무엇이든 물어보세요."},
#     {"role": "human", "content": "추진 방식 차이를 한 문장으로 설명해 주세요"},
# ]
# print(clean_text(model.invoke(messages).content))


# ---------------------------------------------------------------------------
# C. 슬라이딩 윈도우: 시스템 고정 + 최근 N개 (선택)
# ---------------------------------------------------------------------------
# print("\n=== C. 슬라이딩 윈도우 ===")
# full_messages = [
#     SystemMessage("당신은 친절한 조교입니다. 한국어로만 짧게 답하세요."),
#     HumanMessage("제 이름은 Jay입니다."),
#     AIMessage("안녕하세요 Jay님."),
#     HumanMessage("파이썬이 뭐예요?"),
#     AIMessage("프로그래밍 언어입니다."),
#     HumanMessage("제가 방금 제 이름을 뭐라고 했죠?"),
# ]
# system_msg = full_messages[0]
# recent = full_messages[1:][-4:] # 숫자를 바꿔보며 실습해보기
# windowed = [system_msg] + recent
# print(clean_text(model.invoke(windowed).content))


# ---------------------------------------------------------------------------
# D. 토큰 예산 기반 트리밍 (선택)
#    max_tokens는 num_ctx(2048)보다 작게. 답변 생성 여유도 남겨 둡니다.
# ---------------------------------------------------------------------------
# print("\n=== D. trim_messages ===")
# full_messages = [
#     SystemMessage("당신은 친절한 조교입니다. 한국어로만 짧게 답하세요."),
#     HumanMessage("제 이름은 Jay입니다."),
#     AIMessage("안녕하세요 Jay님."),
#     HumanMessage("파이썬이 뭐예요?"),
#     AIMessage("프로그래밍 언어입니다."),
#     HumanMessage("제가 방금 제 이름을 뭐라고 했죠?"),
# ]
# trimmed = trim_messages(
#     full_messages,
#     strategy="last",
#     token_counter=count_tokens_approximately,
#     max_tokens=1500,
#     include_system=True,
#     start_on="human",
#     end_on=("human", "ai"),
# )
# response = model.invoke(trimmed)
# print("content:", clean_text(response.content))
# print("usage_metadata:", response.usage_metadata)