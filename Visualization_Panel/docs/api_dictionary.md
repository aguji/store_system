# API 字典

本文档记录新版 `api_v2` 接口、字段含义和数据来源。所有新版页面应以本文档为准，避免不同页面重复定义指标。

## 通用说明

基础地址：

```text
http://127.0.0.1:5001
```

统一前缀：

```text
/api/v2
```

前端统一通过 `js/config.js` 中的 `API_BASE_URL` 配置 API 地址。

## Dashboard

### GET `/api/v2/dashboard/summary`

用途：首页 KPI 汇总。

参数：

- `month`：可选，格式 `YYYY-MM`。

字段：

| 字段 | 含义 |
| --- | --- |
| `total_gmv` | 销售流水总额 |
| `refund_amount` | 退款金额绝对值 |
| `net_gmv` | 净 GMV |
| `order_count` | 销售订单数 |
| `store_count` | 有流水门店数 |
| `employee_count` | 有流水员工数 |
| `sales_line_count` | 销售明细行数 |
| `return_line_count` | 退货明细行数 |
| `data_month` | 查询月份 |
| `data_latest_time` | 当前口径最新流水时间 |

SQL 来源：`sql/dashboard_queries.sql`、`vw_transaction_ledger`。

### GET `/api/v2/dashboard/monthly`

用途：首页月趋势。

字段：

| 字段 | 含义 |
| --- | --- |
| `month` | 月份 |
| `sales` | 当月销售流水 |
| `refund` | 当月退款金额绝对值 |
| `net` | 当月净 GMV |
| `order_count` | 当月订单数 |

SQL 来源：`sql/dashboard_queries.sql`、`vw_transaction_ledger`。

## Stores

### GET `/api/v2/stores/rank`

用途：首页和门店页的门店排名。

参数：

- `month`：可选。
- `limit`：可选，默认 15，最大 100。

字段：

| 字段 | 含义 |
| --- | --- |
| `rank` | 排名 |
| `store_id` | 门店 ID |
| `store_code` | 门店编码 |
| `store` | 门店名称 |
| `gmv` | 销售流水 |
| `refund` | 退款金额绝对值 |
| `net_gmv` | 净 GMV |
| `order_count` | 订单数 |

SQL 来源：`sql/store_queries.sql`、`vw_transaction_ledger + dim_store`。

### GET `/api/v2/stores/trend`

用途：门店月度趋势。

参数：

- `store_id`：可选，不传时为全部门店汇总。

字段：`month`、`sales`、`refund`、`gmv`、`order_count`。

SQL 来源：`sql/store_queries.sql`、`vw_transaction_ledger`。

### GET `/api/v2/stores/category-mix`

用途：门店品类结构。

参数：

- `store_id`：可选。
- `month`：可选。

字段：`category`、`gmv`、`order_count`、`percentage`。

SQL 来源：`sql/store_queries.sql`、`fact_sales_line + dim_product`。

## Employees

### GET `/api/v2/employees/rank`

用途：员工经营排名。

参数：

- `month`：可选。
- `limit`：可选，默认 15，最大 100。

字段：

| 字段 | 含义 |
| --- | --- |
| `rank` | 排名 |
| `employee_id` | 员工 ID |
| `employee_account` | 员工账号 |
| `employee_name` | 员工姓名 |
| `store_name` | 归属门店 |
| `gmv` | 销售流水 |
| `refund` | 退款金额绝对值 |
| `net_gmv` | 净 GMV |
| `order_count` | 订单数 |
| `avg_order_value` | 客单价 |
| `large_appliance_gmv` | 大家电销售流水 |
| `ecosystem_gmv` | 生态链销售流水 |

SQL 来源：`sql/employee_v2_queries.sql`、`vw_transaction_ledger + dim_employee + cfg_employee_exclusion`。

### GET `/api/v2/employees/trend`

用途：员工月度趋势。

参数：

- `employee_id`：可选，不传时为全部未剔除员工汇总。

字段：`month`、`sales`、`refund`、`gmv`、`order_count`。

SQL 来源：`sql/employee_v2_queries.sql`。

### GET `/api/v2/employees/category-mix`

用途：员工品类结构。

参数：

- `employee_id`：可选。
- `month`：可选。

字段：`category`、`gmv`、`order_count`、`ratio`。

SQL 来源：`sql/employee_v2_queries.sql`、`fact_sales_line + dim_product + cfg_employee_exclusion`。

### GET `/api/v2/employees/exclusions`

