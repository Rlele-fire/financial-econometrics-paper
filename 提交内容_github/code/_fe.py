# -*- coding: utf-8 -*-
"""共享估计工具：双向固定效应 OLS、聚类标准误、Wald 联合检验、权重缩尾"""
import numpy as np
import pandas as pd
from scipy import stats

from _common import CLEAN

EVENT = pd.Timestamp("2022-08-01")
PRE_WIN = (pd.Timestamp("2021-08-01"), pd.Timestamp("2022-07-31"))
RUNUP = (pd.Timestamp("2022-05-01"), pd.Timestamp("2022-07-31"))
CTRL = ["s_rv20", "ln_mcap", "s_turn_pct", "age"]


# ------------------------------------------------------------------ 基础
def demean_mat(X, a, b, iters=60, tol=1e-11):
    """交替投影双向去均值；a/b 为已 factorize 的分组编号"""
    X = np.asarray(X, dtype=float).copy()
    if X.ndim == 1:
        X = X[:, None]
    cnt_a, cnt_b = np.bincount(a).astype(float), np.bincount(b).astype(float)
    for _ in range(iters):
        prev = X.copy()
        for g, cnt in ((a, cnt_a), (b, cnt_b)):
            for j in range(X.shape[1]):
                m = np.bincount(g, weights=X[:, j]) / cnt
                X[:, j] -= m[g]
        if np.max(np.abs(X - prev)) < tol:
            break
    return X


def cluster_vce(X, u, cl, K):
    k = X.shape[1]
    meat = np.zeros((k, k))
    for g in range(cl.max() + 1):
        idx = np.where(cl == g)[0]
        s = X[idx].T @ u[idx]
        meat += np.outer(s, s)
    G = cl.max() + 1
    n = len(u)
    XtX_inv = np.linalg.pinv(X.T @ X)
    V = XtX_inv @ meat @ XtX_inv
    V *= G / (G - 1) * (n - 1) / max(n - K, 1)
    return V, G


def feols(df, y, xs, g1="code", g2="date", cluster="code"):
    """双向固定效应 OLS，券聚类标准误；返回系数表（attrs 存 N/组数/组内 R2）"""
    cols = list(dict.fromkeys([y] + xs + [g1, g2, cluster]))
    d = df[cols].dropna()
    a = pd.factorize(d[g1])[0]
    b = pd.factorize(d[g2])[0]
    D = demean_mat(d[[y] + xs].values, a, b)
    Y, X = D[:, 0], D[:, 1:]
    XtX_inv = np.linalg.pinv(X.T @ X)
    coef = XtX_inv @ X.T @ Y
    u = Y - X @ coef
    K = X.shape[1] + a.max() + b.max() + 1
    V, G = cluster_vce(X, u, pd.factorize(d[cluster])[0], K)
    se = np.sqrt(np.clip(np.diag(V), 0, None))
    t = np.divide(coef, se, out=np.zeros_like(coef), where=se > 0)
    p = 2 * (1 - stats.t.cdf(np.abs(t), G - 1))
    out = pd.DataFrame({"var": xs, "coef": coef, "se": se, "t": t, "p": p})
    out.attrs.update(n=len(d), bonds=d[g1].nunique(), dates=d[g2].nunique(),
                     r2=1 - (u @ u) / (Y @ Y), vce=V, G=G, XtX_inv=XtX_inv)
    return out


