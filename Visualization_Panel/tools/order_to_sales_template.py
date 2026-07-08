"""Convert order-detail Excel into the monthly sales template format.

Default use:
    python tools/order_to_sales_template.py

The script reads "4月零售通订单明细.xlsx", uses "5月销售表.xlsx" as the
layout/style template, and writes "outputs/4月订单明细_转销售表模板.xlsx".
"""

from __future__ import annotations

import argparse
from collections import defaultdict
from copy import copy
from pathlib import Path
from typing import Any

import openpyxl
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side


CATEGORIES = [
    "GMV",
    "生态链",
    "PC/平板/可穿戴",
    "大家电（黑+白+厨+电）",
    "空调备货",
    "清样",
]

# Business category mapping from order-detail columns to sales-template columns.
PC_WEARABLE_L1 = {"平板", "笔记本电脑", "穿戴和手配"}
HOME_APPLIANCE_L1 = {"白电", "电视"}
HOME_APPLIANCE_L2 = {"厨房大电"}


def normalize(value: Any) -> str:
    return str(value).strip() if value is not None else ""


def to_float(value: Any) -> float:
    if value in (None, "", "-"):
        return 0.0
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def to_int(value: Any) -> int:
    if value in (None, "", "-"):
        return 0
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return 0


def header_map(ws: openpyxl.worksheet.worksheet.Worksheet) -> dict[str, int]:
    headers = {}
    for idx, cell in enumerate(ws[1]):
        name = normalize(cell.value)
        if name and name not in headers:
            headers[name] = idx
    return headers


def find_month_from_name(path: Path, fallback: str) -> str:
    name = path.name
    for month in range(1, 13):
        if f"{month}月" in name:
            return f"{month}月"
    return fallback


def load_targets(path: Path | None) -> dict[str, dict[str, float]]:
    if not path or not path.exists():
        return {}

    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    ws = wb.active
    targets: dict[str, dict[str, float]] = {}
    for row in ws.iter_rows(min_row=4, values_only=True):
        if not row or not row[0]:
            continue
        store_code = normalize(row[0])
        if not store_code or store_code == "门店编码":
            continue
        targets[store_code] = {}
        col = 2
        for category in CATEGORIES:
            targets[store_code][category] = to_float(row[col]) if col < len(row) else 0.0
            col += 3
    wb.close()
    return targets


def should_include(status: str, include_status: set[str] | None) -> bool:
    if include_status is None:
        return True
    return status in include_status


def aggregate_orders(order_file: Path, include_status: set[str] | None) -> dict[str, dict[str, Any]]:
    wb = openpyxl.load_workbook(order_file, data_only=True, read_only=True)
    ws = wb.active
    headers = header_map(ws)
    required = ["门店编码", "门店名称", "订单状态", "一级分类", "二级分类", "商品名称", "数量", "支付总额"]
    missing = [name for name in required if name not in headers]
    if missing:
        raise ValueError(f"订单明细缺少必要列: {', '.join(missing)}")

    stores: dict[str, dict[str, Any]] = {}
    sums: dict[str, dict[str, float]] = defaultdict(lambda: defaultdict(float))

    for row in ws.iter_rows(min_row=2, values_only=True):
        store_code = normalize(row[headers["门店编码"]])
        if not store_code:
            continue
        status = normalize(row[headers["订单状态"]])
        if not should_include(status, include_status):
            continue

        store_name = normalize(row[headers["门店名称"]])
        category_l1 = normalize(row[headers["一级分类"]])
        category_l2 = normalize(row[headers["二级分类"]])
        product_name = normalize(row[headers["商品名称"]])
        quantity = to_int(row[headers["数量"]])
        payment = to_float(row[headers["支付总额"]])

        stores.setdefault(store_code, {"store_code": store_code, "store_name": store_name})
        sums[store_code]["GMV"] += payment

        if category_l1 == "生态链":
            sums[store_code]["生态链"] += payment
        if category_l1 in PC_WEARABLE_L1:
            sums[store_code]["PC/平板/可穿戴"] += payment
        if category_l1 in HOME_APPLIANCE_L1 or category_l2 in HOME_APPLIANCE_L2:
            sums[store_code]["大家电（黑+白+厨+电）"] += payment
        if category_l1 == "白电" and category_l2 == "空调":
            sums[store_code]["空调备货"] += quantity
        if "清样" in product_name:
            sums[store_code]["清样"] += quantity

    wb.close()

    result = {}
    for store_code, meta in stores.items():
        result[store_code] = {**meta, "achievement": dict(sums[store_code])}
    return result


