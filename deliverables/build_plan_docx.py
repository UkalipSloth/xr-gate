"""프로젝트 계획서 Word 초안 생성기 (양식: 인지감성 AI에이전트 프로젝트 계획서).

실행: python build_plan_docx.py
출력: deliverables/계획서/(정지원)인지감성AI에이전트 프로젝트 계획서.docx
사용자가 내용을 원본 HWP 양식에 옮겨 붙인 뒤 PDF로 변환한다. 안내 문구·예시는 넣지 않는다.
"""
import os
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt, RGBColor

HERE = Path(__file__).resolve().parent
OUT_DIR = HERE / "계획서"
OUT_DIR.mkdir(exist_ok=True)
FIG = HERE / "figures" / "fig_plan_simple.png"

STUDENT_ID = os.environ.get("STUDENT_ID", "학번")  # 학번은 공개 저장소에 두지 않음
NAME = "정지원"
FONT = "맑은 고딕"

doc = Document()
sec = doc.sections[0]
sec.page_width, sec.page_height = Cm(21.0), Cm(29.7)
sec.left_margin = sec.right_margin = Cm(1.8)
sec.top_margin = sec.bottom_margin = Cm(1.4)

style = doc.styles["Normal"]
style.font.name = FONT
style.font.size = Pt(9.5)
style.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)
style.paragraph_format.space_after = Pt(2)
style.paragraph_format.line_spacing = 1.05


def para(text="", bold=False, size=None, align=None, color=None, after=None, before=None):
    p = doc.add_paragraph()
    if text:
        r = p.add_run(text)
        r.bold = bold
        if size:
            r.font.size = Pt(size)
        if color:
            r.font.color.rgb = RGBColor.from_string(color)
    if align:
        p.alignment = align
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    if before is not None:
        p.paragraph_format.space_before = Pt(before)
    return p


def rich(parts, after=None):
    """parts = [(text, bold), ...]"""
    p = doc.add_paragraph()
    for text, bold in parts:
        r = p.add_run(text)
        r.bold = bold
    if after is not None:
        p.paragraph_format.space_after = Pt(after)
    return p


def heading(text):
    p = para(text, bold=True, size=11.5, before=4, after=2)
    p.paragraph_format.keep_with_next = True
    return p


def table(rows, widths, header=True):
    t = doc.add_table(rows=len(rows), cols=len(rows[0]))
    t.style = "Table Grid"
    t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for j, w in enumerate(widths):
        t.columns[j].width = w
    for i, row in enumerate(rows):
        for j, cell_text in enumerate(row):
            cell = t.cell(i, j)
            cell.width = widths[j]
            cell.text = ""
            p = cell.paragraphs[0]
            p.paragraph_format.space_after = Pt(0)
            lines = cell_text.split("\n")
            for k, line in enumerate(lines):
                r = p.add_run(line)
                r.font.size = Pt(8.5)
                if (header and i == 0) or j == 0:
                    r.bold = True
                if k < len(lines) - 1:
                    r.add_break()
            if header and i == 0:
                p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    return t


# ---------------- 머리 ----------------
para("인지감성 AI에이전트 프로젝트 계획서", bold=True, size=16, align=WD_ALIGN_PARAGRAPH.CENTER, after=4)
para(f"학번: {STUDENT_ID}    이름: {NAME}", align=WD_ALIGN_PARAGRAPH.RIGHT, after=6)

rich([("기본 공통 목표 : ", True),
      ("LangGraph, RAG, MCP를 활용해 사용자의 상황과 감정을 함께 살피고, 문서와 시스템에서 확인한 사실을 바탕으로 알맞게 도와주는 AI 에이전트를 구현", False)], after=4)
rich([("나의 프로젝트 명 : ", True),
      ("출시 마감에 쫓기는 XR 개발자의 불안을 고려하는 출시 전 안전·인증 사전검수 멀티 에이전트 (XR-Gate)", True)], after=4)
