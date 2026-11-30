"""부가요소 B — 싱글 에이전트 기준선 (9장 p.271 비교 실험).

공정한 비교를 위해 멀티(project.py)와 같은 것을 준다:
  같은 모델(config.MODEL), 같은 문서 검색 도구(search_guideline), 같은 MCP 서버의 도구 6개 전부,
  같은 작성 규칙(WRITER_RULES)·이관 조건(HANDOFF_RULE)·응대 지침(STYLES)을 하나의 시스템 프롬프트에 넣음.
다른 점은 역할 분리 방식뿐: 그래프·검사 갈래·verify·응대 선택 코드 없이 create_agent 하나가 모두 판단한다.

실행: .venv\\Scripts\\python.exe single_agent.py --case T03   (로그: results/<실행ID>.jsonl, mode=single)
"""
import argparse
import asyncio
from datetime import datetime, timezone
from time import perf_counter
from uuid import uuid4

from dotenv import load_dotenv
from langchain.agents import create_agent
from langchain.mcp import MCPAdapter
from langchain_google_genai import ChatGoogleGenerativeAI

import config
from project import Log
from rag_tools import search_guideline

SYSTEM_PROMPT = f"""당신은 {config.SERVICE} 에이전트입니다. XR 개발자의 질문에 혼자서 답합니다.
- 출시 기준 근거는 search_guideline으로 안내서 조항을 찾아 조항 번호와 함께 씁니다.
- 빌드 검사는 MCP 도구(check_performance, check_visual_safety, check_comfort)로 하고, 판정은 도구 결과를 그대로 씁니다.
- 빌드 정보·제출 횟수·마감일은 get_build, get_submission_info로 확인합니다.
- 다음에 해당하면 자동 안내를 하지 말고 {config.HANDOFF_TO}에게 넘긴다고 답합니다: {config.HANDOFF_RULE}.
  검사 결과에 CRITICAL이 있어도 담당자에게 넘깁니다.
- 빌드 ID나 플랫폼이 없으면 지어내지 말고 물어봅니다.
- 개발자의 감정을 표현에서 추정하고, 실제 마감·제출 이력을 확인해 아래 응대 지침 중 알맞은 것을 골라 설명 방식만 조정합니다.
{chr(10).join(f'  · {k}: {v}' for k, v in config.STYLES.items())}
- 작성 규칙:
{chr(10).join('  · ' + r for r in config.WRITER_RULES)}
"""


async def run(message, case="custom"):
    run_id = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S") + "_" + uuid4().hex[:6]
    output = config.ROOT / "results"
    output.mkdir(exist_ok=True)
    log = Log(output / f"{run_id}.jsonl")
    log.emit("start", mode="single", run_id=run_id, case=case, model=config.MODEL, message=message)
    start = perf_counter()
    load_dotenv(config.ROOT / ".env")
    model = ChatGoogleGenerativeAI(model=config.MODEL, temperature=0.0)
    async with MCPAdapter(config.ROOT / "mcp_server.py") as adapter:
        tools = await adapter.list_tools()
        log.emit("mcp_connected", tools=sorted(t.name for t in tools))
        agent = create_agent(model, tools=[search_guideline, *tools], system_prompt=SYSTEM_PROMPT)
        result = await agent.ainvoke({"messages": [{"role": "user", "content": message}]},
                                     config={"callbacks": [log], "recursion_limit": config.GRAPH_LIMIT})
        reply = result["messages"][-1].text
    log.emit("finish", status="single", path=["single_agent"], **log.counts(), reply=reply,
             seconds=round(perf_counter() - start, 3))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--case", choices=list(config.CASES), default="T03")
    parser.add_argument("--message")
    args = parser.parse_args()
    asyncio.run(run(args.message or config.CASES[args.case], args.case))
