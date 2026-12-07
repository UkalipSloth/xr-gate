"""인지감성 응대 시험 — 감정 축 + 서버의 실제 일정·이력으로 응대 지침을 고르는 규칙. 키·모델 없이 실행.

감정 축 값은 모델이 추정할 값을 직접 넣는다(모델 추정 정확도는 시험하지 않음).
남은 일수·제출 횟수·새로 통과한 항목 수는 MCP 서버 함수가 계산한 실제 값을 쓴다(인지와 감성의 결합).
"""
import config
import mcp_server as server


def facts(build_id, platform="quest"):
    """서버가 계산한 상황 사실. 검사를 먼저 돌려야 '새로 통과한 항목'이 계산됨."""
    server.REPORTS.clear()
    for area in server.AREAS:
        server.run_area(build_id, platform, area)
    sub = server.submission_info(build_id)
    report = server.check_report(build_id, platform)
    return sub["days_left"], sub["submission_count"], len(report.get("fixed_since_last", []))


def main():
    days, count, fixed = facts("XR-002")
    assert (days, count, fixed) == (1, 3, 1), (days, count, fixed)
    xr001_days, _, _ = facts("XR-001")
    assert xr001_days == 14

    cases = [  # (예문, valence, arousal, control, uncertain, 서버 사실, 기대 스타일)
        ("T09a 중립", "중립", "낮음", "알 수 없음", False, (days, count, fixed), "neutral"),
        ("T09b 불안 + 실제 마감 D-1", "불쾌", "높음", "낮음", False, (days, count, fixed), "urgent_anxious"),
        ("T09c 좌절 + 3회째·새로 통과 1개", "불쾌", "낮음", "낮음", False, (days, count, fixed), "discouraged_progress"),
        ("분노(근거 요구)", "불쾌", "높음", "높음", False, (days, count, fixed), "angry_evidence"),
        ("T09d '내일 마감'이라 했지만 실제 D-14", "불쾌", "높음", "낮음", False, (xr001_days, 1, 0), "anxious_not_urgent"),
        ("문서만 질문(마감 정보 없음) + 불안", "불쾌", "높음", "낮음", False, (None, None, 0), "anxious_generic"),
        ("첫 제출 + 좌절", "불쾌", "낮음", "낮음", False, (14, 1, 0), "discouraged_first"),
        ("단서 상충 → 불확실", "불쾌", "높음", "낮음", True, (days, count, fixed), "uncertain"),
        ("만족", "유쾌", "높음", "높음", False, (days, count, fixed), "positive"),
    ]
    for name, v, a, c, unc, (d, n, f), expected in cases:
        sid, text, why = config.choose_style(v, a, c, unc, d, n, f)
        assert sid == expected, (name, sid, why)
        assert text == config.STYLES[expected]
        print(f"  {name:<34} → {sid:<20} ({why})")
    print(f"PASS: 응대 지침 선택 {len(cases)}건 — 같은 감정이라도 서버의 실제 마감·이력에 따라 지침이 달라짐")

    # 판정은 감정과 무관: 같은 빌드를 어떤 스타일로 안내하든 서버 판정표는 동일해야 함
    server.REPORTS.clear()
    for area in server.AREAS:
        server.run_area("XR-002", "quest", area)
    before = server.check_report("XR-002", "quest")
    for _, v, a, c, unc, (d, n, f), _ in cases:
        config.choose_style(v, a, c, unc, d, n, f)
    after = server.check_report("XR-002", "quest")
    assert before == after and after["overall"] == "FAIL"
    server.REPORTS.clear()
    print("PASS: 응대 지침 선택 전후 판정표 동일 (판정 불변, 안내서 6.1조)")


if __name__ == "__main__":
    main()
