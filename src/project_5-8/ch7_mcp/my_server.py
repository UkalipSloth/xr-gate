"""
7장 응용 — 나만의 MCP 서버 (AI와 함께 바꾸는 실습용)

order_server.py를 '바꾸기 쉬운 틀'로 정리한 것. 지금은 한빛몰 주문 서버로 동작함
  - [바꿀 자리] DATA와 도구 함수를 내 주제로 바꿈 (도구 = @mcp.tool 함수 하나)
  - 이 파일과 ch7_myagent.py를 함께 AI에게 첨부하고 원고 7-4의 프롬프트로 바꿔 달라고 함
  - 지킬 원칙 (7-1 설계 포인트)
      ① 정확해야 하는 계산 · 판단(날짜, 금액, 기한)은 도구 안의 코드가 함
      ② 데이터를 바꾸는 도구는 '요청 접수'까지만 함 (확정은 사람)
      ③ docstring에 '무엇을 · 언제' 쓰는 도구인지 적음 — 모델은 이 설명만 보고 고름
직접 실행하지 않음. ch7_myagent.py가 자동으로 띄움
"""

from datetime import date

from fastmcp import FastMCP

# ===========================================================================
# [바꿀 자리] 서버 이름 · 데이터
# ===========================================================================
SERVER_NAME = "hanbit-orders"
TODAY = "2026-10-17"
DATA = {  # 실습용 가상 데이터 (실제로는 회사 DB · API에 연결되는 자리)
    "A1001": {"owner": "cust_042", "item": "전기포트", "status": "배송 완료", "date": "2026-10-05"},
    "A1002": {"owner": "cust_042", "item": "유리 머그컵 세트", "status": "배송 완료", "date": "2026-10-14"},
    "A1003": {"owner": "cust_042", "item": "무선청소기", "status": "배송 중", "date": None},
}
REQUESTS = []  # 요청 접수함
# ===========================================================================

mcp = FastMCP(SERVER_NAME)


# [바꿀 자리] 조회 도구 — 원칙 ①: 경과일 계산은 코드가 함
@mcp.tool
def get_item(item_id: str) -> dict:
    """주문번호(예: A1001)로 상품, 상태, 배송 완료일, 배송 후 지난 일수(days_passed)를 조회한다."""
    item = DATA.get(item_id.strip().upper())
    if item is None:
        return {"error": f"{item_id}를 찾을 수 없음"}
    days = (date.fromisoformat(TODAY) - date.fromisoformat(item["date"])).days if item["date"] else None
    return {"id": item_id.upper(), **item, "today": TODAY, "days_passed": days}


# [바꿀 자리] 목록 도구
@mcp.tool
def list_items(owner: str) -> list[dict]:
    """고객 ID(예: cust_042)로 주문 목록(주문번호, 상품, 상태)을 조회한다."""
    return [{"id": k, "item": v["item"], "status": v["status"]} for k, v in DATA.items() if v["owner"] == owner]


# [바꿀 자리] 요청 도구 — 원칙 ②: 접수까지만
@mcp.tool
def submit_request(item_id: str, reason: str) -> dict:
    """환불 '요청'을 접수한다. 확정하지 않으며 담당자 승인 후 확정된다."""
    if item_id.upper() not in DATA:
        return {"error": f"{item_id}를 찾을 수 없음"}
    ticket = f"REQ-{len(REQUESTS) + 1:04d}"
    REQUESTS.append({"ticket": ticket, "id": item_id.upper(), "reason": reason})
    return {"ticket": ticket, "status": "승인 대기"}


if __name__ == "__main__":
    mcp.run(show_banner=False)
