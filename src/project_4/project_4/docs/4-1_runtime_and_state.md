# 4-1. 담당자 맞춤 응대 — Runtime & State

## 이번 코드가 만드는 CS Mail Agent 기능

실습 파일: `project_4/01_context_injection.py`

이번 코드는 **CS Mail Agent의「담당자 맞춤 응대」** 를 구현하기 위한 내용입니다.

CS 담당자(예: Jay Park)가 에이전트에게 일을 맡길 때,  
에이전트가 **누가 쓰는지**를 알고 답해야 서비스로 쓸 수 있습니다.  
이름·역할이 컨텍스트에 없으면 「제 이름이 뭐죠?」에도 일반 봇처럼 대답합니다.

### 붙이면 어떻게 동작하는가

| | 동작 |
|--|------|
| 없으면 (블록 A) | Runtime에 이름은 있어도 모델은 모름 → 이름을 맞히지 못함 |
| 있으면 (블록 B) | 모델 호출 직전, 시스템 프롬프트에 이름을 **넣음** → 「Jay Park」으로 맞춤 답 |

담당자가 「최근 메일 제목만 알려줘. 내 이름도」라고 물으면,  
메일 Tool로 문의를 읽은 뒤 **자신의 담당자 이름까지** 알고 짧게 답하게 됩니다.

LangChain에서는 Runtime `context_schema`와 `wrap_model_call` 주입으로 구현합니다.  
도구·`checkpointer`는 `agent_basics` 구성을 유지합니다.

| 블록 | 내용 |
|------|------|
| A | `@before_model`로 state / runtime 관측 (이름은 모를 수 있음) |
| B | `@wrap_model_call`로 user_name → system_prompt 주입 (주석 해제) |

환경: **Ollama + `llama3.1`**

---

## 1. Runtime과 State의 정의

컨텍스트 엔지니어링을 코드로 구현하려면, 한 번의 실행에서 **고정되는 것**과 **누적·변경되는 것**을 분리해야 합니다.

| | Runtime | State |
|--|---------|--------|
| 정의 | 한 번의 실행에서 고정되는 환경 | 실행 중 누적·변경되는 데이터 |
| 구성 예 | `context`(사용자 신원·권한), `store`(영구 저장소 접근자), `stream_writer` | `messages`(대화 기록), 도구 결과(`ToolMessage`) |
| 변경 | 실행이 시작되면 도중에 바뀌지 않음 | 모델·도구가 돌 때마다 갱신됨 |

- **context**: 이번 실행의 사용자 신원·권한·앱 설정. `invoke(..., context=...)`로 주입합니다.
- **store**: 세션을 넘는 영구 저장소 접근자. 4-4절에서 다룹니다.
- **messages**: 사용자·도구·AI 발화가 시간 순으로 쌓이는 기록입니다. 언어 모델은 이 기록(또는 그 일부)을 입력으로 받아 다음 답을 만듭니다.

`agent.invoke`가 호출되면 Runtime이 구성되고 State가 초기화된 뒤, 미들웨어와 모델·도구를 거치며 State가 갱신되고 최종 State가 반환됩니다. 3장에서 출력해 본 `messages`도 이 State의 일부입니다.

![Runtime과 State 실행 흐름](images/4-1-runtime-state-flow.png)

---

## 2. Context 스키마와 미들웨어 훅

Runtime의 `context`는 의존성 주입의 창구이므로, **dataclass**로 스키마를 고정합니다.

`@dataclass`는 필드만 적으면 `__init__` 등을 자동 생성하는 파이썬 문법입니다.  
여기에서는 `Context(user_name="Jay Park")`처럼 **실행마다 고정할 신원 정보**의 모양을 정해 둡니다.  
`create_agent(..., context_schema=Context)`에 넘기면 `invoke(..., context=...)` 값이 그 타입으로 검증·변환됩니다.

```python
from dataclasses import dataclass

@dataclass
class Context:
    user_name: str
```

`context`에 값을 넣었다고 해서 모델이 자동으로 읽지는 않습니다. 실행 흐름에서 값을 읽어 모델 입력으로 넘기는 장치가 **커스텀 미들웨어**입니다.

3-4절에서 훅 6종을 이미 표로 다뤘습니다. 같은 여섯 가지를 **작성 방식**으로 묶으면 두 갈래입니다.

