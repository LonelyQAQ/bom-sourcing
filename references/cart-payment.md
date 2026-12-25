# 加购与确认订单页操作（browser-use）

前置：外部 Edge/Chrome 已通过 Qoder Browser Connector 连接，淘宝已登录；只操作本次选中商品，**任何情况下不点“立即支付/提交订单”**。

## 1. 连接与标签页

- 每轮重新 `createBrowserAgent()` → `browsers.list()` → `browsers.get(id)` → `tabs.new()`；上一轮的 tab 可能 `TAB_NOT_OWNED`。
- 结束时若要留给用户付款：`(await browser.capabilities.get('visibility')).set(true)` + `await tab.markDeliverable()`，保持确认订单页打开。

## 2. 打开商品页并选 SKU

- 用 `tab.goto('https://item.taobao.com/item.htm?id=...')`，等待 3s，读 `tab.ax.get('state',{disableDiffing:true})`。
- 页面有 `ID: skuOptionsArea` 时，按规格精确点击：
  `tab.playwright.getByText('0603 470nF ±10% X7R', {exact:true}).click()`
  再点电压/封装：`getByText('50V', {exact:true})`、`getByText('0603', {exact:true})`。
- 每个 SKU 点击后等 0.7–1s；多规格列表不要凭默认项加购。
- 芯片多 SKU（如 翻好的/散新货/全新原装）：默认选「全新原装」，若价格高于推荐价需在结果里说明。
- 若 SKU 无法确认（如只有通用型号的弹簧顶针 Hxxx 系列）：跳过并告知用户，不猜 SKU。

## 3. 数量与购物车行

- 商品页的数量 `input` 用 `getByRole('textbox').last().fill('N')` **可能不生效（仍按 1 加购）**；不要在商品页死磕。
- 先按默认 1 加购，再到购物车页统一改数量：

```js
// 购物车页：div[class*="cartItemDPQContainer"] 内含标题与数量 input
const conts = tab.playwright.locator('div[class*="cartItemDPQContainer"]');
for (let i=0;i<await conts.count();i++){
  const t = await conts.nth(i).innerText();
  if (t.includes('P2835P1IRS7G12')) {
    const inp = conts.nth(i).locator('input');
    await inp.click(); await inp.fill('50'); await inp.press('Enter');
    await sleep(1600);
    // 如有“确定”弹窗：getByRole('button',{name:'确定',exact:true}).click()
  }
}
```

- 注意：购物车里可能有几十件历史商品，按标题/规格关键字定位行，不要用全局 nth。
- 数量换算：贴片阻容常为 100只/50只整包；按需 N 颗时拍 `ceil(N/pack)`；用户要求备用数量时按用户规则（如芯片 5、贴片 50、电解 10+）折算到拍数。

## 4. 勾选本次商品（不要全选）

- 每行容器 `div[class*="cartItemInfoContainer"]`，其内 `.ant-checkbox` 为勾选框；隐藏的 `input[type=checkbox]` 直接 click 可能超时。
- 逐行匹配标题/规格后点击 `.ant-checkbox`，点击后该行和店铺行会一起勾选；确认页面底部出现 `结算(N)` 且 N 等于本次商品数。
- **不要点顶部“全选”**（会把历史购物车商品一起选中）。

## 5. 结算 → 确认订单页

- 点 `getByText('结算(N)', {exact:true})`，等待 4s，URL 应为 `https://buy.taobao.com/auction/order/confirm_order.htm`，标题「确认订单」。
- 核对：商品行数/规格/数量、合计金额、支付宝已选、收货地址；报告金额。
- 停在确认订单页即可，页面有「立即支付」按钮也**绝不点击**；把 tab `markDeliverable()` + 可见窗口交还用户付款。

## 6. 常见坑

| 现象 | 处理 |
|---|---|
| TAB_NOT_OWNED | 重新 createBrowserAgent + tabs.new（或 claimTab 用户标签） |
| 商品页填数量后仍加 1 | 到购物车页对应行 input 填值+Enter |
| 点击隐藏 checkbox 超时 | 点击行内 `.ant-checkbox` |
| 勾选后结算件数不对 | 逐行核对 `.ant-checkbox` 类是否含 `ant-checkbox-checked`，或看 `结算(N)` |
| 多规格标题为系列链接 | 必须在详情页确认所选 SKU 与 BOM 封装/容值/耐压一致 |
| 搜不到/无确定 SKU | 不加购，在清单中标“搜不到”并给搜索链接 |
| 风控/验证码/登录失效 | 停止并让用户处理，不绕过 |
