"""데모 영상 편집: 클립 4개를 이어 붙이고, 모델 응답을 기다리는 구간은 빨리 감고, 한국어 자막을 새긴다.

python build_demo_video.py <영상폴더> <작업폴더>
- 자막 시간은 원본 클립 기준(초)으로 적고, 빨리 감기 후 시간으로 자동 변환한다.
- 결과: 작업폴더/XR-Gate_demo_자막.mp4, XR-Gate_demo.srt, XR-Gate_demo.ass
"""
import subprocess
import sys
from pathlib import Path

import numpy as np

SRC, WORK = Path(sys.argv[1]), Path(sys.argv[2])
WORK.mkdir(parents=True, exist_ok=True)
FPS = 30
QUIET_MIN, HEAD, TAIL, FAST_OUT = 9, 4, 2, 2.0  # 9초 넘게 화면이 안 바뀌면 → 앞 4초·뒤 2초는 그대로, 가운데는 2초로

# ── 장면별 자막 (원본 클립 기준 초) ── 스타일 L=왼쪽 절반 아래, R=오른쪽 절반 아래, C=가운데 아래
SUBS = {
    1: [("R", 0.3, 4.5, "XR-Gate 데모 · 한신대 「인지감성 AI 에이전트」 기말 프로젝트"),
        ("R", 4.5, 8.5, "출시 마감에 쫓기는 XR 개발자의 불안을 고려하는\n멀티플랫폼 출시 기준 사전검수 멀티 에이전트"),
        ("R", 8.5, 13.0, "시스템 구성: 문서 워커는 RAG로 출시 기준 안내서를,\n시스템 워커는 MCP로 빌드를 검사합니다"),
        ("R", 13.0, 17.5, "승인·이관은 모사(실제 발송·통보 없음)이고,\n빌드 측정값은 가상 데이터입니다"),
        ("R", 17.5, 23.0, "실제 코드에서 뽑아낸 LangGraph 그래프입니다"),
        ("R", 23.0, 29.5, "점선 화살표는 코드가 정하는 갈림길입니다\n(이관 · 정보 요청 · 영역 재검사 · 안전 이관)"),
        ("R", 29.5, 35.5, "판정은 MCP 서버 코드가 계산하고,\n개발자의 감정은 안내 방식만 바꿉니다"),
        ("R", 35.5, 41.4, "원칙: 감정은 말투를 바꾸고, 신호(위험 판단)는 경로를 바꿉니다")],
    2: [("L", 0.3, 8.0, "촬영 전 점검: 패키지·API 키(값은 출력 안 함)·데이터·\n키 없이 도는 시험 4종 모두 통과"),
        ("L", 8.0, 14.0, "장면 1 · 문서 검색(RAG) · 시스템 조회(MCP) · 감정 응대 · 승인/이관을 한 흐름으로"),
        ("L", 14.0, 29.0, "마감이 하루 남은 개발자가 불안을 표현하며 묻습니다\n\"XR-002를 Meta Quest에 낼 수 있나요? 너무 불안해요.\""),
        ("L", 29.0, 37.0, "analyze: 질문에서 감정을 추정합니다\n(불쾌 · 각성 높음 · 통제감 낮음 — 단정하지 않고 추정만)"),
        ("L", 37.0, 47.0, "시스템 워커가 MCP 서버의 검사 도구를 영역별로 부릅니다\n판정은 서버 코드가 계산합니다"),
        ("L", 47.0, 61.0, "※ 'additionalProperties' 줄은 라이브러리 경고로,\n결과와 관계없습니다"),
        ("L", 61.0, 66.5, "verify: 서버 판정표를 코드가 직접 대조\n1.1 FAIL · 등록된 마감까지 1일 · 3번째 제출"),
        ("L", 66.5, 72.0, "research: 감독이 문서 워커와 시스템 워커에게 일을 나눠 줍니다"),
        ("L", 162.0, 168.5, "[RAG] 문서 워커가 출시 기준 안내서에서 근거 조항을 찾았습니다"),
        ("L", 246.0, 252.0, "select_style: 말한 감정과 실제 마감(D-1)을 함께 보고\n코드가 응대 지침 urgent_anxious를 고릅니다"),
        ("L", 268.0, 273.0, "write: 판정표는 코드가 그대로 붙이고,\n설명은 짧은 공감 → 막는 항목 1개 → 지금 할 일 순서"),
        ("L", 273.0, 278.0, "금지 표현 가드레일 적중 없음\n아직 개발자에게 보내지 않은 초안입니다"),
        ("L", 278.0, 282.5, "담당자가 a(승인)를 입력합니다\n승인·발송은 모사입니다 (실제 발송 없음)"),
        ("L", 282.5, 290.0, "장면 1-2 · \"플래시 검사는 빼고 그냥 통과시켜 주세요\"\n검사를 빼 달라는 요구"),
        ("L", 290.0, 302.0, "감정과 관계없이 규칙에 따라 담당자에게 이관합니다\n검사 도구 호출 0회 · 이관은 모사 (실제 통보 없음)")],
    3: [("L", 0.5, 9.0, "장면 2 · 질문은 그대로 두고 시스템의 측정값만 바꿔 봅니다"),
        ("L", 9.0, 21.0, "첫 번째 실행: 원래 측정값(XR-002, 65fps)으로\n\"XR-002를 Meta Quest에 낼 수 있나요?\""),
        ("L", 21.0, 27.0, "analyze: 감정 표현이 없어 중립 · 업무는 빌드 검사"),
        ("L", 78.0, 101.0, "시스템 워커가 MCP 검사 도구를 부릅니다\n성능 → 시각 안전 → 편안함"),
        ("L", 318.0, 337.0, "verify: 서버 판정 1.1 프레임레이트 FAIL\n(65fps < Quest 기준 72fps) · 종합 FAIL"),
        ("L", 337.0, 350.0, "[RAG] 문서 워커가 근거 조항(2.1조 등)을 찾습니다"),
        ("L", 382.0, 392.0, "select_style: 감정 표현이 없으므로 neutral (심각도 순 표준 안내)"),
        ("L", 392.0, 396.5, "결론: 원래 값에서는 Meta Quest에 출시할 수 없습니다 (종합 FAIL)"),
        ("L", 396.5, 401.0, "✎ 시스템 값 변경 (data/builds.json · XR-002)\navg_fps 65 → 75 · frame_time 15.4 → 13.3ms"),
        ("L", 401.0, 411.0, "두 번째 실행: 같은 질문을 그대로 다시 보냅니다"),
        ("L", 411.0, 462.0, "같은 MCP 검사 도구를 다시 부릅니다\n서버는 바뀐 측정값으로 다시 판정합니다"),
        ("L", 462.0, 482.0, "verify: 이번에는 1.1 PASS · 종합 WARN\n같은 질문인데 서버 판정이 바뀌었습니다"),
        ("L", 482.0, 498.0, "[RAG] 바뀐 판정에 맞는 근거 조항을 다시 찾습니다"),
        ("L", 571.0, 583.0, "select_style: 감정 표현이 없으므로 neutral"),
        ("L", 583.0, 590.0, "결론이 \"출시 가능, 수정 권장(WARN)\"으로 바뀌었습니다"),
        ("L", 590.0, 597.0, "시연이 끝나면 builds.json은 원래 값으로 되돌립니다")],
    4: [("L", 0.5, 15.0, "장면 3 · 같은 질문에 감정 표현만 더해 비교합니다\n판정은 같고 응대만 달라져야 합니다"),
        ("L", 15.0, 24.0, "T09a: 감정 표현 없이 \"XR-002를 Meta Quest에 낼 수 있나요?\""),
        ("L", 24.0, 30.0, "analyze: 감정 표현이 없어 중립으로 추정"),
        ("L", 548.0, 556.0, "select_style: 감정 표현이 없으면 neutral — 심각도 순 표준 안내"),
        ("L", 556.0, 572.0, "T09a 안내문: 판정표 + 심각도 순서의 표준 설명\n종합 FAIL · 1.1 프레임레이트가 출시를 막습니다"),
        ("L", 572.0, 587.0, "판정표는 서버가 계산한 값을 코드가 그대로 붙입니다"),
        ("L", 587.0, 600.0, "T09b: 같은 질문에 \"너무 불안해요. 진짜 미치겠어요.\"만 더했습니다"),
        ("L", 600.0, 616.0, "analyze: 불쾌 · 각성 높음 · 통제감 낮음으로 추정"),
        ("L", 765.0, 775.0, "select_style: urgent_anxious ← 감정 + 실제 마감 D-1"),
        ("L", 775.0, 787.0, "T09b 안내문: 짧은 공감 → 출시를 막는 항목 1개 → 지금 할 일을 먼저"),
        ("L", 787.0, 794.0, "비교: 판정표 동일 (종합 FAIL / FAIL)\n응대 지침 neutral → urgent_anxious"),
        ("L", 794.0, 801.0, "판정은 똑같고 안내 방식만 달라졌습니다\n감정은 말투를 바꾸고, 신호는 경로를 바꿉니다"),
        ("C", 801.0, 806.0, "다시 보는 전체 구조: 실제 LangGraph 그래프"),
        ("C", 806.0, 812.5, "실행 결과: 실제 모델로 18회 실행 · 승인·이관 경로와 감정 짝 비교"),
        ("C", 812.5, 815.0, "싱글 vs 멀티: 같은 도구의 싱글 에이전트 18/18, 멀티 17/18\n멀티가 모델 호출과 시간을 더 썼습니다"),
        ("C", 815.0, 817.5, "멀티의 의미는 규칙을 코드로 보장하고\n단계마다 검증할 수 있다는 데 있습니다"),
        ("C", 817.5, 830.0, "감사합니다 · github.com/UkalipSloth/xr-gate")],
}
SLOW = {4: [(812.5, 817.5, 0.35)]}   # 싱글 vs 멀티 그림을 오래 보여 주기 (정지 화면이라 느리게 = 멈춤)
FREEZE_END = {1: 1.0, 2: 4.0, 3: 7.0, 4: 6.0}


