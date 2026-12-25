#!/usr/bin/env python3
"""按用户选中项导出采购链接清单（md）。

用法:
  python3 scripts/export_links.py --compare compare.json --bom bom.json \
      --source-bom BOM.xlsx --by raw --select "2,3,4,5,15,26,27,29" \
      --out "选中链接_2026-12-25.md"

--by:
  raw    原始导出 BOM 的 No.（需 --source-bom 解析位号后匹配 compare 条目）
  proc   采购清单序号（compare.json items 的 1 起始序号，与 BOM采购_*.xlsx 采购清单一致）
  desig  位号（如 C2,U34）

--select 逗号分隔；raw/proc 为序号，desig 为位号。
"""
import argparse
import json
import sys
from datetime import date
from pathlib import Path
from urllib.parse import quote

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass


def norm_desigs(s):
    return frozenset(x.strip().upper() for x in str(s or "").replace("，", ",").split(",") if x.strip())


def read_raw_bom_xlsx(path):
    import openpyxl

    wb = openpyxl.load_workbook(path, read_only=True, data_only=True)
    ws = wb.worksheets[0]
    rows = list(ws.iter_rows(values_only=True))
    if not rows:
        return {}
    header = [str(x or "").strip().lower() for x in rows[0]]
    idx_no = header.index("no.") if "no." in header else 0
    idx_des = header.index("designator") if "designator" in header else 3
    out = {}
    for r in rows[1:]:
        if r is None or r[idx_no] in (None, ""):
            continue
        try:
            no = int(str(r[idx_no]).strip())
        except ValueError:
            continue
        out[no] = {
            "designators": str(r[idx_des] or "").strip(),
            "comment": str(r[2] or "").strip() if len(r) > 2 else "",
        }
    return out


def search_url(search):
    return "https://s.taobao.com/search?q=" + quote(str(search or ""))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--compare", required=True)
    ap.add_argument("--bom", default=None, help="bom.json（可选，仅用于校验/展示）")
    ap.add_argument("--source-bom", default=None, help="原始立创 BOM xlsx（--by raw 必需）")
    ap.add_argument("--by", choices=["raw", "proc", "desig"], required=True)
    ap.add_argument("--select", required=True, help="逗号分隔的编号或位号")
    ap.add_argument("--out", default=None)
    args = ap.parse_args()

    compare = json.loads(Path(args.compare).read_text(encoding="utf-8"))
    items = compare.get("items", [])
    raw_bom = {}
    if args.by == "raw":
        if not args.source_bom:
            raise SystemExit("--by raw 需要 --source-bom BOM.xlsx")
        raw_bom = read_raw_bom_xlsx(args.source_bom)

    sel = [x.strip() for x in str(args.select).replace("，", ",").split(",") if x.strip()]
    picked = []
    missing_sel = []

    if args.by == "proc":
        for s in sel:
            try:
                i = int(s) - 1
            except ValueError:
                missing_sel.append(s)
                continue
            if 0 <= i < len(items):
                picked.append((str(i + 1), items[i]))
            else:
                missing_sel.append(s)
    elif args.by == "desig":
        wanted = {x.upper() for x in sel}
        for it in items:
            ds = norm_desigs(it.get("designators"))
            if ds & wanted:
                picked.append((",".join(sorted(ds & wanted)), it))
                wanted -= ds
        missing_sel = sorted(wanted)
    else:  # raw
        by_ds = {}
        for idx, it in enumerate(items, 1):
            by_ds.setdefault(norm_desigs(it.get("designators")), []).append((idx, it))
        for s in sel:
            try:
                no = int(s)
            except ValueError:
                missing_sel.append(s)
                continue
            rec = raw_bom.get(no)
            if not rec:
                missing_sel.append(str(no))
                continue
            ds = norm_desigs(rec["designators"])
            hit = by_ds.get(ds)
            if not hit:
                # 兜底：按位号交集匹配
                hit = [(idx, it) for idx, it in enumerate(items, 1) if ds & norm_desigs(it.get("designators"))]
            if hit:
                picked.append((str(no), hit[0][1]))
            else:
                missing_sel.append(str(no))

    out_path = args.out or f"选中链接_{date.today().isoformat()}.md"
    lines = [
        f"# 选中项采购链接 {date.today().isoformat()}",
        "",
        f"- 选择方式：{args.by}",
        f"- 已选：{args.select}",
        "- 说明：到手单价/本次成本按 compare.json 的候选包装数量估算；实际包装、运费与 SKU 以商品页/结算页为准。",
        "",
        "| 编号 | 位号 | 型号/值 | 封装 | 数量 | 推荐店铺 | 到手单价 | 本次成本 | 链接 |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    summary = []
    for no, it in picked:
        r = it.get("recommended")
        des = str(it.get("designators", ""))
        if len(des) > 40:
            des = des[:37] + "..."
        if r:
            url = r.get("url", "")
            link = f"[链接]({url})"
            cost = r.get("cost", "")
            unit = r.get("pack_unit", "")
            shop = r.get("shop", "")
        else:
            url = search_url(it.get("search"))
            link = f"[搜不到，点此搜索]({url})"
            cost = unit = shop = "—"
        lines.append(
            f"| {no} | {des} | {it.get('comment','')} | {it.get('footprint','')} | {it.get('qty','')} | {shop} | {unit} | {cost} | {link} |"
        )
        summary.append(f"{no}: {it.get('comment','')} x{it.get('qty','')} -> {url if r else '搜不到'}")

    if missing_sel:
        lines += ["", f"- 无法解析的编号/位号：{', '.join(missing_sel)}"]

    Path(out_path).write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"OK {len(picked)} selected -> {out_path}")
    for s in summary:
        print("  " + s)
    if missing_sel:
        print("  未匹配: " + ", ".join(missing_sel))


if __name__ == "__main__":
    main()
