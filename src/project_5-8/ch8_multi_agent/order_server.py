"""
7장. MCP 서버 — 한빛몰 주문 · 배송 조회 시스템 (가상)

이 파일은 '서버'임. 직접 실행하지 않고, ch8_multi_agent.py(클라이언트)가 필요할 때 자동으로 띄움 (stdio 방식)
  - 도구(Tool)    get_order       주문번호로 상품 · 배송 상태 · 배송 완료일 조회
                  list_orders     고객 ID로 최근 주문 목록 조회
                  request_refund  환불 '요청' 접수 (확정 아님 — 매뉴얼 1.2: 팀장 승인 후 확정)
  - 리소스(Resource) policy://contact   CS 운영 시간 · 연락처 안내문

5장 RAG와의 차이
  RAG  = 회사 '문서'(매뉴얼)에서 뜻이 비슷한 조각을 찾음        → "규정이 어떻게 되나?"
  MCP  = 회사 '시스템'(주문 DB)에 정확한 값을 물어봄             → "이 주문은 지금 어떤 상태인가?"

실행 전: pip install "langchain[mcp]"   (fastmcp 포함)
"""

from datetime import date  # 경과일 계산

from fastmcp import FastMCP  # MCP 서버를 쉽게 만드는 라이브러리

mcp = FastMCP("hanbit-orders")  # 서버 이름 — 클라이언트가 이 이름으로 서버를 구분함

# 실습용 가상 주문 DB (실제로는 회사 DB · API에 연결되는 자리)
TODAY = "2026-10-17"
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
REFUND_REQUESTS = []  # 환불 요청 접수함 (서버가 켜져 있는 동안만 유지)


@mcp.tool  # 이 함수가 MCP 도구가 됨. 함수 이름 = 도구 이름, docstring = 도구 설명 (5-4 @tool과 같음)
def get_order(order_id: str) -> dict:
    """주문번호(예: A1001)로 주문 상품, 가격, 배송 상태, 배송 완료일, 배송 후 지난 일수(days_since_delivery)를 조회한다."""
    order = ORDERS.get(order_id.strip().upper())
    if order is None:
        return {"error": f"주문번호 {order_id}를 찾을 수 없음"}
    days = None
    if order["delivered_at"]:  # 날짜 계산은 모델에게 맡기지 않고 서버(코드)가 함 — 소형 모델은 날짜 뺄셈을 자주 틀림
        days = (date.fromisoformat(TODAY) - date.fromisoformat(order["delivered_at"])).days
    return {"order_id": order_id.upper(), **order, "today": TODAY, "days_since_delivery": days}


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
    return {"ticket": ticket, "status": "승인 대기", "note": "CS팀장 승인 후 확정됨"}


@mcp.resource("policy://contact")  # 리소스: 모델이 '실행'하는 것이 아니라 '읽는' 데이터
def contact_info() -> str:
    """CS 운영 시간과 연락처"""
    return "한빛몰 고객센터: 평일 09:00~18:00, 1588-0000 (실습용 가상 번호)"


if __name__ == "__main__":
    mcp.run(show_banner=False)  # 기본은 stdio — 클라이언트가 이 파일을 하위 프로세스로 띄워 표준 입출력으로 대화함
