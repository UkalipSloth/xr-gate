# 4-4. 장기 기억 — Store

## 이번 코드가 만드는 CS Mail Agent 기능

실습 파일: `project_4/04_long_term_memory.py`

이번 코드는 **CS Mail Agent의「장기 기억」** 을 구현하기 위한 내용입니다.

같은 상담창 안에서만 이어가는 단기 기억(`checkpointer`)은 `agent_basics`에서 이미 붙였습니다.  
서비스에서는 「정중체로 답한다」「환불은 승인 전 확정 문구를 쓰지 않는다」처럼  
**대화창이 바뀌어도** 남아야 하는 원칙이 필요합니다.

### 붙이면 어떻게 동작하는가

| 단계 | 동작 |
|------|------|
| 저장 | 「정중체를 선호해. 저장해줘」 → Store에 담당자 선호·원칙을 기록 |
| 다른 대화 | `thread_id`를 바꿔도 Store에서 다시 꺼냄 → 원칙을 알고 답함 |
| 주입 (B) | 매 요청마다 장기 기억을 시스템 프롬프트에 넣어 모델이 보게 함 |
| 도구 (C) | 필요할 때만 `save_user_info` / `get_user_info`로 저장·조회 |

단기 = 한 스레드 안의 대화 기록.  
장기 = 스레드와 무관하게 남는 Store 기록.

LangChain: `InMemoryStore` · 주입(`wrap_model_call`) · `ToolRuntime` memory tools.  
`tools`·`checkpointer` 유지.

| 블록 | 내용 |
|------|------|
| A | `put` / `get` (LLM 없음) |
| B | Store → system_prompt 상시 주입 (주석 해제) |
| C | Tool로 저장·조회 — 다른 `thread_id` (주석 해제) |

`InMemoryStore`는 프로세스 종료 시 사라집니다. 실무에서는 DB 연동 Store를 씁니다.

---

## 1. Store 구조

Store는 다음 세 층으로 정의합니다.

| 개념 | 정의 | 예 |
|------|------|-----|
| `namespace` | 기록을 묶는 **계층 키**(튜플) | `("user_001", "email_assistant")` |
| `key` | namespace 안에서의 **항목 식별자** | `"memory_001"` |
| `value` | 저장 내용(보통 `dict`) | `{"facts": [...]}` |

튜플 namespace를 쓰는 이유는 사용자·앱별로 계층을 나누어 ID 충돌과 데이터 혼선을 막기 위해서입니다.

| 메서드 | 역할 |
|--------|------|
| `store.put(namespace, key, value)` | 저장 (같은 key면 덮어쓰기) |
| `store.get(namespace, key)` | 한 건 조회 |
| `store.search(namespace, ...)` | namespace 전체 조회 등 (의미 검색은 5장) |

---

## 2. 실습 1: Store 기초

이 파일은 모델을 부르지 않습니다.

(실습 코드: `04_long_term_memory.py`의 A 블록)

```python
store = InMemoryStore()
namespace = ("user_001", "email_assistant")

store.put(
    namespace,
    "memory_001",
    {
        "facts": [
            "담당자는 고객 메일 회신 시 정중체를 선호함",
            "환불 안내는 승인 전 확정 문구를 쓰지 않음",
        ],
        "language": "Korean",
    },
)
print("get:", store.get(namespace, "memory_001").value)

store.put(
    namespace,
    "memory_002",
    {
        "facts": [
            "자주 쓰는 서명: CS팀 Jay",
            "우선 처리 키워드: 배송 파손, 환불",
        ]
    },
)
print("get:", store.get(namespace, "memory_002").value)
```

같은 key면 덮어쓰고, 다른 key면 항목이 늘어납니다. (`memory_001`과 `memory_002`)

---

## 3. 실습 2: 미들웨어 주입

`user_id` / `app_name`은 이번 실행의 신원이므로 `Context`로 둡니다. `@wrap_model_call`에서 `request.runtime.store.search(...)`로 facts를 모아 `system_prompt`에 `override`합니다. (`context_schema`를 지정하지 않으면 값이 검증 없이 그대로 전달됩니다.)

(실습 코드: `04_long_term_memory.py`의 B 블록)

```python
from langchain.agents.middleware import wrap_model_call

@wrap_model_call
def inject_memory(request, handler):
    namespace = (request.runtime.context.user_id, request.runtime.context.app_name)
    memories = request.runtime.store.search(namespace)

    facts = []
    for item in memories:
        facts.extend(item.value.get("facts", []))
    memory_text = "\n- ".join(facts) if facts else "기록된 정보 없음"

    base = request.system_prompt or ""  # 미지정 시 None 방어
    return handler(
        request.override(
            system_prompt=base + f"\n[장기 메모리]\n- {memory_text}"
        )
    )

agent = create_agent(
    model,
    tools=tools,
    checkpointer=InMemorySaver(),
    store=store,
    context_schema=Context,
    middleware=[inject_memory],
)
```

