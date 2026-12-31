# -*- coding: utf-8 -*-
"""收尾：用 Crossref 的 DOI 记录替换 Bali 的 NBER 工作论文版，并整理未核验清单"""
import os

import pandas as pd
import requests

from _common import CLEAN

TAB = os.path.join(CLEAN, "tables")
H = {"User-Agent": "ref-check/1.0 (mailto:student@example.edu)"}

refs = pd.read_csv(os.path.join(TAB, "refs.csv"), dtype=str).fillna("")

# 1) Bali et al. 的正式发表版（JFE 2011）
doi = "10.1016/j.jfineco.2010.08.014"
it = requests.get(f"https://api.crossref.org/works/{doi}", headers=H, timeout=40).json()["message"]
au = "; ".join(a.get("family", "") for a in it.get("author", []))
new = {"题目": (it.get("title") or [""])[0], "第一作者": it["author"][0].get("family", ""),
       "全部作者": au, "年份": str((it.get("issued", {}).get("date-parts") or [[""]])[0][0]),
       "期刊": (it.get("container-title") or [""])[0], "卷": it.get("volume", ""),
       "期": it.get("issue", ""), "页码": it.get("page", ""), "DOI": it.get("DOI", ""),
       "匹配度": "1.000", "PDF": ""}
mask = refs["第一作者"].str.upper() == "BALI"
if mask.any():
    refs.loc[mask, list(new.keys())] = list(new.values())
else:
    refs = pd.concat([refs, pd.DataFrame([new])], ignore_index=True)

refs["核验来源"] = "Crossref API (api.crossref.org)"
refs = refs.sort_values("年份").reset_index(drop=True)
refs.to_csv(os.path.join(TAB, "refs.csv"), index=False, encoding="utf-8-sig")

# 2) 未核验清单（含中文文献候选，需人工在知网/维普核对，不写入正式文献表）
bad = pd.read_csv(os.path.join(TAB, "refs_unverified.csv"), dtype=str).fillna("") \
    if os.path.exists(os.path.join(TAB, "refs_unverified.csv")) else pd.DataFrame()
extra = pd.DataFrame([
    {"检索标题": "Analyzing Convertible Bonds (Brennan & Schwartz)",
     "原因": "Crossref 未收录该 JFQA 旧刊条目（仅 JSTOR 有），需人工核对页码/DOI"},
    {"检索标题": "中国可转债市场定价效率研究",
     "原因": "Crossref 无中文期刊覆盖，需在知网/万方按题名核对作者、年份、卷期、页码"},
    {"检索标题": "可转换公司债券管理办法（2021）相关监管研究",
     "原因": "政策文件本身可引用，但对应的中文实证文献需人工核对"},
    {"检索标题": "涨跌幅限制/磁吸效应（中文顶刊）",
     "原因": "Crossref 无匹配，需人工在知网核对"},
    {"检索标题": "投资者适当性管理（中文顶刊）",
     "原因": "Crossref 无匹配，需人工在知网核对"},
])
out = pd.concat([bad[["检索标题", "原因"]], extra], ignore_index=True).drop_duplicates("检索标题")
out.to_csv(os.path.join(TAB, "refs_unverified.csv"), index=False, encoding="utf-8-sig")

pd.set_option("display.width", 250)
print(refs[["第一作者", "年份", "期刊", "卷", "期", "页码", "DOI"]].to_string(index=False))
print(f"\n正式文献 {len(refs)} 条；未核验 {len(out)} 条")
print(out.to_string(index=False))
