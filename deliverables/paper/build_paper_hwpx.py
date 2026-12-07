"""논문 보고서 HWPX 생성기.

양식: 사용자가 한글에서 저장한 「1.+한신스카이_논문보고서_sample+엣히피.hwpx」 (서식·머리말·꼬리말·로고를 그대로 씀)
내용: paper/draft/0*.md 초안, 그림: paper/figures/*.png
사용: python build_paper_hwpx.py <양식.hwpx> <출력.hwpx>

샘플의 문단·표·그림 서식 ID(paraPr/charPr/borderFill)를 그대로 가져다 쓰고, 글만 바꾼다.
빨간 안내 글씨(샘플의 charPr 129~157 중 일부)는 본문에서 쓰지 않고 검은 글씨 서식을 쓴다 (HEADING_RED로 전환 가능).
"""
import copy, random, re, struct, sys, zipfile
from pathlib import Path
from lxml import etree

HERE = Path(__file__).resolve().parent
DRAFT = HERE.parent / "draft"
FIGS = HERE.parent / "figures"
HP = "http://www.hancom.co.kr/hwpml/2011/paragraph"
HC = "http://www.hancom.co.kr/hwpml/2011/core"
NS = {"hp": HP, "hc": HC, "hh": "http://www.hancom.co.kr/hwpml/2011/head"}
q = lambda tag: f"{{{HP}}}{tag}"

COL_W = 22960          # 한 단 너비 (HWPUNIT, 샘플 lineseg horzsize)
HEADING_RED = False    # True면 샘플처럼 장 제목을 빨간 서식(140)으로

# ---- 샘플 서식 ID (header.xml 분석 결과) ----
S = dict(
    h1=("27", "11", "140" if HEADING_RED else "33"),   # paraPr, style, charPr — HY견고딕 10pt
    h2=("8", "12", "59"),                              # HY견고딕 8.5pt
    body=("9", "3", "32"),                             # 바탕 9.1pt, 첫 줄 들여쓰기, 양쪽 정렬
    blank=("12", "0", "3"),
    gap=("12", "0", "80"),                             # 표·그림 앞뒤의 작은 간격 (4.5pt 빈 줄)
    fig=("32", "0", "52"),                             # 가운데
    figcap=("25", "0", ("66", "46")),                  # 돋움 8.5 bold + 보통
    tblcap=("6", "13", ("38", "47")),
    ref=("29", "0", "40"),                             # 내어쓰기
    link=("39", "0", "50"),
)
DRAFT_VER = "v4"
# 표: 논문에서 흔히 쓰는 3선 표(위·아래 굵은 선, 머리 아래 선, 세로선 없음). borderFill 24~27은 header.xml에 새로 추가
BF_NEW = {
    "24": ("0.4 mm", "#000000", "0.12 mm", "#000000", "#E8E8E8"),   # 머리 행: 위 굵게, 아래 보통, 회색 바탕
    "25": ("0.12 mm", "#000000", "0.1 mm", "#B4B4B4", None),        # 본문 첫 행: 위는 머리 아래 선과 겹침
    "26": ("0.1 mm", "#B4B4B4", "0.1 mm", "#B4B4B4", None),         # 본문 중간 행: 옅은 회색 행 구분선
    "27": ("0.1 mm", "#B4B4B4", "0.4 mm", "#000000", None),         # 마지막 행: 아래 굵게
}
CELL_HEAD = dict(bf="24", para="22", style="20", char="38")   # 가운데, 돋움 8.5 bold
CELL_BODY = dict(bf="26", para="6", style="13", char="22")    # 왼쪽, 돋움 8pt
CELL_BODY_C = dict(CELL_BODY, para="22", style="20")          # 본문 칸도 모두 가운데 (정렬 통일)

TITLE_KR = "출시 마감 불안을 고려하는 멀티플랫폼 XR 출시 기준 사전검수 인지감성 멀티 에이전트"
TITLE_EN = ("A Cognitive-Affective Multi-Agent System for Pre-Release Checks of Multi-Platform XR Apps "
            "Considering Developers' Deadline Anxiety")
