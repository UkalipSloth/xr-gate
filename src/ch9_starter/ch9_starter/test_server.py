"""실제 별도 MCP 서버에 연결. 모델·키·임베딩은 사용하지 않음."""
import asyncio
import json
from pathlib import Path
from langchain.mcp import MCPAdapter


def unpack(result):
    if isinstance(result, dict):
        return result
    if isinstance(result, str):
        return json.loads(result)
    for block in result:
        if isinstance(block, dict) and block.get("type") == "text":
            return json.loads(block["text"])
    raise ValueError(f"도구 결과 형식 확인 필요: {type(result).__name__}")


async def main():
    async with MCPAdapter(Path(__file__).parent / "mcp_server.py") as adapter:
        tools = {t.name: t for t in await adapter.list_tools()}
        assert set(tools) == {"get_order", "list_orders", "request_refund"}
        out = unpack(await tools["get_order"].ainvoke({"order_id": "A1002"}))
        assert out["days_since_delivery"] == 3
        assert "error" in unpack(await tools["get_order"].ainvoke({"order_id": "Z9999"}))
        # 목록 반환은 MCP 어댑터에 따라 텍스트 JSON 블록으로 포장될 수 있음.
        listed = await tools["list_orders"].ainvoke({"customer_id": "cust_042"})
        assert "A1002" in str(listed)
        empty = await tools["list_orders"].ainvoke({"customer_id": "없는고객"})
        assert "A1002" not in str(empty)
        for oid in ["A1001", "A1003"]:
            assert unpack(await tools["request_refund"].ainvoke({"order_id": oid, "reason": "가상 테스트"}))["accepted"] is False
        out = unpack(await tools["request_refund"].ainvoke({"order_id": "A1002", "reason": "가상 테스트"}))
        assert out["accepted"] is True and out["status"] == "승인 대기(가상)"
        assert unpack(await tools["request_refund"].ainvoke({"order_id": "A1002", "reason": " "}))["accepted"] is False
        print("PASS: 실제 MCP 도구 목록·조회·없는 ID·기한/배송 조건 거절·요청 접수·빈 사유 거절")

    # 날짜 경계·모순 데이터는 처리 함수를 직접 시험. 실제 MCP 전송 시험과 구분함.
    import mcp_server as server
    cases = [
        ("2026-10-10", "배송 완료", True),   # 정확히 7일
        ("2026-10-09", "배송 완료", False),  # 8일
        ("2026-10-18", "배송 완료", False),  # 미래 날짜
        ("2026-10-16", "배송 중", False),    # 날짜가 있어도 상태 미완료면 거절
    ]
    try:
        for delivered, status, expected in cases:
            server.ORDERS["TEST"] = {"customer_id": server.SESSION_CUSTOMER, "item": "가상", "status": status, "delivered_at": delivered}
            assert server.refund_rules("TEST", "시험")["accepted"] is expected
    finally:
        server.ORDERS.pop("TEST", None)
        server.REQUESTS.clear()
    print("PASS: 서버 규칙 단독 시험 4건(7일·8일·미래·상태 모순). 모델 시험 아님.")


if __name__ == "__main__":
    asyncio.run(main())