def feols_trend(df, y, xs, tcol="t", g1="code", g2="date", iters=12):
    """券固定效应 + 券特定线性趋势 + 日期固定效应（交替投影），券聚类标准误"""
    cols = list(dict.fromkeys([y] + xs + [tcol, g1, g2]))
    d = df[cols].dropna()
    code = pd.factorize(d[g1])[0]
    date = pd.factorize(d[g2])[0]
    n_code, n_date = code.max() + 1, date.max() + 1
    t = d[tcol].values.astype(float)

    # 每只券内对 [截距, 趋势] 回归取残差（向量化最小二乘）
    def resid_bond(M):
        out = np.empty_like(M)
        for g in range(n_code):
            idx = np.where(code == g)[0]
            tg = t[idx]
            Z = np.column_stack([np.ones(len(idx)), tg])
            beta = np.linalg.lstsq(Z, M[idx], rcond=None)[0]
            out[idx] = M[idx] - Z @ beta
        return out

    X = d[[y] + xs].values.astype(float)
    for _ in range(iters):
        X = resid_bond(X)
        cnt = np.bincount(date, minlength=n_date).astype(float)
        for j in range(X.shape[1]):
            X[:, j] -= (np.bincount(date, weights=X[:, j], minlength=n_date) / cnt)[date]
        if np.max(np.abs(X)) < 1e-8:
            break
    Y, Xd = X[:, 0], X[:, 1:]
    XtX_inv = np.linalg.pinv(Xd.T @ Xd)
    coef = XtX_inv @ Xd.T @ Y
    u = Y - Xd @ coef
    K = Xd.shape[1] + n_date + 2 * n_code
    V, G = cluster_vce(Xd, u, code, K)
    se = np.sqrt(np.clip(np.diag(V), 0, None))
    tt = np.divide(coef, se, out=np.zeros_like(coef), where=se > 0)
    p = 2 * (1 - stats.t.cdf(np.abs(tt), G - 1))
    out = pd.DataFrame({"var": xs, "coef": coef, "se": se, "t": tt, "p": p})
    out.attrs.update(n=len(d), bonds=n_code, dates=n_date, r2=1 - (u @ u) / (Y @ Y),
                     vce=V, G=G)
    return out


def wald(out, names):
    """对 names 的系数做联合为零检验（卡方，聚类稳健）"""
    idx = [out.index[out["var"] == n][0] for n in names]
    b = out.loc[idx, "coef"].values
    V = out.attrs["vce"][np.ix_(idx, idx)]
    q = b @ np.linalg.pinv(V) @ b
    p = 1 - stats.chi2.cdf(q, len(idx))
    return q, len(idx), p


def wins(s, lo=1, hi=99):
    a, b = np.nanpercentile(s, [lo, hi])
    return s.clip(a, b)


def stars(p):
    return "***" if p < 0.01 else "**" if p < 0.05 else "*" if p < 0.1 else ""


# ------------------------------------------------------------------ 样本
def load_panel(with_expo=True):
    p = pd.read_parquet(f"{CLEAN}/panel_daily.parquet")
    p["rating_num"] = (p["信用评级"].astype(str).str.replace("sti", "", regex=False)
                       .map({"AAA": 7, "AA+": 6, "AA": 5, "AA-": 4, "A+": 3, "A": 2,
                             "A-": 1, "BBB+": 0.5, "BBB": 0, "BBB-": -0.5, "BB+": -1,
                             "BB": -1.5, "B+": -2, "B-": -2.5, "CCC": -3, "CC": -3.5,
                             "C": -4}))
    for c in ["turn", "ampl", "rv20", "prem_cv", "dev", "comove60"]:
        if c in p:
            p[c] = wins(p[c])
    p["amt_ratio"] = p["b_amt"] / p["s_amt"].replace(0, np.nan)   # 转债成交额/正股成交额
    if not with_expo:
        return p

    pre = p[(p["date"] >= PRE_WIN[0]) & (p["date"] <= PRE_WIN[1])].copy()
    pre["hit"] = ((pre["b_close"] >= 130) & (pre["turn"] >= 0.02)).astype(float)
    pre["jump"] = (pre["pct_chg"] >= 9).astype(float)
    e = pre.groupby("code").agg(hit=("hit", "sum"), jump=("jump", "sum"),
                                n=("hit", "size"), px=("b_close", "mean"),
                                tu=("turn", "mean"), rv=("rv20", "mean"),
                                prem=("prem_cv", "mean"), bv=("纯债价值", "mean"),
                                cv=("转股价值", "mean"))
    e["expo"] = e["hit"] / e["n"]           # 主口径：炒作暴露度（0~1）
    e["expo_jump"] = e["jump"]              # 稳健性口径：改革前一年内单日涨幅≥9% 次数
    e["expo_jump_z"] = (e["expo_jump"] - e["expo_jump"].mean()) / e["expo_jump"].std()
    p = p.merge(e[["expo", "expo_jump", "expo_jump_z", "px", "tu", "rv", "prem", "n"]],
                left_on="code", right_index=True, how="left")
    p = p.dropna(subset=["expo"])
    has = p.groupby("code")["post"].agg(["min", "max"])
    keep = has[(has["min"] == 0) & (has["max"] == 1)].index
    p = p[p["code"].isin(keep)].copy()
    p["did"] = p["expo"] * p["post"]
    p["did_jump"] = p["expo_jump_z"] * p["post"]
    return p