para("나는 XR 앱을 Meta Quest·Android XR 스토어에 내려는 1인·소규모 개발자를 돕는, 빌드가 플랫폼 출시 기준을 통과하는지 "
     "근거와 함께 알려 주는 에이전트를 만들고 싶다. 이 에이전트는 개발자가 마감에 쫓겨 불안하거나 반복 반려로 지쳐 보일 때, "
     "그 말을 실제 마감 일정·제출 이력과 대조한 뒤 판정은 그대로 두고 출시를 막는 항목 1개와 지금 할 한 단계부터 안내하는 것이 특징이다.",
     after=2)

# ---------------- 1 ----------------
heading("1. 문제점 또는 필요성")
para("① XR 앱의 출시 기준은 플랫폼마다 다르고 흩어져 있다. Meta Quest는 지정 주사율(72fps)과 크래시·데이터 손실 금지를 필수로 두고[1][2], "
     "Android XR은 프레임 시간 13.8ms 미만, 초당 3회 미만 점멸, 카메라 연속 회전 금지를 기본 품질 기준으로 제시하며[3], "
     "광과민 기준은 W3C WCAG 2.3.1[4]에 따로 있다.", after=1)
para("② 기준만 알려 주는 FAQ는 내 빌드의 측정값을 모르고, 측정 도구는 근거 조항과 플랫폼 간 차이를 설명하지 않아 개발자가 둘을 직접 대조해야 한다.",
     after=1)
para("③ 마감 직전 반려가 반복되는 상황에서는 같은 말투의 긴 보고서가 무엇부터 고칠지 정하기 어렵게 만들 수 있다.")

# ---------------- 2 ----------------
heading("2. 문제점과 필요성을 해결하는 인지감성 멀티 AI에이전트 구성")
para("2-1 전체 시스템(초안)", bold=True, after=2)
doc.add_picture(str(FIG), width=Cm(14.5))
doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
para("<제안하는 에이전트의 LangGraph 그래프 시각화>", align=WD_ALIGN_PARAGRAPH.CENTER, size=9, after=3)
para("분석 → (이관 | 정보 요청 | 조사 | 빌드 검사) 분기, 검사는 요청 영역만 실행 후 서버 판정표로 대조, 근거 수집 → 응대 선택 → 작성 → 담당자 승인. "
     "(구현 후 실제 그래프로 갱신)", size=8.5)

para("2-2 구성", bold=True, before=4, after=2)
table([
    ["항목", "변경 내용"],
    ["문서 워커 (RAG)", "Meta VRC·Android XR 품질 가이드라인·WCAG 2.3.1을 조항 단위로 요약·재구성한 출시 기준 문서에서 "
                       "미통과 항목의 근거 조항·출처 검색"],
    ["시스템 워커 (MCP)", "가상 빌드 DB MCP 서버에서 영역별 검사(성능·시각 안전·편안함)와 제출 이력·마감일을 조회·해석. "
                         "판정과 남은 일수는 서버 코드가 계산 (측정값은 가상 데이터)"],
    ["감정에 따른 응대", "쾌·불쾌 × 각성 × 대처 가능성(통제감)[5][6]으로 상태를 추정하고, 실제 마감 임박도·제출 횟수와 대조해 응대 지침 선택 "
                       "(예: 불안 + 마감 임박 → 막는 항목 1개와 지금 할 한 단계 먼저). 판정·기준은 감정과 무관"],
    ["승인 · 이관", "출시 지원 담당자(사람)가 안내문 승인(interrupt, 모사) / 검사 우회 요구·법적 분쟁·CRITICAL 판정은 담당자에게 이관(모사)"],
    ["추가 학습 요소", "감성 원형 모형·인지평가 이론을 상태 추정과 응대 선택 규칙으로 구현"],
], [Cm(3.4), Cm(14.0)])

# ---------------- 3 ----------------
heading("3. 구현 계획")
table([
    ["수정할 파일", "변경 내용"],
    ["config.py", "서비스명·워커 역할, 감정 축별 응대 지침 표, 이관 조건, 테스트 예문"],
    ["mcp_server.py", "가상 빌드 4건과 Quest·Android XR 기준값, 영역별 검사 도구 3개, 제출 이력·판정표 조회 도구, 판정·남은 일수 서버 계산"],
    ["rag_tools.py, data/", "출시 기준 문서(조항 단위, 조항마다 출처 URL·확인일)로 교체, 검색 도구 설명 수정"],
    ["project.py", "analyze 확장(의도·플랫폼·영역·감정 축), 영역 갈래(dispatch), verify, escalate·ask_info 분기, select_style, write 응답 후 규칙 검사"],
    ["test_server.py, test_graph.py", "판정 규칙(경계값·플랫폼 차이)과 모든 갈림길 경로를 키 없이 시험"],
], [Cm(3.4), Cm(14.0)])
para("필수 범위: 분석 → 조사(문서·시스템 워커) → 응대 선택 → 작성 → 승인/이관.  확장 범위: 영역 갈래 라우팅, verify 재검사, 싱글 대비 비교 실험.",
     size=9, before=2)

