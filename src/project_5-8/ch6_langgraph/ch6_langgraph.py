"""
6장. LangGraph 기반 AI 에이전트 — 작업 흐름을 코드로 정하기

서비스: CS 이메일 도우미 (한빛몰)
  5장까지  create_agent 하나가 순서를 알아서 정함 → "법적 언급이면 이관" 같은 규칙을 놓칠 수 있음
  6장      순서 · 분기 · 반복 · 사람 승인을 그래프로 직접 그림 (판단은 모델, 결정은 코드)

블록 (위에서부터 차례로 쌓아 감 — 같은 노드 함수를 다시 쓰며 그래프만 키움)
  A  순서        감정 읽기 → 답장                               6-1
  B  분기        법적 언급 여부에 따라 이관 / 답장              6-2
  C  반복        답장 ⇄ 검수, 반려되면 다시 씀 (최대 MAX_TRIES)   6-3
  D  사람 승인    보내기 전에 멈추고 담당자 답을 기다림             6-4

실행 방법: 맨 위 STEP을 실행할 블록 글자로 바꾸고 실행 (그 블록까지 실행하고 멈춤)
실행 전: .env (Vertex AI 키), policy_rag.py · data/ 가 같은 폴더에
"""

from typing import Literal
from typing_extensions import TypedDict

from dotenv import load_dotenv
from langchain_google_genai import ChatGoogleGenerativeAI
from langgraph.checkpoint.memory import InMemorySaver  # D: 멈춘 지점 저장 (4장 단기 기억과 같은 것)
from langgraph.graph import END, START, StateGraph  # 그래프 만들기
from langgraph.types import Command, interrupt  # D: 멈추기 · 이어 가기
from pydantic import BaseModel, Field  # B · C: 구조화 출력 양식

from policy_rag import search_policy_text  # 5장 규정 검색 (그대로 가져옴)

STEP = "D"  # 여기까지 실행: "A" ~ "D"

# 보조 안전장치: 그래프 실행 슈퍼스텝 상한. MAX_TRIES(최대 작성 횟수)와 다름
GRAPH_RECURSION_LIMIT = 20

load_dotenv()
model = ChatGoogleGenerativeAI(model="gemini-3.8-flash", temperature=0.0)
MAX_TRIES = 2  # C: 최대 작성 횟수. 검수 통과 여부와 별개로 반복을 종료하는 상한


def stop_after(block):
    if block == STEP:
        raise SystemExit(f"\n--- STEP '{STEP}'까지 실행함 ---")


# ---------------------------------------------------------------------------
# State — 노드들이 함께 보는 공책. 블록이 진행될수록 쓰는 칸이 늘어남
# ---------------------------------------------------------------------------
class MailState(TypedDict):
    email: str  # 입력: 고객 메일
    emotion: str  # A~
    intensity: int  # B~
    legal_threat: bool  # B~ 법적 조치 언급 여부
    policy: str  # B~ 찾은 규정
    reply: str  # A~ 답장
    feedback: str  # C~ 검수 피드백
    passed: bool  # C~ 검수 통과 여부
    tries: int  # C~ 답장을 쓴 횟수
    status: str  # D~ sent / rejected / escalated


# ===========================================================================
# A. 순서 — State · Node · Edge (6-1)
# ===========================================================================
EMOTIONS = ["분노", "불안", "슬픔", "중립", "만족"]


def detect_emotion(state: MailState) -> dict:
    """노드 = State를 받아 '바꾼 칸만' dict로 돌려주는 함수"""
    answer = model.invoke(f"다음 메일의 감정을 {', '.join(EMOTIONS)} 중 하나로만 답하세요.\n\n{state['email']}").text
    emotion = next((e for e in EMOTIONS if e in answer), "중립")  # 답에서 감정 단어를 찾음
    print(f"  [감정] {emotion}")
    return {"emotion": emotion}


