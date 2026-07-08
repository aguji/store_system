from services.mysql_query import fetch_all
from services.response import normalize_rows
from services.sql_loader import get_query


SQL_FILE = "store_queries.sql"


def stores_rank(month=None, limit=15):
    sql = get_query(SQL_FILE, "stores_rank")
    rows, elapsed_ms = fetch_all(sql, {"month": month, "limit": limit})
    data = normalize_rows(rows)
    for row in data:
        row["rank"] = row.pop("ranking")
    return {
        "data": data,
        "meta": {
            "elapsed_ms": elapsed_ms,
            "sql_source": f"sql/{SQL_FILE}#stores_rank",
            "tables": ["vw_transaction_ledger", "dim_store"],
        },
    }


def store_trend(store_id=None):
    sql = get_query(SQL_FILE, "store_trend")
    rows, elapsed_ms = fetch_all(sql, {"store_id": store_id})
    return {
        "data": normalize_rows(rows),
        "meta": {
            "elapsed_ms": elapsed_ms,
            "sql_source": f"sql/{SQL_FILE}#store_trend",
            "tables": ["vw_transaction_ledger"],
        },
    }


def store_category_mix(store_id=None, month=None):
    sql = get_query(SQL_FILE, "store_category_mix")
    rows, elapsed_ms = fetch_all(sql, {"store_id": store_id, "month": month})
    data = normalize_rows(rows)
    total = sum(row["gmv"] for row in data) or 0
    for row in data:
        row["percentage"] = round((row["gmv"] / total * 100), 2) if total else 0
    return {
        "data": data,
        "meta": {
            "elapsed_ms": elapsed_ms,
            "sql_source": f"sql/{SQL_FILE}#store_category_mix",
            "tables": ["fact_sales_line", "dim_product"],
        },
    }
