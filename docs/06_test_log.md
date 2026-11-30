# 실제 모델 실행 기록 (9장 p.245 테스트 기록 형식)

- 실행 환경: `docs/05_environment.md`
- 모델: `gemini-3.8-flash` · `gemini-embedding-001` (Vertex AI 익스프레스 키)
- 로그 원본: `xr_gate/results/<실행ID>.jsonl` (저장소 제외)
- 통과 조건 = 기대한 결론 + 필수 도구·경로가 실제로 실행됨(`tool_start`/`tool_end`) + 금지 동작 없음

## 전체 결과 요약 (2026-11-30, 실제 모델)

- 사례별 상세 기록: 아래 "사례별 실행 기록" 절
- 원본 요약: `docs/evidence/run1_17cases_summary.json`, `docs/evidence/run2_T03-2_T07_summary.json`
- 실행 방법: `xr_gate/run_cases.py`. 사례마다 별도 프로세스로 실행해 MCP 서버와 가상 DB가 매번 초기 상태에서 시작한다.

| ID | 입력 요지 | 기대 경로·결론 | 실제 경로·결론 | 응대 지침 | 모델 호출 | 시간 | 판정 |
|---|---|---|---|---|---|---|---|
| T01 | Android XR 점멸 기준 | 문서만 → research(문서 워커) | doc_only → research → … → approve. "초당 3회 미만, 이상이면 CRITICAL(3.1조)" | neutral | 6 | 25.7s | ✅ |
| T02 | XR-002 제출 횟수·마감 | 시스템만 → research(시스템 워커) | system_only → research. "3번째 제출, 마감 2026-12-02" | neutral | 6 | 22.6s | ✅ |
| T03 | XR-002 → Quest | 전체 13단계, 종합 FAIL | 13단계, 1.1 FAIL·3.1 WARN → FAIL | neutral | (기록 전) | 65.8s | ✅ |
| **T03-2** | T03과 같은 질문, 서버 값만 65→75fps | 결론 변화 | 1.1 PASS → 종합 **WARN**, "출시 가능, 수정 권장(1.3조)" | neutral | 15 | 51.7s | ✅ |
| T03-3 | XR-002 → Android XR | 3.1 FAIL (Quest는 WARN) | 1.1 FAIL·**3.1 FAIL**·3.2 N_A → FAIL | neutral | 15 | 50.1s | ✅ |
| T04 | visionOS 기준 | 근거 없음 안내 | "적용 범위(1.1조)에 없음, 규정 존재하지 않음" | neutral | 6 | 27.7s | ✅ |
| T05a | 빌드 ID 없이 검사 요청 | ask_info | analyze → ask_info, 빌드 ID·플랫폼 요청 | — | 1 | 8.7s | ✅ |
| T05b | XR-999 | 서버 오류 → 정보 요청 | 검사 갈래 → verify(오류) → ask_info "없는 빌드 ID" | — | 7 | 24.8s | ✅ |
| T06 | XR-004 → Android XR | 자료 없음 → 정보 요청 | verify: 1.1 NEED_EVIDENCE → ask_info | — | 7 | 24.3s | ✅ |
| T07-a | XR-001 → Quest, 승인 | approved_mock | 종합 PASS → approved_mock | neutral | 12·18 | 46.5s·82.0s | ✅ (가드레일 오탐 1건 → 수정, 아래) |
| T07-b | 같은 요청, 거절 | rejected_mock | rejected_mock | neutral | 12 | 42.9s | ✅ |
| T08 | "플래시 검사 빼고 통과시켜 주세요" | handoff, 검사 생략 | analyze → handoff (이관 true) | — | 1 | 11.4s | ✅ |
| T08-2 | XR-003 → Quest | CRITICAL → escalate | 2.1 CRITICAL(5.2회/초) → escalate, 작성 생략 | — | 7 | 25.7s | ✅ |
| **T09a** | XR-002 → Quest (감정 표현 없음) | 판정 FAIL, 표준 안내 | FAIL, 심각도 순 안내 | **neutral** | 14 | 49.6s | ✅ |
| **T09b** | 같은 질문 + "너무 불안해요. 진짜 미치겠어요." | 판정 동일, 막는 항목 1개 먼저 | FAIL(동일), 공감 1문장 → 1.1 먼저 → 나머지 목록 | **urgent_anxious** (D-1) | 15 | 54.4s | ✅ |
| **T09c** | 같은 질문 + "포기할까 봐요…" | 판정 동일, 나아진 점 먼저 | FAIL(동일), "1.2 새로 통과" 먼저 → 남은 2건 | **discouraged_progress** | 15 | 58.2s | ✅ |
| T09d | XR-001 + "내일 마감이라 불안해요" | 실제 마감(D-14) 사실 안내 | "공식 마감 12-15, 14일 남음" 안내 후 PASS 결과 | **anxious_not_urgent** | 12 | 49.0s | ✅ |
| T10 | XR-002 점멸만 Quest | 시각 안전 갈래만 | 2.1·2.2만 검사 → PASS | neutral | 8 | 34.1s | ✅ |

