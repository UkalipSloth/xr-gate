"""학생 수정 ④: 8장 주문 서버의 데이터·함수·설명을 내 주제로 바꾸기.
직접 실행하지 않음. project.py 또는 test_server.py가 실제 MCP 연결로 띄움.
조사 담당에는 조회 도구만 제공하며 요청 도구는 안전 검사 연습·직접 테스트용임.
"""
from datetime import date
from fastmcp import FastMCP

mcp = FastMCP("hanbit-project")
TODAY = "2026-10-17"  # 재현을 위한 가상 고정일
REFUND_DAYS = 7  # 매뉴얼 1.1과 일치. 문서를 바꾸면 이 값도 함께 점검
ORDERS = {
    "A1001": {"customer_id": "cust_042", "item": "전기포트", "status": "배송 완료", "delivered_at": "2026-10-05"},
    "A1002": {"customer_id": "cust_042", "item": "유리 머그컵 세트", "status": "배송 완료", "delivered_at": "2026-10-14"},
    "A1003": {"customer_id": "cust_042", "item": "무선청소기", "status": "배송 중", "delivered_at": None},
}
REQUESTS = []  # 프로세스 종료 시 소멸. 결제·재고·실제 환불 처리 없음
SESSION_CUSTOMER = "cust_042"  # 서버가 정한 가상 로그인 사용자. 모델의 인자로 바꾸지 않음


def lookup(order_id):
    key = order_id.strip().upper()
    order = ORDERS.get(key)
    if order is None:
        return {"error": "없는 주문번호", "order_id": key}
    if order["customer_id"] != SESSION_CUSTOMER:
        return {"error": "조회할 수 없는 주문", "order_id": key}
    days = (date.fromisoformat(TODAY) - date.fromisoformat(order["delivered_at"])).days if order["delivered_at"] else None
    return {"order_id": key, **order, "today": TODAY, "days_since_delivery": days}


@mcp.tool
def get_order(order_id: str) -> dict:
    """주문번호로 상품·배송 상태·배송 후 일수를 조회한다. 날짜 계산은 서버가 한다."""
    return lookup(order_id)


@mcp.tool
def list_orders(customer_id: str) -> list[dict]:
    """고객 ID로 주문번호·상품·배송 상태 목록을 조회한다."""
    if customer_id != SESSION_CUSTOMER:
        return []
    return [{"order_id": k, "item": v["item"], "status": v["status"]}
            for k, v in ORDERS.items() if v["customer_id"] == customer_id]


def refund_rules(order_id: str, reason: str) -> dict:
    """서버의 요청 처리 함수. 모델 없이도 조건을 시험할 수 있게 분리함."""
    order = lookup(order_id)
    if "error" in order:
        return {"accepted": False, **order}
    days = order["days_since_delivery"]
    if order["status"] != "배송 완료" or days is None or not 0 <= days <= REFUND_DAYS:
        return {"accepted": False, "note": "배송 완료 후 7일 이내 조건을 충족하지 않음"}
    if not reason.strip():
        return {"accepted": False, "note": "요청 사유 필요"}
    ticket = f"RF-{len(REQUESTS)+1:04d}"
    REQUESTS.append({"ticket": ticket, "order_id": order["order_id"], "reason": reason})
    return {"accepted": True, "ticket": ticket, "status": "승인 대기(가상)"}


@mcp.tool
def request_refund(order_id: str, reason: str) -> dict:
    """가상 환불 요청을 승인 대기로 접수한다. 배송 완료·7일 이내 조건을 서버가 확인하며 실제 환불은 하지 않는다."""
    return refund_rules(order_id, reason)


if __name__ == "__main__":
    mcp.run(show_banner=False)
