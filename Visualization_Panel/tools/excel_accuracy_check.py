from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from import_data_new_to_mysql import (  # noqa: E402
    DEFAULT_DATA_DIR,
    build_rows,
    expected_month_from_filename,
    read_workbook,
    sorted_files,
)


def money(value):
    if value is None:
        return Decimal("0.00")
    if isinstance(value, Decimal):
        return value
    return Decimal(str(value))


def main(argv=None):
    directory = Path(argv[0]) if argv else DEFAULT_DATA_DIR
    files = sorted_files(directory)
    if not files:
        print(f"未找到 Excel 文件: {directory}")
        return 1

    grand_sales_rows = 0
    grand_return_rows = 0
    grand_sales_amount = Decimal("0.00")
    grand_refund_amount = Decimal("0.00")
    failed = 0

    print("=" * 116)
    print("Excel 原始数据准确性检查（只读，不写数据库）")
    print("=" * 116)
    print(
        f"{'文件':<14} {'内容月份':<8} {'销售行':>8} {'退货行':>8} "
        f"{'销售金额':>16} {'退款金额':>14} {'净额':>16} {'异常':>6} {'结论'}"
    )

    for path in files:
        parsed = read_workbook(path)
        built = build_rows(parsed, batch_id=0)

        expected_month = expected_month_from_filename(path)
        actual_month = next(iter(built.months)) if len(built.months) == 1 else ""
        sales_rows = len(built.sales_rows)
        return_rows = len(built.return_rows)
        sales_amount = sum((money(row.get("total_payment")) for row in built.sales_rows), Decimal("0.00"))
        refund_amount = sum((money(row.get("refund_total")) for row in built.return_rows), Decimal("0.00"))
        net_amount = sales_amount - refund_amount
        error_count = sum(1 for err in built.errors if err.severity == "ERROR")
        warning_count = sum(1 for err in built.errors if err.severity == "WARNING")

        ok = True
        notes = []
        if expected_month is None:
            ok = False
            notes.append("文件名不合规")
        elif actual_month != expected_month:
            ok = False
            notes.append("文件名月份与内容不一致")
        if error_count:
            ok = False
            notes.append(f"{error_count}个错误")
        if sales_rows == 0:
            ok = False
            notes.append("销售行为0")

        if ok:
            notes.append("通过")
        else:
            failed += 1

        grand_sales_rows += sales_rows
        grand_return_rows += return_rows
        grand_sales_amount += sales_amount
        grand_refund_amount += refund_amount

        warn_text = f"; {warning_count}个警告" if warning_count else ""
        print(
            f"{path.name:<14} {actual_month:<8} {sales_rows:>8} {return_rows:>8} "
            f"{sales_amount:>16,.2f} {refund_amount:>14,.2f} {net_amount:>16,.2f} "
            f"{len(built.errors):>6} {','.join(notes)}{warn_text}"
        )

    print("-" * 116)
    print(
        f"{'合计':<14} {'':<8} {grand_sales_rows:>8} {grand_return_rows:>8} "
        f"{grand_sales_amount:>16,.2f} {grand_refund_amount:>14,.2f} "
        f"{(grand_sales_amount - grand_refund_amount):>16,.2f}"
    )
    print("=" * 116)
    if failed:
        print(f"结论：有 {failed} 个文件未通过准确性检查。")
        return 2
    print("结论：全部文件通过准确性检查。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
