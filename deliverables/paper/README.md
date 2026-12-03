# 논문 보고서 그림·생성기

| 파일 | 만드는 것 | 읽는 기록 |
|---|---|---|
| `figures/make_graph_figure.py` | 그림 1 실제 LangGraph 그래프 | `xr_gate/구조도.md` (`draw_mermaid()` 출력) |
| `figures/make_log_figures.py` | 그림 2 승인·이관 경로, 그림 3 감정 짝 비교 | `docs/evidence/run1_17cases_summary.json` |
| `figures/make_fig4.py` | 그림 4 싱글 vs 멀티 | `docs/evidence/experiment_b_run1.json` |
| `build_paper_hwpx.py` | 논문 HWPX (과제 양식에 초안·그림을 채움) | 과제 양식 파일은 교수님 자료라 저장소에 없음 |

실행: 저장소 최상위에서 `python deliverables/paper/figures/make_log_figures.py .` (모델 호출 없음, matplotlib 필요). 그림은 스크립트 옆에 저장되고, README용 사본은 `docs/images/`에 있다.
