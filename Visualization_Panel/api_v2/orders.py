from datetime import datetime

from flask import Blueprint, Response, jsonify, request

from services.order_service import export_orders, list_orders, order_detail, order_filters, parse_params


orders_bp = Blueprint("orders_v2", __name__, url_prefix="/orders")


@orders_bp.route("")
def list_():
    try:
        return jsonify(list_orders(request.args))
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400


@orders_bp.route("/filters")
def filters():
    return jsonify(order_filters())


@orders_bp.route("/export")
def export():
    try:
        parse_params(request.args)
        csv_text = export_orders(request.args)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    month = request.args.get("month") or "all"
    today = datetime.now().strftime("%Y%m%d")
    filename = f"orders_{month}_{today}.csv"
    return Response(
        csv_text,
        mimetype="text/csv; charset=utf-8",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@orders_bp.route("/<transaction_type>/<int:id_value>")
def detail(transaction_type, id_value):
    try:
        result = order_detail(transaction_type, id_value)
    except ValueError as exc:
        return jsonify({"error": str(exc)}), 400
    if not result["data"]:
        return jsonify({"error": "order not found"}), 404
    return jsonify(result)
