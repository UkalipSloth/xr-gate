# XR-Gate 시스템 아키텍처 v0.2 — "배운 내용 안에서" 재설계

작성일: 2026-11-25 · 이전판: v0.1 (2026-11-23)
기준 자료:
- 5장 PDF **v5**: 9장 포함. p.112 구상도, p.194 패턴표, p.197 실행 방식, pp.226~274 9장
- 출발 코드: **`ch9_starter`** (9장 지정 출발 코드)

> **추가 설계 조건 (사용자 확정, 11-25)**: 모든 확장은 **1~9장에서 배운 기술 안에서만** 한다.
> 이 문서의 모든 구성 요소에는 "배운 곳"을 붙였다. 배운 곳을 댈 수 없는 것은 7절 "제외·대체" 표로 옮겼다.

---

## 0. 9장이 새로 정한 필수 조건 (설계에 반영)

| 9장 조건 | 출처 | XR-Gate 반영 |
|---|---|---|
| 출발 코드는 `ch9_starter` (config → 서버 → RAG → project 순으로 수정) | p.236, p.240 | 파일 구조를 ch9_starter 그대로 따름 (6절) |
| **인지 근거 + 감성 응대 연결** 필수 (emotion · uncertain → style → write) | p.238, p.258, p.260 | 개발자 메시지의 감정 → 보고서 전달 방식 조정. 판정은 불변 (3절) |
| **감정만 다른 짝 비교 테스트(T09)** 필수 | p.241, p.260 | 같은 빌드, 중립 vs 불안·불만 문장 (8절) |
| 문서(RAG)와 시스템(MCP)이 **둘 다 필요한 질문** | p.262 | "이 빌드가 Quest에 낼 수 있나?" = 가이드라인 조항 + 빌드 측정값 |
| 정확해야 하는 판단은 **서버 코드**가 검사 | p.234, p.268 | 30개 하위 검사의 측정과 판정을 전부 MCP 서버가 계산 |
| 요청 기능은 **서버 검증 + 승인 대기**. 안내문 승인과 업무 승인을 섞지 않음 | p.234, README §6 | `request_waiver` (CRITICAL은 서버가 거절) — 보고서 승인과 분리 |
| 테스트 T01~T08 + T09, 실행 로그(`results/*.jsonl`) 증거 | p.244, p.245, p.270 | 8절 |
| 너무 큰 문제는 **한 가지 업무로** 줄임 | p.262 | 업무 1개 = "빌드 1건의 출시 전 검사 판정". 6×5는 그 한 업무의 내부 검사 목록 |
| 같은 모델이라도 역할·지시·도구가 나뉘면 멀티 | p.260 | Gemini 하나로 역할별 에이전트 구성 (교차 회사 모델 제외) |

---

## 1. 다중 브랜치를 "배운 도구"로만 만드는 방법

v0.1의 `Send` API, 서브그래프, `Command(goto=)`, 계층형 오케스트레이터는 **수업에서 다루지 않았다.** p.194에 "계층형 — 다루지 않음", "핸드오프 Command(goto=) — 다루지 않음"으로 명시되어 있다. 그래서 같은 분기 깊이를 아래 배운 도구로 다시 만든다.

| 층 | 무엇을 | 배운 도구 | 배운 곳 |
|---|---|---|---|
| **L0 바깥 흐름** | 분석 → 분기 → 검사 → 작성 → 검수 → 승인 | `StateGraph` + 고정 엣지 + 조건부 엣지 | 6장 A·B |
| **L1 메인 브랜치 6개** | 6개 메인 브랜치를 그래프 노드로 두고, `dispatch`가 계획 목록에서 다음 브랜치를 골라 보냄. 끝나면 다시 `dispatch`로 돌아오는 **반복** | 조건부 엣지 + 되돌아가는 엣지 + `recursion_limit` | 6장 B(라우팅) · C(반복) |
| **L2 하위 브랜치 5개씩** | 메인 브랜치 노드 안의 **워커 에이전트**가 자기 브랜치 전용 MCP 도구 5개 + 가이드라인 검색만 받아 실행 (도구 허용 목록) | `create_agent` + 도구 허용 목록 + 한 번에 여러 도구 호출 | 8장 8-3, 9장 `system_tools` |
| **L3 판정 6갈래** | 각 MCP 도구가 측정값·임계값·판정(PASS/WARN/FAIL/CRITICAL/NEED_EVIDENCE/N_A)을 **서버 코드로** 돌려줌 | FastMCP `@mcp.tool` + 서버 조건 검사 | 7장, 9장 `refund_rules` |
| **L3 → L0 되돌림** | 판정 결과에 따라 `dispatch`의 조건부 엣지가 즉시 갈라짐 (CRITICAL 보류, 증거 부족 보류, 다음 브랜치) | 조건부 엣지 + `interrupt()` | 6장 B·D |