def copy_row_style(ws: openpyxl.worksheet.worksheet.Worksheet, src_row: int, dst_row: int, max_col: int) -> None:
    for col in range(1, max_col + 1):
        src = ws.cell(src_row, col)
        dst = ws.cell(dst_row, col)
        if src.has_style:
            dst._style = copy(src._style)
        if src.number_format:
            dst.number_format = src.number_format
        if src.alignment:
            dst.alignment = copy(src.alignment)
        if src.border:
            dst.border = copy(src.border)
        if src.fill:
            dst.fill = copy(src.fill)
        if src.font:
            dst.font = copy(src.font)


def write_template(
    template_file: Path,
    output_file: Path,
    month_label: str,
    aggregates: dict[str, dict[str, Any]],
    targets: dict[str, dict[str, float]],
) -> None:
    wb = openpyxl.load_workbook(template_file)
    ws = wb.active
    ws["A1"] = f"{month_label}大家电门店销售达成"

    max_col = 20
    if ws.max_row > 3:
        ws.delete_rows(4, ws.max_row - 3)

    rows = sorted(aggregates.values(), key=lambda item: item["achievement"].get("GMV", 0), reverse=True)
    for offset, item in enumerate(rows, start=4):
        copy_row_style(ws, 4 if ws.max_row >= 4 else 3, offset, max_col)
        store_code = item["store_code"]
        ws.cell(offset, 1).value = store_code
        ws.cell(offset, 2).value = item["store_name"]
        col = 3
        for category in CATEGORIES:
            target = targets.get(store_code, {}).get(category, 0.0)
            achievement = item["achievement"].get(category, 0.0)
            rate = achievement / target if target else 0.0
            ws.cell(offset, col).value = target
            ws.cell(offset, col + 1).value = round(achievement, 2)
            ws.cell(offset, col + 2).value = rate
            col += 3

    output_file.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_file)
    wb.close()


