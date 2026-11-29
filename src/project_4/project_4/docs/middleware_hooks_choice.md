# 훅 고르기 한 장 (6종)

요청당 1회인지·모델 루프마다인지, 그리고 State에 남기는지(노드) / 이번 호출만인지(랩)로 고릅니다.  
같은 “이름 알려 주기”도 `before_model`이면 기록에 쌓이고, `wrap`이면 호출에만 실립니다.

| 훅 | 언제 | State / 남는 것 | 대표 예 |
|----|------|-----------------|--------|
| `before_agent` | 요청당 **1회** (루프 전) | `return {...}` → State 반영. `jump_to: "end"`로 조기 종료 | 보안 차단 (02), 가드레일 앞 (03) |
| `before_model` | 모델 호출마다 **N회** | `return {"messages": ...}` → State 갱신. 조건 없으면 **중복 쌓임** | 긴 기록 → 핵심만 남기기 / 관측 (`return None`, 01 A) |
| `after_model` | 모델 응답 직후마다 **N회** | State 갱신 가능 (응답·도구 호출 직후 검증) | 모델 출력 로깅·형식 검사 |
| `after_agent` | 요청당 **1회** (반환 직전) | 최종 답 교정. (03 B: content 직접 수정 후 `None`) | 가드레일 뒤·Judge (03) |
| `wrap_model_call` | 모델 호출마다 **N회** | `override(...)`는 **이번 request만**. 지시문은 State에 **안 남음** | 담당자 이름 (01 B), 호출별 모델 교체 (02 B) |
| `wrap_tool_call` | 도구 호출마다 | 이번 도구 요청만 감쌈. State messages에 지시문 안 쌓음 | 도구 인자 검증·재시도·로깅 |

관련 실습: [4-1](4-1_runtime_and_state.md) · [4-2](4-2_custom_middleware.md) · [4-3](4-3_guardrails.md)
