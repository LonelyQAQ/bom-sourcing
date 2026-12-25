#!/usr/bin/env python3
"""
把立创 EDA 导出的 BOM xlsx 归一化为比价用 JSON。

用法:
    python3 scripts/parse_bom.py BOM.xlsx --out bom.json [--sheet 工作表名]

输出字段:
    designators 位号（合并后逗号分隔）
    qty         总数量
    comment     器件值/型号
    footprint   封装
    mpn         厂商型号
    lcsc        立创编号
    category    passive / chip
    params      阻容感关键参数（阻值/容值/耐压/精度/功率/感值）
    substitutable 阻容感=True，芯片=False
    search      搜索关键词（淘宝/1688）
"""

import argparse
import json
import re
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
from pathlib import Path

try:
    from openpyxl import load_workbook
except ImportError:
    print("❌ 需要 openpyxl：pip install openpyxl")
    sys.exit(1)

HEADER_ALIASES = {
    "designator": ["designator", "位号", "refdes", "reference", "references"],
    "comment": ["comment", "value", "器件值", "名称", "型号", "标称值"],
    "footprint": ["footprint", "封装"],
    "quantity": ["quantity", "数量", "qty", "count"],
    "mpn": ["manufacturer part", "厂商型号", "mpn", "manufacturer part number"],
    "lcsc": ["lcsc part", "立创编号", "lcsc", "lcsc part #"],
    "supplier": ["supplier part", "供应商型号", "供应商编号"],
}

PASSIVE_FP = re.compile(r"^(R|C|L)\d{3,4}|^(RES|CAP|IND)", re.I)
RES_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(R|K|M|Ω|k|m)?\b", re.I)
CAP_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(p|n|u|µ|m)F", re.I)
IND_RE = re.compile(r"(\d+(?:\.\d+)?)\s*(u|µ|n|m)H", re.I)
VOLT_RE = re.compile(r"(\d+(?:\.\d+)?)\s*V\b", re.I)
TOL_RE = re.compile(r"±?\s*(\d+(?:\.\d+)?)\s*%")
PWR_RE = re.compile(r"(\d+)\s*/\s*(\d+)\s*W", re.I)
CHIP_HINT = re.compile(r"IC|芯片|MCU|LDO|MOS|TVS|二极管|三极管|运放|驱动", re.I)
OTHER_FP = re.compile(r"CONN|HDR|Header|FPC|KF301|XT60|LED", re.I)
SIZE_RE = re.compile(r"(0201|0402|0603|0805|1206|1210|1812|2512)")
CHIP_FP = re.compile(r"(SOP|SOIC|QFN|DFN|SOT|TSSOP|ESOP|LQFP|TQFP|BGA|VQFN|TO-\d|SOD|SMA|SMB|SMC|DIP|SSOP|MSOP)", re.I)


def norm(s):
    return re.sub(r"\s+", " ", str(s or "")).strip()


def find_header(ws):
    for r in range(1, min(ws.max_row, 30) + 1):
        cells = [norm(ws.cell(r, c).value).lower() for c in range(1, ws.max_column + 1)]
        hit = 0
        for aliases in HEADER_ALIASES.values():
            if any(a in cells for a in aliases):
                hit += 1
        if hit >= 3:
            return r
    return None


def map_columns(ws, header_row):
    cols = {}
    for c in range(1, ws.max_column + 1):
        v = norm(ws.cell(header_row, c).value).lower()
        for key, aliases in HEADER_ALIASES.items():
            if key not in cols and v in aliases:
                cols[key] = c
    return cols


def extract_params(comment):
    p = {}
    m = CAP_RE.search(comment)
    if m:
        p["capacitance"] = f"{m.group(1)}{m.group(2).lower()}F"
    m = IND_RE.search(comment)
    if m:
        p["inductance"] = f"{m.group(1)}{m.group(2).lower()}H"
    if "capacitance" not in p and "inductance" not in p:
        m = RES_RE.search(comment)
        if m:
            p["resistance"] = f"{m.group(1)}{(m.group(2) or '').upper()}"
    m = VOLT_RE.search(comment)
    if m:
        p["voltage"] = f"{m.group(1)}V"
    m = TOL_RE.search(comment)
    if m:
        p["tolerance"] = f"{m.group(1)}%"
    m = PWR_RE.search(comment)
    if m:
        p["power"] = f"{m.group(1)}/{m.group(2)}W"
    return p


