import csv
import io

from services.mysql_query import fetch_all, fetch_one
from services.response import normalize_row, normalize_rows
from services.sql_loader import get_query


SQL_FILE = "order_queries.sql"
VALID_TRANSACTION_TYPES = {"SALE", "REFUND", "ALL"}


def parse_params(args):
    page = max(1, int(args.get("page", 1) or 1))
    page_size = max(1, min(int(args.get("page_size", 50) or 50), 200))
    tx_type = (args.get("transaction_type") or "SALE").upper()
    if tx_type not in VALID_TRANSACTION_TYPES:
        raise ValueError("transaction_type must be SALE, REFUND, or ALL")
    return {
        "page": page,
        "page_size": page_size,
        "offset": (page - 1) * page_size,
        "month": args.get("month") or None,
        "store_id": int(args["store_id"]) if args.get("store_id") else None,
        "employee_id": int(args["employee_id"]) if args.get("employee_id") else None,
        "keyword": args.get("keyword") or None,
        "transaction_type": tx_type,
        "order_status": args.get("order_status") or None,
        "category": args.get("category") or None,
    }


def build_union_sql(params, for_count=False, for_export=False):
    branches = []
    if params["transaction_type"] in ("SALE", "ALL"):
        branches.append(sales_select())
    if params["transaction_type"] in ("REFUND", "ALL"):
        branches.append(return_select())
    base = "\nUNION ALL\n".join(branches)
    where = build_where(params)
    if for_count:
        return f"SELECT COUNT(*) AS total FROM ({base}) q WHERE {where}"
    order_limit = "" if for_export else "LIMIT %(page_size)s OFFSET %(offset)s"
    return f"SELECT * FROM ({base}) q WHERE {where} ORDER BY transaction_time DESC, id DESC {order_limit}"


def sales_select():
    return """
SELECT
    'SALE' AS transaction_type,
    s.sales_line_id AS id,
    DATE_FORMAT(s.pay_time, '%%Y-%%m') AS month,
    s.store_id,
    s.employee_id,
    s.product_id,
    s.store_name,
    s.salesperson_name AS employee_name,
    s.sa_order_no AS order_no,
    s.sa_order_no,
    s.od_delivery_no AS od_order_no,
    s.platform_order_no,
    s.product_sku AS sku,
    s.product_name,
    COALESCE(NULLIF(p.business_group, ''), NULLIF(s.category_l1, ''), '未分类') AS category,
    s.quantity,
    s.total_payment AS amount,
    s.order_status,
    s.order_source,
    s.pay_time AS transaction_time,
    s.batch_id,
    s.source_row_no
FROM fact_sales_line s
LEFT JOIN dim_product p ON p.product_id = s.product_id
"""


def return_select():
    return """
SELECT
    'REFUND' AS transaction_type,
    r.return_line_id AS id,
    DATE_FORMAT(r.return_time, '%%Y-%%m') AS month,
    r.store_id,
    r.employee_id,
    r.product_id,
    r.store_name,
    r.salesperson_name AS employee_name,
    r.return_order_no AS order_no,
    r.sa_order_no,
    '' AS od_order_no,
    r.platform_order_no,
    r.product_sku AS sku,
    r.product_name,
    COALESCE(NULLIF(p.business_group, ''), NULLIF(r.category_l1, ''), '未分类') AS category,
    r.quantity,
    -ABS(r.refund_total) AS amount,
    r.return_status AS order_status,
    r.order_source,
    r.return_time AS transaction_time,
    r.batch_id,
    r.source_row_no
FROM fact_return_line r
LEFT JOIN dim_product p ON p.product_id = r.product_id
"""