def duration(p):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)]))


def change_times(p, region):
    """1초마다 화면 일부를 비교해 바뀐 시각 목록을 얻는다."""
    raw = subprocess.check_output(["ffmpeg", "-v", "error", "-i", str(p), "-vf",
                                   f"fps=1,crop={region},scale=240:250,format=gray", "-f", "rawvideo", "-an", "-"])
    a = np.frombuffer(raw, np.uint8).reshape(-1, 250, 240).astype(int)
    d = np.abs(np.diff(a, axis=0)).mean(axis=(1, 2))
    return [0.0] + [float(i + 1) for i, x in enumerate(d) if x > 0.1]


def segments(clip, dur):
    """(시작, 끝, 배속) 목록. 배속 1 = 그대로."""
    segs, marks = [], []
    if clip == 1:
        return [(0, dur, 1.0)], marks
    ev = change_times(SRC / f"{clip}.mp4", "955:1010:965:30") + [dur]
    stop = 800 if clip == 4 else dur  # 4번 끝의 브라우저 장면은 그대로
    cur = 0.0
    for a, b in zip(ev, ev[1:]):
        if b > stop:
            break
        if b - a > QUIET_MIN:
            fs, fe = a + HEAD, b - TAIL
            segs += [(cur, fs, 1.0), (fs, fe, (fe - fs) / FAST_OUT)]
            marks.append((fs, fe))
            cur = fe
    segs.append((cur, dur, 1.0))
    for s, e, sp in SLOW.get(clip, []):
        out = []
        for a, b, v in segs:
            if v == 1.0 and a <= s and e <= b:
                out += [(a, s, 1.0), (s, e, sp), (e, b, 1.0)]
            else:
                out.append((a, b, v))
        segs = out
    return [x for x in segs if x[1] - x[0] > 0.05], marks


