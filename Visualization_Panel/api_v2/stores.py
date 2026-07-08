import re

from flask import Blueprint, jsonify, request

from services.store_service import store_category_mix, store_trend, stores_rank


stores_bp = Blueprint("stores_v2", __name__, url_prefix="/stores")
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


def optional_store_id():
    value = (request.args.get("store_id") or "").strip()
    if not value:
        return None
    try:
        return int(value)
    except ValueError as exc:
        raise ValueError("store_id must be an integer") from exc


def optional_month():
    month = (request.args.get("month") or "").strip() or None
    if month and not MONTH_PATTERN.match(month):
        raise ValueError("month must be YYYY-MM")
    return month


@stores_bp.route("/rank")
def rank():
    try:
        month, limit = query_args()
        return jsonify(stores_rank(month=month, limit=limit))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@stores_bp.route("/trend")
def trend():
    try:
        return jsonify(store_trend(store_id=optional_store_id()))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@stores_bp.route("/category-mix")
def category_mix():
    try:
        return jsonify(store_category_mix(store_id=optional_store_id(), month=optional_month()))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
