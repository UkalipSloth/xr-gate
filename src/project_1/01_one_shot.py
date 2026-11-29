# google-genai 패키지에서 Gemini를 호출하는 모듈을 가져온다.
from google import genai

# Google AI Studio에서 발급한 API 키. 1번은 기초라서 코드에 직접 넣는다.
API_KEY = "API_KEY"
# 사용할 Gemini 모델 이름. flash는 빠르고 간단한 실습용이다.
MODEL_NAME = "gemini-3.5-flash"
# 모델에게 보낼 질문. 이 문자열만 바꿔도 다른 답을 받는다.
MESSAGE = "AI 에이전트가 뭐야?"

# API 키로 Gemini 서버에 연결하는 클라이언트를 만든다.
client = genai.Client(api_key=API_KEY)
# 모델에게 MESSAGE를 한 번 보내고 답을 받는다. 대화 기억은 없다.
response = client.models.generate_content(model=MODEL_NAME, contents=MESSAGE)
# 답 텍스트를 출력한다. 비어 있으면 "(응답 없음)"을 출력한다.
print(response.text or "(응답 없음)")
