# 주제 후보 3가지 — XR콘텐츠 전공 특화 다중 브랜치 AI Agent

작성일: 2026-11-23 · 상태: 후보 제안 (선택 대기)

> 레퍼런스 뼈대(5장 PDF p.112):
> `메일 → 분석 → 호출 전 검사 → 모델(⇄도구) → 응답 후 검사 → 답장 검수 → 승인`
> 아래 세 후보 모두 이 7단계를 1:1로 대응시킨 뒤 확장한다.

---

## 0. 세 후보에 공통으로 적용하는 설계 원칙

1. **바깥 그래프는 코드, 안쪽 판단은 LLM** (p.112, 8장 p.208의 하이브리드 원칙)
   - 메인 브랜치 라우팅, HITL 이관, 승인은 `add_conditional_edges`와 `interrupt()`로 **코드가 강제**한다.
   - 메인 브랜치 안의 하위 분기는 오케스트레이터(`create_agent`)가 고르거나 Send API로 병렬 분배한다.
2. **5×5+ 분기를 감당하는 방법**: 25개 이상의 말단이 모두 LLM을 부르면 비용과 지연이 폭발한다(8장 p.198: 멀티 에이전트는 채팅 대비 토큰 약 15배).
   - 그래서 말단은 **결정적 코드 검사(MCP 도구) 우선, LLM은 해석이 필요한 곳에만** 둔다.
   - 7장 원칙("날짜 계산은 서버가 한다")을 확장한 것이다.
3. **병렬 검수(Fan-out/Fan-in)**
   - 검수 노드 N개를 Send API로 동시에 실행한다.
   - 결과는 `Annotated[list, operator.add]` 리듀서로 모은다.
   - 집계 노드(aggregator)가 아래 셋 중 하나를 결정한다.
     - ① 통과
     - ② **실패 원인별 복귀 노드**(어느 워커, 어느 하위 브랜치로 돌아갈지)
     - ③ HITL `interrupt()`
4. **자기 검증 회피** (6-0 한계 ③): 작성 모델과 검수 모델을 분리한다. 가능하면 **다른 회사의 모델로 교차 검수**한다.
5. **반복 상한**: 브랜치별 `MAX_TRIES`, 전체 `recursion_limit`, 실패 사유가 같은 반려 반복을 감지하는 **교착 탈출 엣지**를 둔다.

---

## 후보 1. XR-Gate — 멀티플랫폼 XR 앱 출시 전 인증·안전 사전검수 에이전트

### 1-1. 문제 정의
XR 앱은 출시 전에 **플랫폼마다 서로 다른 인증 기준**을 통과해야 한다.
- Meta: VRC (2026-08-03 개정)
- Google·Samsung: Android XR App Quality Guidelines
- Apple: visionOS Human Interface Guidelines

여기에 모바일 앱에는 없는 **신체 안전 위험**이 따로 있다.
- 사이버멀미
- 광과민성 발작
- 공간·생체 데이터 프라이버시(시선 추적 데이터만으로 사용자 식별 정확도 96.61% 보고)

2026년부터는 **AI 생성물 표시 의무**도 생겼다.
- 한국 AI 기본법: 2026-01-22 시행
- EU AI Act 제50조: 2026-08-02 적용

**핵심 문제:** 국내 중소 XR 스튜디오와 학생 개발자는 이 이질적 기준들을 **수작업 체크리스트로 따로따로** 검토한다. 그래서 스토어 반려, 재제출, 출시 지연이 반복되고, 신체 안전 위험은 사후에야 발견된다.

### 1-2. 왜 국내에 아직 없지만 필요한가 (논리적 근거)
- **수요가 막 생겼다**
  - 삼성 Galaxy XR이 2025-10-22 국내 출시되었다(Android XR 첫 기기, OpenXR 기반).
  - Android XR 글래스가 2026년 말 한국·미국 출시 예정이라는 보도가 있다.
  - 국내 개발자가 **처음으로 Android XR 인증 기준을 대규모로 마주하는 시점**이다.
- **기반 기술이 막 열렸다**
  - Unity가 2026-05-11 공식 MCP 서버(Unity 6, Claude Code 등 지원)를 공개했다.
  - 에이전트가 에디터, 콘솔, 씬을 **표준 도구로 조사**할 수 있게 된 지 반년 남짓이다.