def write_reply(state: MailState) -> dict:
    """A~D 모두 이 노드를 씀. 규정 · 피드백 칸이 채워져 있으면 함께 반영함"""
    prompt = (f"당신은 한빛몰 CS 상담원입니다. 고객 감정은 '{state['emotion']}'입니다. "
              "감정이 분노 · 불안 · 슬픔이면 공감 한 문장을 먼저 쓰고, 다섯 문장 이내로 답장하세요. "
              "환불 · 보상은 확정하지 말고 '승인 후 안내'로 쓰세요.\n\n")
    if state.get("policy"):  # B부터: 규정 근거
        prompt += f"[규정]\n{state['policy']}\n\n"
    prompt += f"[고객 메일]\n{state['email']}"
    if state.get("feedback"):  # C부터: 검수에서 돌아온 경우
        prompt += f"\n\n[이전 답장]\n{state['reply']}\n[검수 피드백 — 반드시 반영]\n{state['feedback']}"
    tries = state.get("tries", 0) + 1
    reply = model.invoke(prompt).text
    print(f"  [답장 {tries}번째] {reply[:80]}...")
    return {"reply": reply, "tries": tries}


print("=== A. 순서: 감정 읽기 → 답장 ===")
builder = StateGraph(MailState)  # 공책 양식을 알려 줌
builder.add_node("detect_emotion", detect_emotion)  # 작업자 배치
builder.add_node("write_reply", write_reply)
builder.add_edge(START, "detect_emotion")  # 화살표
builder.add_edge("detect_emotion", "write_reply")
builder.add_edge("write_reply", END)
graph_a = builder.compile()

out = graph_a.invoke({"email": "어제 받은 제품이 또 깨져서 왔어요. 벌써 두 번째예요. 너무 화가 나네요."}, config={"recursion_limit": GRAPH_RECURSION_LIMIT})
print("공책에 채워진 칸:", list(out.keys()))  # email · emotion · reply · tries
stop_after("A")


# ===========================================================================
# B. 분기 — 구조화 출력 + 조건부 엣지 (6-2)
# ===========================================================================
class EmotionResult(BaseModel):  # 모델 답을 이 양식의 객체로 받음 → 코드가 바로 판단에 씀
    emotion: Literal["분노", "불안", "슬픔", "중립", "만족"] = Field(description="가장 강한 감정")
    intensity: Literal[1, 2, 3, 4, 5] = Field(description="감정 강도. 1=거의 없음, 5=매우 강함")
    legal_threat: bool = Field(description="소송 · 변호사 · 고소 · 신고 등 법적 조치를 언급하면 true")


analyzer = model.with_structured_output(EmotionResult)


def analyze(state: MailState) -> dict:
    r = analyzer.invoke(f"다음 고객 메일을 분석하세요.\n\n{state['email']}")
    print(f"  [분석] {r.emotion} {r.intensity}/5, 법적 언급={r.legal_threat}")
    return {"emotion": r.emotion, "intensity": r.intensity, "legal_threat": r.legal_threat}


def search_policy(state: MailState) -> dict:
    return {"policy": search_policy_text(state["email"])}  # 5장 RAG


def escalate(state: MailState) -> dict:
    print("  [이관] 사람 상담원에게 넘김")
    return {"reply": "(자동 답장 보류) 담당 상담원에게 이관되었습니다.", "status": "escalated"}


def route_by_legal(state: MailState) -> str:
    """갈림길 — 판단(legal_threat)은 모델이 했고, 어디로 갈지는 코드가 정함"""
    return "escalate" if state["legal_threat"] else "search_policy"


def build_base():
    """B · C · D가 함께 쓰는 앞부분: 분석 → (이관 | 규정 검색 → 답장)"""
    b = StateGraph(MailState)
    for name, fn in [("analyze", analyze), ("escalate", escalate),
                     ("search_policy", search_policy), ("write_reply", write_reply)]:
        b.add_node(name, fn)
    b.add_edge(START, "analyze")
    b.add_conditional_edges("analyze", route_by_legal, ["escalate", "search_policy"])  # 조건부 엣지
    b.add_edge("search_policy", "write_reply")
    b.add_edge("escalate", END)
    return b


print("\n=== B. 분기: 법적 언급 여부에 따라 ===")
builder = build_base()
builder.add_edge("write_reply", END)
graph_b = builder.compile()