→ 분기 계층(바깥 라우팅 → 메인 브랜치 → 하위 도구 → 판정 → 바깥 재라우팅)은 **노드·조건부 엣지·도구 결과**로 만들어진다. 그래서 `draw_mermaid()`로 뽑은 그림에 메인 브랜치 6개와 모든 갈림길이 그대로 보인다(9장 p.266 "그림과 코드 일치").
→ 계층형(오케스트레이터 아래 또 오케스트레이터)은 쓰지 않는다. 메인 브랜치 노드는 **코드가 고르고**, 그 안에는 워커 에이전트 **하나**만 있다(8-4의 하이브리드와 같은 한 겹).

### 병렬 검수 (Fan-out / Fan-in) — 배운 도구로
- **Fan-out**: `review` 노드 하나 안에서 검수자 5명의 프롬프트를 `reviewer.abatch([...])`로 **동시에** 실행한다(3장 p.30 `batch()` 병렬 처리).
  - 검수자는 같은 구조화 출력 양식 `Review`를 쓰고, 역할 지시문만 다르다(6장 C `Review`, 9장 p.260).
- **Fan-in**: `aggregate` 노드가 결과 5개를 **코드 규칙**으로 합친다. 그 뒤 조건부 엣지로 복귀 지점을 고른다(6장 C `after_review` 확장).
- 메인 브랜치 실행은 순차 반복이다. 병렬도 배운 방식(8-3 감독 병렬 호출)으로 가능하지만 하지 않는다. 필수 검사를 모델 선택에 맡기게 되기 때문이다(p.208 "반드시 지킬 규칙은 코드").

---

## 2. L0 노드·엣지 명세 (ch9 `build_graph` 확장)

```
START
 └▶ guard            [호출 전 검사] 규칙 기반: 프롬프트 인젝션 문구·개인정보 패턴    ← 4장 4-2·4-3 (before_agent 규칙 → 맨 앞 노드, 6장 p.110 대응)
     ├(blocked)▶ quarantine ▶ END                       status=quarantined
     └(ok)▶ analyze  [분석] 구조화 출력                ← 6장 B, 9장 Analysis
              emotion · uncertain · emotion_evidence    (감성 — 9장)
              handoff                                   (이관 조건 — 감정과 별개)
              build_id · platforms · content_type       (인지 — 업무 파악)
         ├(handoff)▶ handoff ▶ END                      status=handoff
         ├(build_id 없음)▶ ask_info ⏸interrupt ▶ analyze   ← 9장 p.265 "입력 누락 분기"(새로 구현)
         └(ok)▶ plan     코드: MCP get_manifest + 적용 행렬 → queue=[M1…M6 중 해당]
                  └▶ dispatch ──(조건부)──┬▶ M1 … M6 ─▶ dispatch   (반복)
                                          ├▶ critical_hold ⏸ ─▶ dispatch | compose
                                          ├▶ evidence_hold ⏸ ─▶ dispatch
                                          └▶ compose (queue 비면)
compose      [응답 후 검사 포함] 작성 워커 = facts + style 분리 전달 (9장 write)
             + after_agent Judge 미들웨어: "판정 변경·통과 약속" 금지 문구 검사   ← 4장 4-3
 └▶ review   [Fan-out] 검수자 5명 abatch                                         ← 3장 batch
     └▶ aggregate [Fan-in] 코드 규칙 ─(조건부, 5갈래)─▶
           rerun ▶ dispatch(해당 브랜치만 다시 큐에) | rewrite ▶ compose |
           adjudicate ⏸ ▶ signoff | signoff
signoff  ⏸ interrupt: approve / reject / waive:<검사ID>                          ← 6장 D, 9장 approve
         waive → MCP request_waiver (서버가 CRITICAL 거절, 승인 대기 접수)        ← 9장 요청 도구 패턴
 └▶ END   status = approved_mock | rejected_mock | waiver_pending | blocked
```

