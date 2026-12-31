# -*- coding: utf-8 -*-
"""任务 4：参考文献核验与开放获取 PDF 下载

流程
----
1) 用 Crossref API 按标题检索，只保留标题高度匹配的记录（作者/年份/期刊/卷期/页码/DOI 全部取自 Crossref，不手工填写）
2) 用 Unpaywall API 查是否有合法开放获取 PDF，有则下载到 refs/，命名「作者-年份-短标题.pdf」
3) 未检索到或未匹配的条目写入 refs_unverified.csv，不进入正式文献表

输出
----
data/clean/tables/refs.csv
data/clean/tables/refs_unverified.csv
refs/*.pdf
"""
import difflib
import json
import os
import re
import time

import pandas as pd
import requests

from _common import CLEAN, ROOT, log

TAB = os.path.join(CLEAN, "tables")
REFS = os.path.join(ROOT, "refs")
os.makedirs(TAB, exist_ok=True)
os.makedirs(REFS, exist_ok=True)

UA = {"User-Agent": "ref-check/1.0 (mailto:student@example.edu)"}
UA_PDF = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                        "(KHTML, like Gecko) Chrome/120.0 Safari/537.36",
          "Accept": "application/pdf,*/*"}
EMAIL = "student@example.edu"

CANDIDATES = [
    # 转债定价
    ("A Contingent-Claims Valuation of Convertible Securities", "en"),
    ("Analyzing Convertible Bonds Brennan Schwartz Journal of Financial and Quantitative Analysis", "en"),
    ("Valuing Convertible Bonds with Credit Risk", "en"),
    # 彩票型偏好
    ("Stocks as Lotteries: The Implications of Probability Weighting for Security Prices American Economic Review", "en"),
    ("Who Gambles in the Stock Market", "en"),
    ("Maxing Out: Stocks as Lotteries and the Cross-Section of Expected Returns Journal of Financial Economics", "en"),
    # 涨跌幅限制
    ("Price Limit Performance: Evidence from the Tokyo Stock Exchange", "en"),
    ("Price limits and stock market volatility", "en"),
    # 散户行为
    ("Do Retail Trades Move Markets", "en"),
]


def norm(s):
    return re.sub(r"[^0-9a-z\u4e00-\u9fff]+", "", str(s).lower())


def crossref(title, retries=3):
    url = "https://api.crossref.org/works"
    params = {"query.bibliographic": title, "rows": 5, "mailto": EMAIL,
              "select": "DOI,title,author,issued,container-title,volume,issue,page,type,link"}
    for i in range(retries):
        try:
            r = requests.get(url, params=params, headers=UA, timeout=40)
            if r.status_code == 200:
                items = r.json()["message"]["items"]
                best, best_score = None, 0
                for it in items:
                    t = (it.get("title") or [""])[0]
                    s = difflib.SequenceMatcher(None, norm(t), norm(title)).ratio()
                    if s > best_score:
                        best, best_score = it, s
                return best, best_score
            time.sleep(5 * (i + 1))
        except Exception:
            time.sleep(5 * (i + 1))
    raise RuntimeError("crossref failed")


def unpaywall(doi):
    try:
        r = requests.get(f"https://api.unpaywall.org/v2/{doi}",
                         params={"email": EMAIL}, timeout=40)
        if r.status_code != 200:
            return None
        j = r.json()
        loc = j.get("best_oa_location") or {}
        return loc.get("url_for_pdf") or loc.get("url")
    except Exception:
        return None


def short_title(t, n=24):
    t = re.sub(r"[^\w\u4e00-\u9fff ]", "", t)
    return "_".join(t.split()[:5])[:n]


def main():
    rows, bad = [], []
    for title, lang in CANDIDATES:
        time.sleep(2.0)
        try:
            it, score = crossref(title)
        except Exception as e:
            log(f"  Crossref 失败 {title[:40]}: {type(e).__name__}")
            bad.append({"检索标题": title, "原因": f"检索失败 {type(e).__name__}"})
            continue
        if it is None or score < 0.80:
            log(f"  未匹配 ({score:.2f}) {title[:40]}")
            bad.append({"检索标题": title, "原因": f"Crossref 无高置信匹配 (sim={score:.2f})"})
            continue
        au = it.get("author") or []
        a1 = (au[0].get("family") or au[0].get("name") or "") if au else ""
        yr = (it.get("issued", {}).get("date-parts") or [[None]])[0][0]
        rec = {
            "题目": (it.get("title") or [""])[0],
            "第一作者": a1,
            "全部作者": "; ".join((a.get("family") or a.get("name") or "") for a in au),
            "年份": yr,
            "期刊": (it.get("container-title") or [""])[0],
            "卷": it.get("volume", ""),
            "期": it.get("issue", ""),
            "页码": it.get("page", ""),
            "DOI": it.get("DOI", ""),
            "匹配度": round(score, 3),
            "PDF": "",
        }
        pdf = unpaywall(rec["DOI"]) if rec["DOI"] else None
        if pdf:
            fn = f"{a1}-{yr}-{short_title(rec['题目'])}.pdf"
            fp = os.path.join(REFS, fn)
            try:
                rr = requests.get(pdf, headers=UA_PDF, timeout=120)
                if rr.status_code == 200 and len(rr.content) > 20000:
                    with open(fp, "wb") as f:
                        f.write(rr.content)
                    rec["PDF"] = fn
                    log(f"  下载成功 {fn}")
                else:
                    log(f"  PDF 不可用({rr.status_code}) {rec['DOI']}")
            except Exception as e:
                log(f"  PDF 下载失败 {rec['DOI']} {type(e).__name__}")
        rows.append(rec)
        log(f"  OK {score:.2f} | {a1} {yr} | {rec['期刊']} {rec['卷']}({rec['期']}) {rec['页码']}")

    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(TAB, "refs.csv"), index=False, encoding="utf-8-sig")
    pd.DataFrame(bad).to_csv(os.path.join(TAB, "refs_unverified.csv"),
                             index=False, encoding="utf-8-sig")
    print(df.to_string(index=False))
    print(f"\n核验通过 {len(df)} 条，未通过 {len(bad)} 条，PDF {df['PDF'].ne('').sum() if len(df) else 0} 份")


if __name__ == "__main__":
    main()
