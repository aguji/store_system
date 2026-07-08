from services.mysql_query import fetch_all, fetch_one
from services.response import normalize_row, normalize_rows
from services.sql_loader import get_query


SQL_FILE = "dashboard_queries.sql"


def dashboard_summary(month=None):
    sql = get_query(SQL_FILE, "dashboard_summary")
    row, elapsed_ms = fetch_one(sql, {"month": month})
    return {
        "data": normalize_row(row),
        "meta": {
            "elapsed_ms": elapsed_ms,
            "sql_source": f"sql/{SQL_FILE}#dashboard_summary",
            "tables": ["vw_transaction_ledger"],
        },
    }


def dashboard_monthly():
    sql = get_query(SQL_FILE, "dashboard_monthly")
    rows, elapsed_ms = fetch_all(sql)
    return {
        "data": normalize_rows(rows),
        "meta": {
            "elapsed_ms": elapsed_ms,
            "sql_source": f"sql/{SQL_FILE}#dashboard_monthly",
            "tables": ["vw_transaction_ledger"],
        },
    }

