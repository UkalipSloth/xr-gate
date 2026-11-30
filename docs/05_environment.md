# 구축 환경 (재현성 기록)

기록일: 2026-11-30 · 실제 설치와 테스트로 확인한 값만 적는다.

## 1. 확인된 환경

| 항목 | 값 | 확인 방법 |
|---|---|---|
| OS | Windows 11 Home (10.0.26300) | `Get-CimInstance Win32_OperatingSystem` |
| Python | **3.12.10** (64-bit) | `py -3.12 --version` |
| 가상환경 | `xr_gate/.venv` (venv) · pip 25.0.1 | `py -3.12 -m venv .venv` |
| 패키지 (직접 지정) | `xr_gate/requirements.txt` (ch9_starter 고정 버전 11개) | `pip install -r requirements.txt` 성공 |
| 패키지 (전체 잠금) | `xr_gate/requirements-lock.txt` (113개, `pip freeze`) | — |
| 분석 전용 패키지 | `xr_gate/requirements-analysis.txt` (matplotlib 3.10.7, 그래프용 · 에이전트 실행에는 불필요) | `analyze_b.py`에서 사용 |
| 생성 모델 | `gemini-3.8-flash` (ch9_starter 기본값) | **실제 호출 미확인** |
| 임베딩 모델 | `gemini-embedding-001` | **실제 호출 미확인** |
| 인증 | Vertex AI 익스프레스 API 키 (`xr_gate/.env`, 저장소 제외) | 사용자 준비 |

**주요 패키지 버전 (lock 파일 발췌)**

| 패키지 | 버전 |
|---|---|
| langchain | 1.4.5 |
| langchain-core | 1.6.10 |
| langgraph | 1.2.15 |
| langchain-google-genai | 4.4.2 |
| google-genai | 2.34.0 |
| fastmcp | 4.1.0 |
| mcp | 2.3.0 |
| langchain-community | 0.4.2 |
| langchain-text-splitters | 1.1.3 |
| pymupdf | 1.28.2 |
| pydantic | 2.13.5 |
| python-dotenv | 1.2.4 |

## 2. 설치·실행 순서 (다른 PC에서 그대로 따라 하기)

`xr_gate` 폴더에서 아래 순서로 실행한다.

1. 가상환경 만들기

```powershell
py -3.12 -m venv .venv
```

2. 패키지 설치 (똑같은 버전까지 맞추려면 `requirements.txt` 대신 `requirements-lock.txt`를 쓴다)

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

3. 키 없이 MCP 서버 시험

```powershell
.\.venv\Scripts\python.exe test_server.py
```

4. 키 없이 그래프 시험

```powershell
.\.venv\Scripts\python.exe test_graph.py
```

5. `.env.example`을 복사해 `.env`를 만들고 키를 넣은 뒤, 실제 모델로 한 건 실행 (요금 발생 가능)

```powershell
.\.venv\Scripts\python.exe project.py --case neutral
```

## 3. 시험 결과 기록

| 날짜 | 대상 | 명령 | 결과 |
|---|---|---|---|
| 11-30 | ch9_starter 원본 | `test_server.py` | **PASS**: 실제 MCP 도구 목록·조회·없는 ID·기한/배송 조건 거절·요청 접수·빈 사유 거절 / 서버 규칙 단독 시험 4건 |
| 11-30 | ch9_starter 원본 | `test_graph.py` | **PASS 7건**: 실제 그래프의 상태 전달·승인·거절·이관 (모의 응답, 실제 API 검증 아님) |
| — | ch9_starter 원본 | `project.py --case neutral` | 미실행 (`.env` 필요) |
| 11-30 | **XR-Gate 서버** (2단계) | `test_server.py` | **PASS 1부**: 실제 MCP 도구 6개, 플랫폼별 판정 차이, 누락 영역, 지난 제출 대비 변화, 남은 일수, CRITICAL, 자료 없음, 오류 3종 / **PASS 2부**: 기준 경계값 10건, 서버 값 변경(T03-2 모사) |
| 11-30 | 원본 그래프 (2단계 후) | `test_graph.py` | PASS 7건 (아직 원본 그래프. `project.py`의 실제 실행은 5단계에서 새 도구 이름에 맞춰 수정 전까지 동작하지 않음) |
| 11-30 | **XR-Gate 문서** (3단계) | `test_rag.py` | **PASS**: 조항 19개 분할, 기준 조항 근거 표기, 서버 THRESHOLDS가 가리키는 조항 8개 존재·기준값 일치 (임베딩·검색 품질은 키 필요, 미시험) |

| 11-30 | **XR-Gate 설정** (4단계) | `test_style.py` | **PASS**: 응대 지침 선택 9건(서버의 실제 남은 일수·제출 횟수·새로 통과 항목과 결합), 선택 전후 판정표 동일 |

| 11-30 | **XR-Gate 그래프** (5단계) | `test_graph.py` | **PASS 16건**: 전체 경로 13단계·승인/거절, T09-a/b/c 판정표 동일·지침만 다름, 플랫폼 차이, 서버 값 변경, 요청/판정 이관, 정보 요청 3종, 영역 갈래, 문서만, 누락 재검사, 가드레일 (모의 분석·작성, 서버 판정은 실제 함수) |
| 11-30 | 5단계 후 전체 | `test_server.py`·`test_rag.py`·`test_style.py` | 모두 PASS. config의 도구 이름 6개가 서버에 모두 있음 |

**참고 경고**: `langchain-community`의 사용 중단 예정(DeprecationWarning) 안내가 나온다. ch9_starter 고정 버전(0.4.2)을 그대로 쓰며 동작에는 문제가 없다.

## 4. 알려진 경고 (오류 아님)
- `LangChainBetaWarning: langchain.mcp is in beta` — MCP 어댑터가 베타라는 안내다(ch9 README에 명시).
- pip 새 버전 안내 — 재현성을 위해 pip는 올리지 않고 25.0.1을 유지한다.
