# -*- coding: utf-8 -*-
"""步骤 20：生成实体附录 A（补充结果）与附录 B（数据说明＋复现说明）

数据来源全部为已落盘结果文件，不重新估计：
  data/clean/tables/eventstudy_all.csv
  data/clean/tables/eventstudy_pretrend_tests.csv
  data/clean/tables/tab_mechanism.csv
  data/clean/tables/dev_*.csv
  data/clean/tables/psm_matched_codes.csv
  data/clean/tables/tab_control_outcome.csv
输出：paper/附录A.docx、paper/附录B.docx
"""
import os

import pandas as pd
from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml.ns import qn
from docx.shared import Cm, Pt

BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TAB = os.path.join(BASE, "data", "clean", "tables")
FIGDIR = os.path.join(BASE, "data", "clean", "figs")
OUT = os.path.join(BASE, "paper")
os.makedirs(OUT, exist_ok=True)


def new_doc():
    d = Document()
    st = d.styles["Normal"]
    st.font.name = "Times New Roman"
    st.font.size = Pt(10.5)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), "宋体")
    return d


def h(d, t, size=14):
    p = d.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = p.add_run(t)
    r.bold = True
    r.font.name = "SimHei"
    r.font.size = Pt(size)
    r._element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")


def sub(d, t, size=11):
    p = d.add_paragraph()
    r = p.add_run(t)
    r.bold = True
    r.font.name = "SimHei"
    r.font.size = Pt(size)
    r._element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")


def para(d, t):
    p = d.add_paragraph(t)
    p.paragraph_format.first_line_indent = Pt(21)
    p.paragraph_format.space_after = Pt(6)
    p.paragraph_format.line_spacing = 1.5


def note(d, t):
    p = d.add_paragraph(t)
    for r in p.runs:
        r.font.size = Pt(9)


def table(d, df, cap=None):
    if cap:
        p = d.add_paragraph()
        r = p.add_run(cap)
        r.bold = True
        r.font.size = Pt(9)
        r.font.name = "SimHei"
        r._element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    t = d.add_table(rows=1, cols=len(df.columns))
    t.style = "Table Grid"
    for j, c in enumerate(df.columns):
        cell = t.rows[0].cells[j]
        cell.text = ""
        r = cell.paragraphs[0].add_run(str(c))
        r.bold = True
        r.font.size = Pt(8)
    for _, row in df.iterrows():
        cells = t.add_row().cells
        for j, c in enumerate(df.columns):
            v = row[c]
            if isinstance(v, float):
                v = f"{v:.4f}"
            cells[j].text = ""
            r = cells[j].paragraphs[0].add_run(str(v))
            r.font.size = Pt(8)
    return t


def figure(d, path, cap, width=15.5):
    if not os.path.exists(path):
        print("MISSING FIG", path)
        return
    p = d.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    p.add_run().add_picture(path, width=Cm(width))
    c = d.add_paragraph()
    c.alignment = WD_ALIGN_PARAGRAPH.CENTER
    r = c.add_run(cap)
    r.bold = True
    r.font.size = Pt(9)
    r.font.name = "SimHei"
    r._element.rPr.rFonts.set(qn("w:eastAsia"), "黑体")


