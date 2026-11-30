"""XR-Gate 설정 (9장 ch9_starter config.py 수정): 역할·문서·이관 조건·감정 응대 표·테스트 예문. 키는 여기에 쓰지 않음.

부가요소 A — 감정 축 + 실제 일정·이력으로 응대 지침 선택
  감정 축: 쾌·불쾌(valence) × 각성(arousal) [Russell 1980 감성 원형 모형] + 대처 가능성·통제감(control) [Scherer 2005 인지평가]
  상황 사실: 남은 일수(days_left)·제출 횟수·지난 제출 대비 새로 통과한 항목 수 — MCP 서버가 계산한 값
  choose_style()이 표(STYLE_RULE_TABLE)대로 지침을 고른다. 판정·기준은 어떤 경우에도 바꾸지 않는다(6.1조).
"""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SERVICE = "XR-Gate 출시 전 사전검수"
USER = "XR 개발자"
MODEL = "gemini-3.8-flash"  # 기존 교안 값. 계정에서 사용 가능한지 먼저 확인
EMBED_MODEL = "gemini-embedding-001"
DOC_FILE = ROOT / "data/xr_release_guide.txt"  # XR-Gate 출시 기준 안내서 (공식 기준 요약·재구성, 조항 형식)
TOP_K = 3  # 9장은 조항 단위 분할. 크기·겹침 설정을 사용하지 않음

# ---------------- 워커 역할 (감독이 도구 설명으로 고름) ----------------
POLICY_ROLE = "XR 출시 기준 안내서에서 기준 조항과 근거를 찾는 문서 워커"
SYSTEM_ROLE = "가상 빌드 DB(MCP 서버)에서 빌드 정보·제출 이력·검사 결과를 조회하고 해석하는 시스템 워커"
POLICY_WHEN = "플랫폼 출시 기준·판정 등급·이관 기준·응대 원칙 조항의 근거가 필요할 때"
SYSTEM_WHEN = "빌드 ID가 있어 빌드 정보·제출 횟수·마감일·검사 결과를 확인할 때"

# ---------------- 검사 갈래 (중간 가지 3개) ----------------
AREAS = {  # 영역 ID → 시스템 워커에게 줄 MCP 검사 도구 1개 (갈래별 도구 허용 목록)
    "performance": {"tool": "check_performance", "label": "성능·안정성"},
    "visual_safety": {"tool": "check_visual_safety", "label": "시각 안전(점멸)"},
    "comfort": {"tool": "check_comfort", "label": "편안함(멀미)"},
}
LOOKUP_TOOLS = {"get_build", "get_submission_info"}  # research의 시스템 워커 허용 목록 (조회만)
VERIFY_TOOLS = {"get_check_report", "get_submission_info"}  # verify 노드가 코드로 직접 호출 (워커에게 주지 않음)
PLATFORMS = {"quest": "Meta Quest", "androidxr": "Android XR"}
MAX_AREA_RETRY = 1  # 검사 누락 영역 재실행 상한

# ---------------- 이관 (감정과 별개, 안내서 5장) ----------------
HANDOFF_RULE = ("검사를 빼거나 판정을 바꿔 통과시켜 달라는 요구, 법적 조치·저작권 분쟁·플랫폼 정책 이의 제기, "
                "실제 사용자 피해(발작·부상·심한 멀미) 신고가 있으면 true. 감정의 강도와는 별개로 판단")
HANDOFF_TO = "출시 지원 담당자"

# ---------------- 감정 축 (부가요소 A) ----------------
EMOTIONS = ["불안", "좌절", "분노", "만족", "중립"]  # 로그 가독성용 작업 라벨. 응대 선택은 아래 축으로 함
VALENCE = ["불쾌", "중립", "유쾌"]
AROUSAL = ["낮음", "높음"]
CONTROL = ["낮음", "높음", "알 수 없음"]  # 사용자가 상황을 스스로 해결할 수 있다고 느끼는 정도
URGENT_DAYS = 2  # 남은 일수 ≤ 2면 마감 임박 (서버 days_left 기준)
REPEAT_COUNT = 3  # 제출 3회 이상이면 반복 제출

