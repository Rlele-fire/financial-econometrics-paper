# -*- coding: utf-8 -*-
"""探测 akshare 各接口可用性（不写数据，只报告字段与条数）"""
import traceback

import akshare as ak


def probe(name, fn):
    print("=" * 70)
    print(f"[{name}]")
    try:
        df = fn()
        print(f"OK  rows={len(df)}")
        print(f"cols={list(df.columns)}")
        print(df.head(3).to_string())
        print(df.tail(2).to_string())
        return df
    except Exception as e:
        print(f"FAIL {type(e).__name__}: {e}")
        traceback.print_exc(limit=1)
        return None


if __name__ == "__main__":
    probe("bond_cb_list_em 可转债一览表", lambda: ak.bond_cb_list_em())
    probe("bond_cb_comparison_em 可转债比价表(实时快照)", lambda: ak.bond_cb_comparison_em())
    probe("bond_cb_value_analysis_em 单券价值分析", lambda: ak.bond_cb_value_analysis_em(symbol="113050"))
    probe("bond_cb_daily_sina 单券日线", lambda: ak.bond_cb_daily_sina(symbol="sh113050"))
    probe("bond_cb_hist_min_em 单券分钟", lambda: ak.bond_cb_hist_min_em(symbol="128142", period="5"))
    probe("stock_zh_a_hist_em 正股日线", lambda: ak.stock_zh_a_hist_em(
        symbol="600519", period="daily", start_date="20180101", end_date="20251231", adjust="qfq"))
    probe("bond_cb_list_ths 转债列表(同花顺)", lambda: ak.bond_cb_list_ths())
    print("=" * 70)
    print("done")
