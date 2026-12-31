# -*- coding: utf-8 -*-
"""数据质量核验：单位、缺失、覆盖、溢价率公式一致性"""
import os

import numpy as np
import pandas as pd

from _common import RAW, log

lst = pd.read_csv(os.path.join(RAW, "cb_list.csv"), dtype={"债券代码": str, "正股代码": str})
val = pd.read_csv(os.path.join(RAW, "cb_valuation.csv"), dtype={"代码": str})

print("== 估值表 ==")
print("rows", len(val), "bonds", val["代码"].nunique(),
      "dates", val["日期"].min(), "~", val["日期"].max())
print("缺失率:", val[["收盘价", "转股价值", "纯债价值", "转股溢价率"]].isna().mean().round(4).to_dict())

# 溢价率公式一致性：SWAPOR ?= FCLOSE/SWAPVALUE - 1
v = val.dropna(subset=["收盘价", "转股价值", "转股溢价率"])
v = v[v["转股价值"] > 0]
calc = (v["收盘价"] / v["转股价值"] - 1) * 100
diff = (calc - v["转股溢价率"]).abs()
print(f"溢价率公式核验: n={len(v)} 中位误差={diff.median():.4f}pct  95分位={diff.quantile(.95):.4f}pct")

# 与新浪日线收盘价对比（取一只券）
import glob
for code in ["113524", "123111", "128009"]:
    fp = os.path.join(RAW, "cache", "bond", f"{code}.csv")
    if not os.path.exists(fp):
        continue
    s = pd.read_csv(fp)
    s["日期"] = s["date"]
    b = val[val["代码"] == code][["日期", "收盘价"]]
    m = s.merge(b, on="日期")
    e = (m["close"] - m["收盘价"]).abs()
    print(f"{code}: 新浪 vs 东财 收盘价 n={len(m)} 最大差={e.max():.3f} 中位差={e.median():.3f}")

# 换手率量级检验
print("\n== 换手率量级（volume 单位=张 的假设检验）==")
for code in ["113524", "123111", "110055"]:
    fp = os.path.join(RAW, "cache", "bond", f"{code}.csv")
    if not os.path.exists(fp):
        continue
    s = pd.read_csv(fp)
    size = lst.loc[lst["债券代码"] == code, "发行规模"].iloc[0]      # 亿元
    turn = s["volume"] / (size * 1e6)                              # 张/张
    print(f"{code} 发行规模={size}亿  n={len(s)}  换手中位={turn.median():.3%} "
          f"95分位={turn.quantile(.95):.2%} 最大={turn.max():.2%}")

print("\n== 估值表按年份覆盖 ==")
val["y"] = pd.to_datetime(val["日期"]).dt.year
print(val.groupby("y").agg(rows=("代码", "size"), bonds=("代码", "nunique")).to_string())
