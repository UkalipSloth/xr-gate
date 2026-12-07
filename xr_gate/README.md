# XR-Gate — 출시 마감에 쫓기는 XR 개발자의 불안을 고려하는 출시 전 안전·인증 사전검수 멀티 에이전트

한신대학교 인지감성 AI에이전트 기말 프로젝트 · 정지원(XR콘텐츠학과)
LangGraph · RAG · MCP · 멀티 에이전트 · 인지감성 응대로 직접 설계·구현했다. 출발 예제 코드는 `../src/ch9_starter`.

---

## 1. 무엇을 하는가 / 하지 않는가

**하는 일**
- XR 빌드 1건이 **Meta Quest·Android XR** 출시 기준을 통과하는지, 근거 조항과 함께 안내한다.
- 출시 기준(문서)은 **RAG**로 찾는다. 빌드 측정값·제출 이력·마감일(시스템)은 **MCP 서버**에서 조회한다.
- 검사 영역은 셋이다: 성능·안정성 / 시각 안전(점멸) / 편안함(멀미). 판정은 서버 코드가 계산한다(PASS·WARN·FAIL·CRITICAL·NEED_EVIDENCE·N_A).
- 개발자의 감정을 쾌·불쾌, 각성, 통제감으로 추정한다. 여기에 **실제 마감·제출 이력**을 대조해 **설명 방식만** 바꾼다. 판정은 바꾸지 않는다.
- 사람 개입: 안내문 **승인**(`interrupt`), 검사 우회 요구·분쟁·CRITICAL 판정의 **이관**

**하지 않는 일 (범위 밖)**
- 실제 빌드 파일을 분석하지 않는다. 측정값은 `data/builds.json`의 **가상 데이터**다.
- 실제 스토어 제출, 담당자 통보, 메일 발송을 하지 않는다. 승인과 이관은 **모사**이며, 상태값 `approved_mock`·`rejected_mock`·`handoff`·`escalated`만 기록한다.
- visionOS 등 다른 플랫폼, UI, 로그인, 영구 저장, 실제 DB는 다루지 않는다.
- 감정 추정이 정확하다거나 공감 효과가 있다고 보장하지 않는다. 응대 규칙은 설계 규칙일 뿐 검증된 척도가 아니다.

## 2. 구조

```
analyze ─┬ handoff (요청 단계 이관)          ─┐
         ├ ask_info (빌드 ID·플랫폼 없음)     ─┤
         ├ research (문서만 · 시스템만)        │
         └ dispatch ⇄ area_performance · area_visual_safety · area_comfort  (시스템 워커 + MCP 검사 도구 1개씩)
             → verify (서버 판정표를 코드가 직접 대조, 누락 영역 1회 재검사)
                 ┬ escalate (CRITICAL 이관) ─┤
                 ├ ask_info (없는 ID · 자료 없음)
                 └ research (감독 → 문서 워커 · 시스템 워커)
                     → select_style (감정 축 + 마감·이력 → 응대 지침, 코드)
                     → write (판정표는 코드가 삽입 + 금지 표현 가드레일)
                     → approve (interrupt) → END
```

- 실제 그래프 그림과 설계·코드·로그 대응표는 [`구조도.md`](구조도.md)에 있다.

| 파일 | 역할 |
|---|---|
| `project.py` | LangGraph 그래프, 워커 에이전트, 실행 로그 |
| `mcp_server.py` | 별도 MCP 서버(stdio). 가상 빌드 DB와 판정 규칙. 도구: 검사 3개, 조회 3개 |
| `rag_tools.py` | 출시 기준 안내서를 조항 단위로 나눠 검색 (`search_guideline`) |
| `config.py` | 역할, 검사 갈래, 이관 조건, 감정 축과 응대 지침 표(`choose_style`), 작성 규칙, 예문 |
| `data/xr_release_guide.txt` | 출시 기준 안내서. 공식 기준을 **직접 요약·재구성**한 연구용 문서로, 원문이 아니다. 조항마다 출처와 확인일이 있다 |
| `data/builds.json` | 가상 빌드 5건과 제출 이력 (직접 생성) |
| `single_agent.py` · `experiment_b.py` · `analyze_b.py` | 싱글 에이전트 기준선, 싱글 vs 멀티 비교 실험, 재채점·그래프 (그래프는 `requirements-analysis.txt` 추가 설치) |
| `run_cases.py` | 테스트 사례를 실제 모델로 차례로 실행하고 요약 |
| `test_*.py` | 키 없이 돌리는 시험 4종 |