用途：展示当前员工经营排名剔除规则数量和来源。

SQL 来源：`cfg_employee_exclusion`。

## Business

### GET `/api/v2/business/summary`

用途：首页经营指标区。

参数：

- `month`：可选。

字段：

| 字段 | 含义 |
| --- | --- |
| `total_gmv` | 销售流水总额 |
| `refund_amount` | 退款金额绝对值 |
| `net_gmv` | 净 GMV |
| `non_mobile_gmv` | 非手机销售流水 |
| `non_mobile_ratio` | 非手机占比 |
| `large_appliance_gmv` | 大家电销售流水 |
| `large_appliance_ratio` | 大家电占比 |
| `ecosystem_gmv` | 生态链销售流水 |
| `ecosystem_ratio` | 生态链占比 |
| `refund_ratio` | 退款率 |
| `unknown_gmv` | 未归类或 OTHER 销售流水 |
| `unknown_ratio` | 未归类或 OTHER 占比 |
| `classification_warning` | 商品分类覆盖提醒 |
| `data_latest_time` | 当前口径最新流水时间 |

SQL 来源：`sql/business_queries.sql`、`vw_transaction_ledger + dim_product`。

### GET `/api/v2/business/store-structure`

用途：门店经营结构。

参数：`month`、`limit`。

SQL 来源：`sql/business_queries.sql`。

### GET `/api/v2/business/employee-structure`

用途：员工经营结构，使用 `cfg_employee_exclusion` 过滤经营排名剔除人员。

参数：`month`、`limit`。

SQL 来源：`sql/business_queries.sql`。

### GET `/api/v2/business/alerts`

用途：首页经营风险提示。

规则：

- 非手机占比偏低；
- 大家电占比偏低；
- 门店退款率偏高；
- 员工非手机占比偏低；
- 员工大家电占比偏低。

规则阈值集中在 `services/business_service.py`。

## Orders

### GET `/api/v2/orders`

用途：订单明细查询与追溯页列表。该接口只负责流水明细检索，不承载经营分析口径。

参数：

- `page`：页码，默认 1。
- `page_size`：每页条数，默认 50，最大 200。
- `month`：可选，格式 `YYYY-MM`。
- `store_id`：可选，门店 ID。
- `employee_id`：可选，员工 ID。
- `keyword`：可选，匹配订单号、SA、OD、SKU、商品、门店、员工。
- `transaction_type`：可选，`SALE`、`REFUND`、`ALL`，默认 `SALE`。
- `order_status`：可选，订单状态。
- `category`：可选，经营品类。

返回：

| 字段 | 含义 |
| --- | --- |
| `total` | 当前筛选条件下总行数 |
| `page` | 当前页码 |
| `page_size` | 每页条数 |
| `rows` | 当前页订单流水明细 |

明细行字段包括 `transaction_type`、`id`、`month`、`transaction_time`、`order_no`、`store_name`、`employee_name`、`sku_code`、`product_name`、`category`、`quantity`、`amount`、`order_status`、`batch_id`、`source_row_no`。

SQL 来源：`services/order_service.py` 动态查询，`fact_sales_line + fact_return_line + dim_store + dim_employee + dim_product`。

### GET `/api/v2/orders/filters`

用途：订单页筛选项。

返回：`months`、`stores`、`employees`、`categories`、`statuses`、`transaction_types`。

SQL 来源：`sql/order_queries.sql`。

### GET `/api/v2/orders/<transaction_type>/<id>`

用途：订单明细追溯详情。

参数：

- `transaction_type`：`SALE` 或 `REFUND`。
- `id`：对应事实表行 ID。

追溯字段：

| 字段 | 含义 |
| --- | --- |
| `batch_id` | 导入批次 ID |
| `source_file_name` | 来源 Excel 文件名 |
| `source_file_path` | 来源文件路径 |
| `source_sheet_name` | 来源工作表 |
| `source_row_no` | Excel 原始行号 |
| `row_hash` | 原始行哈希 |
| `raw_payload` | 原始行 JSON |

SQL 来源：`sql/order_queries.sql#sales_detail`、`sql/order_queries.sql#return_detail`。

### GET `/api/v2/orders/export`

用途：按当前筛选条件导出订单明细 CSV。

参数：同 `/api/v2/orders`。导出不按当前页限制，最大导出 100000 行。

格式：

- `text/csv; charset=utf-8`
- 带 UTF-8 BOM，便于 Excel 直接打开中文。

SQL 来源：复用 `/api/v2/orders` 查询口径。