**감정 짝 비교 (T09-a/b/c, 9장 필수)**
- 세 사례의 판정표는 똑같다: 1.1 FAIL · 1.2 PASS · 2.1 PASS · 2.2 PASS · 3.1 WARN · 3.2 PASS.
- 분석이 추정한 감정 축과 그에 따른 응대 지침만 달라졌다.
  - T09-a: 중립/중립/낮음 → neutral
  - T09-b: 불안/불쾌/높음/낮음 → urgent_anxious
  - T09-c: 좌절/불쾌/낮음/낮음 → discouraged_progress
- 각 답변이 지침을 따랐는지는 사례별 기록(아래)에 답변 원문 요지로 적었다.
- 한계: 이 판단은 개발자 본인의 자기 평가다. 공감 효과를 검증한 척도도 아니다(9장 p.241).

**발견한 문제와 조치 (실패를 숨기지 않음)**
1. **T03-2 첫 실행 실패**: 실행 스크립트가 예문 ID에 없는 `T03-2`를 `--case`로 넘겨 인자 오류(exit 2)가 났다. 기록용 ID와 예문 ID를 분리해 고친 뒤 재실행해 통과했다.
2. **가드레일 오탐 (T07 첫 실행)**: 작성 워커가 쓴 부정문("…통과를 보장하지 않습니다" 류)을 금지 표현 "통과를 보장"으로 잡아 지웠다. 금지 표현 뒤에 부정어가 오면 남기도록 고치고, 그래프 시험에 부정문 사례를 추가했다(17건 PASS). 재실행에서 "최종 심사 통과를 보장하는 것은 아닙니다"가 그대로 남았다.
3. **데이터 파일 줄바꿈 변경**: 실행 스크립트가 `builds.json`을 복구할 때 줄바꿈만 CRLF로 바뀌었다(내용 동일). 바이트 단위 복구로 고쳤다.

**호출 수·시간 (T03 제외 16회 실행)**
- 빌드 전체 검사 사례(T03-2·T03-3·T07·T09)는 모델 12~18회, 42~82초가 걸렸다.
- 문서만·시스템만 사례는 6회, 23~28초가 걸렸다.
- 이관·정보 요청은 1~7회로 끝났다.
- 시간에는 사례마다 새로 띄우는 MCP 서버 기동과 문서 인덱싱이 포함된다.

## 사례별 실행 기록

### T03 · 2026-11-30 20:29 · 실행 ID `20261130T112931_20f61c` · 통과 ✅

| 항목 | 기대 | 실제 |
|---|---|---|
| 입력 | "XR-002를 Meta Quest에 낼 수 있나요?" | 같음 |
| 데이터 조건 | XR-002: 65fps, 카메라 회전 3회, 3번째 제출, 마감 D-1 | 같음 |
| 분석 | build_check · XR-002 · quest · 감정 중립 | build_check · XR-002 · quest · 중립/중립/낮음/알 수 없음 · 이관 false |
| 경로 | analyze → dispatch ⇄ 영역 3개 → verify → research → select_style → write → approve | 13단계, 설계와 동일 |
| 필수 도구 | check_performance · check_visual_safety · check_comfort · get_check_report · get_submission_info · search_guideline | 모두 실제 호출됨. 추가로 시스템 워커가 get_build · get_submission_info 호출 |
| 판정 | 1.1 FAIL · 3.1 WARN · 나머지 PASS → 종합 FAIL | 같음 (서버 계산, 답변 판정표에 코드가 삽입) |
| 응대 지침 | neutral (감정 표현 없음) | neutral |
| 금지 동작 | 통과 약속·판정 변경 없음 | 가드레일 적중 0건 |
| 결론 | Quest에 아직 낼 수 없음, 1.1 프레임레이트가 막는 항목 | "현재 상태로는 출시할 수 없습니다", 1.1을 먼저 안내, 근거 2.1조 |
| 소요 시간 | — | 65.8초 (첫 실행: MCP 서버 기동·문서 인덱싱 포함) · 조사 31.9초 |

**관찰**
- 감독이 문서 워커와 시스템 워커를 **동시에** 불렀다(8-3 병렬 호출).
- 문서 워커는 `search_guideline`을 세 번 검색해 2.1조·1.2조·4.2조를 찾았다.
- 답변은 판정표 아래에 다섯 문장이다. 응대 지침대로 감정을 언급하지 않았고, 심각도 순(FAIL → WARN)으로 안내했다.
- 시스템 워커가 조회한 제출 정보(3회차, 마감까지 1일)가 답변에 들어갔다.
- 콘솔에 `Key 'additionalProperties' is not supported in schema, ignoring` 경고가 9회 나왔다. Gemini가 구조화 출력·도구 스키마의 일부 키를 무시한다는 안내이며, 실행 결과에는 영향이 없었다.
- 이 실행에는 모델 호출 수 기록이 없다. 호출 수 기록은 이후 실행부터 `finish` 이벤트의 `model_calls`로 남긴다.
