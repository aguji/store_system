import re

from flask import Blueprint, jsonify, request

from services.dashboard_service import dashboard_monthly, dashboard_summary


dashboard_bp = Blueprint("dashboard_v2", __name__, url_prefix="/dashboard")
MONTH_PATTERN = re.compile(r"^\d{4}-\d{2}$")


def get_month_arg():
    month = (request.args.get("month") or "").strip()
    if not month:
        return None
    if not MONTH_PATTERN.match(month):
        raise ValueError("month must be YYYY-MM")
    return month


@dashboard_bp.route("/summary")
def summary():
    try:
        return jsonify(dashboard_summary(month=get_month_arg()))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@dashboard_bp.route("/monthly")
def monthly():
    return jsonify(dashboard_monthly())

