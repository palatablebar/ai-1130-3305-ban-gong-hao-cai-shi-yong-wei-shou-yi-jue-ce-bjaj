# 办公耗材试用位收益决策 · 业务规格

批发电商投放员提交企业耗材试用曝光机会。复盘分位置曝光和延迟首单，构建贝叶斯平滑概率，按样本支持度和边际收益控制试用位。

最终输出为按净增收益签发的试用放量指令。决策状态以 `result.decision` 为准，`stages` 按计算顺序保留输入与结果摘要。

## 决策阶段

### `placement_ledger`

按唯一曝光去重并截断未来记录，同 ID 矛盾时明确拒绝这批输入。

输入字段 `views`（rows）、`as_of`（int）。

可复算核对项 `duplicates`、`observed_views.0.id`。

### `first_order_window`

仅满期点击可作转化分母；一笔订单至多归到最近的有资格曝光。

输入字段 `observed_views`（rows）、`orders`（rows）、`as_of`（int）、`horizon`（int）。

可复算核对项 `mature_orders`、`censored_clicks`。

### `account_likelihood`

CTR 使用位置逆倾向和 Beta 先验；CVR 只在已结算点击上平滑。

输入字段 `observed_views`（rows）、`mature_orders`（obj）、`slot_propensity`（obj）。

可复算核对项 `likelihood.ctr`、`likelihood.cvr`、`likelihood.mature`。

### `margin_screen`

按可归因的点击并转化概率计算每次曝光期望净毛利，以最低满期支持度保护放量。

输入字段 `likelihood`（obj）、`cost`（num）、`margin`（num）、`min_gain`（num）、`minimum_support`（int）。

可复算核对项 `gain_review.expected_gain`、`gain_review.shortfalls`。

### `trial_release`

先处理成熟度拦截再判断利润，把仍待结算的曝光和订单证据一并归档。

输入字段 `gain_review`（obj）、`likelihood`（obj）、`censored_clicks`（words）、`order_attribution`（obj）。

可复算核对项 `decision`、`expected_gain`、`evidence.mature`。

## 单据与核对

`rows` 是由对象组成的数组，`obj` 是键值对象，`words` 是字符串数组，`ints` 是整数数组。数值须有限。快照中的后续字段由前序模块派生。

单据时点使用业务输入约定的分钟或日序，具体单位见阶段规则。运行指纹以按键排序的 UTF-8 JSON 计算 SHA-256。相同单据与策略重跑生成同一指纹。

下游动作由 `result.handoff` 记录。业务状态与请求错误分别处理。字段缺失或无效返回 422。有效单据依据模块输出给出签发、冻结、转派或保留证据的结论。
