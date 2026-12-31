# -*- coding: utf-8 -*-
"""任务 1②：定价偏离度系数为正——是真实反转还是指标构造导致

口径
----
dev_cv  = P / 转股价值 - 1                     （只对转股价值）
dev_max = P / max(转股价值, 纯债价值) - 1       （基准口径）
dev_bv  = P / 纯债价值 - 1                     （只对纯债价值）
ln_dev  = ln P - ln max(转股价值, 纯债价值)      （对数口径）

附加检验
--------
LPM      ：1{dev > 当日横截面 p90} 的双向 FE 线性概率模型（看尾部）
Quantile ：双向去均值后的分位数回归 tau = .5/.75/.9/.95
Subsample：CV>=BV（股性券，分母=转股价值） vs BV>CV（债性券，分母=纯债价值）
"""
import os

import numpy as np
import pandas as pd
import statsmodels.api as sm

from _common import CLEAN, log
from _fe import CTRL, demean_mat, feols, load_panel, stars

TAB = os.path.join(CLEAN, "tables")
os.makedirs(TAB, exist_ok=True)

CLEANF = os.path.join(CLEAN, "figs")


def add_devs(p):
    p = p.copy()
    p["dev_cv"] = p["b_close"] / p["转股价值"] - 1
    p["dev_max"] = p["b_close"] / p[["转股价值", "纯债价值"]].max(axis=1) - 1
    p["dev_bv"] = p["b_close"] / p["纯债价值"] - 1
    p["ln_dev"] = np.log(p["b_close"]) - np.log(p[["转股价值", "纯债价值"]].max(axis=1))
    p["is_equity"] = (p["转股价值"] >= p["纯债价值"]).astype(int)
    for c in ["dev_cv", "dev_bv", "ln_dev"]:
        lo, hi = np.nanpercentile(p[c], [1, 99])
        p[c] = p[c].clip(lo, hi)
    return p


def quantile_fe(p, y, xs, taus=(0.5, 0.75, 0.9, 0.95)):
    """先按 券×半年 聚合，再做带虚拟变量的分位数回归（避免逐日去均值后斜率被压平）"""
    d = p[[y] + xs + ["code", "hy"]].dropna()
    g = d.groupby(["code", "hy"]).mean().reset_index()
    X = pd.get_dummies(g[["code", "hy"]].astype(str), drop_first=True).astype(float)
    X = pd.concat([g[xs].astype(float), X], axis=1)
    X = sm.add_constant(X)
    Y = g[y].values
    out = []
    for t in taus:
        res = sm.QuantReg(Y, X).fit(q=t)
        out.append({"tau": t, "coef": res.params["did"], "se": res.bse["did"],
                    "t": res.tvalues["did"], "p": res.pvalues["did"], "N": len(Y)})
    return pd.DataFrame(out)


def main():
    p = add_devs(load_panel())
    log(f"sample rows={len(p)} bonds={p['code'].nunique()}")

    # ---- 0. 分母构成的时变（解释机制的描述证据）----
    p["hy"] = p["date"].dt.year * 100 + np.where(p["date"].dt.month <= 6, 1, 2)
    comp = p.groupby("hy").agg(share_debt=("is_equity", lambda s: 1 - s.mean()),
                                mean_cv=("转股价值", "mean"), mean_bv=("纯债价值", "mean"),
                                mean_px=("b_close", "mean")).round(4)
    comp.to_csv(os.path.join(TAB, "dev_denominator_composition.csv"), encoding="utf-8-sig")
    print("== 分母构成（BV>CV 占比）==")
    print(comp.to_string())

    # ---- 1. 四种口径的 DID ----
    rows = []
    for y, lab in [("dev_cv", "偏离度(仅转股价值)"), ("dev_max", "偏离度(基准max口径)"),
                   ("dev_bv", "偏离度(仅纯债价值)"), ("ln_dev", "对数偏离度")]:
        r = feols(p, y, ["did"] + CTRL)
        b = r.loc[r["var"] == "did"].iloc[0]
        rows.append({"口径": lab, "coef": b["coef"], "se": b["se"], "t": b["t"],
                     "p": b["p"], "N": r.attrs["n"], "star": stars(b["p"])})
        log(f"  {lab:22s} beta={b['coef']:+.4f} se={b['se']:.4f} t={b['t']:+.2f} N={r.attrs['n']}")
    tab = pd.DataFrame(rows)
    tab.to_csv(os.path.join(TAB, "dev_alt_measures.csv"), index=False, encoding="utf-8-sig")
    print("\n== 四种偏离度口径 ==")
    print(tab.to_string(index=False))

    # ---- 2. 股性券 vs 债性券（分母切换的直接检验）----
    rows = []
    for flag, lab in [(1, "股性券 CV>=BV"), (0, "债性券 BV>CV")]:
        sub = p[p["is_equity"] == flag]
        for y, ylab in [("dev_cv", "仅转股价值"), ("dev_bv", "仅纯债价值"), ("dev_max", "max口径")]:
            r = feols(sub, y, ["did"] + CTRL)
            b = r.loc[r["var"] == "did"].iloc[0]
            rows.append({"子样本": lab, "口径": ylab, "coef": b["coef"], "se": b["se"],
                         "t": b["t"], "p": b["p"], "N": r.attrs["n"], "star": stars(b["p"])})
    sub_tab = pd.DataFrame(rows)
    sub_tab.to_csv(os.path.join(TAB, "dev_subsample_equity_debt.csv"), index=False,
                   encoding="utf-8-sig")
    print("\n== 股性/债性子样本 ==")
    print(sub_tab.to_string(index=False))

    # ---- 3. LPM：尾部（当日横截面 p90）----
    p["tail_p90"] = (p["dev_max"] > p.groupby("date")["dev_max"].transform(
        lambda s: s.quantile(0.9))).astype(float)
    r = feols(p, "tail_p90", ["did"] + CTRL)
    b = r.loc[r["var"] == "did"].iloc[0]
    log(f"  LPM tail: beta={b['coef']:+.4f} t={b['t']:+.2f}")
    lpm = pd.DataFrame([{"口径": "LPM: 1{dev>当日p90}", "coef": b["coef"], "se": b["se"],
                         "t": b["t"], "p": b["p"], "N": r.attrs["n"], "star": stars(b["p"])}])
    lpm.to_csv(os.path.join(TAB, "dev_tail_lpm.csv"), index=False, encoding="utf-8-sig")
    print("\n== 尾部 LPM ==")
    print(lpm.to_string(index=False))

    # ---- 4. 分位数回归 ----
    q1 = quantile_fe(p, "dev_max", ["did"] + CTRL)
    q1["口径"] = "dev_max"
    q2 = quantile_fe(p, "dev_cv", ["did"] + CTRL)
    q2["口径"] = "dev_cv"
    qq = pd.concat([q1, q2], ignore_index=True)
    qq.to_csv(os.path.join(TAB, "dev_quantile.csv"), index=False, encoding="utf-8-sig")
    print("\n== 分位数回归（双向去均值后估计，近似）==")
    print(qq.round(4).to_string(index=False))

    # ---- 5. 描述：改革前后 dev 的分布 ----
    summ = p.groupby("post")[["dev_cv", "dev_max", "dev_bv", "转股价值", "纯债价值",
                              "b_close"]].mean().round(3)
    summ.to_csv(os.path.join(TAB, "dev_pre_post_means.csv"), encoding="utf-8-sig")
    print("\n== 改革前后均值 ==")
    print(summ.to_string())


if __name__ == "__main__":
    main()
