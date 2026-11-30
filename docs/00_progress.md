# 진행 상황 (다른 PC에서 이어 갈 때 먼저 읽기)

최종 갱신: 2026-11-29

## 프로젝트
- 과목: 인지감성 AI 에이전트 (5장 PDF v5의 9장 = 개인 프로젝트)
- 주제: **XR-Gate** — 멀티플랫폼 XR 앱 출시 전 인증·안전 사전검수 에이전트
- 기준 레퍼런스: 5장 PDF p.112 구상도 (`메일 → 분석 → 호출 전 검사 → 모델 → 응답 후 검사 → 답장 검수 → 승인`)

## 확정된 결정
| 날짜 | 결정 |
|---|---|
| 11-23 | 주제 후보 3개 중 **후보 1 XR-Gate** 선택 (`docs/01_topic_candidates.md`) |
| 11-23 | 메인 브랜치 6 × 하위 5 이상의 다중 분기, 병렬 검수(Fan-out/Fan-in), HITL `interrupt()` |
| 11-23 | LLM은 클라우드 모델만 사용 (로컬 모델 제외), 1차 시연은 터미널 로그 |
| 11-25 | **추가 조건: 모든 확장은 1~9장에서 배운 기술 안에서만** |
| 11-25 | 출발 코드는 `src/ch9_starter` (9장 지정). 설계 v0.2 (`docs/02_architecture.md`) |
| 11-25 | 9장 필수: 감정 → 응대 지침 연결 + 감정만 다른 짝 테스트(T09). 판정은 감정과 무관하게 불변 |
| 11-30 | 계획서·논문 양식과 배점표 분석 → `docs/03_requirements_gap.md` |
| 11-30 | **범위 축소: "나무 1-3-작은 가지"** = 업무 1개 → 검사 영역 3개 → 영역별 검사 2~3개. 6×5는 논문의 '향후 확장'으로만 남김 |
| 11-30 | ch9 구조 유지: 감독 → **문서 워커(RAG) + 시스템 워커(MCP)** + 감정 응대 (계획서 2-2 표와 1:1) |
| 11-30 | 부가요소 2개: **A. 감성 원형 모형(쾌·불쾌×각성) + 통제 가능성 기반 응대 선택**, **B. 싱글 vs 멀티 비교 실험**. 답변 검수 반복(6장 C)은 기본 범위 |
| 11-30 | 문서 형식: Word 초안 + PNG 그림 → 사용자가 원본 HWP 양식에 옮겨 PDF 변환 |
| 11-30 | GitHub: 제출용 **공개 저장소를 따로** 만듦 (XR-Gate 코드·README·가상 데이터만). 현재 `xr-gate`는 작업용 비공개 유지 |

