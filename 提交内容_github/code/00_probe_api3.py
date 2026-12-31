# -*- coding: utf-8 -*-
"""探测非东方财富通道：新浪日线、集思录转股价/估值"""
import time
import traceback

import akshare as ak


def probe(name, fn, n=3):
    print("=" * 70, flush=True)
    print(f"[{name}]", flush=True)
    t0 = time.time()
    try:
        df = fn()
        print(f"OK rows={len(df)} cost={time.time() - t0:.1f}s")
        print(f"cols={list(df.columns)}")
        print(df.head(n).to_string())
        return df
    except Exception as e:
        print(f"FAIL {type(e).__name__}: {e}")
        traceback.print_exc(limit=1)
        return None


if __name__ == "__main__":
    probe("bond_cb_jsl 集思录实时全表", lambda: ak.bond_cb_jsl(), 3)
    probe("bond_cb_adj_logs_jsl 113050 转股价调整", lambda: ak.bond_cb_adj_logs_jsl(symbol="113050"), 5)
    probe("bond_cb_adj_logs_jsl 123111(下修过?)", lambda: ak.bond_cb_adj_logs_jsl(symbol="123111"), 5)
    for s in ["sh113050", "sz123111", "sh110055"]:
        probe(f"bond_cb_daily_sina {s}", lambda s=s: ak.bond_cb_daily_sina(symbol=s), 2)
        time.sleep(1)