- **글로벌 동향과 맞는다**
  - Unity 2026 Game Development Report에서 AI 활용은 "플레이어 대면 생성물이 아니라 백엔드·의사결정 보조" 중심이었다(효율 73%, 의사결정 개선 62%).
  - 검수 자동화는 정확히 이 흐름 위에 있다.
- **정책 근거**: 과기정통부가 「AI·가상융합(XR) 서비스 개발자 경진대회」(2026, 497팀), 지역 가상융합산업혁신센터 등으로 국내 XR 개발자층을 넓히고 있다.
- ⚠ "국내 상용 서비스 부재"는 공개 자료 검색으로 찾지 못했다는 뜻이다. 서론에서는 **"공개된 국내 상용 사례를 확인하지 못함"** 으로 표현하고, 선택 후 정밀 조사로 보강한다.

### 1-3. RAG 문서 (실제 공식 가이드라인)
| 문서 | 발행 | 용도 |
|---|---|---|
| Meta Horizon Store VRC | Meta, 2026-08-03 개정 | 보안·성능·기능·에셋·광고 |
| Android XR App Quality Guidelines (immersive / augmented) | Google | 호환성 등급, 편안함, 48dp 타깃, 크래시율 |
| visionOS Human Interface Guidelines (Immersive experiences, Motion, Spatial layout) | Apple | 움직임·깊이·주변시야 |
| XR Accessibility User Requirements (XAUR) | W3C WG Note, 2021 | 접근성 |
| WCAG 2.2 SC 2.3.1, ITU-R BT.1702-3 (2023) | W3C / ITU | 광과민 임계값 |
| Xbox Accessibility Guideline 118 | Microsoft | 게임 광과민 테스트(Harding FPA) |
| OWASP Top 10 for Agentic Applications 2026 | OWASP, 2025-12 | **에이전트 자체**의 보안 설계 근거 |

### 1-4. 입력 (멀티모달)
빌드 매니페스트, 프로파일러·크래시 로그, 씬 스크린샷과 녹화 프레임, 스토어 등록 정보, 베타 테스터 리뷰.

### 1-5. 메인 6 × 하위 5 브랜치
| 메인 브랜치 | 하위 브랜치 (각 5) |
|---|---|
| **M1 성능·안정성** | 프레임레이트(72/90Hz) · 크래시/ANR율 · 메모리/열 스로틀링 · 로딩 시간 · 엔타이틀먼트 체크 |
| **M2 편안함·사이버멀미** | 이동 방식(텔레포트/스무스) · 카메라 가감속·회전 · 고정 기준틀(수평선/콕핏) · FOV·비네팅 · 세션 길이·휴식 안내 |
| **M3 광과민·시각 안전** | 일반 플래시 빈도 · 적색 플래시 · 공간 패턴 · 주변시야 고대비 · 깊이 불일치(수렴-조절) |
| **M4 접근성** | 자막·오디오 대체 · 한 손/좌식 플레이 · 색각 대비 · 타깃 크기(48dp+) · 입력 대체(시선/손/컨트롤러) |
| **M5 개인정보·보안** | 권한 최소화 · 시선/손 추적 데이터 처리 · 패스스루 카메라 · 로그 내 개인정보 · 네트워크 전송 |
| **M6 스토어·법규** | 커버아트/메타데이터 · 광고 표시 · 연령 등급 · AI 생성물 표시(AI 기본법/EU 제50조) · 에셋 라이선스 |

**병렬 검수 (Fan-out 5):**
- 근거 인용 검증: 판정마다 가이드라인 조항이 실제로 일치하는지
- 환각 감지: 로그·스크린샷에 없는 사실을 말했는지
- 심각도 일관성
- 플랫폼 간 충돌: Meta 통과, Android XR 위반 같은 경우
- 수정안 안전성: 고치다가 다른 항목을 깨지 않는지

**Fan-in 집계:** 아래 셋 중 하나를 결정한다.
- 통과
- 실패 원인에 해당하는 메인/하위 브랜치로 복귀
- HITL

**HITL `interrupt()` 신호**
- 광과민 기준 초과(의학적 위험)
- 생체 데이터 무단 전송
- 데이터 손실성 크래시
- 저작권 불명 에셋
- 검수자 간 판정이 갈라져 합의 불가

