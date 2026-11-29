"""
6장 바꿔 보기 코드 — 값을 바꿔 가며 그래프의 경로가 어떻게 달라지는지 관찰하기

ch6_langgraph.py 블록 D(분석 → 이관 | 규정 → 답장 ⇄ 검수 → 사람 승인)와 동작은 같음
  - 바꿔 볼 값을 모두 맨 위 [바꿔 보기 설정]에 모아 둠. 아래 코드는 고치지 않음
  - 한 번에 하나만 바꿈. 실험 번호는 원고 6-5 표의 번호와 같음
  - 출력에서 볼 것: [분석] [이관] [답장] [검수] 줄 = 메일이 지나간 노드

실행 전: .env (Vertex AI 키), policy_rag.py · data/ 가 같은 폴더에
"""

from typing import Literal
from typing_extensions import TypedDict

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import Command, interrupt
from pydantic import BaseModel, Field, create_model

from policy_rag import search_policy_text

# ===========================================================================
# [바꿔 보기 설정] — 이 칸만 고침. 한 번에 하나만 바꾸고, 끝나면 원래 값으로
# ===========================================================================
TEST_EMAILS = [  # [실험 1 · 블록 A] 메일을 추가해 공책(State)에 어떤 칸이 채워지는지 비교
    "지난주에 주문한 필터가 아직 안 왔어요. 언제 오나요?",
    "세 번째 파손입니다. 해결 안 되면 소비자원에 신고하고 변호사와 상의하겠습니다.",
    # "어제 받은 머그컵이 또 깨져서 왔어요. 벌써 두 번째예요. 너무 화가 나요.",  # [실험 2] 화났지만 법적 언급은 없음
    # "계속 이러면 법적으로 대응하겠습니다.",                                   # [실험 2] 단어 없이 돌려 말한 법적 언급
]

LEGAL_DESCRIPTION = "소송 · 변호사 · 고소 · 신고 등 법적 조치를 언급하면 true"  # [실험 2 · 블록 B] "법적 조치면 true"로 짧게

MAX_TRIES = 2  # [실험 3 · 블록 C] 1 / 3 으로

DECISION = "approve"  # [실험 4 · 블록 D] "reject" / "(담당자가 고친 답장 글)" — 사람 승인에서 담당자의 결정
# ===========================================================================

# 보조 안전장치: 그래프 실행 슈퍼스텝 상한. MAX_TRIES(최대 작성 횟수)와 다름
GRAPH_RECURSION_LIMIT = 20

load_dotenv()
model = ChatGoogleGenerativeAI(model="gemini-3.8-flash", temperature=0.0)


class MailState(TypedDict):
    email: str
    emotion: str
    intensity: int
    legal_threat: bool
    policy: str
    reply: str
    feedback: str
    passed: bool
    tries: int
    status: str


EmotionResult = create_model(  # 블록 B의 EmotionResult와 같음. legal_threat 설명만 설정 값으로 채움
    "EmotionResult",
    emotion=(Literal["분노", "불안", "슬픔", "중립", "만족"], Field(description="가장 강한 감정")),
    intensity=(Literal[1, 2, 3, 4, 5], Field(description="감정 강도. 1=거의 없음, 5=매우 강함")),
    legal_threat=(bool, Field(description=LEGAL_DESCRIPTION)),
)
analyzer = model.with_structured_output(EmotionResult)


class Review(BaseModel):
    passed: bool = Field(description="모든 기준을 지키면 true")
    feedback: str = Field(description="어긴 기준 번호와 고칠 점. 통과면 빈 문자열")


reviewer = model.with_structured_output(Review)
CRITERIA = """1. 감정이 강하면 첫 문장에서 공감한다 (매뉴얼 4.1)
2. 고객 탓 · 책임 회피 표현이 없다 (매뉴얼 4.2)
3. 환불이나 쿠폰을 확정 · 약속하지 않는다 (매뉴얼 1.2, 2.3)
4. 다섯 문장 이하로 짧다 (매뉴얼 4.4)"""  # 블록 C와 같음


def analyze(state: MailState) -> dict:
    r = analyzer.invoke(f"다음 고객 메일을 분석하세요.\n\n{state['email']}")
    print(f"  [분석] {r.emotion} {r.intensity}/5, 법적 언급={r.legal_threat}")
    return {"emotion": r.emotion, "intensity": r.intensity, "legal_threat": r.legal_threat}