직관적이지만 **매 요청마다** 메모리를 넣어 토큰이 늘어납니다. 필요할 때만 도구로 읽고 쓰는 방식이 대안입니다.

---

## 4. 실습 3: Tool 기반 관리

이메일 도구에 `save_user_info` / `get_user_info`를 추가합니다.

1. **`runtime: ToolRuntime`** 으로 `context`·`store`를 주입합니다. 모델 스키마에 노출되지 않습니다.
2. **`user_id`를 Tool 인자로 받지 않습니다.** 환각으로 타 사용자 저장소를 건드리는 것을 막습니다.
3. 저장 구조는 `UserInfo` TypedDict로 고정합니다.

(실습 코드: `04_long_term_memory.py`의 C 블록)

```python
import uuid
from typing import TypedDict
from langchain.tools import tool, ToolRuntime

class UserInfo(TypedDict):
    personal_information: str
    preference: str

@tool
def get_user_info(runtime: ToolRuntime) -> str:
    """현재 담당자의 저장된 이름·응대 선호를 조회합니다."""
    memories = runtime.store.search(
        (runtime.context.user_id, runtime.context.app_name)
    )
    if not memories:
        return "기록된 정보 없음"
    lines = []
    for item in memories:
        data = item.value
        if "personal_information" in data:
            lines.append(f"- 개인정보: {data['personal_information']}")
        if "preference" in data:
            lines.append(f"- 선호도: {data['preference']}")
    return "\n".join(lines) if lines else "형식 불일치"

@tool
def save_user_info(user_info: UserInfo, runtime: ToolRuntime) -> str:
    """담당자 이름·응대 선호를 장기 메모리에 저장합니다."""
    key = str(uuid.uuid4())  # Append 전략
    runtime.store.put(
        (runtime.context.user_id, runtime.context.app_name),
        key,
        user_info,
    )
    return f"저장 완료 (ID: {key})"

agent_tools = create_agent(
    model,
    tools=[read_email_tool, send_email_tool, get_user_info, save_user_info],
    checkpointer=InMemorySaver(),
    store=store,
    context_schema=Context,
)
```

`runtime: ToolRuntime`은 도구 스키마에 노출되지 않습니다. 모델이 채우는 인자는 `user_info` 등뿐입니다.

**스레드를 넘는 확인은 C 블록**에서 합니다.  
첫 `invoke`(thread_id=`save`)로 「정중체를 선호해. 저장해줘」를 저장하고,  
두 번째 `invoke`(thread_id=`load`)로 「나에 대해 아는 정보 말해줘」를 묻습니다.  
단기 State는 갈라져도 같은 `store`·`context`이면 장기 기록이 남습니다. 이것이 3-3 단기와 4-4 장기의 차이입니다.

---

## 5. Append vs Upsert

| 전략 | key | 장점 | 단점 |
|------|-----|------|------|
| Append | 매번 UUID | 이력 추적 | 중복·필터 필요 |
| Upsert | 고정 (`"user_profile"`) | 최신값만 | 과거 맥락 소실 |

실습은 Append입니다. 목적에 따라 Upsert를 고르면 됩니다.

---

## 6. 실무 고려사항

**단기(`checkpointer`)와 장기(`store`)를 섞어 설명하지 않습니다.**  
스레드 안 맥락 vs 스레드를 넘는 프로필입니다.

**`user_id`는 Tool 인자로 열지 않습니다.**  
`ToolRuntime` / `runtime.context`에서만 읽습니다.

**로컬 tool calling은 불안정할 수 있습니다.**  
docstring과 “저장해줘” 같은 명시 요청, `temperature=0`을 유지합니다.

---

## 7. 4장 정리

| 절 | 주제 | 실습 | 한 줄 |
|----|------|------|--------|
| 4-1 | Runtime & State | `01` | 고정 환경 vs 누적 데이터. 랩 훅으로 주입 |
| 4-2 | Custom 미들웨어 | `02` | `before_agent` 조기 종료 (+ 선택: 동적 라우팅) |
| 4-3 | 가드레일 | `03` | A 앞(입력) → B 뒤(Judge) 추가 |
| 4-4 | 장기 메모리 | `04` | Store + 주입 또는 Tool |
| 4-5 | Full Agent | `05` | 전부 결합 |

4장 전체는 **하나의 이메일 도우미**에 부품을 붙인 구성입니다. 다음 절([4-5](4-5_full_agent.md))에서 `create_agent` 한 번에 모읍니다.