def write_lightweight_template(
    output_file: Path,
    month_label: str,
    aggregates: dict[str, dict[str, Any]],
    targets: dict[str, dict[str, float]],
) -> None:
    wb = Workbook()
    ws = wb.active
    ws.title = "销售达成"

    header_fill = PatternFill("solid", fgColor="FCE4D6")
    category_fill = PatternFill("solid", fgColor="FFF2CC")
    title_fill = PatternFill("solid", fgColor="E2F0D9")
    thin = Side(style="thin", color="D9D9D9")
    border = Border(left=thin, right=thin, top=thin, bottom=thin)
    center = Alignment(horizontal="center", vertical="center")

    ws.merge_cells("A1:T1")
    ws["A1"] = f"{month_label}大家电门店销售达成"
    ws["A1"].font = Font(bold=True, size=14)
    ws["A1"].fill = title_fill
    ws["A1"].alignment = center

    ws["A3"] = "门店编码"
    ws["B3"] = "门店名称"
    col = 3
    for category in CATEGORIES:
        ws.merge_cells(start_row=2, start_column=col, end_row=2, end_column=col + 2)
        ws.cell(2, col).value = category
        ws.cell(2, col).fill = category_fill
        ws.cell(2, col).font = Font(bold=True)
        ws.cell(2, col).alignment = center
        ws.cell(3, col).value = "目标"
        ws.cell(3, col + 1).value = "达成"
        ws.cell(3, col + 2).value = "达成率"
        col += 3

    for row in ws.iter_rows(min_row=2, max_row=3, min_col=1, max_col=20):
        for cell in row:
            if cell.row == 3:
                cell.fill = header_fill
            cell.font = Font(bold=True)
            cell.alignment = center
            cell.border = border

    rows = sorted(aggregates.values(), key=lambda item: item["achievement"].get("GMV", 0), reverse=True)
    for row_idx, item in enumerate(rows, start=4):
        store_code = item["store_code"]
        ws.cell(row_idx, 1).value = store_code
        ws.cell(row_idx, 2).value = item["store_name"]
        col = 3
        for category in CATEGORIES:
            target = targets.get(store_code, {}).get(category, 0.0)
            achievement = item["achievement"].get(category, 0.0)
            rate = achievement / target if target else 0.0
            ws.cell(row_idx, col).value = target
            ws.cell(row_idx, col + 1).value = round(achievement, 2)
            ws.cell(row_idx, col + 2).value = rate
            col += 3
        for cell in ws[row_idx]:
            cell.border = border
            cell.alignment = Alignment(vertical="center")

    for col_idx in range(1, 21):
        ws.cell(3, col_idx).alignment = center
        ws.column_dimensions[openpyxl.utils.get_column_letter(col_idx)].width = 14
    ws.column_dimensions["B"].width = 30
    for col_idx in range(5, 21, 3):
        for row_idx in range(4, 4 + len(rows)):
            ws.cell(row_idx, col_idx).number_format = "0.0%"
    for col_idx in [3, 4, 6, 7, 9, 10, 12, 13]:
        for row_idx in range(4, 4 + len(rows)):
            ws.cell(row_idx, col_idx).number_format = "#,##0.00"
    ws.freeze_panes = "C4"
    ws.auto_filter.ref = f"A3:T{max(3 + len(rows), 4)}"

    output_file.parent.mkdir(parents=True, exist_ok=True)
    wb.save(output_file)
    wb.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="订单明细转月度销售表模板")
    parser.add_argument("--orders", default="4月零售通订单明细.xlsx", help="订单明细 Excel 文件")
    parser.add_argument("--template", default="5月销售表.xlsx", help="销售表模板 Excel 文件")
    parser.add_argument("--targets", default="4月销售表.xlsx", help="可选：提供目标值的销售表")
    parser.add_argument("--output", default="outputs/4月订单明细_转销售表模板.xlsx", help="输出文件")
    parser.add_argument("--month-label", default="", help="标题月份，例如 4月；默认从订单文件名识别")
    parser.add_argument(
        "--preserve-template-style",
        action="store_true",
        help="完整保留模板工作簿样式，文件较大且生成较慢；默认生成轻量兼容模板",
    )
    parser.add_argument(
        "--include-status",
        default="已妥投",
        help="纳入统计的订单状态，逗号分隔；填 all 表示全部状态。默认只统计 已妥投",
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    order_file = Path(args.orders)
    template_file = Path(args.template)
    target_file = Path(args.targets) if args.targets else None
    output_file = Path(args.output)
    month_label = args.month_label or find_month_from_name(order_file, "4月")
    include_status = None if args.include_status.lower() == "all" else {s.strip() for s in args.include_status.split(",") if s.strip()}

    aggregates = aggregate_orders(order_file, include_status)
    targets = load_targets(target_file)
    if args.preserve_template_style:
        write_template(template_file, output_file, month_label, aggregates, targets)
    else:
        write_lightweight_template(output_file, month_label, aggregates, targets)

    total_gmv = sum(item["achievement"].get("GMV", 0) for item in aggregates.values())
    print(f"输出文件: {output_file}")
    print(f"门店数: {len(aggregates)}")
    print(f"GMV达成合计: {total_gmv:.2f}")
    print(f"订单状态口径: {'全部' if include_status is None else ','.join(sorted(include_status))}")


if __name__ == "__main__":
    main()