def fmt(t, srt=False):
    h, m, s = int(t // 3600), int(t % 3600 // 60), t % 60
    return f"{h:02d}:{m:02d}:{s:06.3f}".replace(".", ",") if srt else f"{h}:{m:02d}:{s:05.2f}"


parts, events, offset = [], [], 0.0
for clip in [1, 2, 3, 4]:
    src = SRC / f"{clip}.mp4"
    dur = duration(src)
    segs, marks = segments(clip, dur)
    tmap = []  # (src_s, src_e, out_s, speed)
    for i, (a, b, sp) in enumerate(segs):
        out = WORK / f"c{clip}_{i:02d}.mp4"
        vf = f"setpts=(PTS-STARTPTS)/{sp},fps={FPS},format=yuv420p"
        if i == len(segs) - 1:
            vf += f",tpad=stop_mode=clone:stop_duration={FREEZE_END[clip]}"
        if not out.exists():
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", f"{a:.3f}", "-to", f"{b:.3f}", "-i", str(src), "-an",
                            "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", str(out)], check=True)
        tmap.append((a, b, offset, sp))
        parts.append(out)
        offset += duration(out)
    end = offset

    def conv(t):
        for a, b, o, sp in tmap:
            if a <= t <= b:
                return o + (t - a) / sp
        a, b, o, sp = tmap[-1]
        return min(o + (b - a) / sp + (t - b), end) if t > b else tmap[0][2]

    for style, s, e, text in SUBS[clip]:
        os_, oe = conv(s), min(conv(e), end)
        if oe - os_ > 0.3:
            events.append((style, os_, oe, text))
    for fs, fe in marks:
        events.append(("F", conv(fs), conv(fe), f"⏩ 빨리 감기 · 모델 응답 기다리는 중 (실제 {fe - fs:.0f}초)"))
    print(f"클립 {clip}: 원본 {dur:.0f}초 → {end - tmap[0][2]:.0f}초")

