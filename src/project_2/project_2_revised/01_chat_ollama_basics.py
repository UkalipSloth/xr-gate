"""
01. ChatOllama 기본 호출 실습

실행 전
1. Ollama 실행 중인지 확인
2. ollama pull qwen3:4b  (또는 2-1절에서 고른 모델)
3. pip install -U langchain-ollama

학습 순서
A~D : 원본처럼 먼저 전체 응답을 보고, Qwen3 사고 과정이 어디에 붙는지 확인
E   : (파일 맨 아래, 주석) 답을 깔끔하게 보는 방법 실습 — 주석을 해제하며 단계적으로 실행

[실습] 파라미터는 model = ChatOllama(...) 숫자만 바꿔 비교하세요.
전용 VRAM 4GB면 num_ctx는 4096 이상 올리지 않는 것을 권장합니다.

temperature  (말투/무작위성)
  0.0  → 거의 같은 답, 사실·요약·JSON에 적합
  0.7  → 자연스러운 대화
  1.0  → 표현이 다양해짐 (로컬은 보통 여기까지만)

num_predict (답 길이 상한, 토큰)
  50   → 한 문장도 중간에 끊길 수 있음
  200  → 짧은 설명에 무난
  512  → 여유 있음
  2000 → 더 길어질 수 있으나 느려짐

num_ctx (기억할 문맥 크기, 토큰)
  1024 → 짧음. 앞 대화/규칙이 잘릴 수 있음
  2048 → 이 PC 기본값
  4096 → 여유는 생기지만 느려질 수 있음 (4GB는 여기까지)

client_kwargs timeout (초)
  5    → 일부러 짧게 두면 타임아웃을 볼 수 있음
  120  → 실습 기본
"""

from langchain_ollama import ChatOllama

# 2-1절에서 고른 모델명으로 변경하세요.
MODEL = "llama3.1"

# ---------------------------------------------------------------------------
# A. 단일 호출 (invoke) — 원본: 전체 응답 객체 확인
# ---------------------------------------------------------------------------
model = ChatOllama(
    model=MODEL,
    temperature=0.0,   # ← 0.0 / 0.7 / 1.0 바꿔 보기
    num_predict=512,   # ← 50 / 200 / 512 바꿔 보기
    num_ctx=2048,      # ← 1024 / 2048 / 4096 바꿔 보기
    client_kwargs={"timeout": 120.0},  # ← 5 / 120 바꿔 보기
)

print("=== A. invoke (원본: 전체 응답 확인) ===")
response = model.invoke("안녕하세요. 당신은 누구입니까?") # 질문도 한번 바꿔보자
print(response)  # AIMessage 전체 → content / reasoning / metadata가 한눈에 보임
print("content:", response.content)
print("usage_metadata:", response.usage_metadata)


# ---------------------------------------------------------------------------
# B. temperature 비교 (선택) — 실행하려면 아래 주석 해제
# ---------------------------------------------------------------------------
# print("\n=== B. temperature ===")
# model_temp_0 = ChatOllama(model=MODEL, temperature=0.0, num_predict=100, num_ctx=2048)
# print("[Temperature 0.0]")
# response = model_temp_0.invoke("사과의 매력을 한 문장으로 표현해줘.")
# print("content:", response.content)
# print("usage_metadata:", response.usage_metadata)

# model_temp_1 = ChatOllama(model=MODEL, temperature=1.0, num_predict=200, num_ctx=2048)
# print("[Temperature 1.0]")
# response = model_temp_1.invoke("사과의 매력을 한 문장으로 표현해줘.")
# print("content:", response.content)
# print("usage_metadata:", response.usage_metadata)


# ---------------------------------------------------------------------------
# C. stream
# ---------------------------------------------------------------------------
# print("\n=== C. stream ===")
# model = ChatOllama(model=MODEL, temperature=1.0, num_predict=200, num_ctx=2048)
# for chunk in model.stream("AI Agent란 무엇인지 300자 내외로 설명해 주세요"):
#     print(chunk.content, end="", flush=True)
# print()


# ---------------------------------------------------------------------------
# D. batch — 전용 VRAM 4GB면 max_concurrency=2 권장
# ---------------------------------------------------------------------------
# print("\n=== D. batch ===")
# model = ChatOllama(model=MODEL, temperature=1.0, num_predict=200, num_ctx=2048)
# inputs = [
#     "과적합(Overfitting)이 뭔가요? 한 줄로 요약해줘.",
#     "앵무새의 털 색상이 화려한 이유를 한 줄로 요약해줘.",
#     "AI Agent의 핵심 특징 한 가지는?",
# ]
# responses = model.batch(inputs, config={"max_concurrency": 2})
# for i, res in enumerate(responses):
#     print(f"[{i + 1}번 답변] {res.content}")