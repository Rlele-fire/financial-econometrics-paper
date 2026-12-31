# -*- coding: utf-8 -*-
"""步骤 4：合并三个来源，构造日度面板与核心变量

输出
----
data/clean/panel_daily.parquet   券-日面板（原始变量）
data/clean/desc_stats.csv        描述统计
data/clean/panel_coverage.csv    每券覆盖情况
"""
import glob
import os

import numpy as np
import pandas as pd

from _common import CLEAN, RAW, log

EVENT = pd.Timestamp("2022-08-01")   # 沪深可转债交易新规实施日


def read_bond(code):
    fp = os.path.join(RAW, "cache", "bond", f"{code}.csv")
    if not os.path.exists(fp):
        return None
    d = pd.read_csv(fp)
    if d.empty:
        return None
    d["date"] = pd.to_datetime(d["date"])
    return d.rename(columns={"open": "b_open", "high": "b_high", "low": "b_low",
                             "close": "b_close", "volume": "b_vol"})


def read_stock(code):
    fp = os.path.join(RAW, "cache", "stock", f"{code}.csv")
    if not os.path.exists(fp):
        return None
    d = pd.read_csv(fp)
    if d.empty:
        return None
    d["date"] = pd.to_datetime(d["date"])
    return d.rename(columns={"open": "s_open", "high": "s_high", "low": "s_low",
                             "close": "s_close", "volume": "s_vol", "amount": "s_amt",
                             "outstanding_share": "s_float", "turnover": "s_turn"})


def main():
    lst = pd.read_csv(os.path.join(RAW, "cb_list.csv"), dtype={"债券代码": str, "正股代码": str})
    lst["正股代码"] = lst["正股代码"].str.zfill(6)
    lst["上市时间"] = pd.to_datetime(lst["上市时间"], errors="coerce")
    info = lst.set_index("债券代码")[["债券简称", "正股代码", "正股简称", "发行规模",
                                     "信用评级", "上市时间", "申购日期"]]

    val = pd.read_csv(os.path.join(RAW, "cb_valuation.csv"), dtype={"代码": str})
    if not val.empty:
        val["date"] = pd.to_datetime(val["日期"])
        val = val.drop(columns=["日期", "债券简称"])

    frames, cov = [], []
    for fp in sorted(glob.glob(os.path.join(RAW, "cache", "bond", "*.csv"))):
        code = os.path.basename(fp)[:-4]
        b = read_bond(code)
        if b is None or code not in info.index:
            continue
        scode = info.loc[code, "正股代码"]
        s = read_stock(scode)
        d = b.merge(s, on="date", how="inner") if s is not None else b
        if not val.empty:
            d = d.merge(val[val["代码"] == code].drop(columns=["代码"]), on="date", how="left")
        d["code"] = code
        d["scode"] = scode
        frames.append(d)
        cov.append({"债券代码": code, "正股代码": scode, "n_days": len(d),
                    "start": d["date"].min(), "end": d["date"].max(),
                    "val_cover": d["转股价值"].notna().mean() if "转股价值" in d else np.nan})

    p = pd.concat(frames, ignore_index=True)
    p = p.merge(info.reset_index().rename(columns={"债券代码": "code"}), on="code", how="left")
    p = p[p["b_vol"] > 0].copy()
    p = p.sort_values(["code", "date"]).reset_index(drop=True)

    g = p.groupby("code", group_keys=False)
    # ---- 转债侧 ----
    p["b_ret"] = g["b_close"].transform(lambda x: np.log(x).diff())
    p["b_close_lag"] = g["b_close"].shift(1)
    p["ampl"] = (p["b_high"] - p["b_low"]) / p["b_close_lag"]
    p["b_amt"] = p["b_vol"] * p["b_close"] / 1e8          # 亿元（volume 单位为张）
    p["ln_amt"] = np.log(p["b_amt"].replace(0, np.nan))
    p["turn"] = p["b_vol"] / (p["发行规模"] * 1e6)          # 发行规模亿元 -> 张
    p["rv20"] = g["b_ret"].transform(lambda x: x.rolling(20, min_periods=15).std() * np.sqrt(252))
    p["pct_chg"] = g["b_close"].transform(lambda x: x.pct_change() * 100)
    p["age"] = (p["date"] - p["上市时间"]).dt.days
    # ---- 正股侧 ----
    if "s_close" in p:
        p["s_ret"] = g["s_close"].transform(lambda x: np.log(x).diff())
        p["s_rv20"] = g["s_ret"].transform(
            lambda x: x.rolling(20, min_periods=15).std() * np.sqrt(252))
        p["mcap"] = p["s_close"] * p["s_float"] / 1e8                    # 流通市值（亿元）
        p["ln_mcap"] = np.log(p["mcap"].replace(0, np.nan))
        p["s_turn_pct"] = p["s_turn"] * 100
        p["comove60"] = g.apply(
            lambda d: d["b_ret"].rolling(60, min_periods=30).corr(d["s_ret"]))
    # ---- 估值侧 ----
    if "转股价值" in p:
        p["prem_cv"] = p["转股溢价率"]
        p["prem_bv"] = p["纯债溢价率"]
        p["dev"] = p["b_close"] / p[["转股价值", "纯债价值"]].max(axis=1) - 1
        p["dh"] = ((p["b_close"] >= 130) & (p["prem_cv"] >= 50)).astype(float)
        p.loc[p["prem_cv"].isna(), "dh"] = np.nan
    p["post"] = (p["date"] >= EVENT).astype(int)

    p.to_parquet(os.path.join(CLEAN, "panel_daily.parquet"), index=False)
    pd.DataFrame(cov).to_csv(os.path.join(CLEAN, "panel_coverage.csv"),
                             index=False, encoding="utf-8-sig")

    keys = [c for c in ["b_close", "b_ret", "ampl", "b_amt", "turn", "rv20",
                        "s_ret", "s_rv20", "mcap", "s_turn_pct", "comove60",
                        "转股价值", "纯债价值", "prem_cv", "prem_bv", "dev", "dh"] if c in p]
    desc = p[keys].describe().T
    desc["missing"] = p[keys].isna().mean()
    desc.to_csv(os.path.join(CLEAN, "desc_stats.csv"), encoding="utf-8-sig")
    log(f"panel rows={len(p)} bonds={p['code'].nunique()} "
        f"dates={p['date'].min().date()}~{p['date'].max().date()} -> panel_daily.parquet")


if __name__ == "__main__":
    main()
