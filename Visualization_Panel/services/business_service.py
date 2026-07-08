from services.mysql_query import fetch_all, fetch_one
from services.response import normalize_row, normalize_rows
from services.sql_loader import get_query


SQL_FILE = "business_queries.sql"
LOW_NON_MOBILE_RATIO = 20
LOW_LARGE_APPLIANCE_RATIO = 10
HIGH_REFUND_RATIO = 8
MAX_ALERTS = 5


def pct(part, total):
    return round((part / total * 100), 2) if total else 0


def enrich(row):
    row = normalize_row(row)
    total = row.get("total_gmv") or 0
    row["non_mobile_ratio"] = pct(row.get("non_mobile_gmv") or 0, total)
    row["large_appliance_ratio"] = pct(row.get("large_appliance_gmv") or 0, total)
    if "ecosystem_gmv" in row:
        row["ecosystem_ratio"] = pct(row.get("ecosystem_gmv") or 0, total)
    row["refund_ratio"] = pct(row.get("refund_amount") or 0, total)
    row["unknown_ratio"] = pct(row.get("unknown_gmv") or 0, total)
    row["risk_tags"] = risk_tags(row)
    return row


def risk_tags(row):
    tags = []
    if row.get("non_mobile_ratio", 0) < LOW_NON_MOBILE_RATIO:
        tags.append("LOW_NON_MOBILE_RATIO")
    if row.get("large_appliance_ratio", 0) < LOW_LARGE_APPLIANCE_RATIO:
        tags.append("LOW_LARGE_APPLIANCE_RATIO")
    if row.get("refund_ratio", 0) > HIGH_REFUND_RATIO:
        tags.append("HIGH_REFUND_RATIO")
    return tags


def classification_warning(row, coverage):
    warnings = []
    if row.get("unknown_ratio", 0) > 10:
        warnings.append("商品经营分类仍有未归类数据，相关指标为阶段性口径。")
    if coverage.get("large_appliance_flag_count", 0) == 0:
        warnings.append("is_large_appliance 当前未覆盖，大家电指标暂按白电/电视等分类规则计算。")
    return " ".join(warnings)


def business_summary(month=None):
    row, elapsed_ms = fetch_one(get_query(SQL_FILE, "business_summary"), {"month": month})
    coverage, coverage_ms = fetch_one(get_query(SQL_FILE, "classification_coverage"))
    data = enrich(row)
    data["classification_warning"] = classification_warning(data, coverage)
    return {
        "data": data,
        "meta": {
            "elapsed_ms": round(elapsed_ms + coverage_ms, 2),
            "sql_source": f"sql/{SQL_FILE}#business_summary",
            "tables": ["vw_transaction_ledger", "dim_product"],
            "classification_coverage": normalize_row(coverage),
        },
    }


def store_structure(month=None, limit=20):
    rows, elapsed_ms = fetch_all(get_query(SQL_FILE, "store_structure"), {"month": month, "limit": limit})
    return {
        "data": [enrich(row) for row in rows],
        "meta": {
            "elapsed_ms": elapsed_ms,
            "sql_source": f"sql/{SQL_FILE}#store_structure",
            "tables": ["vw_transaction_ledger", "dim_store", "dim_product"],
        },
    }


def employee_structure(month=None, limit=20):
    rows, elapsed_ms = fetch_all(get_query(SQL_FILE, "employee_structure"), {"month": month, "limit": limit})
    return {
        "data": [enrich(row) for row in rows],
        "meta": {
            "elapsed_ms": elapsed_ms,
            "sql_source": f"sql/{SQL_FILE}#employee_structure",
            "tables": ["vw_transaction_ledger", "dim_employee", "dim_store", "dim_product", "cfg_employee_exclusion"],
        },
    }


def business_alerts(month=None):
    stores = store_structure(month=month, limit=100)["data"]
    employees = employee_structure(month=month, limit=100)["data"]
    alerts = []

    for row in stores:
        add_alerts(alerts, row, "store", row.get("store_id"), row.get("store_name"))
    for row in employees:
        add_alerts(alerts, row, "employee", row.get("employee_id"), row.get("employee_name"), prefix="EMPLOYEE_")

    severity_order = {"high": 0, "medium": 1}
    alerts.sort(key=lambda a: (severity_order.get(a["level"], 9), -abs(a["metric_value"] - a["threshold"])))
    return {
        "data": alerts[:MAX_ALERTS],
        "meta": {
            "elapsed_ms": None,
            "rules": {
                "LOW_NON_MOBILE_RATIO": LOW_NON_MOBILE_RATIO,
                "LOW_LARGE_APPLIANCE_RATIO": LOW_LARGE_APPLIANCE_RATIO,
                "HIGH_REFUND_RATIO": HIGH_REFUND_RATIO,
                "max_alerts": MAX_ALERTS,
            },
        },
    }


def add_alerts(alerts, row, target_type, target_id, target_name, prefix=""):
    if row.get("non_mobile_ratio", 0) < LOW_NON_MOBILE_RATIO:
        alerts.append(alert("medium", f"{prefix}LOW_NON_MOBILE_RATIO", target_type, target_id, target_name, "非手机占比偏低，建议提升生态链和大家电连带。", row["non_mobile_ratio"], LOW_NON_MOBILE_RATIO))
    if row.get("large_appliance_ratio", 0) < LOW_LARGE_APPLIANCE_RATIO:
        alerts.append(alert("medium", f"{prefix}LOW_LARGE_APPLIANCE_RATIO", target_type, target_id, target_name, "大家电占比偏低，建议重点提升白电/电视销售。", row["large_appliance_ratio"], LOW_LARGE_APPLIANCE_RATIO))
    if target_type == "store" and row.get("refund_ratio", 0) > HIGH_REFUND_RATIO:
        alerts.append(alert("high", "HIGH_REFUND_RATIO", target_type, target_id, target_name, "退款率偏高，建议复盘售后和履约问题。", row["refund_ratio"], HIGH_REFUND_RATIO))


def alert(level, alert_type, target_type, target_id, target_name, message, metric_value, threshold):
    return {
        "level": level,
        "alert_type": alert_type,
        "target_type": target_type,
        "target_id": target_id,
        "target_name": target_name,
        "message": message,
        "metric_value": metric_value,
        "threshold": threshold,
    }
