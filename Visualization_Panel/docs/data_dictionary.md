# 数据口径字典

本文档固定当前看板的核心经营指标口径，避免前端、Excel 和数据库之间出现解释不一致。

## 数据来源

新版看板统一以 MySQL `xiaomi_store` 数据库为准。

| 数据 | 来源 |
| --- | --- |
| 销售明细 | `fact_sales_line` |
| 退货明细 | `fact_return_line` |
| 统一流水 | `vw_transaction_ledger` |
| 门店维度 | `dim_store` |
| 员工维度 | `dim_employee` |
| 商品维度 | `dim_product` |
| 员工剔除规则 | `cfg_employee_exclusion` |
| 导入批次 | `etl_import_batch` |

不再以旧 `store_data.db`、`data.js` 或浏览器 `localStorage` 作为新版看板数据源。

## GMV

定义：

```text
销售金额 - 退款金额 = 净 GMV
```

SQL 来源：

```text
vw_transaction_ledger.amount
```

口径：

- 销售流水金额为正数。
- 退款流水金额为负数。
- `net_gmv = SUM(amount)`。

## 总销售额

定义：

```text
所有销售流水金额汇总
```

来源：

```sql
SUM(CASE WHEN transaction_type = 'SALES' THEN amount ELSE 0 END)
```

## 退款金额

定义：

```text
所有退货/退款流水金额绝对值汇总
```

来源：

```sql
ABS(SUM(CASE WHEN transaction_type = 'RETURN' THEN amount ELSE 0 END))
```

## 订单数

定义：

```text
销售流水中按 SA 大单号去重后的订单数
```

如果 `sa_order_no` 为空，则回退使用事实表行 ID。

## 门店 GMV

定义：

```text
按 store_id 汇总统一流水的净 GMV
```

来源：

```text
vw_transaction_ledger + dim_store
```

## 员工 GMV

定义：

```text
按 employee_id 汇总统一流水的净 GMV，并过滤员工经营排名剔除规则
```

来源：

```text
vw_transaction_ledger + dim_employee + cfg_employee_exclusion
```

剔除规则：

- 使用 `cfg_employee_exclusion.is_active = 1`。
- 按员工账号或员工姓名匹配。
- 按 `effective_from` / `effective_to` 判断生效日期。
- 剔除只影响经营排名和员工结构分析，不删除原始订单流水。

## 经营指标

| 指标 | 定义 | 是否含退款 | 月份字段 |
| --- | --- | --- | --- |
| `total_gmv` | 销售流水总额 | 否 | `transaction_month` |
| `refund_amount` | 退款流水绝对值 | 是 | `transaction_month` |
| `net_gmv` | 销售流水减退款流水 | 是 | `transaction_month` |
| `non_mobile_gmv` | 非手机销售流水 | 否 | `transaction_month` |
| `non_mobile_ratio` | `non_mobile_gmv / total_gmv` | 否 | `transaction_month` |
| `large_appliance_gmv` | 大家电销售流水 | 否 | `transaction_month` |
| `large_appliance_ratio` | `large_appliance_gmv / total_gmv` | 否 | `transaction_month` |
| `ecosystem_gmv` | 生态链销售流水 | 否 | `transaction_month` |
| `ecosystem_ratio` | `ecosystem_gmv / total_gmv` | 否 | `transaction_month` |
| `refund_ratio` | `refund_amount / total_gmv` | 是 | `transaction_month` |

## 非手机 GMV

定义：

```text
销售流水中 dim_product.is_mobile = 0 的金额
```

说明：该指标不抵扣退款，用于观察销售结构。

## 大家电 GMV

当前 `is_large_appliance` 字段覆盖仍在完善，因此第一版使用集中规则：

```text
is_large_appliance = 1
或 category_l1 属于 白电、电视
或 category_l2 属于 空调、冰箱、洗衣机
```

说明：大家电属于结构类指标，解释时必须结合商品分类覆盖率。

## 商品分类覆盖说明

当前商品经营分类仍存在阶段性未归类数据。以 `tools/data_health_check.py` 在当前数据库上的检查结果为准：

```text
unknown_gmv: 1860338.40
total_sales_gmv: 9775656.74
unknown_ratio: 19.03%
```

说明：

- 未归类商品不影响销售、退款、净 GMV 等基础流水口径。
- 未归类商品会影响非手机、大家电、生态链等结构类指标的解释。
- 页面和 API 必须保留 `classification_warning`，不应把阶段性分类结果包装成最终完整分类。

## 订单追溯口径

订单明细页定位为查询和追溯页，不承担经营分析逻辑。

追溯字段：

| 字段 | 含义 |
| --- | --- |
| `batch_id` | 导入批次 ID |
| `source_file_name` | 来源 Excel 文件 |
| `source_sheet_name` | 来源工作表 |
| `source_row_no` | Excel 原始行号 |
| `row_hash` | 原始行哈希 |
| `raw_payload` | 原始 Excel 行 JSON |

