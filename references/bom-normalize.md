# 立创 BOM 归一化规则

## 1. 常见列名（立创 EDA 导出）

| 字段 | 常见列名 |
|---|---|
| 位号 | Designator / 位号 / RefDes |
| 器件值/型号 | Comment / Value / 器件值 / 名称 |
| 封装 | Footprint / 封装 |
| 数量 | Quantity / 数量 / Qty |
| 厂商型号 | Manufacturer Part / 厂商型号 / MPN |
| 立创编号 | LCSC Part / 立创编号 |
| 供应商型号 | Supplier Part / 供应商型号 |

`parse_bom.py` 在前 30 行内找包含 ≥3 个字段的表头，缺 Designator 或 Quantity 直接报错。

## 2. 合并与数量

- 合并键：`(厂商型号 or 器件值) + 封装`（小写、去多余空格）。
- 位号去重后逗号拼接；数量求和。
- 同一器件不同封装不合并（如 0603 与 0805 的 10K）。

## 3. 分类与可替代

| 类别 | 判定 | 替代规则 |
|---|---|---|
| passive | 封装以 R/C/L 开头，或器件值含阻值/容值/感值 | 同封装、同阻值/容值、耐压/精度/功率不低于原值，可换品牌 |
| chip | 其余（含 IC/芯片/MCU/LDO/MOS/TVS/二极管 等关键词） | 必须同厂商同型号，不做跨厂商替代 |

## 4. 参数提取（阻容感）

从器件值里提取，写进 `params`，用于搜索和核对：

| 参数 | 示例 |
|---|---|
| resistance | 10K、4.7K、0R、100R、1M |
| capacitance | 100nF、22uF、220uF、10pF |
| inductance | 4.7uH、10uH |
| voltage | 25V、50V、16V |
| tolerance | 1%、5%、±1% |
| power | 1/8W、1/4W、0.1W |

缺参数时不要猜：在搜索词里保留原器件值，并在比价备注写"参数待核"。

## 5. 搜索词

| 类别 | 搜索词 | 示例 |
|---|---|---|
| passive | 封装 + 器件值（含精度/耐压） | `0603 10K 1% 1/8W`、`1206 22uF 25V` |
| chip | 厂商型号 + 封装 | `SCT2450 ESOP-8`、`DRV8701 VQFN-24` |

## 6. 输出示例

```json
{
 "key": "sct2450|esop-8",
 "designators": "U6",
 "qty": 1,
 "comment": "SCT2450",
 "footprint": "SOP-8E",
 "mpn": "SCT2450STER",
 "category": "chip",
 "params": {},
 "substitutable": false,
 "search": "SCT2450STER SOP-8E"
}
```
