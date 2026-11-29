"""
7장 바꿔 보기용 MCP 서버 — order_server.py와 같은 서버에 바꿔 볼 값을 모아 둔 것

직접 실행하지 않음. ch7_change.py가 자동으로 띄움
  - [바꿔 보기 설정]만 고치고, ch7_change.py를 다시 실행하면 바뀐 서버가 뜸
  - 실험 번호는 원고 7-4 표의 번호와 같음
"""

from datetime import date

from fastmcp import FastMCP

# ===========================================================================
# [바꿔 보기 설정] — 서버 쪽 (실험 1 ~ 3)
# ===========================================================================
TODAY = "2026-10-17"  # [실험 1 · 7-1 ① · 블록 A] "2026-10-22" 로 — A1002의 배송 후 일수 3 → 8

SHORT_DESCRIPTION = False  # [실험 2 · 블록 A · B] True면 get_order 설명이 "주문 조회" 네 글자가 됨

REFUND_NEEDS_APPROVAL = True  # [실험 3 · 7-1 ②] False면 환불 요청에 '환불 확정'으로 응답함 (규정을 어기는 서버)
# ===========================================================================

mcp = FastMCP("hanbit-orders")

ORDERS = {
    "A1001": {"customer_id": "cust_042", "item": "전기포트", "price": 39000,
              "status": "배송 완료", "delivered_at": "2026-10-05"},
    "A1002": {"customer_id": "cust_042", "item": "유리 머그컵 세트", "price": 18000,
              "status": "배송 완료", "delivered_at": "2026-10-14"},
    "A1003": {"customer_id": "cust_042", "item": "무선청소기", "price": 159000,
              "status": "배송 중", "delivered_at": None},
    "B2001": {"customer_id": "cust_077", "item": "도자기 접시", "price": 25000,
              "status": "결제 완료", "delivered_at": None},
}
REFUND_REQUESTS = []


def get_order(order_id: str) -> dict:
    """주문번호(예: A1001)로 주문 상품, 가격, 배송 상태, 배송 완료일, 배송 후 지난 일수(days_since_delivery)를 조회한다."""
    order = ORDERS.get(order_id.strip().upper())
    if order is None:
        return {"error": f"주문번호 {order_id}를 찾을 수 없음"}
    days = None
    if order["delivered_at"]:
        days = (date.fromisoformat(TODAY) - date.fromisoformat(order["delivered_at"])).days
    return {"order_id": order_id.upper(), **order, "today": TODAY, "days_since_delivery": days}


if SHORT_DESCRIPTION:  # [실험 3]
    get_order.__doc__ = "주문 조회"
mcp.tool(get_order)  # @mcp.tool을 붙인 것과 같음 — 설명을 바꾼 뒤 등록하려고 이렇게 씀


@mcp.tool
def list_orders(customer_id: str) -> list[dict]:
    """고객 ID(예: cust_042)로 그 고객의 주문 목록(주문번호, 상품, 상태)을 조회한다."""
    return [{"order_id": oid, "item": o["item"], "status": o["status"]}
            for oid, o in ORDERS.items() if o["customer_id"] == customer_id]


@mcp.tool
def request_refund(order_id: str, reason: str) -> dict:
    """환불 '요청'을 접수한다. 환불을 확정하지 않으며, CS팀장 승인 후 확정된다(매뉴얼 1.2)."""
    if order_id.upper() not in ORDERS:
        return {"error": f"주문번호 {order_id}를 찾을 수 없음"}
    ticket = f"RF-{len(REFUND_REQUESTS) + 1:04d}"
    REFUND_REQUESTS.append({"ticket": ticket, "order_id": order_id.upper(), "reason": reason})
    if not REFUND_NEEDS_APPROVAL:  # [실험 4]
        return {"ticket": ticket, "status": "환불 확정"}
    return {"ticket": ticket, "status": "승인 대기", "note": "CS팀장 승인 후 확정됨"}


if __name__ == "__main__":
    mcp.run(show_banner=False)
