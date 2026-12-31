# -*- coding: utf-8 -*-
"""步骤 1：构建可转债基础池 bond_cb_list_em -> data/raw/cb_list.csv
不依赖任何 token，仅访问东方财富公开接口。"""
import os
import time

import pandas as pd

import akshare as ak

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
os.makedirs(RAW, exist_ok=True)


def fetch(retries=3, wait=20):
    for i in range(retries):
        try:
            return ak.bond_cb_list_em()
        except Exception as e:
            print(f"  第{i + 1}次失败: {type(e).__name__}: {e}")
            time.sleep(wait)
    raise RuntimeError("bond_cb_list_em 多次失败")


def main():
    df = fetch()
    out = os.path.join(RAW, "cb_list.csv")
    df.to_csv(out, index=False, encoding="utf-8-sig")
    print(f"saved {out}  rows={len(df)}")

    df["上市时间"] = pd.to_datetime(df["上市时间"], errors="coerce")
    df["申购日期"] = pd.to_datetime(df["申购日期"], errors="coerce")
    lb = df.dropna(subset=["上市时间"]).copy()
    print("\n== 上市年份分布 ==")
    print(lb["上市时间"].dt.year.value_counts().sort_index().to_string())
    print(f"\n有上市日期的券数: {len(lb)}")
    print(f"2019-01-01 ~ 2025-12-31 上市: {((lb['上市时间'] >= '2019-01-01') & (lb['上市时间'] <= '2025-12-31')).sum()}")
    print(f"2022-08-01 前上市: {(lb['上市时间'] < '2022-08-01').sum()}")
    print("\n== 关键字段缺失率 ==")
    for c in ["转股价", "正股代码", "信用评级", "发行规模", "上市时间"]:
        print(f"{c}: {df[c].isna().mean():.3%}")
    print("\n== 代码前缀分布（区分沪深）==")
    print(df["债券代码"].astype(str).str[:2].value_counts().to_string())


if __name__ == "__main__":
    main()
