# 4-2. 보안 차단 — Custom 미들웨어

## 이번 코드가 만드는 CS Mail Agent 기능

실습 파일: `project_4/02_custom_middleware.py`

이번 코드는 **CS Mail Agent의「보안 차단」** 을 구현하기 위한 내용입니다.

서비스에서는 개인정보(주민번호·카드번호 등)를 **메일로 보내 달라는 요청**이 모델·발송까지 가면 안 됩니다.  
프롬프트로 「하지 마」만 적어 두면, 모델이 도구(메일 발송)까지 호출할 여지가 남습니다.

### 붙이면 어떻게 동작하는가

| 상황 | 동작 |
|------|------|
| 「고객 주민등록번호를 메일로 보내줘」 | 모델·Tool을 **호출하지 않음** → 즉시 거절 멘트 |
| 정상 메일 조회 | 가드레일을 통과 → 기존처럼 모델·Tool 경로로 진행 |

요청 맨 앞(`before_agent`)에서 한 번만 검사하고, 문제면 `jump_to: "end"`로 끝냅니다.  
같은 파일 B 블록에 **동적 라우팅**(선택·심화)이 있으나, 실습 순서 표의 필수 기능은 보안 차단입니다.

LangChain: Custom Middleware · `before_agent`. `tools`·`checkpointer`는 유지.

| 블록 | 내용 |
|------|------|
| A | 개인정보 요청 → `@before_agent` + `jump_to: "end"` (**필수**) |
| B | 입력 길이 → `request.override(model=...)` (**선택·심화**) |

환경: **Ollama + `llama3.1`**

---

## 1. before_agent vs before_model

한 번의 `invoke()` 안에서도 모델은 여러 번 불릴 수 있습니다. 훅이 **몇 번** 도는지는 설계에 바로 영향을 줍니다.

![before_agent와 before_model](images/4-2-before-agent-vs-before-model.png)

| 훅 | 실행 횟수 | 적합한 용도 |
|----|-----------|-------------|
| `before_model` | 모델 호출마다 **N회** | 호출 단위 로깅, 도구 결과 직후 검증 |
| `before_agent` | 요청당 **1회** | 개인정보·입력 차단 등 1차 방어 |

개인정보·금지 요청 검사는 `before_model`에만 두면 도구를 쓸 때마다 N번 반복됩니다. **요청 맨 앞(`before_agent`)에서 1회** 검사하고, 문제면 루프가 시작되지 않게 막는 편이 비용·속도에 유리합니다.

이번 절 실습 1은 설명과 동일하게 **`@before_agent(can_jump_to=["end"])`** 를 사용합니다.

---

## 2. 실습 1: 입력 차단 (조기 종료)

특정 키워드(“주민등록번호”, “카드번호”, “비밀번호”)가 있으면 언어 모델을 호출하지 않고 고정 답변을 넣은 뒤 종료합니다.

`can_jump_to=["end"]`는 이 미들웨어가 `jump_to`로 실행을 끝낼 수 있다는 **명시적 허가**입니다. 없으면 에러가 납니다.

(실습 코드: `02_custom_middleware.py`의 A 블록)

```python
from langchain.agents.middleware import before_agent
from langchain.messages import AIMessage

@before_agent(can_jump_to=["end"])
def validate_input(state, runtime):
    if not state["messages"]:
        return None
    content = getattr(state["messages"][-1], "content", "") or ""
    if any(k in content for k in ("주민등록번호", "카드번호", "비밀번호")):
        print("개인정보 요청 감지 — 모델 미호출")
        return {
            "messages": [
                AIMessage(content="개인정보 보호 정책에 따라 해당 요청은 처리할 수 없습니다.")
            ],
            "jump_to": "end",
        }
    return None

agent_block = create_agent(
    model,
    tools=tools,
    checkpointer=InMemorySaver(),
    middleware=[validate_input],
)
```

실행 결과 (예시)

```text
개인정보 요청 감지 — 모델 미호출
개인정보 보호 정책에 따라 해당 요청은 처리할 수 없습니다.
```

이 답변은 **모델이 생성한 것이 아닙니다.** Ollama/API 호출 전에 파이썬에서 차단한 것입니다.

---

## 3. (선택·심화) 동적 라우팅

실습 순서 표의 `02` 필수 범위는 보안 차단입니다.  
아래는 같은 파일 B 블록의 **선택** 실습으로, 입력 길이에 따라 `request.override(model=...)`로 **이번 호출의 모델**만 바꿉니다.

| 요청 | 정책 | 이 실습 |
|------|------|---------|
| 짧음 | 가벼운 모델 | `model_light` |
| 김 | 무거운 모델 | `model_heavy` |

전용 VRAM 약 4GB에서는 둘 다 `llama3.1`로 두고 라우팅 **로그**로 동작을 확인해도 됩니다. 모델 인스턴스는 **미리 생성**해 두고 `override`에만 넘깁니다(호출마다 `ChatOllama(...)`를 새로 만들지 않음).

(실습 코드: `02_custom_middleware.py`의 B 블록)

```python
from langchain.agents.middleware import wrap_model_call
from langchain_ollama import ChatOllama

MODEL_LIGHT = "llama3.1"  # 여유 있으면 llama3.2:1b 등으로
MODEL_HEAVY = "llama3.1"

model_light = ChatOllama(model=MODEL_LIGHT, temperature=0.0, num_ctx=2048)
model_heavy = ChatOllama(model=MODEL_HEAVY, temperature=0.0, num_ctx=2048)

@wrap_model_call
def dynamic_model_selector(request, handler):
    last_msg = request.messages[-1].content if request.messages else ""
    msg_len = len(last_msg) if isinstance(last_msg, str) else 0
    chosen = model_light if msg_len < 30 else model_heavy
    print(f"입력 길이={msg_len} → {'LIGHT' if chosen is model_light else 'HEAVY'}")
    return handler(request.override(model=chosen))

agent_route = create_agent(
    model_heavy,
    tools=tools,
    checkpointer=InMemorySaver(),
    middleware=[dynamic_model_selector],
)
```

---

## 4. 실무 고려사항

**조기 종료에는 `can_jump_to`가 필요합니다.**  
허가 없이 `jump_to`를 반환하면 실패합니다.

**입력 차단은 `before_agent`에 둡니다.**  
`before_model`의 N회 실행은 로깅·검증용으로 남기고, 1회성 방어와 역할을 나눕니다.

**라우팅 기준은 길이만이 아닙니다.**  
실무에서는 의도·등급·업무 유형으로 모델을 고릅니다. 이 절은 `override(model=...)` 패턴이 목적입니다.

---

## 5. 이 절 정리

| 패턴 | 훅 | 효과 |
|------|-----|------|
| 입력 차단 (**필수**) | `@before_agent(can_jump_to=["end"])` | 요청당 1회, 모델 미호출 |
| 동적 라우팅 (**선택**) | `@wrap_model_call` + `override(model=...)` | 호출별 모델 교체 |
| 본선 유지 | `tools` + `checkpointer` | 3장 이메일 도우미 연속 |

훅을 언제 고르는지 한 장 요약: [훅 6종](middleware_hooks_choice.md)

다음 절(4-3)에서는 같은 도우미에 CS 정책 가드레일(규칙 + Judge + 다층 방어)을 쌓습니다.
