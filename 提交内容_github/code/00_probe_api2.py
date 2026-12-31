# -*- coding: utf-8 -*-
"""第二轮探测：转股价调整、转股/余额、概况、老券覆盖度"""
import traceback

import akshare as ak


def probe(name, fn, head=3):
    print("=" * 70)
    print(f"[{name}]")
    try:
        df = fn()
        print(f"OK  rows={len(df)}")
        print(f"cols={list(df.columns)}")
        print(df.head(head).to_string())
        return df
    except Exception as e:
        print(f"FAIL {type(e).__name__}: {e}")
        traceback.print_exc(limit=1)
        return None


if __name__ == "__main__":
    probe("bond_cb_adj_logs_jsl 转股价调整记录", lambda: ak.bond_cb_adj_logs_jsl(symbol="113050"), 5)
    probe("bond_cb_conversion_cninfo 巨潮转股情况", lambda: ak.bond_cb_conversion_cninfo(symbol="113050"), 5)
    probe("bond_cb_profile_sina 转债概况", lambda: ak.bond_cb_profile_sina(symbol="sh113050"), 8)
    probe("bond_cb_info_em 转债详情", lambda: ak.bond_cb_info_em(symbol="113050"))
    probe("bond_cb_hist_min_em sz前缀", lambda: ak.bond_cb_hist_min_em(symbol="sz128142", period="5"), 2)
    # 老券覆盖度检验：113011 光大转债（2017-03 发行，2023-03 到期）
    probe("value_analysis 老券 113011", lambda: ak.bond_cb_value_analysis_em(symbol="113011"), 2)
    probe("value_analysis 老券 128009", lambda: ak.bond_cb_value_analysis_em(symbol="128009"), 2)
    probe("daily_sina 老券 113011", lambda: ak.bond_cb_daily_sina(symbol="sh113011"), 2)
    print("=" * 70)
    print("done")
