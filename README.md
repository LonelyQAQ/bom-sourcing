# BOM 淘宝/1688 采购比价

把立创 EDA 的 BOM 变成带链接、可下单的比价清单：按到手价挑"性价比最高"，不选最贵；经用户明确授权后可按选中项导出链接、加入购物车并打开确认订单页（不付款）。

## 快速使用

```bash
# 1. BOM 归一化
python3 scripts/parse_bom.py BOM.xlsx --out bom.json

# 2. 浏览器搜完候选后（candidates.json），算到手价并排序
python3 scripts/price_calc.py --bom bom.json --candidates candidates.json --out compare.json

# 3. 出采购清单（xlsx + md，含商品链接）
python3 scripts/make_xlsx.py --compare compare.json --bom bom.json \
  --out "BOM采购_$(date +%F).xlsx" --md "BOM采购_$(date +%F).md"

# 4. 按用户选中项导出链接（--by raw 原始BOM No. / proc 采购清单序号 / desig 位号）
python3 scripts/export_links.py --compare compare.json --bom bom.json \
  --source-bom BOM.xlsx --by raw --select "2,3,4,5,15,26,27,29" \
  --out "选中链接_$(date +%F).md"
```

## 加购与确认订单页

仅在用户当前消息明确授权时执行，详见 `SKILL.md` 步骤 9–10 与 `references/cart-payment.md`：

- 多规格商品在详情页选对 SKU；无法确定 SKU 的条目跳过并说明。
- 加购后在购物车页改数量、逐行勾选（不点全选），核对 `结算(N)`。
- 点“结算”进入确认订单页，**绝不点“立即支付/提交订单”**，由用户自己付款。

## 计价与筛选

- 单件到手价 = (商品价 + 运费) / 一包数量；再按需求数量折算总价。
- 大众常用件：月销 ≥200；小众件：评分 ≥4.7、好评 ≥98%、评价数 ≥50。
- 芯片必须同厂商同型号；阻容感可同规格替代。
- 达标候选里取折算单件成本最低的作为推荐，另给次选。

## 输出

- `BOM采购_<日期>.xlsx`：采购清单 / 候选比价 / 搜不到 / 说明（每行带商品链接）。
- `BOM采购_<日期>.md`：手机可读的清单。
- `选中链接_<日期>.md`：按用户选中项导出的链接/店铺/单价清单。

## 要求与边界

- Python 3 + openpyxl；外部 Edge/Chrome 已登录淘宝、1688（Qoder Browser Connector）。
- 默认只搜索、比价；未经用户当前轮明确授权不加购、不点“结算”；任何情况下不付款、不提交订单；不绕过验证码/登录。
- 价格、运费、月销为抓取时点数据，以店铺结算页为准。
