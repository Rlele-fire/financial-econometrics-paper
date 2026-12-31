# -*- coding: utf-8 -*-
"""写入 10 条已逐字段核实的中文核心期刊文献。

每条均在“验证URL”所指页面上实际读到：完整题名、全部作者、期刊名、年份、期号、起止页码。
数据来源：期刊官网/CNKI 期刊门户、维普期刊详情页、《中国经济问题》编辑部目录页。
"""
import csv
import os

OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                   "data", "clean", "tables", "refs_cn.csv")

HEADER = ["序号", "题名", "作者", "期刊", "年份", "期号", "页码", "验证URL", "对应主题线"]

ROWS = [
    # ① 可转债定价与转股溢价
    [1,
     "中国可转换债券定价研究",
     "郑振龙;林海",
     "厦门大学学报(哲学社会科学版)",
     "2004",
     "2",
     "93-99",
     "https://xmds.cbpt.cnki.net/portal/journal/portal/client/paper/373bb3ab626bd3695ca28b510a68d1bd",
     "①可转债定价与转股溢价"],
    [2,
     "可转换公司债券申购和收益的影响因素研究——基于信用申购以来的经验证据",
     "蒋彧;乔玉晗",
     "中国经济问题",
     "2021",
     "4",
     "50-63",
     "http://zgjjwt.juqk.net/sell/itemid-149442.shtml",
     "①可转债定价与转股溢价"],
    [3,
     "中国可转债折价成因分析",
     "李汉军;罗长林;马书博",
     "中央财经大学学报",
     "2014",
     "2",
     "44-50",
     "https://lib.cqvip.com/Qikan/Article/Detail?id=48456411",
     "①可转债定价与转股溢价"],
    # ② 可转债投机炒作、异常波动与监管
    [4,
     "深市可转债市场发展及运行情况分析",
     "曾蓓蓓",
     "证券市场导报",
     "2020",
     "11",
     "57-61,77",
     "https://zqscdb.szse.cn/cn/article/id/0931daa6-9d53-4968-b593-9a5c5c3e1977",
     "②可转债投机炒作/异常波动与监管"],
    [5,
     "浅析可转债新规对市场的影响",
     "张政",
     "债券",
     "2022",
     "11",
     "78-80",
     "https://lib.cqvip.com/Qikan/Article/Detail?id=7108385499",
     "②可转债投机炒作/异常波动与监管"],
    # ③ 涨跌幅限制与波动/磁吸效应
    [6,
     "交易限制与股票市场定价效率——基于创业板涨跌幅限制放宽的准自然实验研究",
     "顾明;曾力;陈海强;倪博",
     "金融研究",
     "2022",
     "11",
     "189-206",
     "http://www.jryj.org.cn/CN/abstract/abstract1122.shtml",
     "③涨跌幅限制与波动/磁吸效应"],
    [7,
     "涨跌停制度变革、股票流动性与资本市场表现",
     "赵家悦;卢锐;柳建华;Jerry Cao",
     "金融研究",
     "2024",
     "3",
     "113-131",
     "http://www.jryj.org.cn/CN/abstract/abstract1316.shtml",
     "③涨跌幅限制与波动/磁吸效应"],
    [8,
     "中国股市涨跌停板对投资者交易行为的影响",
     "李超",
     "中央财经大学学报",
     "2005",
     "9",
     "30-34",
     "https://lib.cqvip.com/Qikan/Article/Detail?id=20134945",
     "③涨跌幅限制与波动/磁吸效应"],
    # ④ 投资者适当性门槛与散户交易
    [9,
     "法律社会学语境下新三板市场投资者准入限制制度的社会利益目标分析",
     "徐冬根",
     "比较法研究",
     "2016",
     "4",
     "36-45",
     "https://lib.cqvip.com/Qikan/Article/Detail?id=669630921",
     "④投资者适当性门槛与散户交易"],
    [10,
     "互联网金融投资者准入制度的经济分析",
     "吴艳梅;李敏",
     "理论与改革",
     "2017",
     "1",
     "142-147",
     "https://lib.cqvip.com/Qikan/Article/Detail?id=670980351",
     "④投资者适当性门槛与散户交易"],
]

os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(HEADER)
    w.writerows(ROWS)

print("written:", OUT, "rows:", len(ROWS))
