# -*- coding: utf-8 -*-
"""补充核验：Bali et al.(JFE 2011) 与 Brennan & Schwartz(1980) 的正式发表版"""
import requests

H = {"User-Agent": "ref-check/1.0 (mailto:student@example.edu)"}
QUERIES = [
    ("Maxing Out: Stocks as Lotteries and the Cross-Section of Expected Returns", "Journal of Financial Economics"),
    ("Analyzing Convertible Bonds", "Journal of Financial and Quantitative Analysis"),
]
for title, jour in QUERIES:
    r = requests.get("https://api.crossref.org/works",
                     params={"query.bibliographic": title, "rows": 8,
                             "mailto": "student@example.edu",
                             "select": "DOI,title,author,issued,container-title,volume,issue,page"},
                     headers=H, timeout=40)
    items = r.json()["message"]["items"]
    print("=" * 70)
    print(title)
    for it in items:
        j = (it.get("container-title") or [""])[0]
        if jour.lower()[:12] not in j.lower():
            continue
        au = "; ".join(a.get("family", "") for a in (it.get("author") or []))
        print(f"  {au} | {(it.get('issued',{}).get('date-parts') or [[None]])[0][0]} | {j} "
              f"{it.get('volume')}({it.get('issue')}) {it.get('page')} | {it.get('DOI')} | "
              f"{(it.get('title') or [''])[0][:60]}")
