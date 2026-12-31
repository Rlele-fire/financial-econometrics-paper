# -*- coding: utf-8 -*-
"""整理 refs/ 下的文献 PDF：统一命名、抽取首页字段、与 refs_cn.csv 逐字段核对。"""
import csv
import re
import shutil
from pathlib import Path

import pymupdf

ROOT = Path(r"D:\Works\金融计量学")
REF = ROOT / "refs"
TXT = ROOT / "data" / "clean" / "tables" / "refs_txt"
TXT.mkdir(parents=True, exist_ok=True)

# 序号 -> (新文件名, 短标题关键词)
MANIFEST = {
    1: ("郑振龙-2004-中国可转换债券定价研究.pdf", "中国可转换债券定价研究"),
    2: ("蒋彧-2021-可转换公司债券申购和收益的影响因素研究.pdf", "可转换公司债券申购和收益"),
    3: ("李汉军-2014-中国可转债折价成因分析.pdf", "中国可转债折价成因"),
    4: ("曾蓓蓓-2020-深市可转债市场发展及运行情况分析.pdf", "深市可转债市场发展"),
    5: ("张政-2022-浅析可转债新规对市场的影响.pdf", "浅析可转债新规"),
    6: ("顾明-2022-交易限制与股票市场定价效率.pdf", "交易限制与股票市场定价效率"),
    7: ("赵家悦-2024-涨跌停制度变革、股票流动性与资本市场表现.pdf", "涨跌停制度变革"),
    8: ("李超-2005-中国股市涨跌停板对投资者交易行为的影响.pdf", "中国股市涨跌停板对投资者交易行为"),
    9: ("徐冬根-2016-法律社会学语境下新三板投资者准入限制.pdf", "法律社会学语境下新三板"),
    10: ("吴艳梅-2017-互联网金融投资者准入制度的经济分析.pdf", "互联网金融投资者准入制度"),
}

rows = list(csv.DictReader((ROOT / "data/clean/tables/refs_cn.csv").open(encoding="utf-8-sig")))


def norm(s: str) -> str:
    """去掉空白与常见分隔符，便于做包含判断。"""
    return re.sub(r"[\s\-—－_·,，、.。:：;；()（）\[\]【】“”\"'《》]", "", s)


def find_pdf(kw: str):
    cands = [p for p in REF.glob("*.pdf") if norm(kw) in norm(p.stem)]
    return cands[0] if cands else None


def page_text(pdf, i):
    try:
        return pdf[i].get_text("text")
    except Exception:
        return ""


report = []
for r in rows:
    idx = int(r["序号"])
    newname, kw = MANIFEST[idx]
    src = find_pdf(kw)
    if src is None:
        report.append((idx, "缺文件", "", ""))
        continue
    dst = REF / newname
    if src.name != newname:
        shutil.move(str(src), str(dst))
    pdf = pymupdf.open(dst)
    head = page_text(pdf, 0)
    last = page_text(pdf, pdf.page_count - 1)
    (TXT / f"{idx:02d}.txt").write_text(
        "\n\n=====PAGE1=====\n" + head + "\n\n=====LAST=====\n" + last, encoding="utf-8"
    )
    n = norm(head)
    authors = [a for a in r["作者"].split(";") if a]
    miss = [a for a in authors if norm(a) not in n]
    checks = {
        "题名": norm(r["题名"])[:18] in n,
        "年份": r["年份"] in n,
        "期号": bool(re.search(rf"(第)?{r['期号']}\s*期", head)) or f"({r['期号']})" in head,
        "起始页": r["页码"].split("-")[0].split(",")[0] in head,
        "作者": not miss,
    }
    report.append((idx, dst.name, pdf.page_count, checks, miss))

print(f"{'#':<3}{'文件':<52}{'页':<5}字段核对")
for item in report:
    if item[1] == "缺文件":
        print(f"{item[0]:<3}{'— 未找到 PDF —':<52}")
        continue
    idx, name, pages, checks, miss = item
    flags = " ".join(f"{k}{'✓' if v else '✗'}" for k, v in checks.items())
    extra = f" 缺作者:{miss}" if miss else ""
    print(f"{idx:<3}{name[:50]:<52}{pages:<5}{flags}{extra}")
