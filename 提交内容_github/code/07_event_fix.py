# -*- coding: utf-8 -*-
"""任务 1①：转股溢价率平行趋势诊断与三种事件研究设定

设定
----
S1 基准   ：20 交易日/格，窗口 ±8 格，基准期 = -1 格
S2 2021 基准：按半年划格（2019H1~2025H2），基准期 = 2021 全年
S3 剔除抢跑期：丢弃 2022-05-01~2022-07-31，再按 S1 做

输出：data/clean/tables/eventstudy_*.csv、data/clean/figs/es_*.png
"""
import os

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt

matplotlib.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
matplotlib.rcParams["axes.unicode_minus"] = False

from _common import CLEAN, log
from _fe import CTRL, EVENT, RUNUP, feols, feols_trend, load_panel, wald

TAB = os.path.join(CLEAN, "tables")
FIG = os.path.join(CLEAN, "figs")
os.makedirs(TAB, exist_ok=True)
os.makedirs(FIG, exist_ok=True)

DEPS = {"turn": "换手率", "ampl": "日内振幅", "rv20": "20日已实现波动", "prem_cv": "转股溢价率"}


def es_bins(p, bin_days=20, lo=-8, hi=8, base=-1):
    dates = np.sort(p["date"].unique())
    pos = {d: i for i, d in enumerate(dates)}
    ev = int(np.searchsorted(dates, np.datetime64(EVENT)))
    p = p.copy()
    p["rel"] = (((p["date"].map(pos) - ev) // bin_days).astype(int))
    p = p[(p["rel"] >= lo) & (p["rel"] <= hi)]
    dum = pd.get_dummies(p["rel"], prefix="rel").astype(float)
    p = pd.concat([p.reset_index(drop=True), dum.reset_index(drop=True)], axis=1)
    cols = [c for c in dum.columns if c.startswith("rel_")]
    for c in cols:
        p["expo_" + c] = p["expo"] * p[c]
    xs = [c for c in p.columns if c.startswith("expo_rel_") and c != f"expo_rel_{base}"]
    return p, xs, [c for c in xs if c.endswith(tuple([f"_{k}" for k in range(lo, 0)]))]


def es_halfyear(p, base_period=202102):
    """半年格事件研究：只以 2021H2 为基准期，2021H1 与 2026 年各格均单独报出

    改革前联合检验只纳入 2019H1—2021H1（常态区间）；2022H1 是抢跑期，
    单独报系数、不并入检验，避免把政策预期当成事前趋势的证据。
    """
    p = p.copy()
    p["hy"] = p["date"].dt.year * 100 + np.where(p["date"].dt.month <= 6, 1, 2)
    p = p[(p["hy"] >= 201901) & (p["hy"] <= 202602)]
    dum = pd.get_dummies(p["hy"], prefix="hy").astype(float)
    p = pd.concat([p.reset_index(drop=True), dum.reset_index(drop=True)], axis=1)
    cols = [c for c in dum.columns if c.startswith("hy_")]
    for c in cols:
        p["expo_" + c] = p["expo"] * p[c]
    bases = [f"expo_hy_{base_period}"]
    xs = [c for c in p.columns if c.startswith("expo_hy_") and c not in bases]
    pre = [c for c in xs if int(c.split("_")[-1]) < 202201]
    return p, xs, pre


def run(tag, p, xs, pre_names, label_map=None, trend=False):
    rows, recs = [], []
    for y, lab in DEPS.items():
        if p[y].notna().sum() < 5000:
            continue
        if trend:
            full = feols_trend(p, y, xs + CTRL)
        else:
            full = feols(p, y, xs + CTRL)
        r = full[full["var"].isin(xs)].copy()
        r["k"] = r["var"].str.rsplit("_", n=1).str[-1].astype(int)
        if label_map:
            r["k_label"] = r["k"].map(label_map)
        if pre_names:
            q, dfq, pq = wald(full, pre_names)
        else:
            q, dfq, pq = np.nan, 0, np.nan
        recs.append({"设": tag, "被解释变量": lab, "N": full.attrs["n"],
                     "改革前联合检验 chi2": q, "df": dfq, "p值": pq})
        r["dep"] = lab
        r["设"] = tag
        rows.append(r)
        log(f"  [{tag}] {lab:10s} N={full.attrs['n']}  pre-trend chi2={q:.2f} p={pq:.4f}")
    return pd.concat(rows, ignore_index=True), pd.DataFrame(recs)


def plot(es, tag, fname):
    fig, axes = plt.subplots(2, 2, figsize=(11, 7))
    for ax, (dep, lab) in zip(axes.ravel(), DEPS.items()):
        r = es[es["dep"] == lab].sort_values("k")
        if r.empty:
            ax.axis("off")
            continue
        ax.axhline(0, color="grey", lw=0.8)
        ax.axvline(0, color="red", lw=0.8, ls="--")
        ax.errorbar(r["k"], r["coef"], yerr=1.96 * r["se"], fmt="o-", ms=4, lw=1)
        ax.set_title(lab)
        ax.set_xlabel("event time (bin)")
    fig.suptitle(f"Event study — {tag}, exposure-weighted")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, fname), dpi=140)
    plt.close(fig)