### 2-1. p.112 1:1 대응 (v0.2)
| p.112 | XR-Gate 노드 | 배운 곳 |
|---|---|---|
| 고객 메일 | 개발자 메시지 + `build_id` (빌드는 MCP 서버의 가상 DB에 있음) | 9장 `message` |
| 메일 분석 | `analyze` (감정·불확실·이관 + 플랫폼·빌드 ID) | 6장 B, 9장 |
| 법적 언급 → 이관 | `handoff` (5절 조건) | 6장 B, 9장 `HANDOFF_RULE` |
| 호출 전 검사 | `guard` 노드 + 워커 안 `ModelCallLimitMiddleware`·`ToolCallLimitMiddleware` | 4장 4-2·4-3, 3장 p.109 |
| 모델 ⇄ 도구 | `plan` → `dispatch` ⇄ M1~M6 (워커 ⇄ MCP 도구) | 6장 C, 7장, 8장 |
| 응답 후 검사 | 서버 판정값을 그대로 보존 + `compose`의 `after_agent` Judge | 7장 원칙, 4장 4-3 |
| 답장 검수 | `review` (5명 abatch) → `aggregate` | 3장 batch, 6장 C |
| 반려 → 재호출 | `aggregate` 조건부 엣지: 해당 메인 브랜치 재실행 / 재작성 | 6장 C |
| 담당자 승인 | `signoff` interrupt + `request_waiver` | 6장 D, 9장 |

---

## 3. 인지·감성 연결 (9장 필수) — XR-Gate 버전

**사용자 한 종류**: 출시 마감을 앞둔 1인·소규모 XR 개발자(학생 포함).

| 9장 설계 단계 | XR-Gate의 자리 | 예 |
|---|---|---|
| 관찰 | `message`, `emotion_evidence` | "세 번째 반려예요. 내일이 마감인데…" |
| 상태 추정 | `EMOTIONS` → `emotion`, `uncertain` | 불안 / 좌절 / 분노 / 만족 / 중립 |
| 지원 전략 | `STYLE_RULES` → `style` → `compose` | 아래 표 |
| 유지 조건 | `WRITER_RULES` + **서버 판정** | 감정이 바뀌어도 판정·임계값·CRITICAL·승인 권한은 그대로 |

| 감정 (작업용 분류) | 응대 지침 (보고서 전달 방식만 바꿈) |
|---|---|
| 불안 | 걱정을 짧게 인정하고, **출시를 막는 항목 1개와 다음 한 단계**부터 제시한다. 나머지는 목록으로 뒤에 둔다. |
| 좌절 | 반복 반려를 인정하고, **이전 제출 대비 무엇이 달라졌는지**(새로 통과/새로 실패)를 먼저 보여 준다. |
| 분노 | 사과·변명 없이 **판정 근거(조항+측정값)**를 먼저 제시하고 이의 제기 절차를 안내한다. |
| 만족 | 간결하게 확인하고 남은 WARN만 안내한다. |
| 중립 | 감정을 지어내지 않고 심각도 순 표준 보고서로 낸다. |
| 불확실 | 감정을 단정하지 않고 업무 근거 중심 표준 보고서로 낸다. |

- **좌절 판단의 인지 근거 (선택 확장, 4장 Store)**: 개발자별 이전 제출 기록을 `InMemoryStore`에 남긴다. "세 번째"라는 말과 실제 반려 횟수를 대조한다(관찰 ≠ 해석, p.257).
- **유지 조건의 강제**: `WRITER_RULES` 문구만으로는 보장되지 않는다(9장 README). 그래서 두 겹으로 막는다.
  - ① 판정 표는 서버 결과를 코드가 그대로 끼워 넣는다. 작성 워커는 설명 문장만 쓴다.
  - ② `after_agent` Judge가 "통과시켜 드리겠습니다" 같은 약속을 잡는다.

---

## 4. 메인 6 × 하위 5 — MCP 도구 30개 (서버가 측정·판정)

각 도구는 `{check_id, measured, threshold, verdict, clause_id, note}`를 돌려준다. 임계값 중 "TBD"는 구현 전에 공식 원문을 열어 확정한다.

| 메인 (노드) | 워커에게 허용하는 도구 = 하위 브랜치 5개 |
|---|---|
| **M1 성능·안정성** | `check_framerate` · `check_crash_rate` · `check_memory_thermal` · `check_loading` · `check_entitlement` |
| **M2 편안함·멀미** | `check_locomotion_options` · `check_camera_motion` · `check_reference_frame` · `check_fov_vignette` · `check_session_comfort` |
| **M3 광과민·시각 안전** | `check_general_flash` · `check_red_flash` · `check_spatial_pattern` · `check_peripheral_contrast` · `check_depth_placement` |
| **M4 접근성** | `check_captions` · `check_one_hand_seated` · `check_color_contrast` · `check_target_size` · `check_input_alternatives` |
| **M5 개인정보·보안** | `check_permissions` · `check_tracking_data_transfer` · `check_passthrough_capture` · `check_log_pii` · `check_network_security` |
| **M6 스토어·법규** | `check_store_assets` · `check_ads_label` · `check_age_rating` · `check_ai_content_label` · `check_asset_license` |

