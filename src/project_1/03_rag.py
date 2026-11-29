# 운영체제 환경 변수(os.environ)를 읽기 위해 가져온다.
import os
# 키가 없을 때 프로그램을 끝내기 위해 가져온다.
import sys
# 파일 경로를 다루기 위해 Path를 가져온다.
from pathlib import Path

# .env 파일을 읽어 환경 변수로 넣어 주는 함수를 가져온다.
from dotenv import load_dotenv
# google-genai 패키지에서 Gemini를 호출하는 모듈을 가져온다.
from google import genai
# PDF 파일에서 텍스트를 꺼내기 위해 가져온다.
from pypdf import PdfReader

# 프로젝트 폴더의 .env를 읽어 GEMINI_API_KEY를 환경 변수에 넣는다.
load_dotenv()

# 답을 생성할 때 쓰는 Gemini 모델 이름.
MODEL_NAME = "gemini-3.5-flash"
# 글을 숫자 목록(벡터)으로 바꿀 때 쓰는 임베딩 모델 이름.
EMBED_MODEL = "gemini-embedding-001"
# 이 파일과 같은 폴더 안의 pdfs 폴더 경로를 만든다.
PDF_DIR = Path(__file__).parent / "pdfs"

# 학생이 여기에 텍스트를 직접 추가한다. PDF가 아닌 지식이다.
DOCS = [
    # 모델이 원래 모르는 사내 정보 예시.
    "AIDLab 사내 카페테리아는 평일 11:30부터 14:00까지 운영한다. 메뉴는 김치찌개와 제육볶음이다.",
    # "스터디는 언제 해?"를 치면 이 문서가 골라져야 한다.
    "AIDLab Python 스터디는 매주 화요일 오후 4시에 회의실 B에서 진행한다.",
    # 실습에서 쓰는 모델 이름을 문서에 적어 둔 예시.
    "이 프로젝트의 Gemini 실습 모델은 gemini-3.5-flash를 기본으로 쓴다.",
]


# 두 숫자 목록이 얼마나 비슷한지 계산한다. 1에 가까울수록 비슷하다.
def cosine_similarity(a, b):
    # 같은 위치의 숫자를 곱해서 모두 더한다. 내적이다.
    dot = sum(x * y for x, y in zip(a, b))
    # 각 벡터의 길이(노름)로 나눠서 -1~1 사이 값으로 만든다.
    return dot / ((sum(x * x for x in a) ** 0.5) * (sum(y * y for y in b) ** 0.5))


# 환경 변수에 GEMINI_API_KEY가 없으면 실행을 멈춘다.
if not os.environ.get("GEMINI_API_KEY"):
    # 학생에게 .env에 키를 넣으라고 알려 준다.
    print(".env 파일에 GEMINI_API_KEY를 넣어주세요.")
    # 종료 코드 1로 프로그램을 끝낸다.
    sys.exit(1)

# DOCS의 각 문자열을 {출처, 본문} 형태로 바꾼다. 출처는 "직접 추가"다.
docs = [{"source": "직접 추가", "text": text} for text in DOCS]
# pdfs 폴더에 있는 .pdf 파일을 하나씩 연다.
for path in PDF_DIR.glob("*.pdf"):
    # PDF의 페이지를 1쪽부터 센다.
    for i, page in enumerate(PdfReader(path).pages, start=1):
        # 페이지에서 글자를 꺼내고, 없으면 빈 문자열로 둔 뒤 공백을 제거한다.
        text = (page.extract_text() or "").strip()
        # 글자가 있는 페이지만 문서 목록에 넣는다.
        if text:
            # 출처에 파일 이름과 쪽 수를 적어, 나중에 어디서 찾았는지 보여 준다.
            docs.append({"source": f"{path.name} {i}쪽", "text": text})

# 환경 변수의 키로 Gemini 클라이언트를 만든다.
client = genai.Client()
# 모든 문서 본문을 임베딩 모델에 넣어 숫자 목록으로 바꾼다.
doc_embs = client.models.embed_content(
    # 문서용 임베딩 모델을 지정한다.
    model=EMBED_MODEL,
    # 각 문서의 text만 모아서 보낸다.
    contents=[d["text"] for d in docs],
    # 문서 검색용 임베딩임을 알려 준다. 질문용과 구분이 있다.
    config={"task_type": "RETRIEVAL_DOCUMENT"},
# embed_content 결과에서 임베딩 목록만 꺼낸다.
).embeddings

# 시작 안내를 출력한다. 종료 방법은 02와 같이 exit다.
print("문서에서 찾아 답합니다. 종료: exit\n")

# 사용자가 종료할 때까지 질문을 계속 받는다.
while True:
    # input에서 Ctrl+C 등이 나와도 프로그램이 에러로 죽지 않게 한다.
    try:
        # 터미널에서 한 줄을 받고, 앞뒤 공백을 제거한다.
        question = input("나: ").strip()
    # Ctrl+C나 입력 종료면 반복을 끝낸다.
    except (KeyboardInterrupt, EOFError):
        # while 루프를 빠져나간다.
        break
    # exit 또는 quit를 치면 검색을 끝낸다.
    if question.lower() in ("exit", "quit"):
        # while 루프를 빠져나간다.
        break
    # 빈 줄이면 검색하지 않고 다시 입력을 받는다.
    if not question:
        # 이번 반복만 건너뛰고 while 처음으로 돌아간다.
        continue

    # 방금 받은 질문도 숫자 목록(벡터)으로 바꾼다.
    q_vec = client.models.embed_content(
        # 질문에도 같은 임베딩 모델을 쓴다.
        model=EMBED_MODEL,
        # 이번에 입력한 질문 문자열을 보낸다.
        contents=question,
        # 질문 검색용 임베딩임을 알려 준다. 문서용과 구분이 있다.
        config={"task_type": "RETRIEVAL_QUERY"},
    # 결과 목록의 첫 번째 임베딩에서 숫자 배열만 꺼낸다.
    ).embeddings[0].values

    # 문서 임베딩과 원문을 짝지운 뒤, 질문과 가장 비슷한 짝을 고른다.
    best_pair = max(
        # 임베딩과 문서를 같은 순서로 짝짓는다.
        zip(doc_embs, docs),
        # 각 짝의 임베딩(x[0])과 질문 벡터의 유사도를 비교 기준으로 쓴다.
        key=lambda x: cosine_similarity(q_vec, x[0].values),
    )
    # 짝에서 문서 정보만 꺼낸다. [0]은 임베딩, [1]은 {source, text}다.
    best = best_pair[1]
    # 고른 문서가 DOCS인지 PDF 몇 쪽인지를 보여 준다. 실습의 핵심이다.
    print(f"(검색: {best['source']})")

    # 고른 문서만 넣고, 문서에 없으면 모른다고 하라고 지시하는 프롬프트를 만든다.
    prompt = f"아래 문서만 보고 답해. 없으면 모른다고 해.\n\n{best['text']}\n\n질문: {question}"
    # 1번과 같이 단발로 생성한다. 가까운 문서가 프롬프트에 들어가 있는 것만 다르다.
    response = client.models.generate_content(model=MODEL_NAME, contents=prompt)
    # 모델 답을 출력한다. 비어 있으면 "(응답 없음)"을 출력한다.
    print(f"Gemini: {response.text or '(응답 없음)'}\n")