def main():
    p = load_panel()
    log(f"sample rows={len(p)} bonds={p['code'].nunique()}")

    # S1 基准
    d1, xs1, pre1 = es_bins(p)
    es1, t1 = run("S1_基准20日格", d1, xs1, pre1)
    plot(es1, "S1 20-day bins (base = bin -1)", "es_s1_base.png")

    # S2 半年格，基准期只取 2021H2（2021H1 与 2026 年各格单独报出）
    d2, xs2, pre2 = es_halfyear(p)
    es2, t2 = run("S2_2021基准半年格", d2, xs2, pre2)
    es2["k"] = es2["var"].str.rsplit("_", n=1).str[-1].astype(int)
    fig, axes = plt.subplots(2, 2, figsize=(11, 7))
    for ax, (dep, lab) in zip(axes.ravel(), DEPS.items()):
        r = es2[es2["dep"] == lab].sort_values("k")
        ax.axhline(0, color="grey", lw=0.8)
        ax.axvline(202201.5, color="red", lw=0.8, ls="--")
        ax.errorbar(r["k"], r["coef"], yerr=1.96 * r["se"], fmt="o-", ms=4, lw=1)
        ax.set_title(lab)
    fig.suptitle("Event study — S2 half-year bins, base = 2021H2")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "es_s2_2021base.png"), dpi=140)
    plt.close(fig)

    # S3 剔除抢跑期（基准期 -1 已被剔除，改用最早的 -8 格作基准）
    p3 = p[~((p["date"] >= RUNUP[0]) & (p["date"] <= RUNUP[1]))].copy()
    d3, xs3, pre3 = es_bins(p3, base=-8)
    es3, t3 = run("S3_剔除抢跑期", d3, xs3, pre3)
    plot(es3, "S3 drop 2022-05~07 run-up (base = bin -8)", "es_s3_droprunup.png")

    # S4 短窗口 ±2 格（±40 交易日）
    d4, xs4, pre4 = es_bins(p, lo=-2, hi=2)
    es4, t4 = run("S4_短窗口±2格", d4, xs4, pre4)
    plot(es4, "S4 short window +/-2 bins", "es_s4_shortwin.png")

    # S5 券特定线性趋势（吸收差异化事前趋势）
    d5, xs5, pre5 = es_bins(p)
    d5["t"] = (d5["date"] - d5["date"].min()).dt.days
    es5, t5 = run("S5_券特定趋势", d5, xs5, [], trend=True)
    plot(es5, "S5 with bond-specific linear trends", "es_s5_bondtrend.png")

    es = pd.concat([es1, es2, es3, es4, es5], ignore_index=True)
    es.to_csv(os.path.join(TAB, "eventstudy_all.csv"), index=False, encoding="utf-8-sig")
    tt = pd.concat([t1, t2, t3, t4, t5], ignore_index=True)
    tt.to_csv(os.path.join(TAB, "eventstudy_pretrend_tests.csv"), index=False,
              encoding="utf-8-sig")
    print(tt.to_string(index=False))


if __name__ == "__main__":
    main()