def build_appendix_a():
    d = new_doc()
    h(d, "附录A  补充结果")
    para(d, "本附录汇总正文未完整列出的中间结果，与正文表1—表5同源、同口径。事件研究的三种分箱设定"
            "（S1、S3—S5）与正文S2使用同一份券—日面板、同一组控制变量与同一聚类方式；定价偏离度部分"
            "对应正文第五节（三）；匹配清单对应正文第六节的倾向得分匹配。")

    es = pd.read_csv(os.path.join(TAB, "eventstudy_all.csv"))

    sub(d, "表A1  S1（20交易日格）事件研究：暴露度×bin 交互项系数")
    s1 = es[es["设"] == "S1_基准20日格"].copy()
    s1["k"] = s1["k"].astype(int)
    cols = ["换手率", "日内振幅", "20日已实现波动", "转股溢价率"]
    wide = s1.pivot_table(index="k", columns="dep", values="coef").reindex(columns=cols)
    se = s1.pivot_table(index="k", columns="dep", values="se").reindex(columns=cols)
    out = pd.DataFrame({"bin": wide.index})
    for c in cols:
        out[c + "_系数"] = wide[c].values
        out[c + "_标准误"] = se[c].values
    table(d, out.round(4))
    note(d, "注：基准期为 bin=-1（2022-08-01 前 20 个交易日）；改革前联合检验 χ²(7)=41.39，p=6.8×10⁻⁷，"
            "未通过平行趋势；标准误按券聚类。该设定与正文 S2 并列报告，不单独用于因果推断。")

    sub(d, "表A2  S2（半年格）其余被解释变量")
    rows = []
    for dep in ["日内振幅", "20日已实现波动", "转股溢价率"]:
        r = es[(es["设"] == "S2_2021基准半年格") & (es["dep"] == dep)].sort_values("k")
        for _, x in r.iterrows():
            rows.append({"被解释变量": dep, "期间": int(x["k"]), "系数": round(x["coef"], 4),
                         "标准误": round(x["se"], 4), "t": round(x["t"], 2)})
    table(d, pd.DataFrame(rows))
    note(d, "注：S2 以 2021H2 为基准期；振幅与 20 日已实现波动的改革前联合检验 p 值均小于 10⁻⁹，"
            "不满足平行趋势，正文只作水平比较；转股溢价率 χ²(5)=10.52，p=0.062。")

    rows = []
    for tag in ["S3_剔除抢跑期", "S4_短窗口±2格", "S5_券特定趋势"]:
        r = es[(es["设"] == tag) & (es["dep"] == "换手率")].sort_values("k")
        for _, x in r.iterrows():
            rows.append({"设定": tag, "bin": int(x["k"]), "系数": round(x["coef"], 4),
                         "标准误": round(x["se"], 4), "t": round(x["t"], 2)})
    table(d, pd.DataFrame(rows), "表A3  S3—S5 换手率事件研究系数")
    note(d, "注：S3 剔除 2022-05~2022-07 抢跑期、以 bin=-8 为基准，改革前联合检验 χ²(7)=27.17、p=0.0003；"
            "S4 为前后各 2 格短窗口；S5 加入券特定线性趋势。三者均未通过平行趋势检验，仅用于稳健性对照。")

    sub(d, "图A1—图A4  各分箱设定下的事件研究（暴露度×bin 系数与95%置信区间）")
    for fn, cap in [("es_s1_base.png", "图A1  S1：20交易日格（基准 bin=-1）"),
                    ("es_s3_droprunup.png", "图A2  S3：剔除2022-05~07抢跑期（基准 bin=-8）"),
                    ("es_s4_shortwin.png", "图A3  S4：±2格短窗口"),
                    ("es_s5_bondtrend.png", "图A4  S5：加入券特定线性趋势")]:
        figure(d, os.path.join(FIGDIR, fn), cap)

    mech = pd.read_csv(os.path.join(TAB, "tab_mechanism.csv"))
    table(d, mech[["机制/分组", "coef", "se", "t", "p", "N", "bonds", "star"]].round(4),
          "表A4  机制检验：五类被解释变量")
    note(d, "注：正文表2“与正股联动”一行取自本表的转债—正股联动行（-0.029，p=0.138），其余各列取自"
            "基准回归 tab_did.csv，两者在缩尾顺序上略有差异，故系数在第 3 位小数上不完全一致。")

    sub(d, "表A5  定价偏离度：分位回归、替代口径与子样本分解")
    for fn, cap in [("dev_quantile.csv", "（1）分位回归"),
                    ("dev_alt_measures.csv", "（2）替代口径"),
                    ("dev_subsample_equity_debt.csv", "（3）按转股价值／纯债价值子样本分解"),
                    ("dev_denominator_composition.csv", "（4）分母构成"),
                    ("dev_tail_lpm.csv", "（5）尾部线性概率模型")]:
        fp = os.path.join(TAB, fn)
        if os.path.exists(fp):
            table(d, pd.read_csv(fp).round(4), cap)
    note(d, "注：对应正文第五节（三）关于 P/max(CV,BV)−1 构成效应的讨论，口径与正文一致。")

    ctrl = os.path.join(TAB, "tab_control_outcome.csv")
    if os.path.exists(ctrl):
        sub(d, "表A6  不受新规约束的对照：正股换手率")
        table(d, pd.read_csv(ctrl).round(4))
        note(d, "注：对应正文第四节（六）。被解释变量为正股换手率（%），控制变量中剔除正股换手率本身，"
                "其余设定同式(1)。")

    psm = pd.read_csv(os.path.join(TAB, "psm_matched_codes.csv"))
    sub(d, "表A7  PSM 匹配保留的券清单")
    para(d, f"共 {len(psm)} 只券进入匹配样本，与未匹配样本合计构成正文第六节 PSM 一行的 387,353 个观测。")
    codes = psm["matched_code"].astype(str).tolist()
    t = d.add_table(rows=1, cols=8)
    t.style = "Table Grid"
    for j in range(8):
        c = t.rows[0].cells[j]
        c.text = ""
        r = c.paragraphs[0].add_run("代码")
        r.bold = True
        r.font.size = Pt(8)
    for i in range(0, len(codes), 8):
        cells = t.add_row().cells
        for j in range(8):
            cells[j].text = ""
            r = cells[j].paragraphs[0].add_run(codes[i + j] if i + j < len(codes) else "")
            r.font.size = Pt(8)
    fp = os.path.join(OUT, "附录A.docx")
    d.save(fp)
    print("saved:", fp)


