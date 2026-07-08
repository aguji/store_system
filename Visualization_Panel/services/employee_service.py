from services.mysql_query import fetch_all
from services.response import normalize_rows
from services.sql_loader import get_query


SQL_FILE = "employee_v2_queries.sql"


def employees_rank(month=None, limit=15):
    sql = get_query(SQL_FILE, "employees_rank")
    rows, elapsed_ms = fetch_all(sql, {"month": month, "limit": limit})
    data = normalize_rows(rows)
    for row in data:
        row["rank"] = row.pop("ranking")
        row["employee"] = row["employee_name"]
    return {
        "data": data,
        "meta": {
            "elapsed_ms": elapsed_ms,
            "sql_source": f"sql/{SQL_FILE}#employees_rank",
            "tables": ["vw_transaction_ledger", "dim_employee", "cfg_employee_exclusion"],
        },
    }


def employee_trend(employee_id=None):
    sql = get_query(SQL_FILE, "employee_trend")
    rows, elapsed_ms = fetch_all(sql, {"employee_id": employee_id})
    return {
        "data": normalize_rows(rows),
        "meta": {
            "elapsed_ms": elapsed_ms,
            "sql_source": f"sql/{SQL_FILE}#employee_trend",
            "tables": ["vw_transaction_ledger", "dim_employee", "cfg_employee_exclusion"],
        },
    }


def employee_category_mix(employee_id=None, month=None):
    sql = get_query(SQL_FILE, "employee_category_mix")
    rows, elapsed_ms = fetch_all(sql, {"employee_id": employee_id, "month": month})
    data = normalize_rows(rows)
    total = sum(row["gmv"] for row in data) or 0
    for row in data:
        row["ratio"] = round((row["gmv"] / total * 100), 2) if total else 0
    return {
        "data": data,
        "meta": {
            "elapsed_ms": elapsed_ms,
            "sql_source": f"sql/{SQL_FILE}#employee_category_mix",
            "tables": ["fact_sales_line", "dim_product", "dim_employee", "cfg_employee_exclusion"],
        },
    }


def active_exclusions():
    sql = get_query(SQL_FILE, "active_exclusions")
    rows, elapsed_ms = fetch_all(sql)
    return {
        "data": normalize_rows(rows),
        "meta": {
            "elapsed_ms": elapsed_ms,
            "sql_source": f"sql/{SQL_FILE}#active_exclusions",
            "tables": ["cfg_employee_exclusion"],
        },
    }