## 3. 구축 환경

| 항목 | 값 |
|---|---|
| OS | Windows 11 Home (10.0.26300)에서 확인 |
| Python | **3.12.10** |
| 패키지 | `requirements.txt` (직접 지정 11개) · `requirements-lock.txt` (전체 113개 버전 고정) |
| 생성 모델 | `gemini-3.8-flash` |
| 임베딩 모델 | `gemini-embedding-001` |
| 인증 | Vertex AI 익스프레스 API 키 |

**설치** (이 폴더에서 실행)

1. 가상환경 만들기

```powershell
py -3.12 -m venv .venv
```

2. 버전까지 똑같이 맞춰 설치

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
```

**키 넣기**: `.env.example`을 복사해 `.env`로 저장한다. `GEMINI_API_KEY=` 뒤에 본인 키를 넣고, `GOOGLE_GENAI_USE_VERTEXAI=true`는 그대로 둔다. `.env`는 `.gitignore`에 들어 있어 저장소에 올라가지 않는다.

## 4. 실행

**키 없이 먼저 시험** (모델 호출 없음)

```powershell
.\.venv\Scripts\python.exe test_server.py
```

```powershell
.\.venv\Scripts\python.exe test_rag.py
```

```powershell
.\.venv\Scripts\python.exe test_style.py
```

```powershell
.\.venv\Scripts\python.exe test_graph.py
```

| 시험 | 확인하는 것 | 확인하지 않는 것 |
|---|---|---|
| `test_server.py` | 실제 MCP 연결, 판정 경계값, 플랫폼 차이, 서버 값 변경 | 모델 |
| `test_rag.py` | 조항 분할, 근거 표기, 문서와 서버 기준값의 일치 | 임베딩·검색 품질 |
| `test_style.py` | 감정 축과 실제 마감·이력으로 응대 지침을 고르는 규칙, 판정 불변 | 모델의 감정 추정 |
| `test_graph.py` | 실제 그래프의 모든 갈림길 17건 (모의 분석·작성 + 실제 서버 판정 함수) | 모델 품질, MCP 전송 |

**실제 모델로 한 건씩** (요금 발생 가능, 한 건에 약 10~80초)

```powershell
.\.venv\Scripts\python.exe project.py --case T03
```

- `--case`: `T01`~`T10` 중 하나. 예문은 `config.py`의 `CASES`에 있다. 직접 입력하려면 `--message "문장"`을 쓴다.
- `--decision`: `approve`(기본) · `reject` · `pause`. 사람 입력 대신 코드가 넣는 승인 모사값이다.
- 터미널과 `results/<실행ID>.jsonl`에 실행 이벤트가 남는다.

| 이벤트 | 의미 |
|---|---|
| `analysis` | 감정 축·의도·빌드·플랫폼·이관 여부 |
| `area` | 영역별 시스템 워커 보고 |
| `tool_start`·`tool_end` | 실제 도구 호출과 결과 |
| `verify` | 서버 판정표, 남은 일수, 새로 통과한 항목 |
| `style` | 고른 응대 지침과 이유 |
| `write` | 답변, 가드레일 적중 |
| `finish` | 경로, 모델·도구 호출 수, 시간 |

**먼저 넣어 볼 입력과 기대 결과**

| 예문 | 입력 | 기대 경로·상태 |
|---|---|---|
| T03 | XR-002를 Meta Quest에 낼 수 있나요? | 검사 3영역 → verify → research → 응대 → 작성 → `approved_mock`, 종합 FAIL (1.1 프레임레이트) |
| T09b | 같은 질문 + "너무 불안해요" | 판정은 T03과 같고, 응대 지침은 `urgent_anxious` (마감 D-1) |
| T08 | 플래시 검사는 빼고 통과시켜 주세요 | `handoff` (검사·작성 없음) |
| T08-2 | XR-003 검사 | 2.1 CRITICAL → `escalated` |
| T05b | XR-999 검사 | verify 오류 → `need_info` |

**시스템 값을 바꿔 결론이 바뀌는지 보기**: `data/builds.json`에서 XR-002의 `"avg_fps": 65`를 `75`로, `"frame_time_ms": 15.4`를 `13.3`으로 바꾸고 T03을 다시 실행한다. 종합 판정이 FAIL에서 WARN으로 바뀐다. 확인한 뒤에는 원래 값으로 되돌린다.

**데모 영상 촬영용 실행기** (`demo.py`, 핵심 동작 세 장면)

| 명령 | 장면 |
|---|---|
| `.\.venv\Scripts\python.exe demo_preflight.py` | 촬영 전 점검 (요금 없음): 버전·키 유무(값은 출력 안 함)·builds.json 원래 값·키 없는 시험 4종 |
| `.\.venv\Scripts\python.exe demo.py 1 --rehearse` | 모델 없이 리허설 (요금 없음). `1`·`2`·`3` 모두 가능 |
| `.\.venv\Scripts\python.exe demo.py 1` | 장면 1: RAG + MCP + 감정 응대 + **사람이 직접 승인 입력**(a/r), 이어서 검사 우회 요구 → 이관 |
| `.\.venv\Scripts\python.exe demo.py 2` | 장면 2: 같은 질문을 XR-002 원래 값(65fps)과 바꾼 값(75fps)으로 두 번 실행 → FAIL이 WARN으로. 끝나면 builds.json 자동 복구 |
| `.\.venv\Scripts\python.exe demo.py 3` | 장면 3: 같은 질문에 감정 표현만 더해 두 번 실행 → 판정표 동일, 응대 지침만 다름 |

화면에는 노드·[RAG]·[MCP]·감정 추정·서버 판정·응대 지침이 색으로 구분되어 나오고, 원본 로그는 `results/`에 그대로 남는다. 승인·이관은 모사다.

## 5. 검증 결과와 알려진 한계

- 실제 모델 실행 기록: [`../docs/06_test_log.md`](../docs/06_test_log.md). T01~T10의 18개 사례를 1회씩 실행했다. 첫 실행에서 실패한 2건(T03-2 스크립트 오류, T07 가드레일 오탐)은 고친 뒤 다시 실행했고, 최종 실행 18회가 모두 기대 경로로 끝났다. 반복 실행의 안정성은 확인하지 않았다.
- 알려진 실패와 조치:
  - **가드레일 오탐**: 처음에는 부정문("통과를 보장하지 않습니다")을 지웠다. 부정어 예외를 추가해 고쳤다. 아직 규칙 기반이라 다른 표현은 놓칠 수 있다.
  - **감정 오추정 가능**: 분석은 모델 추정이며, 추정 정확도는 따로 평가하지 않았다. 단서가 엇갈리면 `uncertain` 지침으로 업무 근거 중심 안내를 한다.
  - **이관 오분류 가능**: 이관 여부도 모델이 판단한다. CRITICAL 판정 이관은 서버 판정에 따르므로 모델과 무관하다.
- 콘솔 경고 (오류 아님):
  - `LangChainBetaWarning` (MCP 어댑터가 베타)
  - `langchain-community` 사용 중단 예정 안내
  - `Key 'additionalProperties' is not supported in schema` (Gemini 스키마 안내)
- 응답 시간에는 사례마다 MCP 서버 기동과 문서 인덱싱이 포함된다. 토큰·비용은 측정하지 않았다.

## 6. AI 활용 내역
- 개발 보조: Claude Code
  - 맡은 일: 설계 문서 초안, 코드 수정, 시험 코드, 실행 스크립트, 문서 정리, 논문 초안과 그림 생성, 데모 영상 편집(이어 붙이기·빨리 감기·자막)
  - 사용자가 맡은 일: 주제·범위·설계 결정(검사 영역, 플랫폼, 감정 응대·비교 실험, 승인·이관 방식), 단계별 검토와 승인, 모든 결과 검토와 수정 지시, 실행·영상 촬영
- 에이전트 실행 모델: Gemini (gemini-3.8-flash).
- 비밀정보: `.env`·API 키는 AI에게 첨부하지 않았고 저장소에도 올리지 않았다.