def find(name, *cands):
    for c in cands:
        if os.path.exists(c):
            return c
    raise FileNotFoundError(name)


def build_appendix_b():
    d = new_doc()
    h(d, "附录B  数据说明与复现说明")
    srcs = [find("数据说明", os.path.join(BASE, "提交内容", "02_数据", "数据说明.md"),
                 os.path.join(BASE, "data", "数据说明.md")),
            find("复现说明", os.path.join(BASE, "提交内容", "03_代码", "复现说明.md"),
                 os.path.join(BASE, "code", "复现说明.md"))]

    def flush(buf):
        if not buf:
            return
        tbl = d.add_table(rows=0, cols=len(buf[0]))
        tbl.style = "Table Grid"
        for i, row in enumerate(buf):
            cells = tbl.add_row().cells
            for j, v in enumerate(row):
                if j >= len(cells):
                    continue
                cells[j].text = ""
                r = cells[j].paragraphs[0].add_run(v)
                r.font.size = Pt(8)
                r.bold = (i == 0)
        d.add_paragraph("")

    for src in srcs:
        buf = []
        for line in open(src, encoding="utf-8").read().splitlines():
            s = line.strip()
            if s.startswith("|"):
                if set(s) <= set("|-: "):
                    continue
                buf.append([x.strip() for x in s.strip("|").split("|")])
                continue
            flush(buf)
            buf = []
            if not s:
                continue
            if s.startswith("#"):
                lvl = len(s) - len(s.lstrip("#"))
                sub(d, s.lstrip("# ").strip(), 12 if lvl <= 1 else 11)
            else:
                p = d.add_paragraph(s)
                p.paragraph_format.line_spacing = 1.5
        flush(buf)
    fp = os.path.join(OUT, "附录B.docx")
    d.save(fp)
    print("saved:", fp)


if __name__ == "__main__":
    build_appendix_a()
    build_appendix_b()