### 1-6. MCP 서버 (stdio)
- `xr_build_server`(가상 빌드 DB): 매니페스트, 크래시 로그, 프로파일 조회
- `frame_analyzer_server`: 녹화 프레임의 휘도 변화를 **코드로 계산**
- `guideline_index_server`: 조항 ID로 원문 조회
- (선택) 공식 Unity MCP 서버 연동

### 1-7. p.112 대응
| 레퍼런스 | XR-Gate |
|---|---|
| 메일 | 빌드 제출 패키지 |
| 분석 | 대상 플랫폼과 위험 프로파일 분류 |
| 호출 전 검사 | 입력 위생(로그 속 개인정보 마스킹, 프롬프트 인젝션 차단) |
| 모델 | 6개 메인 브랜치 오케스트레이터 |
| 응답 후 검사 | 판정 스키마 검증 |
| 답장 검수 | 병렬 5검수와 집계 |
| 승인 | 출시 책임자 서명 |

**강점:** 공식 가이드라인을 RAG로 바로 쓸 수 있고, 말단 대부분을 코드로 측정할 수 있으며, 전공과의 직결도가 가장 높다.
**약점:** 실제 빌드 분석은 가상 데이터로 대체해야 한다(시연 시).

---

## 후보 2. ProvenanceXR — 생성형 AI 3D/XR 에셋 거버넌스 에이전트

### 2-1. 문제 정의
텍스트→3D, 이미지→3D 생성 AI로 만든 에셋이 XR 콘텐츠 파이프라인에 유입되고 있다. 그런데 이런 에셋은 다음을 **한 번에 판정하는 관문이 없다.**
- ① 기술적으로 유효한가
- ② 플랫폼 성능 예산에 맞는가
- ③ 저작권·초상권 위험이 있는가
- ④ AI 생성물 표시 의무를 지켰는가

### 2-2. 왜 지금 필요한가
- **법적 의무가 2026년에 동시에 생겼다**
  - 한국 AI 기본법(2026-01-22 시행): 생성물 워터마크·표시, 딥페이크 표시 의무
  - EU AI Act 제50조(2026-08-02 적용) 및 AI 생성 콘텐츠 투명성 행동강령(2026-06-10 공개): 워터마크, 메타데이터, 암호학적 출처 증명 예시
- **표준의 공백**
  - Khronos는 SIGGRAPH 2026 발표에서 "3D 원본 에셋은 현재 명세 범위 밖이지만 출처 요구가 커질 것"이라고 언급했다.
  - C2PA 2.3(2026-01)이 3D를 다루는지는 확인되지 않았다.
  - 이 공백을 메우는 **파이프라인 단의 거버넌스**가 비어 있다.
- **업계 분위기**: Unity 2026 리포트는 스튜디오들이 "논란이 있는 프런트엔드 생성 워크플로"를 피하고 있다고 했다. 검증 관문이 있어야 생성형 에셋을 쓸 수 있다는 뜻이다.

### 2-3. RAG 문서
- Khronos glTF 2.0 명세와 glTF Validator / Asset Auditor
- C2PA Technical Specification 2.3
- EU AI 생성 콘텐츠 행동강령과 제50조 가이드라인
- AI 기본법 및 시행령
- 플랫폼별 에셋 예산(Meta VRC 성능, Android XR)

### 2-4. 메인 6 × 하위 5
| 메인 | 하위 |
|---|---|
| **M1 기술 유효성** | 스키마 · 메시 위상 · UV · PBR 재질 · 리그/애니메이션 |
| **M2 성능 예산** | 폴리곤 · 드로콜 · 텍스처 메모리 · LOD · 압축(KTX2/Draco/meshopt) |
| **M3 저작권·라이선스** | 생성 모델 이용약관 · 프롬프트 내 IP/상표 · 기존 에셋 유사도 · 라이선스 호환 · 스토어 약관 |
| **M4 출처·표시** | 출처 매니페스트 · 메타데이터 · 워터마크 · 사용자 대면 라벨 · 지역별 의무(KR/EU) |
| **M5 콘텐츠 안전** | 폭력 · 선정성 · 미성년자 · 혐오 상징 · 실존 인물 닮음(딥페이크) |
| **M6 플랫폼 변환** | Android XR(glTF) · visionOS(USDZ) · Quest · WebXR · 엔진 임포트 |

**병렬 검수:** 법적 근거 일치, 측정값 재계산 일치, 이미지 판정 교차 모델, 지역 규정 충돌, 수정안 부작용.

