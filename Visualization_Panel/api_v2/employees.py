import re

from flask import Blueprint, jsonify, request

from services.employee_service import active_exclusions, employee_category_mix, employee_trend, employees_rank


employees_bp = Blueprint("employees_v2", __name__, url_prefix="/employees")
MONTH_PATTERN = re.compile(r"^\d{4}-\d{2}$")


def query_args():
    month = (request.args.get("month") or "").strip() or None
    if month and not MONTH_PATTERN.match(month):
        raise ValueError("month must be YYYY-MM")
    try:
        limit = int(request.args.get("limit", 15))
    except ValueError as exc:
        raise ValueError("limit must be an integer") from exc
    return month, max(1, min(limit, 100))


def optional_employee_id():
    value = (request.args.get("employee_id") or "").strip()
    if not value:
        return None
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError("employee_id must be an integer") from exc


def optional_month():
    month = (request.args.get("month") or "").strip() or None
    if month and not MONTH_PATTERN.match(month):
        raise ValueError("month must be YYYY-MM")
    return month


@employees_bp.route("/rank")
def rank():
    try:
        month, limit = query_args()
        return jsonify(employees_rank(month=month, limit=limit))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@employees_bp.route("/trend")
def trend():
    try:
        return jsonify(employee_trend(employee_id=optional_employee_id()))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@employees_bp.route("/category-mix")
def category_mix():
    try:
        return jsonify(employee_category_mix(employee_id=optional_employee_id(), month=optional_month()))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@employees_bp.route("/exclusions")
def exclusions():
    return jsonify(active_exclusions())
