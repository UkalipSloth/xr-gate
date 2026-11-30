"""XR-Gate 문서 시험 — 키 없이 실행. 임베딩·검색 품질은 시험하지 않음.

확인하는 것
  1. 출시 기준 안내서가 조항 단위(1.1 형식)로 빠짐없이 나뉘는가 (rag_tools.split_articles)
  2. 기준 조항(2~4장)마다 근거(출처)가 적혀 있는가
  3. 규정과 코드 일치 (9장 p.234): 서버 THRESHOLDS가 가리키는 조항이 문서에 있고, 문서의 기준값이 서버 기준값과 같은가
"""
import re

from langchain_community.document_loaders import TextLoader

import config
import mcp_server as server
from rag_tools import split_articles

EXPECTED = {"1.1", "1.2", "1.3", "2.1", "2.2", "2.3", "2.4", "3.1", "3.2", "4.1", "4.2",
            "5.1", "5.2", "5.3", "5.4", "6.1", "6.2", "6.3", "6.4"}


def main():
    docs = TextLoader(str(config.DOC_FILE), encoding="utf-8").load()
    chunks = split_articles(docs)
    by_id = {c.metadata["article"]: c.page_content for c in chunks}
    assert set(by_id) == EXPECTED and len(chunks) == len(EXPECTED), sorted(by_id)
    assert not any(re.search(r"제\d+장", text) for text in by_id.values())  # 다음 장 제목이 조항에 섞이지 않음
    print(f"PASS 1: 조항 {len(chunks)}개로 분할, 장 제목 섞임 없음")

    for cid in [k for k in by_id if k[0] in "234"]:
        assert "근거:" in by_id[cid], cid
    print("PASS 2: 기준 조항(2~4장) 모두 근거 표기")

    referenced = {rule["clause"] for check in server.THRESHOLDS.values() for rule in check.values()}
    assert referenced <= set(by_id), referenced - set(by_id)
    t = server.THRESHOLDS
    assert f"{t['1.1']['quest']['min_fps']}" in by_id["2.1"]                 # 72
    assert f"{t['1.1']['androidxr']['max_frame_ms']}ms" in by_id["2.2"]      # 13.8ms
    assert f"{t['1.2']['androidxr']['max_crash_pct']:g}%" in by_id["2.4"]    # 1%
    assert f"{t['1.2']['androidxr']['min_anr_free_pct']}%" in by_id["2.4"]   # 99.5%
    assert "3회 이하" in by_id["3.1"] and "3회 미만" in by_id["3.1"]           # Quest ≤3 / Android XR <3
    assert t["2.1"]["quest"]["inclusive"] is True and t["2.1"]["androidxr"]["inclusive"] is False
    print(f"PASS 3: 서버가 참조하는 조항 {sorted(referenced)} 모두 문서에 있음, 기준값(72fps·13.8ms·1%·99.5%·초당 3회) 일치")


if __name__ == "__main__":
    main()
