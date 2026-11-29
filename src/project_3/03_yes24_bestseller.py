"""
03. Tool — 외부 API 보강 (YES24 베스트셀러)

⚠️ 본선(이메일 도우미 01→02→04→…→09)과 별도입니다.
   외부 API · .env · 우아한 실패 실습용 보강 파일입니다.

실행 전
1. Ollama + llama3.1
2. https://developers.yes24.com/ API Key
3. agent_basics/.env → YES24_API_KEY=발급키

학습 순서
A : 에이전트 + YES24 도구
B : messages 로그 (선택)
"""

import os
from typing import Any, Dict, List, Union

import requests
from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.tools import tool
from langchain_ollama import ChatOllama

load_dotenv()

MODEL = "llama3.1"

model = ChatOllama(model=MODEL, temperature=0.0, num_ctx=2048)


def require_env(name: str) -> str:
    value = os.getenv(name)
    if not value:
        raise ValueError(
            f"{name} 이 없습니다. agent_basics/.env 에 "
            f"{name}=발급키 형태로 넣어 주세요."
        )
    return value


def _pick(item: Dict[str, Any], *keys: str) -> Any:
    for key in keys:
        if key in item and item[key] not in (None, ""):
            return item[key]
    return None


def _slim_books(items: List[Dict[str, Any]], limit: int = 10) -> List[Dict[str, Any]]:
    slim: List[Dict[str, Any]] = []
    for i, item in enumerate(items[:limit], start=1):
        slim.append(
            {
                "rank": _pick(item, "rank", "Rank", "bestRank", "ranking") or i,
                "title": _pick(
                    item, "title", "goodsNm", "goodsName", "productName", "bookNm"
                ),
                "author": _pick(item, "author", "authorName", "writer", "authors"),
                "publisher": _pick(item, "publisher", "pubNm", "company"),
            }
        )
    return slim


def _extract_items(payload: Any) -> List[Dict[str, Any]]:
    if isinstance(payload, list):
        return [x for x in payload if isinstance(x, dict)]
    if not isinstance(payload, dict):
        return []
    for key in ("items", "itemList", "list", "goodsList", "bestsellerList"):
        value = payload.get(key)
        if isinstance(value, list):
            return [x for x in value if isinstance(x, dict)]
    data = payload.get("data")
    if isinstance(data, list):
        return [x for x in data if isinstance(x, dict)]
    if isinstance(data, dict):
        for key in ("items", "itemList", "list", "goodsList", "bestsellerList"):
            value = data.get(key)
            if isinstance(value, list):
                return [x for x in value if isinstance(x, dict)]
    return []


@tool
def fetch_yes24_bestseller_top10() -> Union[List[Dict[str, Any]], str]:
    """
    현재 시점의 YES24 베스트셀러 Top 10 도서 목록을 조회하여 반환한다.
    반환값은 도서 목록 리스트이거나, 실패 시 에러 메시지(문자열)이다.
    """
    try:
        api_key = require_env("YES24_API_KEY")
        resp = requests.get(
            "https://apis.yes24.com/v1/category/bestseller",
            headers={"X-Api-Key": api_key},
            params={"page": 1, "pageSize": 10},
            timeout=10,
        )
        resp.raise_for_status()
        items = _extract_items(resp.json())
        if not items:
            return "API는 응답했으나 베스트셀러 목록을 찾지 못했습니다."
        return _slim_books(items, limit=10)
    except Exception as e:
        return (
            "API 호출 중 오류가 발생하여 베스트셀러 정보를 가져오지 못했습니다. "
            f"원인: {str(e)}"
        )


agent = create_agent(model, tools=[fetch_yes24_bestseller_top10])


# ---------------------------------------------------------------------------
# A. YES24 도구 호출
# ---------------------------------------------------------------------------
print("=== A. YES24 베스트셀러 (보강) ===")
response = agent.invoke(
    {
        "messages": [
            {
                "role": "user",
                "content": "지금 YES24 베스트셀러 1위부터 3위까지 알려줘.",
            }
        ]
    }
)
print(response["messages"][-1].content)


# ---------------------------------------------------------------------------
# B. 실행 로그 (선택)
# ---------------------------------------------------------------------------
# print("\n=== B. messages 전체 ===")
# print(response)