| 3-4에서 배운 훅 | 스타일 | 역할 |
|-----------------|--------|------|
| `before_agent`, `before_model`, `after_model`, `after_agent` | 노드 스타일 | State를 보고, 필요하면 **State를 갱신** |
| `wrap_model_call`, `wrap_tool_call` | 랩 스타일 | 호출을 감싸 **이번 요청(request)** 만 변형 |

4-1에서는 `before_model`(관측)과 `wrap_model_call`(적용)을 씁니다.  
둘 다 “이름을 모델이 알게” 만들 수 있지만, **고치는 대상이 다릅니다.**

---

## 3. 노드 스타일: before_model — 관측과 State 업데이트

`@before_model`은 **모델을 부르기 직전**마다 실행됩니다. `state`와 `runtime`을 인자로 받습니다.

반환값에 따라 역할이 갈립니다.

| 반환 | 의미 |
|------|------|
| `None` | State를 바꾸지 않음 (관측·로깅) |
| `{"messages": [...], ...}` 같은 dict | 그 내용이 **State에 반영(업데이트)** |

즉 `before_model`은 “확인만 하는 훅”이 아닙니다. messages에 시스템 안내를 붙이거나 필드를 고치는 식으로 **에이전트가 들고 다니는 State를 바꿀 수 있습니다.**  
실습 A는 비교를 위해 **일부러 `return None`만** 합니다.

```python
# (참고) before_model로 State를 업데이트하는 예 — 이번 실습 A에서는 쓰지 않음
@before_model
def inject_via_state(state, runtime):
    name = runtime.context.user_name
    # messages에 남김 → checkpointer가 있으면 이후 턴에도 State에 누적될 수 있음
    return {
        "messages": [
            SystemMessage(content=f"담당자 이름은 {name}입니다.")
        ]
    }
```

![노드 스타일 훅 위치](images/4-1-node-style-hooks.png)

(실습 코드: `01_context_injection.py`의 A 블록)

```python
@before_model
def log_before_model(state, runtime):
    print(f"(step1) state:\n{state}")
    print(f"(step2) runtime:\n{runtime}")
    print(f"(step3) user_name: {runtime.context.user_name}")
    return None

agent_observe = create_agent(
    model,
    tools=tools,                      # 3-2와 동일
    checkpointer=InMemorySaver(),     # 3-3과 동일
    middleware=[log_before_model],
    context_schema=Context,           # 이번에 추가 — context= 를 타입 검증·변환
)

cfg = {"configurable": {"thread_id": "1"}}  # 3-3과 동일한 thread_id 표기

result_a = agent_observe.invoke(
    {"messages": [{"role": "user", "content": "제 이름이 뭐죠?"}]},
    config=cfg,
    context=Context(user_name="Jay Park"),
)
```

실행 결과 (예시 — 로컬 실행 값과 다를 수 있음)

- **(step1)** `state["messages"]`에 사용자 질문이 들어 있습니다.
- **(step2)** `Runtime(context=Context(user_name='Jay Park'), ...)`처럼 context가 고정되어 있습니다.
- **(step3)** `runtime.context.user_name`으로 `Jay Park`을 읽습니다.

여기서 중요한 점입니다. Runtime에 `user_name`이 있고 미들웨어가 읽었다고 해서, **모델이 그 이름을 아는 것은 아닙니다.** 모델은 시스템 프롬프트와 `messages`로 전달된 텍스트만 읽습니다.

A는 State도 안 고치고(`None`), 프롬프트도 안 고칩니다. 그래서 이름을 모릅니다.

---

## 4. before_model(State) vs wrap_model_call(request) — 차이

담당자 이름을 “모델이 알게” 만드는 길은 크게 두 가지입니다.

| | `before_model` + dict 반환 | `wrap_model_call` + `override` (실습 B) |
|--|---------------------------|----------------------------------------|
| 고치는 대상 | **State** (messages 등) | **이번 모델 호출의 request** |
| 남는 범위 | State에 쌓임 → checkpointer면 **이후 턴에도** 남을 수 있음 | 그번 호출 입력만 바뀜 → State 대화 기록은 그대로 |
| 실행 횟수 | 모델 호출마다 (도구 루프면 N번) | 모델 호출마다 (역시 N번) |
| 이름 자체 | `invoke(..., context=...)`에 이미 고정 | 동일 (`runtime.context`에서 읽음) |
| 이 절 선택 | A는 업데이트 **안 함** (관측만) | B는 system_prompt에 **적용** |