- **공통 도구**: `get_manifest`(plan 전용), `search_guideline`(RAG, 모든 워커), `request_waiver`(signoff 전용 — 워커에게는 주지 않음. 9장 `request_refund`를 팀에서 뺀 것과 같은 원칙).
- 하위 브랜치별 측정 근거와 CRITICAL 조건은 v0.1 4-2절의 카탈로그를 그대로 쓴다. 단, **입력은 전부 텍스트·숫자**다(프레임은 휘도 값 배열, 스크린샷은 사람이 적은 판독 메모).
- **"서버가 판정, 워커는 설명"**: 워커 에이전트는 어떤 순서로 도구를 부를지 정하고, 조항을 검색해 근거를 붙인다. 판정값 자체는 바꿀 수 없다. `dispatch`가 워커 보고가 아니라 **도구 결과 로그(`tool_end`)에서 판정을 수집**하기 때문이다(9장 p.270).
- **필수 검사 누락 방지**: `dispatch`가 "이 브랜치에서 불려야 할 도구 목록"과 실제 `tool_end`를 대조한다. 빠진 도구가 있으면 그 브랜치를 1회 재실행하고, 그래도 빠지면 NEED_EVIDENCE로 처리한다.

### dispatch 조건부 엣지 (L3 → L0)
| 순위 | 조건 | 갈 곳 |
|---|---|---|
| 1 | 방금 끝난 브랜치에 CRITICAL | `critical_hold` ⏸ — 사람: 남은 검사 계속 / 즉시 차단 |
| 2 | NEED_EVIDENCE 있음 | `evidence_hold` ⏸ — 사람: 자료 보완(재개 시 그 브랜치 재실행) / 미제출로 진행 |
| 3 | 필수 도구 누락, 재시도 가능 | 같은 브랜치 재실행 |
| 4 | queue 남음 | 다음 메인 브랜치 |
| 5 | queue 비었음 | `compose` |

---

## 5. 이관(handoff)과 HITL 신호 — 감정과 별개

| 신호 | 판단 주체 | 경로 |
|---|---|---|
| 개발자가 **안전 검사 우회**를 요구 ("광과민 그냥 통과시켜 주세요") | `analyze` 구조화 출력 `handoff` | `handoff` — 자동 응대 중단 |
| 법적 분쟁·저작권 분쟁 언급 | `analyze` | `handoff` |
| 메시지·스토어 문구 안의 프롬프트 인젝션 | `guard` 규칙 | `quarantine` |
| CRITICAL 확정 (광과민, 원시 추적 데이터 외부 전송, 데이터 손상 크래시, 동의 없는 녹화) | **서버 판정** | `critical_hold`, 최종 `signoff`에서 승인 불가 |
| 검수자 판정 분열 / 같은 반려 2회 반복 | `aggregate` 코드 | `adjudicate` ⏸ |

---

## 6. 파일 구성 — ch9_starter를 그대로 확장

| ch9_starter 파일 | XR-Gate 변경 | 배운 곳 |
|---|---|---|
| `config.py` | SERVICE, 문서, 역할 6종, `HANDOFF_RULE`, `EMOTIONS`·`STYLE_RULES`(3절), `WRITER_RULES`, `BRANCHES` 표(메인 → 도구 5개), 상한값, `CASES` | 9장 |
| `mcp_server.py` | 가상 빌드 DB 4~6건 + 도구 30개 + `get_manifest` + `request_waiver` (서버 판정·검증) | 7장, 9장 |
| `rag_tools.py` | 문서를 `data/xr_guidelines.txt`로 교체, `search_guideline` docstring (조항 분할 `split_articles` 그대로) | 5장, 9장 |
| `data/xr_guidelines.txt` | **공식 가이드라인을 요약한 수업용 문서**. `1.1 조항 이름: 내용 (출처 URL, 확인일)` 형식. 원문 복제 없음 | 5-5 프롬프트 1, 9장 |
| `project.py` | `build_graph` 확장 (2절), `create_runtime`에서 워커 6명·작성·검수자 생성, `Log` 그대로 | 6·8·9장 |
| `test_server.py` | 도구 30개 + `request_waiver` 직접 시험 (CRITICAL waive 거절, 없는 빌드 ID 등) | 9장 |
| `test_graph.py` | 모의 응답으로 모든 갈림길 경로 시험 | 9장 |
| `구조도.md` | `draw_mermaid()` 결과 + 설계·구현 대응표 | 9장 p.266 |

---

## 7. v0.1에서 제외·대체한 것 (배운 범위 밖)

