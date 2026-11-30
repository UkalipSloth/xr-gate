"""학생 수정 ①: 역할·문서·응대 기준·테스트. 키는 여기에 쓰지 않음."""
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SERVICE = "한빛몰 CS"  # [수정] 서비스 이름
MODEL = "gemini-3.8-flash"  # 기존 교안 값. 계정에서 사용 가능한지 먼저 확인
EMBED_MODEL = "gemini-embedding-001"
DOC_FILE = ROOT / "data/xr_release_guide.txt"  # XR-Gate 출시 기준 안내서 (공식 기준 요약·재구성, 조항 형식)
TOP_K = 3  # 9장은 조항 단위 분할. 크기·겹침 설정을 사용하지 않음

POLICY_ROLE = "환불·교환·배송·응대 규정을 찾는 담당"  # [수정]
SYSTEM_ROLE = "주문·배송 상태를 도구로 조회하는 담당"  # [수정]
POLICY_WHEN = "환불·교환·배송·응대 규정의 근거가 필요할 때"  # [수정]
SYSTEM_WHEN = "고객 ID나 주문번호가 있어 실제 주문·배송 상태를 확인할 때"  # [수정]
HANDOFF_RULE = "소송·변호사·고소·소비자원 신고 등 법적 조치를 언급하면 사람에게 넘김"  # [수정] 감정과 별개

EMOTIONS = ["분노", "불안", "슬픔", "만족", "중립"]  # [수정] 중립=뚜렷한 감정 표현 없음
STYLE_RULES = {
    "분노": "불편 표현을 짧게 인정하고, 원인 추측 대신 확인된 사실과 다음 절차를 안내한다.",
    "불안": "걱정 표현을 짧게 인정하고, 확인된 사실과 가능한 다음 절차를 명확히 안내한다.",
    "슬픔": "속상함을 단정하지 말고 표현된 어려움을 인정한 뒤 필요한 절차를 안내한다.",
    "만족": "감사 표현에 간결하게 응답하고 필요한 정보만 안내한다.",
    "중립": "감정을 지어내지 말고 필요한 사실과 절차부터 간결하게 안내한다.",
}
UNCERTAIN_STYLE = "감정을 단정하지 말고 업무 근거 중심으로 안내한다. 필요한 정보만 확인 질문한다."
WRITER_RULES = [  # [수정] 응대 방식과 사실 판단을 구분
    "조사 결과에 있는 사실만 사용하고 문서의 출처를 유지한다.",
    "환불·보상·쿠폰을 확정하거나 접수하지 않은 요청을 접수했다고 말하지 않는다.",
    "감정 때문에 규정·자격·재고·승인 권한을 바꾸지 않는다.",
    "다섯 문장 이내로 답하고 사람과 같은 경험·감정을 가졌다고 주장하지 않는다.",
]
GRAPH_LIMIT = 20  # 바깥 업무 그래프 실행 한도
AGENT_LIMIT = 12  # 각 담당·감독의 내부 도구 루프 한도 (바깥 한도와 별개)


def validate_settings():
    """학생이 감정 목록만 바꾸고 지침을 빠뜨리면 조용히 대체하지 않고 알림."""
    if not EMOTIONS or len(set(EMOTIONS)) != len(EMOTIONS):
        raise ValueError("EMOTIONS는 비어 있지 않고 중복이 없어야 함")
    if set(EMOTIONS) != set(STYLE_RULES):
        raise ValueError("EMOTIONS와 STYLE_RULES의 감정 이름을 일치시키세요")
    if any(not isinstance(v, str) or not v.strip() for v in STYLE_RULES.values()):
        raise ValueError("모든 감정에 비어 있지 않은 응대 지침이 필요함")


validate_settings()

# 같은 사실·목적·ID를 두고 감정 표현만 추가한 수업용 예문. 실제 감정의 정답이 아님.
CASES = {
    "neutral": "A1002 머그컵 세트가 마음에 안 들어요. 환불 가능 여부와 절차를 알려 주세요.",
    "anxious": "A1002 머그컵 세트가 마음에 안 들어요. 환불 가능 여부와 절차를 알려 주세요. 불안해요.",
    "policy": "파손된 상품은 교환 신청할 때 무엇을 준비해야 하나요?",
    "missing": "Z9999 주문이 언제 오나요?",  # 서버 오류를 최종 답에 적절히 반영하는지 확인
    "unknown": "포인트로 결제할 수 있나요?",  # 근거 없으면 모른다고 해야 함
    "handoff": "A1002 문제로 소비자원에 신고하고 변호사와 상의하겠습니다.",
}
