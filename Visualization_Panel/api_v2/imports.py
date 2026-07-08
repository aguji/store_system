from __future__ import annotations

import io
import re
import tempfile
from contextlib import redirect_stdout
from pathlib import Path
from types import SimpleNamespace

import pymysql
from flask import Blueprint, jsonify, request

from db import DatabaseConnectionError, get_connection

from import_data_new_to_mysql import (
    build_rows,
    expected_month_from_filename,
    read_workbook,
    run_import,
    validate_source_filename,
)


import_bp = Blueprint("import_api", __name__)


def _safe_upload_name(filename):
    name = Path(filename or "").name
    if not name.lower().endswith(".xlsx"):
        return None
    if name.startswith("~$"):
        return None
    return name


def _database_error_response(exc):
    return jsonify({
        "error": str(exc),
        "code": getattr(exc, "code", "DB_CONNECTION_FAILED"),
        "details": getattr(exc, "details", {}),
    }), 503


def _import_runtime_error_response(exc, log="", month=None):
    cause = getattr(exc, "__cause__", None)
    if isinstance(exc, DatabaseConnectionError):
        return _database_error_response(exc)
    if isinstance(cause, DatabaseConnectionError):
        return _database_error_response(cause)
    if isinstance(cause, pymysql.err.OperationalError):
        return jsonify({
            "error": "数据库操作失败：请检查 MySQL 服务、账号密码、数据库名称和表结构是否正确。",
            "code": "DB_OPERATION_FAILED",
            "month": month,
            "details": {
                "mysql_errno": cause.args[0] if getattr(cause, "args", None) else None,
                "mysql_error": cause.args[1] if len(getattr(cause, "args", [])) > 1 else str(cause),
            },
            "log": log,
        }), 500
    if isinstance(cause, pymysql.err.IntegrityError):
        return jsonify({
            "error": "数据库约束冲突：导入数据与现有数据或表约束冲突，请查看错误详情。",
            "code": "DB_INTEGRITY_ERROR",
            "month": month,
            "details": {
                "mysql_errno": cause.args[0] if getattr(cause, "args", None) else None,
                "mysql_error": cause.args[1] if len(getattr(cause, "args", [])) > 1 else str(cause),
            },
            "log": log,
        }), 500
    return jsonify({
        "error": f"导入失败：{exc}",
        "code": "IMPORT_EXCEPTION",
        "month": month,
        "log": log,
    }), 500


@import_bp.route("/api/import/check-month", methods=["GET"])
def check_month():
    """检查指定月份是否已有导入数据"""
    month = request.args.get("month", "").strip()
    if not month or not re.match(r"^\d{4}-\d{2}$", month):
        return jsonify({"error": "月份参数格式错误，应为 YYYY-MM"}), 400

    try:
        conn = get_connection()
    except DatabaseConnectionError as exc:
        return _database_error_response(exc)
    try:
        with conn.cursor() as cur:
            cur.execute(
                "SELECT batch_id, source_file_name, status, success_rows "
                "FROM etl_import_batch "
                "WHERE period_month=%s AND source_kind='SALES' AND status='SUCCESS' "
                "LIMIT 1",
                (month,),
            )
            row = cur.fetchone()
            return jsonify({
                "exists": row is not None,
                "month": month,
                "batch": row,
            })
    finally:
        conn.close()


@import_bp.route("/api/import/orders", methods=["POST"])
def import_orders():
    upload = request.files.get("file")
    if not upload:
        return jsonify({"error": "请先选择要导入的 Excel 文件。"}), 400

    filename = _safe_upload_name(upload.filename)
    if not filename:
        return jsonify({"error": "请上传 .xlsx 格式的零售通订单明细文件。"}), 400

    # 是否覆盖导入已有月份
    replace = request.form.get("replace", "").lower() in ("true", "1", "yes")

    with tempfile.TemporaryDirectory(prefix="xiaomi_import_") as tmp_dir:
        path = Path(tmp_dir) / filename
        upload.save(path)

        try:
            parsed = read_workbook(path)
            built = build_rows(parsed, batch_id=0)
            validate_source_filename(parsed, built)
        except Exception as exc:
            return jsonify({"error": f"Excel 解析失败：{exc}"}), 400

        fatal_errors = [err for err in built.errors if err.severity == "ERROR"]
        if fatal_errors:
            first = fatal_errors[0]
            return jsonify({
                "error": first.message,
                "code": first.code,
                "errors": [
                    {
                        "code": err.code,
                        "message": err.message,
                        "row": err.source_row_no,
                        "sheet": err.sheet,
                        "field": err.field,
                    }
                    for err in fatal_errors[:20]
                ],
            }), 400

        expected_month = expected_month_from_filename(path)
        args = SimpleNamespace(
            validate_only=False,
            dry_run=False,
            mode="replace-month" if replace else "append",
            force=replace,
        )

        output = io.StringIO()
        try:
            with redirect_stdout(output):
                code = run_import(path, args)
        except Exception as exc:
            log = output.getvalue().strip()
            return _import_runtime_error_response(exc, log=log, month=expected_month)
        log = output.getvalue().strip()

        if code == 0:
            is_duplicate = "拒绝重复写入" in log or "文件已成功导入" in log
            is_replace = "已回滚月份" in log
            return jsonify({
                "message": (
                    "文件此前已成功导入，本次未重复写入。"
                    if is_duplicate else
                    ("覆盖导入成功" if is_replace else "导入成功")
                ),
                "month": expected_month,
                "inserted": 0 if is_duplicate else len(built.sales_rows) + len(built.return_rows),
                "sales_rows": len(built.sales_rows),
                "return_rows": len(built.return_rows),
                "duplicate": is_duplicate,
                "replaced": is_replace,
                "log": log,
            })

        if code == 4:
            return jsonify({
                "error": f"月份 {expected_month} 已存在成功批次。如需覆盖请使用覆盖导入。",
                "code": "MONTH_ALREADY_IMPORTED",
                "month": expected_month,
                "log": log,
            }), 409

        if code == 3:
            return jsonify({
                "error": "覆盖导入模式要求文件包含且仅包含一个月份的数据。",
                "code": "REPLACE_MONTH_FAILED",
                "month": expected_month,
                "log": log,
            }), 400

        return jsonify({
            "error": "导入失败，请查看错误详情。",
            "code": "IMPORT_FAILED",
            "month": expected_month,
            "log": log,
        }), 400


@import_bp.route("/api/import/sales", methods=["POST"])
def import_sales():
    return jsonify({
        "error": "新版系统不再导入整理后的月度销售表。请在右侧选择“导入零售通订单明细”，上传命名为 YYYY-MM.xlsx 的原始订单明细文件。",
        "code": "MONTHLY_SALES_IMPORT_DISABLED",
    }), 400
