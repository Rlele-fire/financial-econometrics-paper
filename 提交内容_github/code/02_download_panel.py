# -*- coding: utf-8 -*-
"""步骤 2：下载可转债日度面板（全部走公开、免 token 接口）

通道
----
A. 新浪 可转债日线    ak.bond_cb_daily_sina(symbol="sh113050")
   -> date/open/high/low/close/volume                    【不限流，0.5s/券】
B. 新浪 A 股日线      ak.stock_zh_a_hist_sina(symbol="sh601009")
   -> date/open/high/low/close/volume/amount/outstanding_share/turnover
   -> 含流通股本，可算流通市值                           【不限流，0.5s/只】
C. 东财 转债价值分析  ak.bond_cb_value_analysis_em(symbol="113050")   【可选，易限流】
   -> 日期/收盘价/纯债价值/转股价值/纯债溢价率/转股溢价率

用法
----
python 02_download_panel.py --n 120 --sleep 0.6            # 验证用：抽 120 只
python 02_download_panel.py --sleep 0.8                    # 全样本（2022-08 前上市）
python 02_download_panel.py --n 120 --with-val --sleep 4   # 额外抓东财估值，需慢速
"""
import argparse
import os
import random
import time
import traceback

import pandas as pd

import akshare as ak

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RAW = os.path.join(ROOT, "data", "raw")
CACHE = os.path.join(RAW, "cache")
for sub in ["", "bond", "stock", "val"]:
    os.makedirs(os.path.join(CACHE, sub), exist_ok=True)

LOG_PATH = os.path.join(RAW, "download_log.txt")


def log(msg):
    line = f"{time.strftime('%Y-%m-%d %H:%M:%S')} {msg}"
    print(line, flush=True)
    with open(LOG_PATH, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def pre(code, kind="bond"):
    """返回 sh/sz/bj 前缀。转债 11x -> sh, 12x -> sz；股票按首位判断。"""
    c = str(code)
    if kind == "bond":
        return "sh" if c.startswith("11") else "sz"
    if c[0] in "69":
        return "sh"
    if c[0] in "03":
        return "sz"
    if c[0] in "48":
        return "bj"
    return "sh"


def guarded(fn, retries=3, base_wait=8):
    for i in range(retries):
        try:
            return fn()
        except Exception:
            if i == retries - 1:
                raise
            time.sleep(base_wait * (2 ** i) + random.uniform(0, 2))


def cached(fp, fetch):
    if os.path.exists(fp) and os.path.getsize(fp) > 40:
        return "cached"
    df = guarded(fetch)
    df.to_csv(fp, index=False, encoding="utf-8-sig")
    return f"ok{len(df)}"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=0)
    ap.add_argument("--sleep", type=float, default=0.6)
    ap.add_argument("--with-val", action="store_true")
    ap.add_argument("--start", default="2019-01-01")
    ap.add_argument("--end", default="2025-12-31")
    args = ap.parse_args()

    lst = pd.read_csv(os.path.join(RAW, "cb_list.csv"), dtype={"债券代码": str, "正股代码": str})
    lst["上市时间"] = pd.to_datetime(lst["上市时间"], errors="coerce")
    u = lst[lst["债券代码"].str[:2].isin(["11", "12"])
            & lst["上市时间"].notna()
            & (lst["上市时间"] >= args.start)
            & (lst["上市时间"] <= args.end)].copy()
    u["正股代码"] = u["正股代码"].str.zfill(6)
    u = u.sort_values("上市时间").reset_index(drop=True)
    if args.n:
        step = max(1, len(u) // args.n)
        u = u.iloc[::step].head(args.n).reset_index(drop=True)
    log(f"=== universe {len(u)} bonds | sleep={args.sleep} | with_val={args.with_val} ===")

    stats, fail = [], []
    for i, r in u.iterrows():
        code, scode = r["债券代码"], r["正股代码"]
        rec = {"债券代码": code, "正股代码": scode}
        try:
            rec["bond"] = cached(os.path.join(CACHE, "bond", f"{code}.csv"),
                                 lambda: ak.bond_cb_daily_sina(symbol=f"{pre(code)}{code}"))
            time.sleep(args.sleep)
            rec["stock"] = cached(os.path.join(CACHE, "stock", f"{scode}.csv"),
                                  lambda: ak.stock_zh_a_hist_sina(symbol=f"{pre(scode, 'stock')}{scode}"))
            time.sleep(args.sleep)
            if args.with_val:
                rec["val"] = cached(os.path.join(CACHE, "val", f"{code}.csv"),
                                    lambda: ak.bond_cb_value_analysis_em(symbol=str(code)))
                time.sleep(args.sleep * 4)
        except Exception as e:
            rec["err"] = f"{type(e).__name__}: {str(e)[:80]}"
            fail.append(code)
            log(f"[{i + 1}/{len(u)}] {code} FAIL {rec['err']}")
        else:
            if i % 10 == 0:
                log(f"[{i + 1}/{len(u)}] {code} {r['债券简称']} bond={rec['bond']} stock={rec['stock']}"
                    + (f" val={rec.get('val')}" if args.with_val else ""))
        stats.append(rec)

    pd.DataFrame(stats).to_csv(os.path.join(RAW, "download_status.csv"),
                               index=False, encoding="utf-8-sig")
    log(f"=== done ok={len(u) - len(fail)} fail={len(fail)} ===")


if __name__ == "__main__":
    main()