AUTHORS = "Jiwon Jeong · Hyeonbeom Choi*"
SAMPLE_TITLE = "탐색적 데이터 분석 및 선형회귀 모델을 활용한 FIFA 데이터 분석"

_id = random.Random(20261203)
_z = [100]


def new_id():
    return str(_id.randint(1_000_000_000, 2_000_000_000))


def next_z():
    _z[0] += 1
    return str(_z[0])


def clean(text):
    text = text.replace("**", "").replace("`", "")
    return re.sub(r"\s+", " ", text).strip()


def para(kind, text="", runs=None):
    pp, st, ch = S[kind]
    p = etree.Element(q("p"), id="0", paraPrIDRef=pp, styleIDRef=st, pageBreak="0", columnBreak="0", merged="0")
    if runs is None:
        runs = [(ch if isinstance(ch, str) else ch[1], text)]
    for cid, t in runs:
        r = etree.SubElement(p, q("run"), charPrIDRef=cid)
        etree.SubElement(r, q("t")).text = t
    return p


def caption(kind, text):
    """'그림 1. 설명' → 앞 번호는 굵게."""
    _, _, (bold, normal) = S[kind]
    m = re.match(r"((?:그림|Fig\.|표|Table) \d+\.)\s*(.*)", text)
    return para(kind, runs=[(bold, m.group(1) + " "), (normal, m.group(2))] if m else [(normal, text)])


def set_text(p, text):
    runs = p.findall(q("run"))
    for r in runs[1:]:
        p.remove(r)
    r = runs[0]
    for t in r.findall(q("t")):
        r.remove(t)
    etree.SubElement(r, q("t")).text = text
    drop_lineseg(p)


def drop_lineseg(el):
    for ls in el.xpath(".//hp:linesegarray", namespaces=NS):
        ls.getparent().remove(ls)


# ---------------- 표 ----------------
def cell(style, text, col, row, width):
    tc = etree.Element(q("tc"), name="", header="0", hasMargin="0", protect="0", editable="0", dirty="0",
                       borderFillIDRef=style["bf"])
    sl = etree.SubElement(tc, q("subList"), id="", textDirection="HORIZONTAL", lineWrap="BREAK", vertAlign="CENTER",
                          linkListIDRef="0", linkListNextIDRef="0", textWidth="0", textHeight="0",
                          hasTextRef="0", hasNumRef="0")
    p = etree.SubElement(sl, q("p"), id="2147483648", paraPrIDRef=style["para"], styleIDRef=style["style"],
                         pageBreak="0", columnBreak="0", merged="0")
    r = etree.SubElement(p, q("run"), charPrIDRef=style["char"])
    etree.SubElement(r, q("t")).text = text
    etree.SubElement(tc, q("cellAddr"), colAddr=str(col), rowAddr=str(row))
    etree.SubElement(tc, q("cellSpan"), colSpan="1", rowSpan="1")
    etree.SubElement(tc, q("cellSz"), width=str(width), height="1000")
    etree.SubElement(tc, q("cellMargin"), left="340", right="340", top="130", bottom="130")
    return tc


def text_em(t):
    return sum(1 if ord(c) >= 0x1100 else (0.33 if c == " " else 0.55) for c in t)


def col_widths(rows, total):
    """열 너비: 짧은 열은 줄바꿈 없이 딱 맞게, 남는 너비는 긴 문장 열에 나눠 준다."""
    n = len(rows[0])
    pad = 760
    natural = [max(max(text_em(r[j]) * 800 for r in rows[1:]), text_em(rows[0][j]) * 850) + pad for j in range(n)]
    if sum(natural) <= total:
        return [int(x * total / sum(natural)) for x in natural[:-1]] + [total - sum(int(x * total / sum(natural)) for x in natural[:-1])]
    short = [j for j in range(n) if natural[j] <= total * 0.24]
    w = [0] * n
    for j in short:
        w[j] = int(natural[j])
    rest = [j for j in range(n) if j not in short]
    left = total - sum(w)
    weight = {j: (natural[j] * sum(text_em(r[j]) for r in rows)) ** 0.5 for j in rest}
    for j in rest:
        w[j] = int(left * weight[j] / sum(weight.values()))
    w[rest[-1]] += total - sum(w)
    return w


