-"""
04. LangSmith 추적(Tracing) 실습

실행 전
1. https://smith.langchain.com 계정 + API Key 발급
2. 아래 환경변수를 설정한 뒤 .env 파일에 저장
   - 키를 코드에 직접 넣지 마세요.

.env파일 작성 내용 예시:
  LANGSMITH_TRACING=true
  LANGSMITH_API_KEY="발급받은_실제_API_키를 여기에 입력
  LANGSMITH_PROJECT=My_First_Agent

"""

import os
from dotenv import load_dotenv

# 1. 최상단에서 .env 파일의 환경변수를 시스템으로 불러옴
# 이 코드가 실행된 이후부터는 os.environ에 .env의 값들이 자동 할당됨
load_dotenv()

# 2. 랭체인 모듈 및 로컬 모델 초기화 (환경변수가 주입된 상태에서 로드되어야 함)
from langchain_ollama import ChatOllama

# 로컬 리소스에 최적화된 llama3.1 모델 초기화
model = ChatOllama(
    model="llama3.1", 
    temperature=0.0,
    num_ctx=2048,
)

# 3. 모델 호출 (이 시점부터 랭스미스로 로그가 자동 전송됨)
response = model.invoke("주식을 잘하려면 어떻게 해야하나요? 방법을 알려주세요.")
print(f"답변: {response.content}")