## 현재 단계
- [x] 수업 자료 분석, 주제 선정
- [x] 설계 v0.2 (배운 범위로 재설계)
- [x] 과제 요구사항 대비 점검 (`docs/03_requirements_gap.md`)
- [x] 설계 v0.3 (축소 범위)
- [x] 설계 v0.4 (`docs/02_architecture.md`): 검사 영역 성능/시각 안전/편안함, Quest + Android XR, CRITICAL → 이관, 검사는 시스템 워커가, 영역 갈래 라우팅, 검수 반복 제거, 마감 임박도 추가. 플랫폼 기준은 11-30 공식 페이지로 확인
- [x] 계획서 Word 초안 v1 (`deliverables/계획서/…_초안.docx`, Word 기준 3페이지, 그림 `deliverables/figures/fig_plan_system.png`) — 이름 미기입
- [x] 계획서 재검토(`docs/04_plan_review.md`) → 수정안 전부 반영한 초안 v2: Word 기준 **2페이지**, 계획서용 단순화 그림 `fig_plan_simple.png`(상세판 `fig_plan_system.png`은 논문용)
- [x] 이름 기입: 정지원 (202378223, XR콘텐츠학과) → `deliverables/계획서/(정지원,202378223)인지감성AI에이전트 프로젝트 계획서.docx` (Word 기준 2페이지)
- [ ] 사용자가 HWP 양식으로 옮겨 PDF 제출(12/04, 같은 파일명 .pdf)
- [x] 구현 1단계 일부: `xr_gate/`(ch9_starter 복사본) + `.venv`(Python 3.12.10) + 고정 버전 설치 + 원본 `test_server.py`·`test_graph.py` PASS → `docs/05_environment.md`
- [x] 구현 2단계: `xr_gate/mcp_server.py`(도구 6개, 판정 6종 서버 계산) + `data/builds.json`(가상 빌드 5건) + `test_server.py` PASS
- [ ] `xr_gate/.env` 준비(사용자) → 실제 모델 1건 확인 (원본 project.py는 옛 도구 이름을 써서 5단계 전까지 실제 실행 불가 → 5단계 후 확인)
- [x] 구현 3단계: `data/xr_release_guide.txt`(조항 19개, 공식 기준 요약·재구성, 근거·확인일 표기) + `rag_tools.search_guideline` + `test_rag.py` PASS
- [x] 구현 4단계: `config.py`(역할·검사 갈래·이관 조건·감정 축과 응대 지침 표 `choose_style`·작성 규칙·금지 표현·예문 T01~T10) + `test_style.py` PASS
- [x] 구현 5단계: `project.py` 그래프(노드 13개) + `test_graph.py`(16건 PASS) + `구조도.md`(실제 코드에서 뽑은 Mermaid·대응표)
- [x] `.env` 준비 → **실제 모델 T03 통과** (모델 ID 동작 확인, 13단계 경로·필수 도구 실제 호출, 65.8초) → `docs/06_test_log.md`
- [x] 로그에 모델·도구 호출 수 기록 추가 (`finish` 이벤트 `model_calls`·`tool_calls`)
- [x] 실제 모델로 T01~T10 전체 실행 (18회, 모두 기대 경로·결론) → `docs/06_test_log.md`, 증거 `docs/evidence/`
  - 고친 것: 실행 스크립트 예문 ID 분리, 가드레일 부정문 오탐, 데이터 파일 바이트 복구
- [x] README 작성 (9장 p.247 항목)
- [x] 부가 B 비교 실험: 6사례×3회. 멀티 17/18(워커 반복 한도 오류 1), 싱글 18/18, 모델 호출 9.3 vs 2.9, 시간 57.6s vs 27.5s → `docs/07_experiment_b.md`
  - 조치: 워커 한도 초과를 잡아 그래프 계속 진행, 문서 워커 검색 최대 2회 (재실험 미확인)
- [ ] **다음: 논문 보고서 Word 초안(12/10) → 제출용 공개 저장소 → (마지막) 데모 리허설·녹화**
- 논문 파일명: `(기말고사)인지감성AI_논문보고서_202378223_정지원.pdf`
- 마감: 계획서 **12/04**, 논문보고서 **12/10**(제출일과 별개) · 학번 202378223 · Python 3.12.10 확정
- 역할 분담: 개발 보조 = Claude Code(과제 안내문 허용), 에이전트 실행 모델 = Gemini(수업 코드·배운 범위)
- [ ] 이후: config → mcp_server → RAG 문서 → project.py → 테스트 T01~T11 → 보고서

## 미결 사항
- 임계값 "TBD" 항목은 공식 원문을 열어 확정해야 함
- 메인 브랜치 실행 방식: 순차 반복(권장) vs 8-3 감독 병렬 호출 — 사용자 최종 확인 전

## 저장소 · 다른 PC 설정
- 비공개 저장소: https://github.com/UkalipSloth/xr-gate (브랜치 `main`)
- 새 PC: `git clone` → 강의 PDF 따로 복사 → `.env.example`을 `.env`로 복사해 키 입력 → 작업 전 `git pull`, 작업 후 `git push`

## 폴더
- `docs/` 설계 문서 · `src/` 수업 코드 (압축 해제본, `.env` 제외)
- 수업 PDF와 원본 `.zip`은 저장소에 없음 → 따로 옮겨야 함
- `.env`는 각 PC에서 `.env.example`을 복사해 직접 키 입력