def table(rows):
    total = COL_W - 200
    widths = col_widths(rows, total)
    p = etree.Element(q("p"), id="0", paraPrIDRef="32", styleIDRef="0", pageBreak="0", columnBreak="0", merged="0")
    r = etree.SubElement(p, q("run"), charPrIDRef="52")
    tbl = etree.SubElement(r, q("tbl"), id=new_id(), zOrder=next_z(), numberingType="TABLE", textWrap="TOP_AND_BOTTOM",
                           textFlow="BOTH_SIDES", lock="0", dropcapstyle="None", pageBreak="CELL", repeatHeader="1",
                           rowCnt=str(len(rows)), colCnt=str(len(widths)), cellSpacing="0", borderFillIDRef="1",
                           noAdjust="0")
    etree.SubElement(tbl, q("sz"), width=str(total), widthRelTo="ABSOLUTE", height=str(1000 * len(rows)),
                     heightRelTo="ABSOLUTE", protect="0")
    etree.SubElement(tbl, q("pos"), treatAsChar="1", affectLSpacing="0", flowWithText="1", allowOverlap="0",
                     holdAnchorAndSO="0", vertRelTo="PARA", horzRelTo="PARA", vertAlign="TOP", horzAlign="LEFT",
                     vertOffset="0", horzOffset="0")
    etree.SubElement(tbl, q("outMargin"), left="0", right="0", top="0", bottom="0")
    etree.SubElement(tbl, q("inMargin"), left="340", right="340", top="170", bottom="170")
    center = [True] * len(widths)   # 모든 칸 가운데 정렬로 통일 (v6)
    for i, row in enumerate(rows):
        tr = etree.SubElement(tbl, q("tr"))
        last = i == len(rows) - 1
        for j, text in enumerate(row):
            if i == 0:
                st = CELL_HEAD
            else:
                st = dict(CELL_BODY_C if center[j] else CELL_BODY)
                st["bf"] = "27" if last else ("25" if i == 1 else "26")
            tr.append(cell(st, text, j, i, widths[j]))
    etree.SubElement(r, q("t"))
    return p