def is_passive(comment, footprint):
    if OTHER_FP.search(footprint or "") or CHIP_FP.search(footprint or "") or CHIP_HINT.search(comment):
        return False
    if PASSIVE_FP.search(footprint or ""):
        return True
    return bool(CAP_RE.search(comment) or IND_RE.search(comment) or RES_RE.search(comment))


def build_search(comment, footprint, mpn, passive, params, category):
    if passive:
        size = SIZE_RE.search(footprint or "")
        size = size.group(1) if size else ""
        if "capacitance" in params:
            return " ".join(x for x in [size, params["capacitance"], params.get("voltage")] if x)
        if "resistance" in params:
            return " ".join(x for x in [size, params["resistance"], params.get("tolerance"), params.get("power")] if x)
        if "inductance" in params:
            return " ".join(x for x in [size, params["inductance"]] if x)
        return " ".join(x for x in [size, comment] if x)
    if category == "other":
        c = (mpn or comment).strip().rstrip(".")
        if "2X3" in c.upper() or "2x3" in c:
            return "2.54mm 2x3P 双排针"
        return c
    return " ".join(x for x in [mpn or comment, footprint if len(footprint) < 20 else ""] if x).strip()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("bom")
    ap.add_argument("--out", default="bom.json")
    ap.add_argument("--sheet", default=None)
    args = ap.parse_args()

    path = Path(args.bom)
    if not path.exists():
        print(f"❌ 文件不存在: {path}")
        sys.exit(1)

    wb = load_workbook(path, data_only=True, read_only=True)
    ws = wb[args.sheet] if args.sheet else wb[wb.sheetnames[0]]
    header = find_header(ws)
    if not header:
        print("❌ 找不到表头（需要包含 Designator/Comment/Quantity/Footprint 等列）")
        sys.exit(1)
    cols = map_columns(ws, header)
    for need in ("designator", "quantity"):
        if need not in cols:
            print(f"❌ 缺少必需列: {need}")
            sys.exit(1)

    merged = {}
    for r in range(header + 1, ws.max_row + 1):
        def cell(key):
            c = cols.get(key)
            return ws.cell(r, c).value if c else None

        des = norm(cell("designator"))
        qty = cell("quantity")
        if not des or qty in (None, ""):
            continue
        try:
            qty = int(float(qty))
        except (TypeError, ValueError):
            continue
        if qty <= 0:
            continue
        comment = norm(cell("comment"))
        fp = norm(cell("footprint"))
        mpn = norm(cell("mpn"))
        lcsc = norm(cell("lcsc"))
        supplier = norm(cell("supplier"))
        key = f"{(mpn or comment).lower()}|{fp.lower()}"
        it = merged.get(key)
        if not it:
            it = {
                "designators": set(), "qty": 0, "comment": comment, "footprint": fp,
                "mpn": mpn, "lcsc": lcsc, "supplier": supplier,
            }
            merged[key] = it
        it["designators"].update(x.strip() for x in re.split(r"[,;\s]+", des) if x.strip())
        it["qty"] += qty

    items = []
    for key, it in merged.items():
        comment = it["comment"]
        fp = it["footprint"]
        passive = is_passive(comment, fp)
        if passive:
            category = "passive"
        elif OTHER_FP.search(fp or ""):
            category = "other"
        else:
            category = "chip"
        params = extract_params(comment) if passive else {}
        search = build_search(comment, fp, it["mpn"], passive, params, category)
        items.append({
            "key": key,
            "designators": ",".join(sorted(it["designators"])),
            "qty": it["qty"],
            "comment": comment,
            "footprint": fp,
            "mpn": it["mpn"],
            "lcsc": it["lcsc"],
            "supplier": it["supplier"],
            "category": category,
            "params": params,
            "substitutable": passive,
            "search": search,
        })

    items.sort(key=lambda x: (x["category"], x["comment"], x["footprint"]))
    out = {
        "meta": {"source": str(path), "sheet": ws.title, "items": len(items),
                 "total_qty": sum(i["qty"] for i in items)},
        "items": items,
    }
    Path(args.out).write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"✅ {len(items)} 项 → {args.out}")
    for i in items[:8]:
        print(f"  {i['designators']}: {i['comment']} {i['footprint']} ×{i['qty']} [{i['category']}] 搜: {i['search']}")


if __name__ == "__main__":
    main()
