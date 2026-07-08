# 数据库设计说明

## 设计目标

数据库第一原则是保证每一行 Excel 明细可追溯，再从事实明细动态生成门店、员工、商品和经营指标汇总。新版看板不再依赖旧 SQLite、静态 `data.js` 或浏览器 `localStorage`。

## 分层结构

```text
ODS/原始追溯层
        ↓
维度层
        ↓
事实层
        ↓
查询视图/SQL服务层
        ↓
API v2
```

## 导入批次表

### `etl_import_batch`

用于记录每一次 Excel 文件导入。

关键字段：

| 字段 | 说明 |
| --- | --- |
| `batch_id` | 导入批次主键 |
| `source_file_name` | 来源 Excel 文件名 |
| `source_file_hash` | 文件哈希，用于防重复 |
| `source_sheet_name` | 来源工作表 |
| `source_kind` | `SALES`、`RETURN`、`TARGET`、`OTHER` |
| `period_month` | 数据月份 |
| `status` | `RUNNING`、`SUCCESS`、`FAILED`、`ROLLED_BACK` |
| `success_rows` | 成功导入行数 |
| `error_rows` | 异常行数 |

价值：答辩或排查时可以说明数据来自哪个文件、哪次导入。

## 维度层

### `dim_store`

门店维度，保存门店编码、门店名称、合作商信息、首次和最近出现批次。

### `dim_employee`

员工维度，保存员工账号、员工姓名、当前门店和批次追踪信息。

### `dim_product`

商品维度，保存 SKU、商品名称、三级分类、经营分组、是否手机、是否大家电等字段。

## 事实层

### `fact_sales_line`

销售事实明细表。每一行对应 Excel 销售明细中的一行。

关键追溯字段：

| 字段 | 说明 |
| --- | --- |
| `batch_id` | 来源导入批次 |
| `source_row_no` | Excel 原始行号 |
| `row_hash` | 行哈希，辅助去重和审计 |
| `raw_payload` | 原始行 JSON |

业务字段包括门店、员工、商品、订单号、支付时间、订单状态、数量、支付总额等。

### `fact_return_line`

退货/退款事实明细表。每一行对应 Excel 退货明细中的一行。

关键字段包括退货单号、退款时间、退款状态、退款金额、关联销售行、来源批次和原始 JSON。

## 规则表

### `cfg_employee_exclusion`

员工经营排名剔除规则。员工页和经营指标中的员工排行必须使用数据库规则过滤，禁止在 JS 或 Python 中写死员工名单。

## 查询视图

### `vw_transaction_ledger`

统一流水视图，将销售和退款合并为一张逻辑流水账。

核心口径：

```text
销售：金额为正
退款：金额为负
净GMV：SUM(amount)
```

看板、门店、员工和经营指标均优先基于该视图计算。

## 防重复设计

1. `etl_import_batch` 使用 `source_file_hash + source_kind` 避免同一文件重复导入。
2. `fact_sales_line` 使用 `batch_id + source_row_no` 和 `batch_id + row_hash` 避免批次内重复。
3. `fact_return_line` 同样使用批次行号和行哈希约束。

## 可追溯设计

订单详情接口会返回：

- 来源文件名；
- 来源工作表；
- 导入批次；
- Excel 原始行号；
- 行哈希；
- `raw_payload` 原始 JSON。

因此系统不仅能展示汇总结果，也能解释每一个数字由哪些明细组成。

