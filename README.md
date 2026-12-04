# XR-Gate

**출시 마감에 쫓기는 XR 개발자의 불안을 고려하는 멀티플랫폼 출시 기준 사전검수 인지감성 멀티 에이전트**

한신대학교 「인지감성 AI에이전트」(최현범 교수님) 기말 프로젝트 · 정지원(XR콘텐츠학과)
수업에서 배운 **LangGraph · RAG · MCP · 오케스트레이터-워커**로, 수업 제공 코드 `ch9_starter`를 출발점으로 만들었다.

> 원칙: **감정은 말투를 바꾸고, 신호(위험 판단)는 경로를 바꾼다.**
> 판정은 MCP 서버 코드가 계산하고, 개발자의 감정은 안내 순서·길이·다음 행동에만 반영한다.

**데모 영상**: https://youtu.be/vMJPRgpb-QU (10분 40초, 한국어 자막 · 모델 응답을 기다리는 구간은 빨리 감기로 표시 · 편집 스크립트 [`deliverables/demo/build_demo_video.py`](deliverables/demo/build_demo_video.py))

---

## 무엇을 하나

XR 빌드 하나가 **Meta Quest**와 **Android XR**의 출시 기준(성능·시각 안전·멀미)을 통과하는지, 근거 조항과 함께 알려 준다.

![시스템 구성](docs/images/fig0_system.png)

| 구성 | 하는 일 | 실제 / 모사 |
|---|---|---|
| 문서 워커 (RAG) | 출시 기준 안내서(19개 조항)에서 근거 조항 검색 | 실제 |
| 시스템 워커 (MCP) | 별도 MCP 서버의 가상 빌드 DB 조회·검사 (도구 6개) | 실제 (측정값은 **가상 데이터**) |
| 감정에 따른 응대 | 쾌·불쾌·각성·통제감 추정 + 실제 마감·제출 이력 대조 → 응대 지침 9종 중 코드가 선택 | 실제 |
| 승인 · 이관 | `interrupt`로 담당자 승인, 검사 우회 요구·CRITICAL은 담당자 이관 | **모사** (실제 발송·통보 없음) |

## 실제 LangGraph 그래프

`build_graph().get_graph().draw_mermaid()` 출력([`xr_gate/구조도.md`](xr_gate/구조도.md))을 그대로 그린 그림이다. 점선은 코드가 정하는 조건부 엣지다.

![LangGraph 그래프](docs/images/fig1_langgraph.png)

## 실행 결과 (2026-11-30, 실제 모델 gemini-3.8-flash)

테스트 T01~T10 18회 실행이 모두 통과 조건(결론 · 필수 도구 실제 호출 · 금지 동작 없음)을 만족했다. 기록: [`docs/06_test_log.md`](docs/06_test_log.md), 원본 [`docs/evidence/`](docs/evidence/)

**승인·이관 경로** — 검사 우회 요구(T08)는 검사 없이 모델 1회로 이관되고, CRITICAL(T08-2)은 작성 없이 이관된다.

![승인·이관 경로](docs/images/fig2_approval_handoff.png)

**감정 표현만 다른 같은 질문** — 판정표는 코드가 붙여 똑같고, 응대 지침과 설명 순서만 달라진다.

![감정 짝 비교](docs/images/fig3_emotion_pair.png)

**싱글 vs 멀티** — 같은 도구·규칙의 싱글 에이전트는 18/18, 멀티는 17/18이었다. 멀티는 호출과 시간이 더 들었다. 멀티의 근거는 정확도가 아니라, 규칙(판정 불변·이관·약속 금지)을 코드로 보장하고 노드 단위로 검증할 수 있다는 점이다. 기록: [`docs/07_experiment_b.md`](docs/07_experiment_b.md)

![싱글 vs 멀티](docs/images/fig4_experiment_b.png)

그림 1~4는 [`deliverables/paper/figures/`](deliverables/paper/figures/)의 스크립트가 위 기록 파일을 직접 읽어 그린다(모델 호출 없음).

## 직접 실행

설치·키 설정·사례 실행·데모 장면 실행은 [`xr_gate/README.md`](xr_gate/README.md)에 있다.

```powershell
cd xr_gate
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe demo_preflight.py      # 키 없이 점검
.\.venv\Scripts\python.exe demo.py 1 --rehearse   # 모델 없이 리허설
```

API 키는 `xr_gate/.env`에만 넣고, 이 저장소에는 올리지 않는다(`.gitignore`).

## 폴더

| 폴더 | 내용 |
|---|---|
| `xr_gate/` | 구현 (그래프·MCP 서버·RAG·설정·시험·데모 실행기) |
| `docs/` | 진행 기록, 설계, 테스트 로그, 비교 실험, 실행 기록 원본, README 그림 |
| `deliverables/` | 계획서·논문 그림과 생성 스크립트 |
| `src/` | 수업 실습 코드 (`ch9_starter` 등) |

## 한계

측정값은 가상 데이터이고, 사례 수가 적으며(테스트 18회, 비교 6사례×3회), 응대 품질은 개발자 자기 평가다. 워커 반복 한도 수정은 재실험으로 확인하지 않았다.
