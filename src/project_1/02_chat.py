import os                                                      # 운영체제의 환경 변수(OS Environment Variable)를 사용하기 위한 모듈
import sys                                                     # 프로그램을 종료하거나 시스템 관련 기능을 사용하기 위한 모듈

from dotenv import load_dotenv                                 # .env 파일에 저장된 환경 변수를 불러오는 함수
from google import genai                                       # Google Gemini API를 사용하기 위한 모듈

load_dotenv()                                                  # .env 파일의 환경 변수를 현재 프로그램에 불러옴

MODEL_NAME = "gemini-3.5-flash"                                # 사용할 Gemini 모델 이름 지정

if not os.environ.get("GEMINI_API_KEY"):                       # GEMINI_API_KEY가 환경 변수에 있는지 확인
    print(".env 파일에 GEMINI_API_KEY를 넣어주세요.")             # API Key가 없으면 안내 메시지 출력
    sys.exit(1)                                                # API Key가 없으므로 프로그램 종료

client = genai.Client()                                        # Gemini API와 통신하기 위한 Client 객체 생성
chat = client.chats.create(model=MODEL_NAME)                   # 지정한 모델로 대화 세션 생성

print(f"Gemini({MODEL_NAME})와 대화합니다. 종료: exit\n")         # 프로그램 시작 안내

while True:                                                    # 사용자가 종료할 때까지 대화를 반복
    try:                        
        user_input = input("나: ").strip()                     # 사용자 입력을 받고 앞뒤 공백 제거
    except (KeyboardInterrupt, EOFError):                      # Ctrl+C 또는 입력 종료 발생 시
        break                                                  # 반복문 종료

    if user_input.lower() in ("exit", "quit"):                 # exit 또는 quit 입력 여부 확인
        break                                                  # 입력했다면 대화 종료

    if not user_input:                                         # 빈 문자열이 입력되었는지 확인
        continue                                               # 빈 입력이면 다시 사용자 입력으로 이동

    response = chat.send_message(user_input)                   # 사용자 입력을 Gemini에게 전송
    print(f"Gemini: {response.text or '(응답 없음)'}\n")        # Gemini의 응답을 화면에 출력