# ---------------- 그림 ----------------
class Pictures:
    def __init__(self):
        self.items = []  # (id, zip path, bytes)

    def add(self, path, max_h=None):
        data = path.read_bytes()
        w_px, h_px = struct.unpack(">II", data[16:24])
        bid = f"paper{len(self.items) + 1}"
        self.items.append((bid, f"BinData/{bid}.png", data))
        org_w, org_h = w_px * 75, h_px * 75          # 96dpi 기준 (샘플: 1209px → 90660)
        cur_w = COL_W - 400
        cur_h = int(cur_w * h_px / w_px)
        if max_h and cur_h > max_h:
            cur_h = max_h
            cur_w = int(cur_h * w_px / h_px)
        return self.pic_para(bid, org_w, org_h, cur_w, cur_h, path.name, w_px, h_px)

    def pic_para(self, bid, ow, oh, cw, ch, name, wpx, hpx):
        pp, st, cid = S["fig"]
        p = etree.Element(q("p"), id="0", paraPrIDRef=pp, styleIDRef=st, pageBreak="0", columnBreak="0", merged="0")
        r = etree.SubElement(p, q("run"), charPrIDRef=cid)
        pic = etree.SubElement(r, q("pic"), id=new_id(), zOrder=next_z(), numberingType="PICTURE",
                               textWrap="TOP_AND_BOTTOM", textFlow="BOTH_SIDES", lock="0", dropcapstyle="None",
                               href="", groupLevel="0", instid=new_id(), reverse="0")
        etree.SubElement(pic, q("offset"), x="0", y="0")
        etree.SubElement(pic, q("orgSz"), width=str(ow), height=str(oh))
        etree.SubElement(pic, q("curSz"), width=str(cw), height=str(ch))
        etree.SubElement(pic, q("flip"), horizontal="0", vertical="0")
        etree.SubElement(pic, q("rotationInfo"), angle="0", centerX=str(cw // 2), centerY=str(ch // 2), rotateimage="1")
        ri = etree.SubElement(pic, q("renderingInfo"))
        etree.SubElement(ri, f"{{{HC}}}transMatrix", e1="1", e2="0", e3="0", e4="0", e5="1", e6="0")
        etree.SubElement(ri, f"{{{HC}}}scaMatrix", e1=f"{cw / ow:.6f}", e2="0", e3="0", e4="0", e5=f"{ch / oh:.6f}", e6="0")
        etree.SubElement(ri, f"{{{HC}}}rotMatrix", e1="1", e2="0", e3="0", e4="0", e5="1", e6="0")
        rect = etree.SubElement(pic, q("imgRect"))
        for k, (x, y) in enumerate([(0, 0), (ow, 0), (ow, oh), (0, oh)]):
            etree.SubElement(rect, f"{{{HC}}}pt{k}", x=str(x), y=str(y))
        etree.SubElement(pic, q("imgClip"), left="0", right=str(ow), top="0", bottom=str(oh))
        etree.SubElement(pic, q("inMargin"), left="0", right="0", top="0", bottom="0")
        etree.SubElement(pic, f"{{{HC}}}img", binaryItemIDRef=bid, bright="0", contrast="0", effect="REAL_PIC", alpha="0")
        etree.SubElement(pic, q("effects"))
        etree.SubElement(pic, q("sz"), width=str(cw), widthRelTo="ABSOLUTE", height=str(ch), heightRelTo="ABSOLUTE", protect="0")
        etree.SubElement(pic, q("pos"), treatAsChar="1", affectLSpacing="0", flowWithText="1", allowOverlap="0",
                         holdAnchorAndSO="0", vertRelTo="PARA", horzRelTo="PARA", vertAlign="TOP", horzAlign="LEFT",
                         vertOffset="0", horzOffset="0")
        etree.SubElement(pic, q("outMargin"), left="0", right="0", top="0", bottom="0")
        etree.SubElement(pic, q("shapeComment")).text = f"그림입니다.\n원본 그림의 이름: {name}\n원본 그림의 크기: 가로 {wpx}pixel, 세로 {hpx}pixel"
        etree.SubElement(r, q("t"))
        return p


FIG_FILES = {1: "v2/fig_graph.png", 2: "v2/fig_style.png", 3: "v2/fig_value.png", 4: "fig2_approval_handoff.png",
             5: "fig3_emotion_pair.png", 6: "v2/fig_compare.png"}
FIG_MAX_H = {1: 21000, 2: 16000, 3: 13000, 4: 9000, 5: 12500, 6: 21000}


# ---------------- 초안 읽기 ----------------
def blocks_from_md(text):
    """초안 → (종류, 값) 목록."""
    text = re.split(r"\n## (?:확인 필요|계획서 v7 대비)", text)[0]
    out, tbl = [], None
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("|"):
            cells = [clean(c) for c in s.strip("|").split("|")]
            if all(re.fullmatch(r":?-+:?", c) for c in cells):
                continue
            tbl = tbl or []
            tbl.append(cells)
            continue
        if tbl:
            out.append(("table", tbl)); tbl = None
        if not s or s.startswith(">") or s == "---" or re.fullmatch(r"\*\*\([^)]*\)\*\*", s):
            continue
        if s.startswith("# "):
            out.append(("h1", re.sub(r"\s*\(초안.*\)$", "", s[2:]).strip()))
        elif s.startswith("## "):
            out.append(("h2", clean(s[3:])))
        elif m := re.match(r"\*\*\[그림 (\d+)", s):
            out.append(("figure", int(m.group(1))))
        elif re.match(r"\*\*(그림|Fig\.) \d+\.", s):
            out.append(("figcap", clean(s)))
        elif re.match(r"\*\*(표|Table) \d+\.", s):
            out.append(("tblcap", clean(s)))
        else:
            out.append(("body", clean(s)))
    if tbl:
        out.append(("table", tbl))
    return out


def load_content():
    files = sorted(DRAFT.glob(f"0*_{DRAFT_VER}.md"))
    content = []
    for f in files[:4]:
        content += blocks_from_md(f.read_text(encoding="utf-8"))
    last = files[4].read_text(encoding="utf-8")
    abstract = re.search(r"## \[Abstract\].*?\n(.+?)\n\n\*\*Key word\*\*: (.+?)\n", last, re.S)
    parts = re.split(r"\n## ", last.split("## [Abstract]")[0])
    sec = {}
    for part in parts[1:]:
        head, _, body = part.partition("\n")
        sec[head.strip()] = body
    tail = [("h1", "Ⅴ. 결  론")] + blocks_from_md(sec["Ⅴ. 결론"])
    tail += [("h1", "References")] + [("ref", clean(l)) for l in sec["References"].splitlines() if l.startswith("[")]
    tail += [("h1", "AI 활용 내역")] + blocks_from_md(sec["AI 활용 내역"])
    tail += [("h1", "데모 유튜브 링크"), ("link", "https://youtu.be/vMJPRgpb-QU")]
    tail += [("h1", "소스코드 깃허브 링크"), ("link", "https://github.com/UkalipSloth/xr-gate")]
    return content + tail, clean(abstract.group(1)), clean(abstract.group(2))


def add_border_fills(xml):
    hdr = etree.fromstring(xml)
    bfs = hdr.find(".//hh:borderFills", namespaces=NS)
    HH = bfs.tag.split("}")[0][1:]
    hc = "http://www.hancom.co.kr/hwpml/2011/core"
    for bid, (tw, tc_, bw, bc, fill) in BF_NEW.items():
        bf = etree.SubElement(bfs, f"{{{HH}}}borderFill", id=bid, threeD="0", shadow="0", centerLine="NONE",
                              breakCellSeparateLine="0")
        etree.SubElement(bf, f"{{{HH}}}slash", type="NONE", Crooked="0", isCounter="0")
        etree.SubElement(bf, f"{{{HH}}}backSlash", type="NONE", Crooked="0", isCounter="0")
        etree.SubElement(bf, f"{{{HH}}}leftBorder", type="NONE", width="0.1 mm", color="#000000")
        etree.SubElement(bf, f"{{{HH}}}rightBorder", type="NONE", width="0.1 mm", color="#000000")
        etree.SubElement(bf, f"{{{HH}}}topBorder", type="SOLID", width=tw, color=tc_)
        etree.SubElement(bf, f"{{{HH}}}bottomBorder", type="SOLID", width=bw, color=bc)
        etree.SubElement(bf, f"{{{HH}}}diagonal", type="SOLID", width="0.1 mm", color="#000000")
        if fill:
            fb = etree.SubElement(bf, f"{{{hc}}}fillBrush")
            etree.SubElement(fb, f"{{{hc}}}winBrush", faceColor=fill, hatchColor="#000000", alpha="0")
    bfs.set("itemCnt", str(len(bfs)))
    return etree.tostring(hdr, xml_declaration=True, encoding="UTF-8", standalone=True)


# ---------------- 조립 ----------------
def build(template, out):
    zin = zipfile.ZipFile(template)
    sec = etree.fromstring(zin.read("Contents/section0.xml"))
    kids = list(sec)
    head = kids[:16]                 # 0: 구역·머리 표, 1~13: 제목·저자·초록, 14: Ⅰ. 서론, 15: 머리말·꼬리말
    for k in kids[16:]:
        sec.remove(k)

    set_text(head[1], TITLE_KR)
    set_text(head[2], TITLE_EN)
    set_text(head[5], AUTHORS)
    content, abstract, keywords = load_content()
    set_text(head[9], abstract)
    kw = head[11]
    runs = kw.findall(q("run"))
    label = "".join(runs[0].xpath("./hp:t//text()", namespaces=NS))
    set_text(kw, label)
    r = etree.SubElement(kw, q("run"), charPrIDRef=runs[1].get("charPrIDRef") if len(runs) > 1 else runs[0].get("charPrIDRef"))
    etree.SubElement(r, q("t")).text = keywords
    for el in head[15].xpath(".//hp:t", namespaces=NS):   # 머리말의 샘플 제목
        if el.text and SAMPLE_TITLE in el.text:
            el.text = el.text.replace(SAMPLE_TITLE, TITLE_KR)
    for p in head[1:15]:
        drop_lineseg(p)

    pics = Pictures()
    first_h1 = True
    prev = None
    for kind, val in content:
        if kind == "h1":
            if first_h1:            # 샘플의 'Ⅰ. 서  론' 문단을 그대로 씀
                first_h1 = False
                continue
            sec.append(para("body"))
            sec.append(para("h1", val))
            sec.append(para("blank"))
        elif kind == "h2":
            if prev not in ("h1",):
                sec.append(para("gap"))
            sec.append(para("h2", val))
        elif kind == "body":
            sec.append(para("body", val))
        elif kind == "figure":
            sec.append(para("gap"))
            sec.append(pics.add(FIGS / FIG_FILES[val], FIG_MAX_H.get(val)))
        elif kind in ("figcap", "tblcap"):
            if kind == "tblcap" and prev != "tblcap":
                sec.append(para("gap"))
            sec.append(caption(kind, val))
            if kind == "figcap" and val.startswith("Fig."):
                sec.append(para("gap"))
        elif kind == "table":
            sec.append(table(val))
            sec.append(para("gap"))
        elif kind == "ref":
            sec.append(para("ref", val))
        elif kind == "link":
            sec.append(para("link", val))
        prev = kind

    # 쓰지 않는 샘플 그림 제거, 새 그림 추가
    used = set(sec.xpath("//hc:img/@binaryItemIDRef", namespaces=NS))
    hpf = etree.fromstring(zin.read("Contents/content.hpf"))
    OPF = "http://www.idpf.org/2007/opf/"
    manifest = hpf.find(f"{{{OPF}}}manifest")
    drop = []
    for item in list(manifest):
        iid, href = item.get("id"), item.get("href")
        if href.startswith("BinData/") and iid not in used:
            manifest.remove(item); drop.append(href)
    for bid, href, _ in pics.items:
        etree.SubElement(manifest, f"{{{OPF}}}item", id=bid, href=href, **{"media-type": "image/png", "isEmbeded": "1"})

    with zipfile.ZipFile(out, "w") as zout:
        for info in zin.infolist():
            if info.filename in drop:
                continue
            if info.filename == "Contents/section0.xml":
                data = etree.tostring(sec, xml_declaration=True, encoding="UTF-8", standalone=True)
            elif info.filename == "Contents/header.xml":
                data = add_border_fills(zin.read(info.filename))
            elif info.filename == "Contents/content.hpf":
                data = etree.tostring(hpf, xml_declaration=True, encoding="UTF-8", standalone=True)
            else:
                data = zin.read(info.filename)
            zout.writestr(info, data)
        for _, href, data in pics.items:
            zout.writestr(zipfile.ZipInfo(href, date_time=(2026, 12, 3, 0, 0, 0)), data, compress_type=zipfile.ZIP_DEFLATED)
    print("saved", out, "| blocks", len(content), "| pictures", len(pics.items), "| removed sample images", len(drop))


if __name__ == "__main__":
    build(sys.argv[1], sys.argv[2])
