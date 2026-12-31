# -*- coding: utf-8 -*-
"""第二轮：抽取每篇 PDF 的元数据证据（年/期/页）与摘要、结论片段，供人工核对引用。"""
import re
import unicodedata
from pathlib import Path

import pymupdf

REF = Path(r"D:\Works\金融计量学\refs")
FILES = sorted(REF.glob("*.pdf"))


def fullwidth2half(s: str) -> str:
    out = []
    for ch in s:
        o = ord(ch)
        if 0xFF01 <= o <= 0xFF5E:
            out.append(chr(o - 0xFEE0))
        elif ch == "\u3000":
            out.append(" ")
        else:
            out.append(ch)
    return unicodedata.normalize("NFKC", "".join(out))


def alltext(p):
    return "\n".join(pg.get_text("text") for pg in pymupdf.open(p))


def grab(text, start_pat, n=420):
    m = re.search(start_pat, text)
    if not m:
        return ""
    seg = re.sub(r"[ \t\u3000]+", "", text[m.end():m.end() + n * 2])
    return re.sub(r"\n+", " ", seg)[:n]


for f in FILES:
    t = fullwidth2half(alltext(f))
    print("#" * 78)
    print("FILE:", f.name, "| pages:", pymupdf.open(f).page_count)
    years = sorted(set(re.findall(r"(?<!\d)(20[0-2]\d)(?!\d)", t)))
    issues = sorted(set(re.findall(r"第\s*(\d{1,2})\s*期", t)))
    ranges = sorted(set(re.findall(r"(?<!\d)(\d{1,3}\s*[-—－]\s*\d{1,3})(?!\d)", t)))[:8]
    print("年份:", years, "| 第N期:", issues[:8], "| 页范围:", ranges)
    print("摘要:", grab(t, r"(内容提要|摘\s*要)[:：]?", 330))
    conc = grab(t, r"(六|五|七|四)?[、.]?\s*结\s*论(与|和)?(政策|启示|建议)?[:：]?", 380)
    print("结论:", conc)
