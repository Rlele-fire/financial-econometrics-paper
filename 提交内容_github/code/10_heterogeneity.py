# -*- coding: utf-8 -*-
"""任务 3：机制（散户参与、正股联动）与异质性（规模/评级/溢价率/正股市值）

注：免费日度数据不含成交笔数与投资者结构，散户参与只能以
    换手率、转债成交额/正股成交额之比（amt_ratio）作为代理，正文需说明该局限。
"""
import os

import numpy as np
import pandas as pd

from _common import CLEAN, log
from _fe import CTRL, feols, load_panel, stars

TAB = os.path.join(CLEAN, "tables")
os.makedirs(TAB, exist_ok=True)


def did_row(df, y, tag, sub="全样本"):
    r = feols(df, y, ["did"] + CTRL)
    b = r.loc[r["var"] == "did"].iloc[0]
    return {"机制/分组": tag, "子样本": sub, "coef": b["coef"], "se": b["se"],
            "t": b["t"], "p": b["p"], "N": r.attrs["n"], "bonds": r.attrs["bonds"],
            "star": stars(b["p"])}


def main():
    p = load_panel()
    p["amt_ratio"] = p["amt_ratio"].clip(*np.nanpercentile(p["amt_ratio"], [1, 99]))
    log(f"sample rows={len(p)} bonds={p['code'].nunique()}")

    # ---------------- 机制 ----------------
    mech = []
    for y, lab in [("turn", "散户参与代理①：换手率"),
                   ("amt_ratio", "散户参与代理②：转债/正股成交额"),
                   ("ampl", "日内振幅（投机强度）"),
                   ("comove60", "转债-正股联动（信息含量）"),
                   ("b_ret", "|日收益| 波动")]:
        mech.append(did_row(p, y, lab))
    mech = pd.DataFrame(mech)
    mech.to_csv(os.path.join(TAB, "tab_mechanism.csv"), index=False, encoding="utf-8-sig")
    print("== 机制 ==")
    print(mech.round(4).to_string(index=False))

    # ---------------- 异质性 ----------------
    grp = p.groupby("code").agg(size=("发行规模", "first"), rating=("rating_num", "first"),
                                mcap=("mcap", "mean"), prem=("prem", "first"),
                                expo=("expo", "first"))
    grp["size_hi"] = (grp["size"] > grp["size"].median()).astype(int)
    grp["rating_hi"] = (grp["rating"] >= 5).astype(int)      # AA 及以上
    grp["prem_hi"] = (grp["prem"] > grp["prem"].median()).astype(int)
    grp["mcap_hi"] = (grp["mcap"] > grp["mcap"].median()).astype(int)
    p = p.merge(grp[["size_hi", "rating_hi", "prem_hi", "mcap_hi"]],
                left_on="code", right_index=True, how="left")

    rows = []
    dims = [("发行规模", "size_hi", "大（≥中位）", "小（<中位）"),
            ("信用评级", "rating_hi", "AA 及以上", "AA 以下"),
            ("改革前转股溢价率", "prem_hi", "高（≥中位）", "低（<中位）"),
            ("正股流通市值", "mcap_hi", "大（≥中位）", "小（<中位）")]
    for y in ["turn", "rv20", "ampl", "dev"]:
        for name, col, hi, lo in dims:
            for val, lab in [(1, hi), (0, lo)]:
                sub = p[p[col] == val]
                rows.append(did_row(sub, y, f"{name}×{y}", lab))
    het = pd.DataFrame(rows)
    het.to_csv(os.path.join(TAB, "tab_heterogeneity.csv"), index=False, encoding="utf-8-sig")
    print("\n== 异质性（部分）==")
    print(het.head(32).round(4).to_string(index=False))


if __name__ == "__main__":
    main()