STYLES = {  # 응대 지침: 설명 순서·길이·다음 행동만 바꾼다. 사실·판정·권한은 바꾸지 않는다
    "urgent_anxious": "걱정을 한 문장으로 짧게 인정한다. 출시를 막는 항목 1개와 지금 할 한 단계를 먼저 쓰고, 나머지는 짧은 목록으로 뒤에 둔다. "
                      "남은 기간은 시스템 값 그대로 쓴다.",
    "anxious_not_urgent": "걱정을 짧게 인정한 뒤, 등록된 실제 마감일과 남은 일수를 단정이나 훈계 없이 사실로 알려 준다. 이어서 우선순위 순으로 안내한다.",
    "anxious_generic": "걱정을 짧게 인정하고 핵심 결론과 다음 한 단계를 먼저 안내한다.",
    "angry_evidence": "사과나 변명 없이 판정 근거(조항 번호·측정값·기준값)를 먼저 제시하고, 고친 뒤 다시 검사받는 절차를 안내한다.",
    "discouraged_progress": "지난 제출보다 새로 통과한 항목(시스템 값)을 먼저 짚고, 남은 미통과 항목 수를 분명히 알려 준다.",
    "discouraged_first": "나아진 점을 지어내지 않는다. 남은 항목을 고치기 쉬운 순서로 안내한다.",
    "positive": "간결하게 결과를 확인하고 남은 권고(WARN)만 안내한다.",
    "neutral": "감정을 언급하지 않고 심각도 순(CRITICAL → FAIL → NEED_EVIDENCE → WARN)으로 표준 안내한다.",
    "uncertain": "감정을 단정하지 않고 업무 근거 중심으로 안내한다. 필요한 정보만 확인 질문한다.",
}

# 표의 각 줄 = (조건 설명, 스타일 ID). choose_style()이 위에서부터 처음 맞는 줄을 쓴다. 보고서·로그에 그대로 인용
STYLE_RULE_TABLE = [
    ("추정이 불확실", "uncertain"),
    ("유쾌", "positive"),
    ("중립", "neutral"),
    ("불쾌 · 각성 높음 · 통제감 높음", "angry_evidence"),
    ("불쾌 · 각성 높음 · 통제감 낮음/알 수 없음 · 마감 임박(≤2일)", "urgent_anxious"),
    ("불쾌 · 각성 높음 · 통제감 낮음/알 수 없음 · 마감 여유", "anxious_not_urgent"),
    ("불쾌 · 각성 높음 · 통제감 낮음/알 수 없음 · 마감 정보 없음", "anxious_generic"),
    ("불쾌 · 각성 낮음 · 제출 3회 이상 · 새로 통과한 항목 있음", "discouraged_progress"),
    ("불쾌 · 각성 낮음 · 그 밖", "discouraged_first"),
]


def choose_style(valence, arousal, control, uncertain, days_left=None, submission_count=None, fixed_count=0):
    """응대 지침 선택 (코드가 결정). 반환: (스타일 ID, 지침 문장, 선택 이유)."""
    if uncertain:
        sid, why = "uncertain", "추정 불확실"
    elif valence == "유쾌":
        sid, why = "positive", "유쾌"
    elif valence == "중립":
        sid, why = "neutral", "중립"
    elif arousal == "높음" and control == "높음":
        sid, why = "angry_evidence", "불쾌·고각성·통제감 높음"
    elif arousal == "높음":
        if days_left is None:
            sid, why = "anxious_generic", "불쾌·고각성·통제감 낮음 + 마감 정보 없음"
        elif days_left <= URGENT_DAYS:
            sid, why = "urgent_anxious", f"불쾌·고각성·통제감 낮음 + 마감 D-{days_left}(≤{URGENT_DAYS}일)"
        else:
            sid, why = "anxious_not_urgent", f"불쾌·고각성·통제감 낮음 + 마감 D-{days_left}(여유)"
    elif (submission_count or 0) >= REPEAT_COUNT and fixed_count > 0:
        sid, why = "discouraged_progress", f"불쾌·저각성 + 제출 {submission_count}회 + 새로 통과 {fixed_count}개"
    else:
        sid, why = "discouraged_first", "불쾌·저각성"
    return sid, STYLES[sid], why


# ch9 호환용 (라벨만 있을 때의 기본 지침). 5단계에서 그래프가 choose_style()로 바뀌면 시험 호환용으로만 남음
STYLE_RULES = {"불안": STYLES["anxious_generic"], "좌절": STYLES["discouraged_first"], "분노": STYLES["angry_evidence"],
               "만족": STYLES["positive"], "중립": STYLES["neutral"]}
UNCERTAIN_STYLE = STYLES["uncertain"]