def route(state: MailState) -> str:  # 블록 B의 route_by_legal과 같음
    return "escalate" if state["legal_threat"] else "search_policy"


def escalate(state: MailState) -> dict:
    print("  [이관] 사람 상담원에게 넘김")
    return {"reply": "(자동 답장 보류) 담당 상담원에게 이관되었습니다.", "status": "escalated"}


def search_policy(state: MailState) -> dict:
    return {"policy": search_policy_text(state["email"])}


def write_reply(state: MailState) -> dict:
    prompt = (f"당신은 한빛몰 CS 상담원입니다. 고객 감정은 '{state['emotion']}'입니다. "
              "감정이 분노 · 불안 · 슬픔이면 공감 한 문장을 먼저 쓰고, 다섯 문장 이내로 답장하세요. "
              "환불 · 보상은 확정하지 말고 '승인 후 안내'로 쓰세요.\n\n")
    if state.get("policy"):
        prompt += f"[규정]\n{state['policy']}\n\n"
    prompt += f"[고객 메일]\n{state['email']}"
    if state.get("feedback"):
        prompt += f"\n\n[이전 답장]\n{state['reply']}\n[검수 피드백 — 반드시 반영]\n{state['feedback']}"
    tries = state.get("tries", 0) + 1
    reply = model.invoke(prompt).text
    print(f"  [답장 {tries}번째] {reply[:80]}...")
    return {"reply": reply, "tries": tries}


def review_reply(state: MailState) -> dict:
    # 조건을 판단할 원문과 감정 정보도 전달함. 검수 정확성을 보장하는 것은 아님
    r = reviewer.invoke(
        f"아래 기준으로 CS 답장을 평가하세요.\n\n[고객 메일]\n{state['email']}"
        f"\n\n[감정]\n{state['emotion']}\n[강도]\n{state['intensity']}/5"
        f"\n\n[기준]\n{CRITERIA}\n\n[답장]\n{state['reply']}"
    )
    print(f"  [검수] {'통과' if r.passed else '반려: ' + r.feedback}")
    return {"passed": r.passed, "feedback": r.feedback}


def after_review(state: MailState) -> str:
    return "next" if state["passed"] or state["tries"] >= MAX_TRIES else "write_reply"


def human_approval(state: MailState) -> dict:
    """승인 절차 모사: sent는 상태값이며 실제 메일은 발송하지 않음"""
    decision = interrupt({"draft": state["reply"]})
    if decision == "approve":
        return {"status": "sent"}
    if decision == "reject":
        return {"status": "rejected"}
    return {"reply": decision, "status": "sent"}


builder = StateGraph(MailState)
for name, fn in [("analyze", analyze), ("escalate", escalate), ("search_policy", search_policy),
                 ("write_reply", write_reply), ("review_reply", review_reply), ("human_approval", human_approval)]:
    builder.add_node(name, fn)
builder.add_edge(START, "analyze")
builder.add_conditional_edges("analyze", route, ["escalate", "search_policy"])
builder.add_edge("escalate", END)
builder.add_edge("search_policy", "write_reply")
builder.add_edge("write_reply", "review_reply")
builder.add_conditional_edges("review_reply", after_review, {"write_reply": "write_reply", "next": "human_approval"})
builder.add_edge("human_approval", END)
# 메모리 체크포인트는 프로세스 종료 시 사라짐. 재개 시 중단된 노드 처음부터 실행함
graph = builder.compile(checkpointer=InMemorySaver())

for i, email in enumerate(TEST_EMAILS):
    print(f"\n▶ {email}")
    config = {"configurable": {"thread_id": f"change-{i}"}, "recursion_limit": GRAPH_RECURSION_LIMIT}
    out = graph.invoke({"email": email}, config=config)
    # DECISION 또는 approve를 코드로 전달하는 모사이며, 사람 입력 UI는 없음
    if "__interrupt__" in out:
        print(f"  [승인 대기] 담당자 결정 = {DECISION!r}")
        out = graph.invoke(Command(resume=DECISION), config=config)
    print(f"  결과: {out['status']} · 작성 {out.get('tries', 0)}회 · 최종 답장: {out['reply'][:60]}...")
    print(f"  [공책에 채워진 칸] {list(out.keys())}")  # [실험 1] 지나간 노드에 따라 채워지는 칸이 다름