def build_where(params):
    parts = ["1=1"]
    if params["month"]:
        parts.append("q.month = %(month)s")
    if params["store_id"]:
        parts.append("q.store_id = %(store_id)s")
    if params["employee_id"]:
        parts.append("q.employee_id = %(employee_id)s")
    if params["order_status"]:
        parts.append("q.order_status = %(order_status)s")
    if params["category"]:
        parts.append("q.category = %(category)s")
    if params["keyword"]:
        parts.append("""(
            q.order_no LIKE %(kw)s OR q.sa_order_no LIKE %(kw)s OR q.od_order_no LIKE %(kw)s
            OR q.sku LIKE %(kw)s OR q.product_name LIKE %(kw)s
            OR q.store_name LIKE %(kw)s OR q.employee_name LIKE %(kw)s
        )""")
    return " AND ".join(parts)


def query_params(params):
    qp = dict(params)
    if params["keyword"]:
        qp["kw"] = f"%{params['keyword']}%"
    return qp


def list_orders(args):
    params = parse_params(args)
    qp = query_params(params)
    count_row, count_ms = fetch_one(build_union_sql(params, for_count=True), qp)
    rows, rows_ms = fetch_all(build_union_sql(params), qp)
    return {
        "data": {
            "total": int(count_row.get("total") or 0),
            "page": params["page"],
            "page_size": params["page_size"],
            "rows": normalize_rows(rows),
        },
        "meta": {
            "elapsed_ms": round(count_ms + rows_ms, 2),
            "sql_source": "sql/order_queries.sql + services/order_service.py dynamic filters",
            "tables": ["fact_sales_line", "fact_return_line", "dim_product"],
        },
    }


def order_detail(transaction_type, id_value):
    tx_type = transaction_type.upper()
    if tx_type == "SALE":
        row, elapsed_ms = fetch_one(get_query(SQL_FILE, "sales_detail"), {"id": id_value})
    elif tx_type == "REFUND":
        row, elapsed_ms = fetch_one(get_query(SQL_FILE, "return_detail"), {"id": id_value})
    else:
        raise ValueError("transaction_type must be SALE or REFUND")
    return {
        "data": normalize_row(row) if row else None,
        "meta": {"elapsed_ms": elapsed_ms, "sql_source": f"sql/{SQL_FILE}#{tx_type.lower()}_detail"},
    }


def order_filters():
    rows, elapsed_ms = fetch_all(get_query(SQL_FILE, "order_filters"))
    data = {"months": [], "stores": [], "employees": [], "categories": [], "statuses": [], "transaction_types": ["SALE", "REFUND", "ALL"]}
    for row in normalize_rows(rows):
        kind = row["kind"]
        if kind == "months":
            data["months"].append(row["value"])
        elif kind in ("stores", "employees"):
            data[kind].append({"id": row["id"], "value": row["value"], "label": row["label"]})
        elif kind == "categories":
            data["categories"].append(row["value"])
        elif kind == "statuses":
            data["statuses"].append(row["value"])
    data["months"].sort()
    data["months"].reverse()
    return {"data": data, "meta": {"elapsed_ms": elapsed_ms, "sql_source": f"sql/{SQL_FILE}#order_filters"}}


def export_orders(args):
    params = parse_params(args)
    params["page_size"] = 100000
    params["offset"] = 0
    rows, _ = fetch_all(build_union_sql(params, for_export=True), query_params(params))
    output = io.StringIO()
    output.write("\ufeff")
    writer = csv.writer(output)
    writer.writerow(["月份", "交易类型", "门店", "员工", "订单号", "SA单号", "OD单号", "SKU", "商品名称", "分类", "数量", "金额", "状态", "交易时间", "批次ID", "Excel行号"])
    for row in normalize_rows(rows):
        writer.writerow([
            row.get("month"), row.get("transaction_type"), row.get("store_name"), row.get("employee_name"),
            row.get("order_no"), row.get("sa_order_no"), row.get("od_order_no"), row.get("sku"),
            row.get("product_name"), row.get("category"), row.get("quantity"), row.get("amount"),
            row.get("order_status"), row.get("transaction_time"), row.get("batch_id"), row.get("source_row_no"),
        ])
    return output.getvalue()
