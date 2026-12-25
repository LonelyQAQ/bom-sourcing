#!/usr/bin/env python3
"""
比价计算：单件到手价 = (商品价 x + 运费 y) / 商品数量 n。

用法:
    python3 scripts/price_calc.py --bom bom.json --candidates candidates.json \
        --out compare.json [--boards 1,10] [--min-sales 200] \
        [--min-rating 4.7] [--min-good 98] [--min-reviews 50]

candidates.json 结构:
{
  "items": {
    "<bom key>": [
      {"shop":"店名","title":"标题","price":12.5,"qty":10,"shipping":6,
       "monthly_sales":300,"rating":4.8,"good_rate":98.5,"reviews":120,
       "url":"https://...","match":"exact|spec|mismatch","note":""}
    ]
  }
}

过滤规则:
  - match=mismatch 直接排除
  - 过门槛：月销 >= min-sales，或（评分>=min-rating 且 好评>=min-good 且 评价数>=min-reviews）
    → 大众件走月销，小众件走评价
  - 性价比 = 过门槛里“折算到所需数量”的单件成本最低；不选最贵
"""

import argparse
import json
import math
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass
from pathlib import Path


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bom", required=True)
    ap.add_argument("--candidates", required=True)
    ap.add_argument("--out", default="compare.json")
    ap.add_argument("--boards", default="1,10")
    ap.add_argument("--min-sales", type=int, default=200)
    ap.add_argument("--min-rating", type=float, default=4.7)
    ap.add_argument("--min-good", type=float, default=98.0)
    ap.add_argument("--min-reviews", type=int, default=50)
    ap.add_argument("--rank", choices=["need", "pack"], default="need")
    # need：按满足本次需求的实际成本排序；pack：严格按 (x+y)/n 单件到手价排序
    args = ap.parse_args()

    bom = json.loads(Path(args.bom).read_text(encoding="utf-8"))
    cand = json.loads(Path(args.candidates).read_text(encoding="utf-8"))
    boards_list = [int(x) for x in str(args.boards).split(",") if x.strip()]
    cards = cand.get("items", {})

    def qualifies(c):
        if c.get("match") == "mismatch":
            return False
        if int(c.get("monthly_sales") or 0) >= args.min_sales:
            return True
        return (
            float(c.get("rating") or 0) >= args.min_rating
            and float(c.get("good_rate") or 0) >= args.min_good
            and int(c.get("reviews") or 0) >= args.min_reviews
        )

    def calc(c, need):
        price = float(c.get("price") or 0)
        ship = float(c.get("shipping") or 0)
        pack = int(c.get("qty") or 0)
        if price <= 0 or pack <= 0:
            return None
        packs = math.ceil(need / pack)
        cost = packs * price + ship
        return {
            "pack_unit": round((price + ship) / pack, 4),
            "packs": packs,
            "cost": round(cost, 2),
            "eff_unit": round(cost / need, 4),
        }

    result = {"meta": {"capturedAt": cand.get("meta", {}).get("capturedAt"),
                       "boards": boards_list, "min_sales": args.min_sales,
                       "min_rating": args.min_rating, "min_good": args.min_good,
                       "min_reviews": args.min_reviews, "rank": args.rank},
              "items": []}

    for it in bom["items"]:
        key = it["key"]
        raw = cards.get(key, [])
        need = it["qty"]
        rows = []
        for c in raw:
            d = calc(c, need * boards_list[0])
            if not d:
                continue
            row = dict(c)
            row.update(d)
            row["qualified"] = qualifies(c)
            # 各片数的总价
            row["costs"] = {str(b): calc(c, need * b) for b in boards_list}
            rows.append(row)
        rows.sort(key=lambda r: r["eff_unit"] if args.rank == "need" else r["pack_unit"])
        qualified = [r for r in rows if r["qualified"]]
        relaxed = False
        if not qualified and rows:
            qualified = rows
            relaxed = True
        rec = qualified[0] if qualified else None
        backup = qualified[1] if len(qualified) > 1 else None
        result["items"].append({
            "key": key,
            "designators": it["designators"],
            "comment": it.get("comment"),
            "footprint": it.get("footprint"),
            "qty": need,
            "category": it.get("category"),
            "search": it.get("search"),
            "missing": not rows,
            "relaxed": relaxed,
            "recommended": rec,
            "backup": backup,
            "candidates": rows,
        })

    Path(args.out).write_text(json.dumps(result, ensure_ascii=False, indent=1), encoding="utf-8")

    ok = sum(1 for i in result["items"] if i["recommended"])
    miss = sum(1 for i in result["items"] if i["missing"])
    print(f"✅ {len(result['items'])} 项：有推荐 {ok}，搜不到 {miss} → {args.out}")
    for i in result["items"]:
        if i["missing"]:
            print(f"  ❌ 搜不到: {i['designators']} {i['comment']} {i['footprint']}  搜索: {i['search']}")
            continue
        r = i["recommended"]
        tag = "（已放宽门槛）" if i["relaxed"] else ""
        print(f"  {i['designators']} {i['comment']} ×{i['qty']}: "
              f"{r['shop']} 单件到手价 {r['pack_unit']} 元 / 本次≈{r['eff_unit']} 元 {tag} {r['url']}")
        if i["backup"]:
            b = i["backup"]
            print(f"      次选: {b['shop']} 单件 {b['pack_unit']} 元 / 本次≈{b['eff_unit']} 元 {b['url']}")


if __name__ == "__main__":
    main()