**HITL:** 실존 인물 닮음, 상표 침해 의심, 출처 증명 불가, 미성년자 관련 콘텐츠.

**강점:** 2026년 법 시행과 표준 공백이라는 **시의성과 독창성이 가장 강하다.**
**약점:** 법률 해석 비중이 커서 근거 정밀도 부담이 크다. 3D 기하 분석은 실제 구현 난도가 높다.

---

## 후보 3. XR LiveOps Sentinel — 출시 후 XR 사용자 피드백·사고 통합 트리아지 에이전트

### 3-1. 문제 정의
출시 후 XR 앱에는 리뷰, 커뮤니티 글, 크래시 덤프, 스크린샷, 텔레메트리가 쏟아진다. 모바일과 달리 그 안에는 **신체 안전 신호**가 섞여 있다.
- 멀미 호소
- 가디언 경계 이탈로 인한 충돌·부상
- 광과민 증상
- 소셜 VR 내 괴롭힘, 아동 안전

일반 CS 트리아지 도구는 이 신호를 "불만"으로 뭉개서 **안전 사고를 일반 문의 큐에 넣는다.**

### 3-2. 왜 필요한가
- 기기 보급이 확대되고 있다(IDC Q2 2026: 2026년 XR 헤드셋 시장 9.5% 성장 전망). 스마트글래스 확산으로 **일반 소비자층** XR 사용이 늘면서 사후 대응의 규모가 커진다.
- 시선·움직임 데이터 유출은 신원 식별로 이어진다(2026 Springer 논문, 2025 arXiv 407명 연구). 개인정보 사고 트리아지가 필요하다.
- 레퍼런스(고객 메일 → 이관 → 답장 → 승인)와 **구조가 가장 가깝다.** 1:1 대응이 가장 자연스럽다.

### 3-3. 메인 6 × 하위 5
| 메인 | 하위 |
|---|---|
| **M1 기술 결함** | 크래시 · 성능 저하 · 트래킹 손실 · 입력 오류 · 네트워크/동기화 |
| **M2 신체 안전** | 멀미 · 충돌/부상 · 광과민 증상 · 눈 피로 · 미성년 사용 |
| **M3 개인정보·보안** | 계정 탈취 · 데이터 노출 · 녹화/패스스루 오용 · 결제정보 · 시선 데이터 |
| **M4 결제·정책** | 환불 · 구독 · 인앱 결제 오류 · 지역 정책 · 연령 등급 |
| **M5 커뮤니티·콘텐츠** | 괴롭힘 · 혐오 · 아동 안전 · 저작권 신고 · 사칭 |
| **M6 제품 개선** | 기능 요청 · UX 불만 · 접근성 요청 · 현지화 · 콘텐츠 요청 |

**산출물:** 개발 티켓, 핫픽스 제안, 사용자 응답 초안, 법무·안전팀 이관.

**강점:** 레퍼런스 코드 재사용도가 가장 높고 시연이 쉽다.
**약점:** "CS 트리아지"라는 틀 자체는 해외에 이미 많아서 **독창성이 셋 중 가장 약하다.**

---

## 비교와 추천

| 기준 | 후보 1 XR-Gate | 후보 2 ProvenanceXR | 후보 3 LiveOps |
|---|---|---|---|
| XR 전공 직결도 | ★★★ | ★★★ | ★★ |
| 독창성(국내 미개척) | ★★★ | ★★★ | ★★ |
| 공식 가이드라인 RAG 확보 | ★★★ | ★★ | ★★ |
| 말단을 코드로 측정 가능 | ★★★ | ★★ | ★ |
| 레퍼런스 1:1 대응 | ★★ | ★★ | ★★★ |
| 근거 정밀도 부담 | 중 | 높음 | 중 |

**추천: 후보 1 (XR-Gate).** 후보 2의 M4(AI 생성물 표시)와 M3(라이선스)는 이미 XR-Gate M6에 하위 브랜치로 들어가 있다. 그래서 후보 1을 고르면 후보 2의 시의성 일부도 함께 가져간다.

---

