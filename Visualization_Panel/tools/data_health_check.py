from __future__ import annotations

import sys
from decimal import Decimal
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from db import get_connection


def fetch_one(cursor, sql, params=None):
    cursor.execute(sql, params or {})
    return cursor.fetchone() or {}


def fetch_all(cursor, sql, params=None):
    cursor.execute(sql, params or {})
    return cursor.fetchall()


def as_number(value):
    if value is None:
        return 0
    if isinstance(value, Decimal):
        return float(value)
    return value


def print_section(title):
    print()
    print("=" * 72)
    print(title)
    print("=" * 72)


def main():
    with get_connection() as conn:
        with conn.cursor() as cursor:
            print_section("数据量")
            tables = [
                "etl_import_batch",
                "dim_store",
                "dim_employee",
                "dim_product",
                "fact_sales_line",
                "fact_return_line",
            ]
            for table in tables:
                row = fetch_one(cursor, f"SELECT COUNT(*) AS cnt FROM {table}")
                print(f"{table}: {row['cnt']}")

            print_section("最新数据时间")
            latest = fetch_one(
                cursor,
                """
                SELECT
                  MAX(CASE WHEN transaction_type = 'SALES' THEN transaction_time END) AS latest_sales_time,
                  MAX(CASE WHEN transaction_type = 'RETURN' THEN transaction_time END) AS latest_return_time,
                  MAX(transaction_time) AS latest_transaction_time
                FROM vw_transaction_ledger
                """,
            )
            for key, value in latest.items():
                print(f"{key}: {value}")

            print_section("导入批次状态")
            batches = fetch_all(
                cursor,
                """
                SELECT batch_id, source_file_name, source_kind, period_month, status,
                       total_rows, success_rows, warning_rows, error_rows, finished_at
                FROM etl_import_batch
                ORDER BY batch_id DESC
                LIMIT 10
                """,
            )
            for row in batches:
                print(
                    f"#{row['batch_id']} {row['source_file_name']} "
                    f"{row['source_kind']} {row['period_month']} {row['status']} "
                    f"success={row['success_rows']} warn={row['warning_rows']} "
                    f"error={row['error_rows']} finished={row['finished_at']}"
                )

            print_section("维度匹配异常")
            checks = {
                "sales_null_store": "SELECT COUNT(*) AS cnt FROM fact_sales_line WHERE store_id IS NULL",
                "sales_null_product": "SELECT COUNT(*) AS cnt FROM fact_sales_line WHERE product_id IS NULL",
                "sales_null_employee": "SELECT COUNT(*) AS cnt FROM fact_sales_line WHERE salesperson_name <> '' AND employee_id IS NULL",
                "return_null_store": "SELECT COUNT(*) AS cnt FROM fact_return_line WHERE store_id IS NULL",
                "return_null_product": "SELECT COUNT(*) AS cnt FROM fact_return_line WHERE product_id IS NULL",
                "return_null_employee": "SELECT COUNT(*) AS cnt FROM fact_return_line WHERE salesperson_name <> '' AND employee_id IS NULL",
                "unmatched_returns": "SELECT COUNT(*) AS cnt FROM fact_return_line WHERE related_sales_line_id IS NULL",
            }
            for name, sql in checks.items():
                row = fetch_one(cursor, sql)
                print(f"{name}: {row['cnt']}")

            print_section("金额异常")
            amount_checks = {
                "sales_negative_payment": "SELECT COUNT(*) AS cnt FROM fact_sales_line WHERE total_payment < 0",
                "return_negative_refund": "SELECT COUNT(*) AS cnt FROM fact_return_line WHERE refund_total < 0",
                "sales_zero_payment": "SELECT COUNT(*) AS cnt FROM fact_sales_line WHERE total_payment = 0",
                "return_zero_refund": "SELECT COUNT(*) AS cnt FROM fact_return_line WHERE refund_total = 0",
            }
            for name, sql in amount_checks.items():
                row = fetch_one(cursor, sql)
                print(f"{name}: {row['cnt']}")

            print_section("商品分类覆盖")
            coverage = fetch_one(
                cursor,
                """
                SELECT
                  COALESCE(SUM(CASE WHEN p.business_group IS NULL
                                      OR p.business_group = ''
                                      OR p.business_group = 'OTHER'
                                     THEN s.total_payment ELSE 0 END), 0) AS unknown_gmv,
                  COALESCE(SUM(s.total_payment), 0) AS total_gmv
                FROM fact_sales_line s
                LEFT JOIN dim_product p ON p.product_id = s.product_id
                """,
            )
            total_gmv = as_number(coverage["total_gmv"])
            unknown_gmv = as_number(coverage["unknown_gmv"])
            unknown_ratio = (unknown_gmv / total_gmv * 100) if total_gmv else 0
            print(f"unknown_gmv: {unknown_gmv:.2f}")
            print(f"total_sales_gmv: {total_gmv:.2f}")
            print(f"unknown_ratio: {unknown_ratio:.2f}%")

            print_section("健康检查结论")
            failed_batches = fetch_one(
                cursor,
                "SELECT COUNT(*) AS cnt FROM etl_import_batch WHERE status <> 'SUCCESS'",
            )["cnt"]
            null_store = fetch_one(
                cursor,
                """
                SELECT
                  (SELECT COUNT(*) FROM fact_sales_line WHERE store_id IS NULL)
                  + (SELECT COUNT(*) FROM fact_return_line WHERE store_id IS NULL) AS cnt
                """,
            )["cnt"]
            if failed_batches or null_store:
                print("存在需要复核的数据问题，请优先检查非 SUCCESS 批次和维度匹配异常。")
            else:
                print("核心导入批次和门店维度检查通过。")


if __name__ == "__main__":
    main()
