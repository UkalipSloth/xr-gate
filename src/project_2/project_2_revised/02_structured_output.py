"""
02. 구조화된 출력(Structured Output) 실습

실행 전: Ollama 실행 + 모델 pull. MODEL만 바꾸면 됩니다.
기본 실행: Pydantic(Movie). JSON Schema는 주석 해제 후 실행.

Qwen3: reasoning=True → 사고는 분리되고, 구조화 결과(객체/dict)만 사용합니다.
print(response)는 Movie 객체라서 01번의 AIMessage 전체 출력과는 다릅니다.
"""

from typing import Literal, Optional

from langchain_ollama import ChatOllama
from pydantic import BaseModel, Field

MODEL = "llama3.1"

model = ChatOllama(
    model=MODEL,
    temperature=0.0,
    num_ctx=2048,
)


# ---------------------------------------------------------------------------
# A. Pydantic (권장)
# ---------------------------------------------------------------------------
class Movie(BaseModel):
    """상세한 영화 정보."""

    title: str = Field(description="영화의 제목 (예: 인셉션)")
    year: Optional[int] = Field(
        default=None,
        description="개봉 연도. 정보를 알 수 없다면 None.",
    )
    genre: Literal["액션", "로맨스", "SF", "코미디", "기타"] = Field(
        description="영화의 장르"
    )
    director: str = Field(description="영화 감독 이름")
    rating: float = Field(description="영화 평점 (10점 만점 기준)")


print("=== A. Pydantic ===")
model_with_structure = model.with_structured_output(Movie)
# 파싱 실패 원인 확인 시:
# model_with_structure = model.with_structured_output(Movie, include_raw=True)
# → 반환이 dict가 되므로 response.title 대신 response["parsed"] 등을 봅니다.

response = model_with_structure.invoke("영화 인셉션에 대해 설명해 주세요")
print(response)  # Movie 객체 (필드만). AIMessage 전체가 아님
print(f"제목: {response.title} (타입: {type(response.title)})")
print(f"평점: {response.rating} (타입: {type(response.rating)})")


# ---------------------------------------------------------------------------
# B. JSON Schema (선택)
# ---------------------------------------------------------------------------
# print("\n=== B. JSON Schema ===")
# json_schema = {
#     "title": "Movie",
#     "description": "A movie with details",
#     "type": "object",
#     "properties": {
#         "title": {
#             "type": "string",
#             "description": "The title of the movie",
#         },
#         "year": {
#             "type": ["integer", "null"],
#             "description": "The year the movie was released. Null if unknown.",
#         },
#         "director": {
#             "type": "string",
#             "description": "The director of the movie",
#         },
#         "rating": {
#             "type": "number",
#             "description": "The movie's rating out of 10",
#         },
#     },
#     "required": ["title", "director", "rating"],
# }

# model_with_structure_json = model.with_structured_output(json_schema)
# response_json = model_with_structure_json.invoke(
#     "영화 인터스텔라에 대해서 소개해 주세요"
# )
# print(response_json)  # dict
# print(f"제목: {response_json.get('title')}")
# print(f"감독: {response_json.get('director')}")
# print(f"연도: {response_json.get('year')}")
