# -*- coding: utf-8 -*-
"""步骤 5：基准 DID（强度处理）+ 事件研究 + 稳健性，输出表格与图

模型
----
y_it = beta * (Exposure_i x Post_t) + gamma' X_it + mu_i + lambda_t + eps_it
Exposure_i：改革前一年窗口 [2021-08-01, 2022-07-31] 内该券的"炒作暴露度"（0~1 连续）
Post_t：t >= 2022-08-01
双向固定效应用交替投影去均值实现，标准误按券聚类。
"""
import os

import matplotlib
import numpy as np
import pandas as pd

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from _common import CLEAN, RAW, log

EVENT = pd.Timestamp("2022-08-01")
PRE_WIN = (pd.Timestamp("2021-08-01"), pd.Timestamp("2022-07-31"))


# ---------------------------------------------------------------- 估计工具
def demean(d, cols, g1, g2, iters=50, tol=1e-11):
    """交替投影实现双向固定效应去均值，返回 numpy 矩阵"""
    X = d[cols].astype(float).values.copy()
    a = pd.factorize(d[g1])[0]
    b = pd.factorize(d[g2])[0]
    for _ in range(iters):
        prev = X.copy()
        for g in (a, b):
            cnt = np.bincount(g).astype(float)
            for j in range(X.shape[1]):
                m = np.bincount(g, weights=X[:, j]) / cnt
                X[:, j] -= m[g]
        if np.max(np.abs(X - prev)) < tol:
            break
    return X


def feols(df, y, xs, g1="code", g2="date", cluster="code"):
    cols = list(dict.fromkeys([y] + xs + [g1, g2, cluster]))
    d = df[cols].dropna()
    dm = demean(d, [y] + xs, g1, g2)
    Y = dm[:, 0]
    X = dm[:, 1:]
    XtX_inv = np.linalg.pinv(X.T @ X)
    b = XtX_inv @ X.T @ Y
    u = Y - X @ b
    n, k = X.shape
    nd1, nd2 = d[g1].nunique(), d[g2].nunique()
    K = k + nd1 + nd2 - 1
    cl = pd.factorize(d[cluster])[0]
    meat = np.zeros((k, k))
    for gval in range(cl.max() + 1):
        idx = np.where(cl == gval)[0]
        s = X[idx].T @ u[idx]
        meat += np.outer(s, s)
    G = cl.max() + 1
    V = XtX_inv @ meat @ XtX_inv
    V *= G / (G - 1) * (n - 1) / max(n - K, 1)
    se = np.sqrt(np.clip(np.diag(V), 0, None))
    t = b / se
    from scipy import stats
    p = 2 * (1 - stats.t.cdf(np.abs(t), G - 1))
    out = pd.DataFrame({"var": xs, "coef": b, "se": se, "t": t, "p": p})
    out.attrs["n"] = n
    out.attrs["bonds"] = nd1
    out.attrs["r2"] = 1 - (u @ u) / (Y @ Y)
    return out


# ---------------------------------------------------------------- 主流程
def build_exposure(p):
    """改革前窗口的炒作暴露度：价格>=130 且 换手率高于全样本中位数的交易日占比"""
    pre = p[(p["date"] >= PRE_WIN[0]) & (p["date"] <= PRE_WIN[1])].copy()
    pre["hit"] = ((pre["b_close"] >= 130) & (pre["turn"] >= 0.02)).astype(float)
    e = pre.groupby("code").agg(hit_days=("hit", "sum"), n=("hit", "size"),
                                avg_px=("b_close", "mean"))
    e["expo"] = e["hit_days"] / e["n"]
    return e[["expo", "avg_px", "n"]]


def wins(s, lo=1, hi=99):
    a, b = np.nanpercentile(s, [lo, hi])
    return s.clip(a, b)


