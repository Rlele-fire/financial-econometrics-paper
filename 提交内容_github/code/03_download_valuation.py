# -*- coding: utf-8 -*-
"""步骤 3：批量下载可转债估值数据（转股价值 / 纯债价值 / 溢价率）

用东方财富数据中心 RPTA_WEB_KZZ_LS 报表的批量筛选能力：
一次请求可带 50 个转债代码，配合 ps=8000 分页，约 60-100 次请求即可覆盖全样本，
避免逐券请求触发 push2 限流。

输出 data/raw/cb_valuation.csv（长表：日期 / 代码 / 转股价值 / 纯债价值 / 溢价率）
"""
import os
import time

import pandas as pd
import requests

from _common import RAW, log

URL = "https://datacenter-web.eastmoney.com/api/data/get"
TOKEN = "894050c76af8597a853f5b408b759f5d"
HEAD = {"User-Agent": "Mozilla/5.0"}
BATCH = 50
PAGE_SIZE = 8000
CACHE = os.path.join(RAW, "cache", "val_batch")
os.makedirs(CACHE, exist_ok=True)


def fetch_batch(codes, retries=4):
    fp = os.path.join(CACHE, f"batch_{codes[0]}.csv")
    if os.path.exists(fp) and os.path.getsize(fp) > 40:
        return pd.read_csv(fp, dtype={"ZCODE": str})

    cond = ",".join(f'"{c}"' for c in codes)
    params = {"sty": "ALL", "token": TOKEN, "st": "date", "sr": "-1", "source": "WEB",
              "type": "RPTA_WEB_KZZ_LS", "p": "1", "ps": str(PAGE_SIZE),
              "filter": f"(ZCODE in ({cond}))"}
    rows, page, pages = [], 1, 1
    while page <= pages:
        for i in range(retries):
            try:
                params["p"] = str(page)
                r = requests.get(URL, params=params, timeout=40, headers=HEAD)
                j = r.json()
                res = j["result"]
                pages = res["pages"]
                rows.extend(res["data"] or [])
                break
            except Exception as e:
                if i == retries - 1:
                    raise
                log(f"   val batch retry {i + 1}: {type(e).__name__} {str(e)[:80]}")
                time.sleep(10 * (2 ** i))
        page += 1
        time.sleep(1.0)

    df = pd.DataFrame(rows)
    if df.empty:
        return df
    df = df[["DATE", "ZCODE", "FCLOSE", "SWAPVALUE", "PUREBONDVALUE",
             "SWAPOR", "PUREBONDOR", "BOND_NAME_ABBR"]].copy()
    df.columns = ["日期", "代码", "收盘价", "转股价值", "纯债价值",
                  "转股溢价率", "纯债溢价率", "债券简称"]
    df["日期"] = pd.to_datetime(df["日期"]).dt.strftime("%Y-%m-%d")
    df.to_csv(fp, index=False, encoding="utf-8-sig")
    return df


def main():
    lst = pd.read_csv(os.path.join(RAW, "cb_list.csv"), dtype={"债券代码": str})
    lst["上市时间"] = pd.to_datetime(lst["上市时间"], errors="coerce")
    codes = lst[lst["债券代码"].str[:2].isin(["11", "12"])
                & lst["上市时间"].notna()
                & (lst["上市时间"] >= "2019-01-01")
                & (lst["上市时间"] <= "2025-12-31")]["债券代码"].tolist()
    codes = sorted(set(codes))
    log(f"=== valuation: {len(codes)} bonds, batch={BATCH} ===")

    parts = []
    for k in range(0, len(codes), BATCH):
        chunk = codes[k:k + BATCH]
        try:
            d = fetch_batch(chunk)
            parts.append(d)
            log(f"[{k + 1}-{min(k + BATCH, len(codes))}/{len(codes)}] rows={len(d)}"
                f" ({d['日期'].min() if len(d) else '-'} ~ {d['日期'].max() if len(d) else '-'})")
        except Exception as e:
            log(f"[{k + 1}] FAIL {type(e).__name__}: {str(e)[:120]}")

    df = pd.concat(parts, ignore_index=True) if parts else pd.DataFrame()
    out = os.path.join(RAW, "cb_valuation.csv")
    df.to_csv(out, index=False, encoding="utf-8-sig")
    log(f"saved {out} rows={len(df)} bonds={df['代码'].nunique() if len(df) else 0}")


if __name__ == "__main__":
    main()