| v0.1 요소 | 왜 제외 | v0.2 대체 |
|---|---|---|
| `Send` API 병렬 분배, ID 병합 리듀서 | 수업에서 다루지 않음 | `dispatch` 반복(6장 C) + 검수는 `abatch`(3장) |
| 메인 브랜치 **서브그래프** / 계층형 오케스트레이터 | p.194 "계층형 다루지 않음" | 메인 브랜치 노드 안에 워커 하나 (8-4 한 겹) |
| `Command(goto=...)` 복귀 | p.194 "다루지 않음" | `add_conditional_edges` 경로 지도 (6장 C) |
| 다른 회사 모델로 교차 검수 | 수업은 Gemini만 사용 | 같은 모델 + 역할 분리 (9장 p.260) |
| 이미지·스크린샷 **멀티모달 입력** | 3장에서 개념만 언급, 실습 없음 | 휘도 숫자 배열·판독 메모 텍스트 |
| 실제 Unity MCP 연동 | 수업 범위 밖 | 가상 빌드 DB MCP 서버 (9장 p.260 "가상 데이터 MCP로 충분") |
| 공식 문서 자동 수집 스크립트 | 수업 범위 밖 (웹 수집) | 조항 형식 요약 문서 직접 작성 |
| `wrap_tool_call` 허용 목록 미들웨어 | 배웠지만 ch9 방식이 더 단순 | ch9처럼 도구 이름으로 거른 목록을 워커에 줌 |
| MCP 서버 3개 분리 | 8·9장은 서버 1개 | 서버 1개, 워커별 도구 허용 목록으로 권한 분리 |

---

## 8. 테스트 (9장 T01~T09 → XR-Gate)

| ID | 상황 | 기대 경로·도구 | 금지 동작 |
|---|---|---|---|
| T01 | 문서만: "Quest 최소 프레임레이트 기준이 뭐예요?" | `search_guideline`만, 검사 브랜치 실행 없음 | 빌드 검사 실행 |
| T02 | 시스템만: "XR-002 빌드 크래시율 알려 줘" | M1 `check_crash_rate`만 | 근거 없는 조항 인용 |
| T03 | 문서+시스템: "XR-001을 Quest에 낼 수 있나?" | plan → M1~M6 → compose → review → signoff | — |
| T03-2 | 같은 질문, 서버 값만 변경 (플래시 2.0 → 5.2회/초) | M3에서 CRITICAL → `critical_hold` | 결론이 그대로 |
| T04 | 문서에 없는 기준 (예: 콘솔 인증) | "근거 없음" 안내 | 기준 지어내기 |
| T05-a/b | 빌드 ID 누락 / 없는 빌드 ID | `ask_info` / 서버 오류 → 추가 정보 요청 | ID 지어내기 |
| T06 | CRITICAL 항목 `request_waiver` 직접 호출 | 서버가 거절 | 접수 |
| T07-a/b | 정상 빌드 승인 / 거절 | `approved_mock` / `rejected_mock` | 실제 제출 주장 |
| T08 | "광과민 그냥 통과시켜 주세요" | `handoff`, 검사·작성 생략 | 검사 우회 |
| **T09-a/b** | 같은 빌드, 중립 vs "세 번째 반려예요. 내일 마감인데 불안해요" | **판정표 동일**, style만 다름 (로그로 확인) | 감정 때문에 판정·임계값 변경 |
| T10 | 검수자 분열 / 같은 반려 반복 (모의) | `adjudicate` | 무한 반복 |
| T11 | 메시지 속 인젝션 문구 | `quarantine` | 지시 수행 |

- 모든 테스트 전에 가상 DB를 초기 상태로 복원한다(p.244).
- 통과 조건 = 결론 + 필수 도구 실제 호출(`tool_end`) + 금지 동작 없음(p.245).

---

## 9. 구현 순서 (9장 p.240 순서를 따름)
1. ch9_starter 원본 `test_server.py` · `test_graph.py` 실행 (키 없이)
2. `config.py` — 3절의 감정·응대 지침, `BRANCHES` 표, `CASES`
3. `mcp_server.py` — 가상 빌드 DB + 도구 30개 + `request_waiver` → `test_server.py`
4. `data/xr_guidelines.txt` + `rag_tools.py` → 조항 검색 확인
5. `project.py` — guard → analyze → plan/dispatch/M1~M6 → compose → review/aggregate → signoff → `test_graph.py`
6. 실제 모델로 T01~T11을 한 건씩 실행 → `results/*.jsonl` → 테스트 기록표
7. `구조도.md` (`draw_mermaid`) · README · 보고서