# ---------------- 4 ----------------
heading("4. 기대 효과 및 예상 문제")
table([
    ["항목", "내용"],
    ["기대 효과", "- 기준 문서와 빌드 기록을 따로 대조하지 않고 플랫폼별 출시 가능 여부와 막는 항목을 근거 조항과 함께 안내받는다.\n"
                 "- 같은 빌드도 플랫폼별로 달라지는 결론(예: 카메라 연속 회전)과, 상태·실제 마감에 맞춘 다음 행동을 안내받는다. (가상 데이터 환경의 테스트로 확인 예정)"],
    ["예상 문제와 대응", "- 감정 오추정 → 감정 표현만 다른 짝 질문으로 비교하고, 불확실하면 감정을 단정하지 않는 지침 적용\n"
                        "- 워커의 검사 누락·판정 변경 → verify가 서버 판정표와 대조, 판정표는 코드가 답변에 삽입\n"
                        "- 요약 문서와 공식 원문의 불일치 → 조항마다 출처·확인일 기재, 작성 시 원문 대조\n"
                        "- 호출 수·시간 증가(빌드 1건 약 11~13회 예상) → 필요한 영역만 검사, 실제 실행은 한 건씩, 로그로 실측\n"
                        "- 검증 계획: 감정 짝 질문, 빌드 값 변경(65→75fps) 전후, 없는 ID·문서 밖 질문, 싱글 에이전트 대비 성공 수·필수 조회·시간·호출 수 비교"],
], [Cm(3.4), Cm(14.0)])

# ---------------- 5 ----------------
heading("5. 참고문헌")
refs = [
    '[1] Meta, "Virtual Reality Checks (VRCs) for Meta Horizon Store," Meta for Developers. Accessed: Nov. 30, 2026. '
    '[Online]. Available: https://developers.meta.com/horizon/resources/publish-quest-req/',
    '[2] Meta, "Common VRC failures," Meta for Developers. Accessed: Nov. 30, 2026. [Online]. '
    'Available: https://developers.meta.com/horizon/resources/publish-common-vrc-failures/',
    '[3] Google, "Android XR app quality guidelines: Immersive experiences," Android Developers. Accessed: Nov. 30, 2026. '
    '[Online]. Available: https://developer.android.com/docs/quality-guidelines/android-xr/immersive',
    '[4] W3C, "Understanding Success Criterion 2.3.1: Three Flashes or Below Threshold," WCAG 2.2, Sep. 17, 2025. [Online]. '
    'Available: https://www.w3.org/WAI/WCAG22/Understanding/three-flashes-or-below-threshold.html',
    '[5] J. A. Russell, "A circumplex model of affect," J. Pers. Soc. Psychol., vol. 39, no. 6, pp. 1161–1178, 1980.',
    '[6] K. R. Scherer, "What are emotions? And how can they be measured?," Soc. Sci. Inf., vol. 44, no. 4, pp. 695–729, 2005.',
    '[7] H. Choi, "RAG+LangGraph+MCP 기반의 멀티 AI에이전트(MAS)," 강의자료 v5 및 ch9_starter, Hanshin Univ., 2026.',
]
for r in refs:
    p = para(r, size=8, after=0)
    p.paragraph_format.left_indent = Cm(0.6)
    p.paragraph_format.first_line_indent = Cm(-0.6)

# 양식 파일명 규칙: (이름, 학번)인지감성AI에이전트 프로젝트 계획서 → PDF도 같은 이름으로 저장
out = OUT_DIR / f"({NAME},{STUDENT_ID})인지감성AI에이전트 프로젝트 계획서.docx"
doc.save(out)
print("saved", out)