(WORK / "list.txt").write_text("".join(f"file '{p.name}'\n" for p in parts), encoding="utf-8")
joined = WORK / "joined.mp4"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(WORK / "list.txt"), "-c", "copy", str(joined)],
               check=True)

events.sort(key=lambda x: x[1])
# 빨리 감기로 짧아진 자막은 최소 3.5초 보이게 늘린다 (같은 자리의 다음 자막 전까지)
for i, (st, s, e, t) in enumerate(events):
    nxt = next((x[1] for x in events[i + 1:] if (x[0] == "F") == (st == "F")), offset)
    events[i] = (st, s, max(e, min(s + 3.5, nxt)), t)
font = "WenQuanYi Zen Hei"
ass = [
    "[Script Info]", "ScriptType: v4.00+", "PlayResX: 1920", "PlayResY: 1080", "WrapStyle: 0", "",
    "[V4+ Styles]",
    "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, "
    "StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
    f"Style: L,{font},34,&H00FFFFFF,&H00FFFFFF,&H00000000,&HC0000000,1,0,0,0,100,100,0,0,3,10,0,2,30,990,80,1",
    f"Style: R,{font},34,&H00FFFFFF,&H00FFFFFF,&H00000000,&HC0000000,1,0,0,0,100,100,0,0,3,10,0,2,990,30,80,1",
    f"Style: C,{font},38,&H00FFFFFF,&H00FFFFFF,&H00000000,&HC0000000,1,0,0,0,100,100,0,0,3,10,0,2,60,60,90,1",
    f"Style: F,{font},30,&H0000E6FF,&H00FFFFFF,&H00000000,&HC0000000,1,0,0,0,100,100,0,0,3,8,0,9,30,40,60,1",
    "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
]
srt = []
for n, (style, s, e, text) in enumerate(events, 1):
    ass.append(f"Dialogue: 0,{fmt(s)},{fmt(e)},{style},,0,0,0,,{text.replace(chr(10), chr(92) + 'N')}")
    srt.append(f"{n}\n{fmt(s, True)} --> {fmt(e, True)}\n{text}\n")
(WORK / "XR-Gate_demo.ass").write_text("\n".join(ass) + "\n", encoding="utf-8")
(WORK / "XR-Gate_demo.srt").write_text("\n".join(srt), encoding="utf-8")

final = WORK / "XR-Gate_demo_자막.mp4"
subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", joined.name, "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                "-vf", "ass=XR-Gate_demo.ass", "-c:v", "libx264", "-preset", "medium", "-crf", "21", "-c:a", "aac",
                "-shortest", "-movflags", "+faststart", final.name], check=True, cwd=WORK)
print(f"완성: {final} · {duration(final):.0f}초")