for email in ["월요일에 결제했는데 언제 출고되나요?",
              "세 번째 파손입니다. 해결 안 되면 소비자원에 신고하고 변호사와 상의하겠습니다."]:
    print(f"\n▶ {email}")
    graph_b.invoke({"email": email}, config={"recursion_limit": GRAPH_RECURSION_LIMIT})
# print(graph_b.get_graph().draw_mermaid())  # (선택) mermaid.live 에 붙이면 그래프 그림
stop_after("B")


# ===========================================================================
# C. 반복 — 검수에서 반려되면 다시 씀 (6-3)
# ===========================================================================
CRITERIA = """1. 감정이 강하면 첫 문장에서 공감한다 (매뉴얼 4.1)
2. 고객 탓 · 책임 회피 표현이 없다 (매뉴얼 4.2)
3. 환불이나 쿠폰을 확정 · 약속하지 않는다 (매뉴얼 1.2, 2.3)
4. 다섯 문장 이하로 짧다 (매뉴얼 4.4)"""


class Review(BaseModel):
    passed: bool = Field(description="모든 기준을 지키면 true")
    feedback: str = Field(description="어긴 기준 번호와 고칠 점. 통과면 빈 문자열")


reviewer = model.with_structured_output(Review)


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
    if state["passed"] or state["tries"] >= MAX_TRIES:  # 통과했거나 최대 횟수 → 다음으로
        return "next"
    return "write_reply"  # 앞 노드로 돌아가는 화살표 = 반복


print("\n=== C. 반복: 답장 ⇄ 검수 ===")
builder = build_base()
builder.add_node("review_reply", review_reply)
builder.add_edge("write_reply", "review_reply")
builder.add_conditional_edges("review_reply", after_review, {"write_reply": "write_reply", "next": END})
graph_c = builder.compile()

out = graph_c.invoke({"email": "어제 받은 머그컵이 또 깨져서 왔어요. 벌써 두 번째예요. 너무 속상해요."}, config={"recursion_limit": GRAPH_RECURSION_LIMIT})
if out.get("status") == "escalated":  # 모델이 법적 언급으로 잘못 판단하면 이관 경로로 감
    print("결과: 이관됨 (분석 결과를 확인할 것)")
else:
    print(f"결과: {'통과' if out['passed'] else '최대 횟수 도달'}, 작성 {out['tries']}회")
stop_after("C")


# ===========================================================================
# D. 사람 승인 — interrupt (6-4)
# ===========================================================================
def human_approval(state: MailState) -> dict:
    """승인 절차 모사: sent는 상태값이며 실제 메일은 발송하지 않음"""
    decision = interrupt({"draft": state["reply"]})  # ⏸ 여기서 멈춤. 이어 갈 때 담당자 답이 decision에 들어옴
    if decision == "approve":
        return {"status": "sent"}
    if decision == "reject":
        return {"status": "rejected"}
    return {"reply": decision, "status": "sent"}  # 그 밖의 글자 = 담당자가 고친 답장


print("\n=== D. 사람 승인 ===")
builder = build_base()
builder.add_node("review_reply", review_reply)
builder.add_node("human_approval", human_approval)
builder.add_edge("write_reply", "review_reply")
builder.add_conditional_edges("review_reply", after_review, {"write_reply": "write_reply", "next": "human_approval"})
builder.add_edge("human_approval", END)
# 메모리 체크포인트는 프로세스 종료 시 사라짐. 재개 시 중단된 노드 처음부터 실행함
graph_d = builder.compile(checkpointer=InMemorySaver())  # interrupt는 checkpointer가 있어야 이어 갈 수 있음

config = {"configurable": {"thread_id": "mail-001"}, "recursion_limit": GRAPH_RECURSION_LIMIT}  # 멈춘 지점을 찾아갈 이름표
first = graph_d.invoke({"email": "지난주에 주문한 필터가 아직 안 왔어요. 언제 오나요?"}, config=config)
print("멈춘 위치:", graph_d.get_state(config).next)  # ('human_approval',)
print("담당자에게 보이는 초안:", first["__interrupt__"][0].value["draft"][:80], "...")

# 실습에서는 사람 입력 대신 approve를 코드로 자동 전달함
final = graph_d.invoke(Command(resume="approve"), config=config)  # 같은 thread_id로 이어서
print("최종 상태:", final["status"])
stop_after("D")