def main():
    p = pd.read_parquet(os.path.join(CLEAN, "panel_daily.parquet"))
    log(f"panel {len(p)} rows, {p['code'].nunique()} bonds")

    expo = build_exposure(p)
    p = p.merge(expo, left_on="code", right_index=True, how="left")
    p = p.dropna(subset=["expo"])
    # 只保留改革前后各有观测的券
    has = p.groupby("code")["post"].agg(["min", "max"])
    keep = has[(has["min"] == 0) & (has["max"] == 1)].index
    p = p[p["code"].isin(keep)].copy()
    p["did"] = p["expo"] * p["post"]
    log(f"sample after filter: rows={len(p)} bonds={p['code'].nunique()}")

    xs = ["did", "s_rv20", "ln_mcap", "s_turn_pct", "age"]
    deps = {"ln_amt": "流动性(对数成交额)", "turn": "换手率",
            "ampl": "日内振幅", "rv20": "20日已实现波动", "comove60": "与正股联动"}
    if "prem_cv" in p and p["prem_cv"].notna().mean() > 0.5:
        deps.update({"prem_cv": "转股溢价率", "dev": "定价偏离度", "dh": "双高哑变量"})
    for c in ["turn", "ampl", "rv20", "prem_cv", "dev"]:
        if c in p:
            p[c] = wins(p[c])

    rows = []
    for y, label in deps.items():
        if p[y].notna().sum() < 1000:
            continue
        r = feols(p, y, xs)
        b = r.loc[r["var"] == "did"].iloc[0]
        rows.append({"被解释变量": label, "coef_did": b["coef"], "se": b["se"],
                     "t": b["t"], "p": b["p"], "N": r.attrs["n"],
                     "bonds": r.attrs["bonds"], "R2_within": r.attrs["r2"]})
        log(f"  {label:14s} beta={b['coef']:.5f} se={b['se']:.5f} t={b['t']:.2f} N={r.attrs['n']}")
    tab = pd.DataFrame(rows)
    tab.to_csv(os.path.join(CLEAN, "tab_did.csv"), index=False, encoding="utf-8-sig")
    print(tab.to_string(index=False))

    # ---------------- 事件研究：以 20 交易日为一格，窗口 +-8 格 ----------------
    dates = np.sort(p["date"].unique())
    pos = {d: i for i, d in enumerate(dates)}
    p["t_idx"] = p["date"].map(pos)
    ev = int(np.searchsorted(dates, np.datetime64(EVENT)))
    p["rel"] = ((p["t_idx"] - ev) // 20).astype(int)
    pe = p[(p["rel"] >= -8) & (p["rel"] <= 8)].copy()
    dummies = pd.get_dummies(pe["rel"], prefix="rel").astype(float)
    pe = pd.concat([pe, dummies], axis=1)
    rel_cols = [c for c in pe.columns if c.startswith("rel_")]
    for c in rel_cols:
        pe["expo_" + c] = pe["expo"] * pe[c]
    ev_cols = [c for c in pe.columns if c.startswith("expo_rel_") and c != "expo_rel_-1"]
    for y in [c for c in ["turn", "ampl", "rv20", "prem_cv"] if c in pe and pe[c].notna().mean() > 0.7]:
        r = feols(pe, y, ev_cols + ["s_rv20", "ln_mcap", "age"], g1="code", g2="date")
        r["k"] = r["var"].str.extract(r"rel_(-?\d+)").astype(float)
        r = r.dropna(subset=["k"]).sort_values("k")
        log(f"event study {y}: bins={len(r)} N={r.attrs['n']}")

        fig, ax = plt.subplots(figsize=(7, 4))
        ax.axhline(0, color="grey", lw=0.8)
        ax.axvline(0, color="red", lw=0.8, ls="--")
        ax.errorbar(r["k"], r["coef"], yerr=1.96 * r["se"], fmt="o-", ms=4, lw=1)
        ax.set_xlabel("20-trading-day bins relative to 2022-08-01")
        ax.set_ylabel(f"beta on exposure x bin ({y})")
        ax.set_title(f"Event study: exposure-weighted effects on {y}")
        fig.tight_layout()
        fig.savefig(os.path.join(CLEAN, f"fig_eventstudy_{y}.png"), dpi=150)
        plt.close(fig)
    log("saved tab_did.csv / fig_eventstudy_*.png")

    pd.DataFrame({"code": p["code"].unique()}).to_csv(
        os.path.join(CLEAN, "sample_bonds.csv"), index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
