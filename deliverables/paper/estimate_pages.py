"""HWPX 쪽수 어림 (한글 없이). 글자 폭·줄 간격·표·그림 높이로 2단 높이를 합산한다. 오차 ±0.3쪽 정도."""
import math, sys, zipfile
from lxml import etree
HP = "http://www.hancom.co.kr/hwpml/2011/paragraph"; HH = "http://www.hancom.co.kr/hwpml/2011/head"
NS = {'hp': HP, 'hh': HH}
z = zipfile.ZipFile(sys.argv[1])
hdr = etree.fromstring(z.read('Contents/header.xml'))
ch = {c.get('id'): int(c.get('height')) for c in hdr.iterfind('.//hh:charPr', NS)}
pp = {}
for p in hdr.iterfind('.//hh:paraPr', NS):
    ls = p.find('.//hh:lineSpacing', NS); pp[p.get('id')] = int(ls.get('value')) if ls is not None else 160
sec = etree.fromstring(z.read('Contents/section0.xml'))
COL, COLH = 22960, 65198
def em(t):
    return sum(1 if ord(c) >= 0x1100 else (0.33 if c == ' ' else 0.55) for c in t)
def para_h(p, width):
    runs = p.findall('hp:run', NS)
    text = ''.join(''.join(r.xpath('.//hp:t//text()', namespaces=NS)) for r in runs
                   if r.find('.//hp:tbl', NS) is None and r.find('.//hp:pic', NS) is None)
    size = max([ch.get(r.get('charPrIDRef'), 1000) for r in runs] or [1000])
    lsp = pp.get(p.get('paraPrIDRef'), 160) / 100
    return max(1, math.ceil(em(text) * size / (width * 0.97))) * size * lsp
total = 0
for p in list(sec)[1:]:
    tbl, pic = p.find('.//hp:tbl', NS), p.find('.//hp:pic', NS)
    if tbl is not None and p.getparent() is sec and len(p.findall('.//hp:tbl', NS)) and 'header' not in p.get('id', ''):
        if p is list(sec)[15]:
            continue  # 머리말·꼬리말
        h = 300
        for tr in tbl.findall('hp:tr', NS):
            rh = 0
            for tc in tr.findall('hp:tc', NS):
                w = int(tc.find('hp:cellSz', NS).get('width')) - 680
                m = tc.find('hp:cellMargin', NS)
                pad = int(m.get('top')) + int(m.get('bottom')) if m is not None else 226
                rh = max(rh, sum(para_h(cp, w) for cp in tc.findall('.//hp:p', NS)) + pad)
            h += rh
    elif pic is not None:
        h = int(pic.find('hp:sz', NS).get('height')) + 300
    else:
        h = para_h(p, COL)
    total += h
print(f"단 높이 합 {total / COLH:.2f}단 → 약 {total / COLH / 2:.2f}쪽")
