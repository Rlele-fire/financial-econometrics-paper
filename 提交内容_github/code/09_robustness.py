# -*- coding: utf-8 -*-
"""任务 2：五项稳健性检验 + 安慰剂分布图

1 剔除抢跑期（2022-05-01~2022-07-31）
2 暴露度改用「改革前 12 个月内单日涨幅≥9% 的次数」（标准化）
3 随机化暴露度安慰剂检验（500 次置换）
4 PSM 匹配后重估（按改革前特征 1:1 近邻匹配）
5 剔除 2024 年信用风险窗口（2024-04-01~2024-12-31）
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
from _fe import CTRL, RUNUP, demean_mat, feols, load_panel, stars

TAB = os.path.join(CLEAN, "tables")
FIG = os.path.join(CLEAN, "figs")
os.makedirs(TAB, exist_ok=True)
os.makedirs(FIG, exist_ok=True)

DEPS = {"turn": "换手率", "rv20": "20日已实现波动", "ampl": "日内振幅", "ln_amt": "对数成交额"}
N_PERM = 500
SEED = 20220801


def one(p, y, did_col="did"):
    r = feols(p, y, [did_col] + CTRL)
    b = r.loc[r["var"] == did_col].iloc[0]
    return b["coef"], b["se"], b["t"], b["p"], r.attrs["n"]


def placebo(p, y, n=N_PERM, seed=SEED):
    """置换券级暴露度，重算 did 系数分布（FWL：先去掉 FE 与控制变量）"""
    d = p[[y] + CTRL + ["code", "date", "expo", "post"]].dropna()
    a = pd.factorize(d["code"])[0]
    b = pd.factorize(d["date"])[0]
    D = demean_mat(d[[y] + CTRL].values, a, b)
    Ry, RX = D[:, 0], D[:, 1:]
    XtX_inv = np.linalg.pinv(RX.T @ RX)

    def resid(v):
        return v - RX @ (XtX_inv @ (RX.T @ v))

    Ry_res = resid(Ry)

    expo_bond = d.groupby("code")["expo"].first()
    codes = expo_bond.index.values
    post = d["post"].values.astype(float)
    code_idx = pd.Index(codes).get_indexer(d["code"].values)
    rng = np.random.default_rng(seed)

    betas = np.empty(n)
    for k in range(n):
        perm = rng.permutation(len(codes))
        did_p = expo_bond.values[perm][code_idx] * post
        Dd = demean_mat(did_p, a, b)[:, 0]
        Dr = resid(Dd)
        betas[k] = (Dr @ Ry_res) / (Dr @ Dr)

    r = feols(p, y, ["did"] + CTRL)
    b0 = r.loc[r["var"] == "did", "coef"].iloc[0]
    pval = (np.abs(betas) >= abs(b0)).mean()
    return b0, betas, pval


def build_psm(p):
    """券级改革前特征 + 1:1 近邻匹配（卡尺 0.2 倍标准化距离标准差）"""
    pre = p[p["date"] < "2022-08-01"].groupby("code").agg(
        size=("发行规模", "mean"), rating=("rating_num", "mean"),
        mcap=("mcap", "mean"), prem=("prem_cv", "mean"), turn=("turn", "mean"),
        rv=("rv20", "mean"), px=("b_close", "mean"), expo=("expo", "first"))
    pre["ln_size"] = np.log(pre["size"])
    pre["ln_mcap"] = np.log(pre["mcap"])
    pre = pre.dropna(subset=["ln_size", "ln_mcap", "rating", "prem", "turn", "rv", "px"])
    pre["treat"] = (pre["expo"] > pre["expo"].median()).astype(int)

    X = pre[["ln_size", "rating", "ln_mcap", "prem", "turn", "rv", "px"]].values
    X = (X - X.mean(0)) / X.std(0)
    tr = pre["treat"].values == 1
    t_idx, c_idx = np.where(tr)[0], np.where(~tr)[0]
    dist = np.sqrt(((X[t_idx][:, None, :] - X[c_idx][None, :, :]) ** 2).sum(2))
    cal = 0.2 * dist.std()

    def greedy(caliper):
        used, pairs = set(), []
        for i, row in enumerate(dist):
            order = np.argsort(row)
            for j in order:
                if j not in used and row[j] <= caliper:
                    used.add(j)
                    pairs.append((t_idx[i], c_idx[j]))
                    break
        return pairs

    pairs = greedy(cal)
    if len(pairs) < 30:
        pairs = greedy(np.inf)
        log(f"PSM: 卡尺内匹配对过少（{len(pairs)}），放宽为无卡尺 1:1 近邻")
    matched = [pre.index[i] for pair in pairs for i in pair]
    log(f"PSM: treat={tr.sum()} control={(~tr).sum()} matched pairs={len(pairs)}")
    return pre, matched


def control_outcome(p):
    """不受新规直接约束的对照结果：正股换手率（%）

    转债新规只约束转债自身的价格路径与参与者门槛，正股仍按原有涨跌幅制度交易。
    若高暴露券的正股换手率同期也明显下降，说明转债端的收缩至少有一部分来自正股端
    的共同退潮；若正股端不动，则收缩集中在转债端。控制变量剔除正股换手率本身。
    """
    ctrl = [c for c in CTRL if c != "s_turn_pct"]
    r = feols(p, "s_turn_pct", ["did"] + ctrl)
    b = r.loc[r["var"] == "did"].iloc[0]
    row = {"检验": "对照结果：正股换手率(%)", "coef": b["coef"], "se": b["se"],
           "t": b["t"], "p": b["p"], "N": r.attrs["n"], "bonds": r.attrs["bonds"],
           "star": stars(b["p"])}
    pd.DataFrame([row]).to_csv(os.path.join(TAB, "tab_control_outcome.csv"),
                               index=False, encoding="utf-8-sig")
    log(f"  control outcome 正股换手率: beta={b['coef']:+.4f} se={b['se']:.4f} "
        f"t={b['t']:.2f} p={b['p']:.4f}")
    return row


def main():
    p = load_panel()
    base = {k: one(p, k) for k in DEPS}
    rows = [{"检验": "基准（全样本）", "被解释变量": DEPS[k], "coef": base[k][0],
             "se": base[k][1], "t": base[k][2], "p": base[k][3], "N": base[k][4],
             "star": stars(base[k][3])} for k in DEPS]

    # 0 不受新规约束的对照结果
    control_outcome(p)

    # 1 剔除抢跑期
    p1 = p[~((p["date"] >= RUNUP[0]) & (p["date"] <= RUNUP[1]))]
    for k in DEPS:
        c, se, t, pv, n = one(p1, k)
        rows.append({"检验": "剔除抢跑期", "被解释变量": DEPS[k], "coef": c, "se": se,
                     "t": t, "p": pv, "N": n, "star": stars(pv)})

    # 2 暴露度换成 涨幅≥9% 次数
    p["did2"] = p["expo_jump_z"] * p["post"]
    for k in DEPS:
        c, se, t, pv, n = one(p, k, "did2")
        rows.append({"检验": "暴露度=涨幅≥9%次数", "被解释变量": DEPS[k], "coef": c,
                     "se": se, "t": t, "p": pv, "N": n, "star": stars(pv)})

    # 3 安慰剂
    plac = {}
    for k in DEPS:
        b0, betas, pv = placebo(p, k)
        plac[k] = betas
        rows.append({"检验": f"随机化暴露度(500次)", "被解释变量": DEPS[k],
                     "coef": b0, "se": betas.std(), "t": np.nan, "p": pv,
                     "N": int(p[k].notna().sum()), "star": ""})
        log(f"  placebo {DEPS[k]}: 实际β={b0:+.4f}, 置换均值={betas.mean():+.4f}, "
            f"sd={betas.std():.4f}, p={pv:.4f}")
    pd.DataFrame({k: v for k, v in plac.items()}).to_csv(
        os.path.join(TAB, "placebo_distribution.csv"), index=False)

    fig, axes = plt.subplots(1, len(DEPS), figsize=(4 * len(DEPS), 3.4))
    for ax, k in zip(axes, DEPS):
        ax.hist(plac[k], bins=40, color="#8fb8de", edgecolor="white")
        ax.axvline(base[k][0], color="red", lw=1.5, ls="--")
        ax.set_title(DEPS[k], fontsize=10)
        ax.set_xlabel("placebo beta")
    fig.suptitle("Placebo: randomly permuting bond-level exposure (500 draws)")
    fig.tight_layout()
    fig.savefig(os.path.join(FIG, "placebo_500.png"), dpi=140)
    plt.close(fig)

    # 4 PSM
    pre, matched = build_psm(p)
    pm = p[p["code"].isin(matched)]
    for k in DEPS:
        c, se, t, pv, n = one(pm, k)
        rows.append({"检验": "PSM 匹配样本", "被解释变量": DEPS[k], "coef": c, "se": se,
                     "t": t, "p": pv, "N": n, "star": stars(pv)})
    pd.DataFrame({"matched_code": matched}).to_csv(
        os.path.join(TAB, "psm_matched_codes.csv"), index=False)

    # 5 剔除 2024 信用风险窗口
    p5 = p[~((p["date"] >= "2024-04-01") & (p["date"] <= "2024-12-31"))]
    for k in DEPS:
        c, se, t, pv, n = one(p5, k)
        rows.append({"检验": "剔除2024信用风险窗口", "被解释变量": DEPS[k], "coef": c,
                     "se": se, "t": t, "p": pv, "N": n, "star": stars(pv)})

    tab = pd.DataFrame(rows)
    tab.to_csv(os.path.join(TAB, "tab_robustness.csv"), index=False, encoding="utf-8-sig")
    print(tab.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
