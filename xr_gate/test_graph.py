"""실제 LangGraph + 정해진 모의 응답 시험. API·RAG·모델 품질 검증이 아님."""
import asyncio
from types import SimpleNamespace
from langchain_core.runnables import RunnableLambda
from langgraph.types import Command
from project import build_graph, Log
import config


async def main():
    tests = 0
    for emotion, uncertain in [("중립", False), ("불안", False), ("분노", True)]:
        for decision in ["approve", "reject"]:
            captured = []
            analyzer = RunnableLambda(lambda _: SimpleNamespace(emotion=emotion, uncertain=uncertain, evidence="모의 단서", handoff=False))
            async def research(_):
                return "[모의 문서] 7일, [모의 서버] 배송 후 3일"
            async def writer(prompt):
                captured.append(prompt)
                return "모의 답변. 실제 모델 결과 아님."
            log = Log()
            graph = build_graph(analyzer, research, writer, log)
            cfg = {"configurable": {"thread_id": f"{emotion}-{decision}"}, "recursion_limit": 20}
            out = await graph.ainvoke({"message": "모의 요청"}, cfg)
            assert "__interrupt__" in out
            expected_style = config.UNCERTAIN_STYLE if uncertain else config.STYLE_RULES[emotion]
            assert out["style"] == expected_style
            assert out["emotion"] == emotion and out["uncertain"] is uncertain
            assert out["style"] in captured[0] and out["facts"] in captured[0]
            end = await graph.ainvoke(Command(resume=decision), cfg)
            assert end["status"] == ("approved_mock" if decision == "approve" else "rejected_mock")
            tests += 1
    analyzer = RunnableLambda(lambda _: SimpleNamespace(emotion="중립", uncertain=False, evidence="", handoff=True))
    async def forbidden(_):
        raise AssertionError("이관 경로에서 조사·작성은 실행되면 안 됨")
    graph = build_graph(analyzer, forbidden, forbidden, Log())
    out = await graph.ainvoke({"message": "모의 이관"}, {"configurable": {"thread_id": "handoff"}, "recursion_limit": 20})
    assert out["status"] == "handoff"
    print(f"PASS {tests+1}건: 실제 그래프의 상태 전달·승인·거절·이관. 실제 API 검증 아님.")


if __name__ == "__main__":
    asyncio.run(main())
