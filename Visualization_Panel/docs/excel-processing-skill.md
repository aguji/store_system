# Excel 处理 Skill：订单明细转销售表模板

这个项目新增了一个本地 Excel 处理脚本：

```powershell
python tools/order_to_sales_template.py
```

默认输入：

- `4月零售通订单明细.xlsx`
- `5月销售表.xlsx` 作为格式模板
- `4月销售表.xlsx` 作为目标值来源

默认输出：

- `outputs/4月订单明细_转销售表模板.xlsx`

默认生成轻量模板，结构与销售表一致，适合导入系统和快速查看。如果要完整沿用 `5月销售表.xlsx` 的样式：

```powershell
python tools/order_to_sales_template.py --preserve-template-style
```

## 统计口径

- `GMV`：按门店汇总 `支付总额`
- `生态链`：`一级分类 = 生态链`
- `PC/平板/可穿戴`：`一级分类 in 平板、笔记本电脑、穿戴和手配`
- `大家电（黑+白+厨+电）`：`一级分类 in 白电、电视` 或 `二级分类 = 厨房大电`
- `空调备货`：`一级分类 = 白电` 且 `二级分类 = 空调` 的数量合计
- `清样`：商品名称包含 `清样` 的数量合计

默认只统计 `订单状态 = 已妥投`。如果要统计全部状态：

```powershell
python tools/order_to_sales_template.py --include-status all
```

如果要指定多个状态：

```powershell
python tools/order_to_sales_template.py --include-status 已妥投,已付款,已出库
```

## 注意

订单明细只能计算“达成值”，不能推导月度“目标值”。脚本会优先从 `--targets` 指定的销售表中读取目标值；如果没有目标值，则填 `0`。
