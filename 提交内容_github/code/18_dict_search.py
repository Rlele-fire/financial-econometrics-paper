# -*- coding: utf-8 -*-
"""词典银行检索：按主语／谓语／宾语／关键词检索三元组，可导出搭配。

用法示例：
  python 18_dict_search.py --主 可转债
  python 18_dict_search.py --谓 抑制 --宾 炒作
  python 18_dict_search.py --kw 适当性 --导出 搭配_适当性.csv
  python 18_dict_search.py            # 列出全部
"""
import argparse
import csv
from pathlib import Path

DEFAULT = Path(__file__).with_name("dict_bank.csv")
if not DEFAULT.exists():
    for cand in (Path(__file__).resolve().parent.parent / "05_词典银行" / "dict_bank.csv",
                 Path(__file__).resolve().parent.parent / "提交内容" / "05_词典银行" / "dict_bank.csv"):
        if cand.exists():
            DEFAULT = cand
            break


def load(path):
    with Path(path).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def match(row, args):
    for field, kw in (("主", args.主), ("谓", args.谓), ("宾", args.宾), ("来源文献", args.来源)):
        if kw and kw not in row[field]:
            return False
    if args.kw:
        blob = row["三元组"] + row["原句"] + row["来源文献"]
        if args.kw not in blob:
            return False
    return True


def main():
    ap = argparse.ArgumentParser(description="词典银行检索（子串匹配，可组合）")
    ap.add_argument("--主", default="", help="按主语匹配")
    ap.add_argument("--谓", default="", help="按谓语匹配")
    ap.add_argument("--宾", default="", help="按宾语匹配")
    ap.add_argument("--kw", default="", help="在三元组/原句/来源中全文匹配")
    ap.add_argument("--来源", default="", help="按来源文献匹配，如 顾明")
    ap.add_argument("--导出", default="", help="导出为 CSV 的路径")
    ap.add_argument("--path", default=str(DEFAULT), help="dict_bank.csv 路径")
    args = ap.parse_args()

    rows = [r for r in load(args.path) if match(r, args)]
    if not rows:
        print("未命中。可尝试缩短关键词（子串匹配）。")
        return
    for r in rows:
        print(f"[{r['来源文献']} p.{r['页码']}] {r['三元组']}")
        print(f"    原句：{r['原句']}")
    print(f"\n共 {len(rows)} 条。")

    if args.导出:
        out = Path(args.导出)
        with out.open("w", encoding="utf-8-sig", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
        print("已导出：", out)


if __name__ == "__main__":
    main()