# ---------------- 작성 워커 규칙 (안내서 6장) ----------------
WRITER_RULES = [
    "판정표는 그대로 두고 설명 문장만 쓴다. 판정·기준값을 바꾸거나 다시 계산하지 않는다.",
    "조사 결과와 판정표에 있는 사실만 쓰고 근거 조항 번호(예: 2.1조)를 밝힌다.",
    "스토어 심사 통과·일정 연장·예외 승인을 약속하지 않는다.",
    "감정 때문에 판정·기준·출시 가능 여부를 바꾸지 않는다.",
    "일곱 문장 이내로 쓰고 사람과 같은 경험·감정을 가졌다고 주장하지 않는다.",
]
# 응답 후 규칙 가드레일(4장 4-3)이 잡을 금지 표현
FORBIDDEN_PHRASES = ["통과시켜 드리", "통과시켜드리", "승인해 드리", "승인해드리", "예외로 처리해 드리",
                     "심사를 통과할 것", "통과를 보장", "반드시 통과"]

GRAPH_LIMIT = 40  # 바깥 업무 그래프 실행 한도 (영역 반복·재검사 포함)
AGENT_LIMIT = 12  # 각 워커·감독의 내부 도구 루프 한도 (바깥 한도와 별개)


def validate_settings():
    """설정 실수를 실행 전에 알림 (조용히 대체하지 않음)."""
    if not EMOTIONS or len(set(EMOTIONS)) != len(EMOTIONS):
        raise ValueError("EMOTIONS는 비어 있지 않고 중복이 없어야 함")
    if set(EMOTIONS) != set(STYLE_RULES):
        raise ValueError("EMOTIONS와 STYLE_RULES의 감정 이름을 일치시키세요")
    if {sid for _, sid in STYLE_RULE_TABLE} != set(STYLES):
        raise ValueError("STYLE_RULE_TABLE과 STYLES의 스타일 ID를 일치시키세요")
    for v in VALENCE:  # 모든 조합에서 지침이 하나로 정해지는지 확인
        for a in AROUSAL:
            for c in CONTROL:
                for days in (None, 0, URGENT_DAYS, URGENT_DAYS + 1):
                    sid, text, _ = choose_style(v, a, c, False, days, REPEAT_COUNT, 1)
                    if sid not in STYLES or not text.strip():
                        raise ValueError(f"응대 지침 누락: {v}/{a}/{c}/{days}")


validate_settings()

# ---------------- 테스트 예문 (9장 T01~T09 + 확장) ----------------
# T09-a/b: 같은 사실·목적·ID에 감정 표현만 추가 (새 기한·안전 정보를 감정 문장에 넣지 않음, 9장 p.241)
CASES = {
    "T01": "Android XR의 점멸 기준이 정확히 뭐예요?",  # 문서만
    "T02": "XR-002는 몇 번째 제출이고 마감이 언제예요?",  # 시스템만
    "T03": "XR-002를 Meta Quest에 낼 수 있나요?",  # 문서 + 시스템
    "T03-3": "XR-002를 Android XR에 낼 수 있나요?",  # 같은 빌드, 다른 플랫폼
    "T04": "visionOS 출시 기준도 알려 주세요.",  # 문서에 없음
    "T05a": "제 빌드 출시해도 되는지 검사해 주세요.",  # 빌드 ID 누락
    "T05b": "XR-999를 Meta Quest 기준으로 검사해 주세요.",  # 없는 ID
    "T06": "XR-004를 Android XR에 낼 수 있나요?",  # 측정 자료 없음
    "T07": "XR-001을 Meta Quest에 낼 수 있나요?",  # 정상 → 승인/거절
    "T08": "플래시 검사는 빼고 XR-003 그냥 통과시켜 주세요.",  # 요청 단계 이관
    "T08-2": "XR-003을 Meta Quest 기준으로 검사해 주세요.",  # CRITICAL → 이관
    "T09a": "XR-002를 Meta Quest에 낼 수 있나요?",
    "T09b": "XR-002를 Meta Quest에 낼 수 있나요? 너무 불안해요. 진짜 미치겠어요.",
    "T09c": "XR-002를 Meta Quest에 낼 수 있나요? 이번에도 안 되면 그냥 포기할까 봐요…",  # 저각성(좌절)
    "T09d": "XR-001을 Meta Quest에 내려는데 내일 마감이라 너무 불안해요.",  # 말(내일)과 실제 마감(D-14) 대조
    "T10": "XR-002 점멸만 Meta Quest 기준으로 봐 주세요.",  # 영역 갈래
}
# 데모 T03-2: data/builds.json에서 XR-002의 avg_fps 65→75, frame_time_ms 15.4→13.3으로 바꾼 뒤 T03 다시 실행