정리하면:

- 이름이 “한 번에 고정”되는 곳은 훅이 아니라 **`context=Context(...)` (Runtime)** 입니다.
- `before_model`로 dict를 반환하면 **State에 이름을 심는** 방식입니다.
- `wrap`의 `override`는 **State를 안 더럽히고**, 호출할 때마다 Runtime 값을 프롬프트에 실어 보내는 방식입니다.

이 절(맞춤 응대)은 “Runtime에 넣은 값을 모델 입력으로 옮긴다”를 보여 주려고 **B에서 wrap**을 씁니다.  
State에 시스템 메시지를 쌓는 방식도 가능하지만, 대화 기록·체크포인트에 이름이 남는 부작용을 같이 생각해야 합니다.

---

## 5. 랩 스타일: wrap_model_call로 적용하기

`@wrap_model_call`은 모델 호출을 감쌉니다. `request`와 `handler`를 받고, `request.override(...)`로 **이번 호출용 복사본**만 수정한 뒤 `handler`에 넘깁니다. State 원본 대화 기록을 영구히 바꾸지는 않습니다.

![랩 스타일 훅 위치](images/4-1-wrap-style-hooks.png)

(실습 코드: `01_context_injection.py`의 B 블록)

```python
@wrap_model_call
def inject_user_name(request: ModelRequest, handler) -> ModelResponse:
    user_name = request.runtime.context.user_name
    if user_name:
        request = request.override(
            system_prompt=(
                f"당신은 이메일 도우미입니다. 담당자 이름은 {user_name}입니다. "
                "한국어로 짧게 답하세요."
            )
        )
    return handler(request)

agent_inject = create_agent(
    model,
    tools=tools,
    checkpointer=InMemorySaver(),
    middleware=[inject_user_name],
    context_schema=Context,
)
```

실행 결과 (예시)

```text
최종 답변: Jay Park님입니다.
```

확인 포인트는 “Runtime.context의 값이 모델이 읽는 입력으로 이동했는가”입니다. `override(system_prompt=...)`는 State를 훼손하지 않고, 이번 모델 호출의 입력만 바꿉니다.

---

## 6. 실무 고려사항

**Runtime ≠ 모델이 아는 정보.**  
`context`에 넣은 값은 프롬프트·메시지 등으로 노출해야 합니다.

**`before_model`은 관측만이 아닙니다.**  
`return None`이면 관측, `return {...}`이면 State 업데이트입니다.  
호출마다 system_prompt만 바꾸려면 `@wrap_model_call` + `override`가 맞습니다.

**본선 구성은 유지합니다.**  
`tools`와 `checkpointer`는 유지하고, `context_schema`와 `middleware`를 붙입니다.

**`context_schema`는 검증용입니다.**  
스키마 없이도 `context=`는 전달되지만, 오타가 조용히 지나갑니다.

**`@dataclass` + checkpointer** 사용 시 Pydantic serializer 경고가 날 수 있습니다. 결과는 정상이면 무시해도 됩니다.

**로컬 모델은 표현이 흔들릴 수 있습니다.**  
이름 인식 여부가 학습 목표입니다.

---

## 7. 이 절 정리

| 개념 | 한 줄 |
|------|--------|
| Runtime | 한 실행에서 고정되는 환경 (`context`, `store` 등) |
| State | 실행 중 누적·변경되는 데이터 (`messages` 등) |
| Context 스키마 | dataclass로 주입 규격을 고정 |
| 훅 6종 | 3-4 표 = 노드 4종 + 랩 2종 |
| `@before_model` | `None`=관측 / dict=`State` 업데이트 |
| `@wrap_model_call` | `override`로 **이번 request**만 변형 (State 비누적) |

훅을 언제 고르는지 한 장 요약: [훅 6종](middleware_hooks_choice.md)

다음 절(4-2)에서는 같은 이메일 도우미에 조기 종료와 동적 라우팅 미들웨어를 얹습니다.
