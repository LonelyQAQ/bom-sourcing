#!/usr/bin/env python3
"""
把比价结果写成采购清单 xlsx（含商品链接）和 markdown 摘要。

用法:
    python3 scripts/make_xlsx.py --compare compare.json --bom bom.json \
        --out BOM采购_YYYY-MM-DD.xlsx [--md BOM采购_YYYY-MM-DD.md]
"""

import argparse
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

import datetime as dt
import json
import urllib.parse
from pathlib import Path

try:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter
except ImportError:
    print("❌ 需要 openpyxl：pip install openpyxl")
    raise SystemExit(1)


def taobao(q):
    return "https://s.taobao.com/search?q=" + urllib.parse.quote(q)


def alibaba(q):
    return "https://s.1688.com/selloffer/offer_search.htm?keywords=" + urllib.parse.quote(q)


def style_header(ws, ncol):
    fill = PatternFill("solid", fgColor="1F4E78")
    for c in range(1, ncol + 1):
        cell = ws.cell(1, c)
        cell.font = Font(bold=True, color="FFFFFF")
        cell.fill = fill
        cell.alignment = Alignment(horizontal="center", vertical="center")
    ws.freeze_panes = "A2"


def set_widths(ws, widths):
    for i, w in enumerate(widths, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def link(cell, url):
    cell.hyperlink = url
    cell.style = "Hyperlink"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compare", required=True)
    ap.add_argument("--bom", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--md", default=None)
    args = ap.parse_args()

    comp = json.loads(Path(args.compare).read_text(encoding="utf-8"))
    bom = json.loads(Path(args.bom).read_text(encoding="utf-8"))
    boards = comp["meta"].get("boards", [1])
    b0 = str(boards[0])
    b1 = str(boards[1]) if len(boards) > 1 else b0

    wb = Workbook()
    ws = wb.active
    ws.title = "采购清单"
    headers = ["序号", "位号", "型号/值", "封装", "单片数量", f"{b0}片数量",
               "推荐店铺", "商品链接", "单价x", "数量n", "运费y",
               "单件到手价", f"{b0}片成本", f"{b1}片成本", "月销", "评分", "备注"]
    ws.append(headers)
    style_header(ws, len(headers))

    md = ["| 位号 | 型号/值 | 封装 | 数量 | 推荐店铺 | 到手单价 | 链接 |",
          "|---|---|---|---|---|---|---|"]

    n = 0
    for it in comp["items"]:
        n += 1
        r = it.get("recommended")
        note = []
        if r and r.get("note"):
            note.append(r["note"])
        if it["missing"]:
            note.append("搜不到")
        if it["relaxed"]:
            note.append("已放宽门槛")
        if r:
            costs = r.get("costs", {})
            row = [n, it["designators"], it["comment"], it["footprint"], it["qty"],
                   it["qty"] * int(b0), r["shop"], "打开链接",
                   r["price"], r["qty"], r["shipping"], r["pack_unit"],
                   costs.get(b0, {}).get("cost", ""), costs.get(b1, {}).get("cost", ""),
                   r.get("monthly_sales", ""), r.get("rating", ""), "；".join(note)]
            ws.append(row)
            link(ws.cell(ws.max_row, 8), r["url"])
            md.append(f"| {it['designators']} | {it['comment']} | {it['footprint']} | {it['qty']} | "
                      f"{r['shop']} | {r['pack_unit']} 元 | [链接]({r['url']}) |")
        else:
            ws.append([n, it["designators"], it["comment"], it["footprint"], it["qty"],
                       it["qty"] * int(b0), "—", "—", "", "", "", "", "", "", "", "", "；".join(note)])
            md.append(f"| {it['designators']} | {it['comment']} | {it['footprint']} | {it['qty']} | — | — | — |")
    set_widths(ws, [6, 22, 18, 14, 10, 10, 20, 12, 9, 8, 8, 12, 12, 12, 10, 8, 16])

    ws2 = wb.create_sheet("候选比价")
    h2 = ["位号", "型号/值", "店铺", "标题", "单价x", "数量n", "运费y",
          "单件到手价", "月销", "评分", "好评率", "链接", "达标", "备注"]
    ws2.append(h2)
    style_header(ws2, len(h2))
    for it in comp["items"]:
        for c in it["candidates"]:
            ws2.append([it["designators"], it["comment"], c.get("shop"), c.get("title"),
                        c.get("price"), c.get("qty"), c.get("shipping"), c.get("pack_unit"),
                        c.get("monthly_sales"), c.get("rating"), c.get("good_rate"),
                        "打开链接", "是" if c.get("qualified") else "否", c.get("note", "")])
            link(ws2.cell(ws2.max_row, 12), c.get("url", ""))
    set_widths(ws2, [22, 18, 18, 38, 9, 8, 8, 12, 9, 7, 9, 12, 7, 18])

    ws3 = wb.create_sheet("搜不到")
    h3 = ["位号", "型号/值", "封装", "数量", "搜索关键词", "淘宝搜索", "1688搜索"]
    ws3.append(h3)
    style_header(ws3, len(h3))
    for it in comp["items"]:
        if not it["missing"]:
            continue
        ws3.append([it["designators"], it["comment"], it["footprint"], it["qty"], it["search"],
                    "淘宝搜索", "1688搜索"])
        link(ws3.cell(ws3.max_row, 6), taobao(it["search"]))
        link(ws3.cell(ws3.max_row, 7), alibaba(it["search"]))
    set_widths(ws3, [22, 18, 14, 8, 28, 12, 12])

    ws4 = wb.create_sheet("说明")
    lines = [
        f"生成时间：{dt.datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "计价：单件到手价 = (商品价 x + 运费 y) / 商品数量 n；总价按 ceil(需求数量/n) 包 + 一次运费。",
        "过滤：月销 >= %s，或 评分>=%s 且 好评>=%s%% 且 评价数>=%s。" % (
            comp["meta"].get("min_sales"), comp["meta"].get("min_rating"),
            comp["meta"].get("min_good"), comp["meta"].get("min_reviews")),
        "匹配：芯片同厂商同型号；阻容感同规格可替代（标差异）。",
        "性价比：过门槛的候选里按折算单件成本取最低；不选最贵/旗舰店溢价。",
        "注意：价格为抓取时点数据，可能变动；运费/起订量以店铺实际为准；本表不自动下单。",
        f"来源 BOM：{bom['meta'].get('source')}（{bom['meta'].get('items')} 项）",
    ]
    for s in lines:
        ws4.append([s])
    ws4.column_dimensions["A"].width = 110
    for row in ws4.iter_rows(min_row=1, max_row=ws4.max_row):
        row[0].alignment = Alignment(wrap_text=True, vertical="top")

    Path(args.out).write_bytes(b"")
    wb.save(args.out)
    print(f"✅ xlsx → {args.out}")

    if args.md:
        Path(args.md).write_text(
            f"# BOM 采购清单 {dt.date.today()}\n\n生成：{dt.datetime.now():%Y-%m-%d %H:%M}\n\n"
            + "\n".join(md)
            + "\n\n> 价格为抓取时点；不自动下单。\n",
            encoding="utf-8")
        print(f"✅ md → {args.md}")


if __name__ == "__main__":
    main()