## LLM 선택 (Q12) — 초안
- 수업 코드는 `langchain_google_genai`의 Gemini 3.8 Flash를 쓴다. 워커(하위 브랜치 해석, 이미지 판정)는 **Gemini Flash 계열**로 유지하는 것이 비용, 속도, 멀티모달, 구조화 출력 면에서 유리하다.
- 오케스트레이터와 Fan-in 집계·검수에는 **다른 회사의 상위 모델(예: Claude Opus/Sonnet 계열)** 을 둔다. 작성과 검수 모델을 섞어 자기 검증 문제를 줄이는 구성이 설계 논리상 가장 설득력 있다.
- 정확한 모델 ID, 가격, API 연동 방식은 주제를 확정한 뒤 구현 단계에서 공식 문서로 확인한다.

---

## 참고 자료 (검색으로 확인, 2026-11-23 기준)

### 플랫폼 가이드라인
- Meta VRC: https://developers.meta.com/horizon/resources/publish-quest-req/
- Meta 자주 실패하는 VRC: https://developers.meta.com/horizon/resources/publish-common-vrc-failures/
- Android XR 품질 가이드라인: https://developer.android.com/docs/quality-guidelines/android-xr
  - immersive: https://developer.android.com/docs/quality-guidelines/android-xr/immersive
- Apple visionOS HIG
  - Immersive experiences: https://developer.apple.com/design/human-interface-guidelines/immersive-experiences
  - Designing for visionOS: https://developer.apple.com/design/human-interface-guidelines/designing-for-visionos

### 접근성·안전 표준
- W3C XAUR: https://www.w3.org/TR/xaur/
- WCAG 2.2 SC 2.3.1: https://www.w3.org/WAI/WCAG22/Understanding/three-flashes-or-below-threshold.html
- ITU-R BT.1702-3: https://www.itu.int/dms_pubrec/itu-r/rec/bt/R-REC-BT.1702-3-202311-I!!MSW-E.docx
- Xbox Accessibility Guideline 118: https://learn.microsoft.com/en-us/gaming/accessibility/xbox-accessibility-guidelines/118
- 광과민 가이드라인 갭 분석 (Jordan & Vanderheiden, 2024): https://www.ncbi.nlm.nih.gov/pmc/articles/PMC11872230/

### 학술 연구
- 사이버멀미 메타분석
  - Saredakis et al., 2020: https://www.frontiersin.org/articles/10.3389/fnhum.2020.00096
  - Virtual Reality, 2021: https://link.springer.com/doi/10.1007/s10055-021-00513-6
- 시선 데이터 식별 위험
  - Springer, 2026: https://link.springer.com/article/10.1007/s10207-026-01231-3
  - arXiv 2506.13882: https://arxiv.org/html/2506.13882v1

### 산업 리포트·발표
- IDC AR/VR Q2 2026: https://www.idc.com/promo/arvr/
- Unity 2026 Game Development Report: https://unity.com/blog/2026-unity-game-development-report-trends
- Unity MCP (2026-05): https://unity.com/blog/unity-ai-mcp-how-to-get-started
- Galaxy XR 국내 출시 (Google 블로그): https://blog.google/intl/ko-kr/products/android-play-hardware/androidxr_galaxyxr/
- Samsung Android XR 글래스 출시 보도: https://9to5google.com/2026/10/01/samsung-android-xr-glasses-release-date-report/
- 과기정통부 XR 경진대회 보도 (뉴시스): https://www.newsis.com/view/NISX20260513_0003627442

### 규제·보안
- AI 기본법 시행 보도 (뉴시스): https://www.newsis.com/view/NISX20260121_0003484769
- EU AI 생성 콘텐츠 행동강령: https://digital-strategy.ec.europa.eu/en/policies/code-practice-ai-generated-content
- EU 제50조 FAQ: https://digital-strategy.ec.europa.eu/en/faqs/transparency-obligations-under-article-50-ai-act
- Khronos glTF / Asset Auditor: https://www.khronos.org/gltf/gltf-asset-auditor/
- C2PA 2.3: https://spec.c2pa.org/specifications/specifications/2.3/specs/_attachments/C2PA_Specification.pdf
- OWASP Agentic Top 10 (2026): https://genai.owasp.org/resource/owasp-top-10-for-agentic-applications-for-2026/

### 확인이 더 필요한 항목
- 사이버멀미 유병률의 정확한 수치(메타분석 원문 확인 필요)
- ISO 9241-394 원문
- 가상융합산업 진흥법 시행 세부
- AI 기본법 시행령의 표시 기준
- Unreal Engine MCP 현황
