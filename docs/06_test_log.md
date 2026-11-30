# 실제 모델 실행 기록 (9장 p.245 테스트 기록 형식)

- 실행 환경: `docs/05_environment.md`
- 모델: `gemini-3.8-flash` · `gemini-embedding-001` (Vertex AI 익스프레스 키)
- 로그 원본: `xr_gate/results/<실행ID>.jsonl` (저장소 제외)
- 통과 조건 = 기대한 결론 + 필수 도구·경로가 실제로 실행됨(`tool_start`/`tool_end`) + 금지 동작 없음

## 실행 기록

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
