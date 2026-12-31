# -*- coding: utf-8 -*-
"""测试东财数据中心 RPTA_WEB_KZZ_LS 批量分页接口的过滤语法与吞吐"""
import requests

URL = "https://datacenter-web.eastmoney.com/api/data/get"
H = {"User-Agent": "Mozilla/5.0"}
BASE = {"sty": "ALL", "token": "894050c76af8597a853f5b408b759f5d", "st": "date", "sr": "-1",
        "source": "WEB", "type": "RPTA_WEB_KZZ_LS", "p": "1", "ps": "3"}

CASES = {
    "no_filter": None,
    "date_ge": "(DATE>='2019-01-01')",
    "zcode_in": '(ZCODE in ("113050","128009","123111"))',
    "zcode_prefix": '(ZCODE like "11%")',
}

for name, f in CASES.items():
    params = dict(BASE)
    if f:
        params["filter"] = f
    r = requests.get(URL, params=params, timeout=30, headers=H)
    try:
        j = r.json()
    except Exception:
        print(name, "status", r.status_code, "非JSON:", r.text[:200])
        continue
    res = j.get("result") or {}
    d = res.get("data") or []
    print(f"{name:14s} status={r.status_code} count={res.get('count')} pages={res.get('pages')} rows={len(d)}")
    print("   ", [(x["ZCODE"], x["DATE"][:10]) for x in d])
