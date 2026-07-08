import re

from flask import Blueprint, jsonify, request

from services.business_service import business_alerts, business_summary, employee_structure, store_structure


business_bp = Blueprint("business_v2", __name__, url_prefix="/business")
MONTH_PATTERN = re.compile(r"^\d{4}-\d{2}$")


def optional_month():
    month = (request.args.get("month") or "").strip() or None
    if month and not MONTH_PATTERN.match(month):
        raise ValueError("month must be YYYY-MM")
    return month


def optional_limit(default=20):
    try:
        limit = int(request.args.get("limit", default))
    except ValueError as exc:
        raise ValueError("limit must be an integer") from exc
    return max(1, min(limit, 100))


@business_bp.route("/summary")
def summary():
    try:
        return jsonify(business_summary(month=optional_month()))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@business_bp.route("/store-structure")
def stores():
    try:
        return jsonify(store_structure(month=optional_month(), limit=optional_limit()))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@business_bp.route("/employee-structure")
def employees():
    try:
        return jsonify(employee_structure(month=optional_month(), limit=optional_limit()))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@business_bp.route("/alerts")
def alerts():
    try:
        return jsonify(business_alerts(month=optional_month()))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
