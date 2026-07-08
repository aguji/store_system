import argparse
import hashlib
import json
import math
import re
import sys
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

from openpyxl import load_workbook

from db import get_connection


ROOT_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DATA_DIR = ROOT_DIR / "data_new"
SOURCE_FILE_NAME_PATTERN = re.compile(r"^(20\d{2})-(0[1-9]|1[0-2])$")
SALES_SHEET_HINTS = ("销售", "订单")
RETURN_SHEET_HINTS = ("退货", "退款")
SALES_REQUIRED = {"门店编码", "SA大单号", "OD发货单号", "商品sku", "支付时间", "支付总额"}
RETURN_REQUIRED = {"门店编码", "退货单号", "关联发货单号", "关联SA大单号", "商品sku", "退款时间", "应退总额"}
NULL_STRINGS = {"", "-", "nan", "none", "null", "NaN", "NULL", "None"}
MONEY_FIELDS = {
    "小米合作商分摊金额(店长券)", "商品原价", "实际销售单价", "运费金额", "支付总额",
    "用户实付金额", "国补金额", "渠道优惠金额", "应退运费", "应退总额",
    "收款金额_1", "收款金额_2", "收款金额_3",
}


@dataclass
class ImportMessage:
    severity: str
    code: str
    message: str
    source_row_no: int | None = None
    sheet: str | None = None
    field: str | None = None
    raw_value: object = None


@dataclass
class ParsedSheet:
    kind: str
    sheet_name: str
    header_row: int
    headers: list[str]
    unique_headers: list[str]
    duplicate_headers: list[str]
    rows: list[dict]


@dataclass
class ParsedWorkbook:
    path: Path
    sha256: str
    sales: ParsedSheet | None
    returns: ParsedSheet | None
    messages: list[ImportMessage] = field(default_factory=list)


@dataclass
class BuildResult:
    sales_rows: list[dict] = field(default_factory=list)
    return_rows: list[dict] = field(default_factory=list)
    errors: list[ImportMessage] = field(default_factory=list)
    months: set[str] = field(default_factory=set)
    min_date: datetime | None = None
    max_date: datetime | None = None
    stores: set[str] = field(default_factory=set)
    employees: set[str] = field(default_factory=set)
    products: set[str] = field(default_factory=set)
    skipped_rows: int = 0


def safe_text(value):
    if value is None:
        return None
    if isinstance(value, float) and math.isnan(value):
        return None
    text = str(value).strip()
    if text in NULL_STRINGS:
        return None
    return text


def db_text(value):
    return safe_text(value) or ""


def parse_decimal(value):
    text = safe_text(value)
    if text is None:
        return Decimal("0.00"), False
    text = text.replace(",", "").replace("￥", "").replace("¥", "")
    try:
        return Decimal(text).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP), False
    except (InvalidOperation, ValueError):
        return Decimal("0.00"), True


def parse_int(value):
    text = safe_text(value)
    if text is None:
        return 0, False
    try:
        decimal_value = Decimal(text)
    except (InvalidOperation, ValueError):
        return 0, True
    if decimal_value != decimal_value.to_integral_value():
        return 0, True
    return int(decimal_value), False


def parse_datetime(value):
    raw = safe_text(value)
    if value is None or raw is None:
        return None, False
    if isinstance(value, datetime):
        return value, False
    if isinstance(value, (int, float)) and value > 40000:
        return datetime(1899, 12, 30) + timedelta(days=float(value)), False
    for fmt in ("%Y/%m/%d %H:%M:%S", "%Y-%m-%d %H:%M:%S", "%Y/%m/%d", "%Y-%m-%d"):
        try:
            return datetime.strptime(raw[:19], fmt), False
        except ValueError:
            continue
    return None, True


def json_default(value):
    if isinstance(value, (datetime, Decimal)):
        return str(value)
    return value


def json_dumps(value):
    return json.dumps(value, ensure_ascii=False, default=json_default)


def file_sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def expected_month_from_filename(path):
    match = SOURCE_FILE_NAME_PATTERN.fullmatch(Path(path).stem)
    if not match:
        return None
    return f"{match.group(1)}-{match.group(2)}"


def validate_source_filename(parsed, built):
    expected_month = expected_month_from_filename(parsed.path)
    if expected_month is None:
        built.errors.append(ImportMessage(
            "ERROR",
            "INVALID_SOURCE_FILENAME",
            f"文件名不符合规定：{parsed.path.name}。请改名为 YYYY-MM.xlsx，例如 2026-03.xlsx；月份需与 Excel 内容一致。",
        ))
        return
    if len(built.months) == 1:
        actual_month = next(iter(built.months))
        if actual_month != expected_month:
            built.errors.append(ImportMessage(
                "ERROR",
                "FILENAME_MONTH_MISMATCH",
                f"文件名月份 {expected_month} 与 Excel 内容月份 {actual_month} 不一致，请确认文件名或数据内容。",
            ))


def make_unique_headers(headers):
    unique = []
    counts = {}
    for idx, header in enumerate(headers):
        name = safe_text(header) or f"空列_{idx + 1}"
        if name == "收款金额":
            prev = unique[-1] if unique else ""
            if prev == "支付方式1":
                name = "收款金额_1"
            elif prev == "支付方式2":
                name = "收款金额_2"
            elif prev == "支付方式3":
                name = "收款金额_3"
        counts[name] = counts.get(name, 0) + 1
        unique.append(name if counts[name] == 1 else f"{name}_{counts[name]}")
    duplicates = sorted({h for h in headers if h and headers.count(h) > 1})
    return unique, duplicates


def identify_header(ws):
    best = None
    max_col = ws.max_column
    for row_no in range(1, min(10, ws.max_row) + 1):
        row = next(ws.iter_rows(min_row=row_no, max_row=row_no, max_col=max_col, values_only=True))
        headers = [safe_text(v) or "" for v in row]
        sales_hits = len(SALES_REQUIRED.intersection(headers))
        return_hits = len(RETURN_REQUIRED.intersection(headers))
        non_empty = sum(1 for h in headers if h)
        score = max(sales_hits, return_hits)
        if best is None or (score, non_empty) > (best[0], best[1]):
            best = (score, non_empty, row_no, headers, sales_hits, return_hits)
    return best


def sheet_kind(ws, headers, sales_hits, return_hits):
    name = ws.title
    if any(h in name for h in RETURN_SHEET_HINTS) or return_hits >= 4:
        return "return"
    if any(h in name for h in SALES_SHEET_HINTS) or sales_hits >= 4:
        return "sales"
    return "other"


def read_sheet(ws, kind, header_row, headers, unique_headers):
    rows = []
    for excel_row_no, values in enumerate(
        ws.iter_rows(min_row=header_row + 1, max_col=len(unique_headers), values_only=True),
        start=header_row + 1,
    ):
        if not any(safe_text(v) is not None for v in values):
            continue
        raw = {unique_headers[i]: values[i] if i < len(values) else None for i in range(len(unique_headers))}
        rows.append({"excel_row_no": excel_row_no, "raw": raw})
    duplicate_headers = sorted({h for h in headers if h and headers.count(h) > 1})
    return ParsedSheet(kind, ws.title, header_row, headers, unique_headers, duplicate_headers, rows)


def read_workbook(path):
    path = Path(path).resolve()
    sha = file_sha256(path)
    messages = []
    # Do not use read_only=True here: these source files have stale worksheet
    # dimension metadata, which can make openpyxl expose only the first data row.
    wb = load_workbook(path, read_only=False, data_only=True)
    sales = None
    returns = None
    try:
        for ws in wb.worksheets:
            header = identify_header(ws)
            if not header:
                continue
            _, _, header_row, headers, sales_hits, return_hits = header
            unique_headers, _ = make_unique_headers(headers)
            kind = sheet_kind(ws, headers, sales_hits, return_hits)
            if kind == "sales" and sales is None:
                sales = read_sheet(ws, kind, header_row, headers, unique_headers)
            elif kind == "return" and returns is None:
                returns = read_sheet(ws, kind, header_row, headers, unique_headers)
        if sales is None:
            messages.append(ImportMessage("ERROR", "MISSING_SALES_SHEET", "核心销售工作表不存在"))
        else:
            missing = sorted(SALES_REQUIRED - set(sales.headers))
            for field_name in missing:
                messages.append(ImportMessage("ERROR", "MISSING_SALES_FIELD", f"销售表缺少核心字段: {field_name}", sheet=sales.sheet_name, field=field_name))
        if returns is None:
            messages.append(ImportMessage("WARNING", "MISSING_RETURN_SHEET", "退货工作表不存在，按零退货处理"))
        else:
            missing = sorted(RETURN_REQUIRED - set(returns.headers))
            for field_name in missing:
                messages.append(ImportMessage("ERROR", "MISSING_RETURN_FIELD", f"退货表缺少核心字段: {field_name}", sheet=returns.sheet_name, field=field_name))
    finally:
        wb.close()
    return ParsedWorkbook(path, sha, sales, returns, messages)


def row_hash(kind, source_row_no, raw):
    payload = json_dumps({"kind": kind, "source_row_no": source_row_no, "raw": raw})
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def update_dates(result, dt):
    if not dt:
        return
    result.min_date = dt if result.min_date is None or dt < result.min_date else result.min_date
    result.max_date = dt if result.max_date is None or dt > result.max_date else result.max_date
    result.months.add(dt.strftime("%Y-%m"))


def business_group(category_l1):
    text = safe_text(category_l1) or ""
    if "手机" in text:
        return "手机"
    if "大家电" in text or "空调" in text or "冰箱" in text or "洗衣机" in text:
        return "大家电"
    if "生态" in text:
        return "生态链"
    if "PC" in text or "平板" in text:
        return "PC/平板"
    if "穿戴" in text:
        return "可穿戴"
    return "OTHER"


def build_sales_row(batch_id, sheet_row, result):
    raw = sheet_row["raw"]
    excel_row_no = sheet_row["excel_row_no"]
    store_code = safe_text(raw.get("门店编码"))
    sku = safe_text(raw.get("商品sku"))
    if not store_code:
        result.skipped_rows += 1
        result.errors.append(ImportMessage("ERROR", "MISSING_STORE_CODE", "销售行缺少门店编码", excel_row_no, field="门店编码", raw_value=raw.get("门店编码")))
        return None
    if not sku:
        result.skipped_rows += 1
        result.errors.append(ImportMessage("ERROR", "MISSING_SKU", "销售行缺少商品SKU", excel_row_no, field="商品sku", raw_value=raw.get("商品sku")))
        return None
    pay_time, bad_pay_time = parse_datetime(raw.get("支付时间"))
    delivery_time, bad_delivery_time = parse_datetime(raw.get("妥投时间"))
    if bad_pay_time:
        result.errors.append(ImportMessage("WARNING", "INVALID_DATE", "支付时间无法解析，已置空", excel_row_no, field="支付时间", raw_value=raw.get("支付时间")))
    if bad_delivery_time:
        result.errors.append(ImportMessage("WARNING", "INVALID_DATE", "妥投时间无法解析，已置空", excel_row_no, field="妥投时间", raw_value=raw.get("妥投时间")))
    update_dates(result, pay_time)
    quantity, bad_quantity = parse_int(raw.get("数量"))
    if bad_quantity:
        result.skipped_rows += 1
        result.errors.append(ImportMessage("ERROR", "INVALID_QUANTITY", "销售数量非法", excel_row_no, field="数量", raw_value=raw.get("数量")))
        return None
    money = {}
    for field_name in MONEY_FIELDS:
        money[field_name], bad = parse_decimal(raw.get(field_name))
        if bad:
            result.errors.append(ImportMessage("WARNING", "INVALID_AMOUNT", f"{field_name}无法解析，按0处理", excel_row_no, field=field_name, raw_value=raw.get(field_name)))
    row = {
        "batch_id": batch_id,
        "source_row_no": excel_row_no,
        "row_hash": row_hash("sales", excel_row_no, raw),
        "partner_name": db_text(raw.get("合作商名称")),
        "partner_id": db_text(raw.get("合作商id")),
        "store_code": store_code,
        "store_name": db_text(raw.get("门店名称")),
        "sa_order_no": db_text(raw.get("SA大单号")),
        "od_delivery_no": db_text(raw.get("OD发货单号")),
        "platform_order_no": db_text(raw.get("三方平台订单号")),
        "store_coupon_share": money["小米合作商分摊金额(店长券)"],
        "pay_time": pay_time,
        "delivery_time": delivery_time,
        "order_type": db_text(raw.get("订单类型")),
        "order_status": db_text(raw.get("订单状态")),
        "order_source": db_text(raw.get("订单来源")),
        "payment_method": db_text(raw.get("支付方式")),
        "delivery_method": db_text(raw.get("履约方式")),
        "salesperson_name": db_text(raw.get("订单销售人")),
        "salesperson_account": db_text(raw.get("订单销售人账号")),
        "category_l1": db_text(raw.get("一级分类")),
        "category_l2": db_text(raw.get("二级分类")),
        "category_l3": db_text(raw.get("三级分类")),
        "product_sku": sku,
        "product_name": db_text(raw.get("商品名称")),
        "product_source": db_text(raw.get("商品来源")),
        "original_price": money["商品原价"],
        "actual_price": money["实际销售单价"],
        "quantity": quantity,
        "shipping_fee": money["运费金额"],
        "total_payment": money["支付总额"],
        "sn": db_text(raw.get("SN")),
        "barcode_69": db_text(raw.get("69码")),
        "imei1": db_text(raw.get("IMEI1")),
        "imei2": db_text(raw.get("IMEI2")),
        "user_paid": money["用户实付金额"],
        "national_subsidy": money["国补金额"],
        "channel_discount": money["渠道优惠金额"],
        "delivery_address": safe_text(raw.get("收货地址")),
        "estimated_delivery_time": db_text(raw.get("预计送达时间")),
        "energy_efficiency": db_text(raw.get("能效等级")),
        "payment_method1": db_text(raw.get("支付方式1")),
        "payment_amount1": money["收款金额_1"],
        "payment_method2": db_text(raw.get("支付方式2")),
        "payment_amount2": money["收款金额_2"],
        "payment_method3": db_text(raw.get("支付方式3")),
        "payment_amount3": money["收款金额_3"],
        "raw_payload": json_dumps(raw),
    }
    result.stores.add(store_code)
    account = safe_text(raw.get("订单销售人账号"))
    if account:
        result.employees.add(account)
    result.products.add(sku)
    return row


def build_return_row(batch_id, sheet_row, result):
    raw = sheet_row["raw"]
    excel_row_no = sheet_row["excel_row_no"]
    store_code = safe_text(raw.get("门店编码"))
    sku = safe_text(raw.get("商品sku"))
    if not store_code:
        result.skipped_rows += 1
        result.errors.append(ImportMessage("ERROR", "MISSING_STORE_CODE", "退货行缺少门店编码", excel_row_no, field="门店编码", raw_value=raw.get("门店编码")))
        return None
    if not sku:
        result.skipped_rows += 1
        result.errors.append(ImportMessage("ERROR", "MISSING_SKU", "退货行缺少商品SKU", excel_row_no, field="商品sku", raw_value=raw.get("商品sku")))
        return None
    return_time, bad_return_time = parse_datetime(raw.get("退款时间"))
    original_pay_time, bad_pay_time = parse_datetime(raw.get("支付时间"))
    if bad_return_time:
        result.errors.append(ImportMessage("WARNING", "INVALID_DATE", "退款时间无法解析，已置空", excel_row_no, field="退款时间", raw_value=raw.get("退款时间")))
    if bad_pay_time:
        result.errors.append(ImportMessage("WARNING", "INVALID_DATE", "原支付时间无法解析，已置空", excel_row_no, field="支付时间", raw_value=raw.get("支付时间")))
    update_dates(result, return_time)
    quantity, bad_quantity = parse_int(raw.get("数量"))
    if bad_quantity:
        result.skipped_rows += 1
        result.errors.append(ImportMessage("ERROR", "INVALID_QUANTITY", "退货数量非法", excel_row_no, field="数量", raw_value=raw.get("数量")))
        return None
    money = {}
    for field_name in MONEY_FIELDS:
        money[field_name], bad = parse_decimal(raw.get(field_name))
        if bad:
            result.errors.append(ImportMessage("WARNING", "INVALID_AMOUNT", f"{field_name}无法解析，按0处理", excel_row_no, field=field_name, raw_value=raw.get(field_name)))
    row = {
        "batch_id": batch_id,
        "source_row_no": excel_row_no,
        "row_hash": row_hash("return", excel_row_no, raw),
        "related_sales_line_id": None,
        "partner_name": db_text(raw.get("合作商名称")),
        "partner_id": db_text(raw.get("合作商id")),
        "store_code": store_code,
        "store_name": db_text(raw.get("门店名称")),
        "sa_order_no": db_text(raw.get("关联SA大单号")),
        "return_order_no": db_text(raw.get("退货单号")),
        "platform_order_no": "",
        "return_time": return_time,
        "original_pay_time": original_pay_time,
        "return_status": db_text(raw.get("订单状态")),
        "return_type": db_text(raw.get("订单类型")),
        "order_source": db_text(raw.get("订单来源")),
        "salesperson_name": db_text(raw.get("订单销售人")),
        "salesperson_account": db_text(raw.get("订单销售人账号")),
        "category_l1": db_text(raw.get("一级分类")),
        "category_l2": db_text(raw.get("二级分类")),
        "category_l3": db_text(raw.get("三级分类")),
        "product_sku": sku,
        "product_name": db_text(raw.get("商品名称")),
        "product_source": db_text(raw.get("商品来源")),
        "quantity": abs(quantity),
        "refund_total": abs(money["应退总额"]),
        "refund_user_paid": abs(money["用户实付金额"]),
        "refund_national_subsidy": abs(money["国补金额"]),
        "refund_channel_discount": abs(money["渠道优惠金额"]),
        "sn": db_text(raw.get("SN")),
        "barcode_69": db_text(raw.get("69码")),
        "imei1": db_text(raw.get("IMEI1")),
        "imei2": db_text(raw.get("IMEI2")),
        "raw_payload": json_dumps(raw),
        "_related_od_delivery_no": db_text(raw.get("关联发货单号")),
    }
    result.stores.add(store_code)
    account = safe_text(raw.get("订单销售人账号"))
    if account:
        result.employees.add(account)
    result.products.add(sku)
    return row


def build_rows(parsed, batch_id=0):
    result = BuildResult()
    result.errors.extend(parsed.messages)
    if parsed.sales:
        for sheet_row in parsed.sales.rows:
            row = build_sales_row(batch_id, sheet_row, result)
            if row:
                result.sales_rows.append(row)
    if parsed.returns:
        for sheet_row in parsed.returns.rows:
            row = build_return_row(batch_id, sheet_row, result)
            if row:
                result.return_rows.append(row)
    return result


def print_validation(parsed, built):
    print(f"文件: {parsed.path}")
    print(f"SHA256: {parsed.sha256}")
    for sheet in [parsed.sales, parsed.returns]:
        if not sheet:
            continue
        print(f"工作表: {sheet.sheet_name}")
        print(f"  类型: {sheet.kind}")
        print(f"  字段数量: {len(sheet.headers)}")
        print(f"  重复表头: {', '.join(sheet.duplicate_headers) if sheet.duplicate_headers else '无'}")
        print(f"  业务行数: {len(sheet.rows)}")
    print(f"销售行数: {len(built.sales_rows)}")
    print(f"退货行数: {len(built.return_rows)}")
    print(f"数据月份: {', '.join(sorted(built.months)) if built.months else '无'}")
    print(f"日期范围: {built.min_date} -> {built.max_date}")
    print(f"缺SKU数量: {sum(1 for e in built.errors if e.code == 'MISSING_SKU')}")
    print(f"缺门店编码数量: {sum(1 for e in built.errors if e.code == 'MISSING_STORE_CODE')}")
    print(f"非法日期数量: {sum(1 for e in built.errors if e.code == 'INVALID_DATE')}")
    print(f"非法金额数量: {sum(1 for e in built.errors if e.code == 'INVALID_AMOUNT')}")
    print(f"异常数量: {len(built.errors)}")
    can_import = not any(e.severity == "ERROR" for e in built.errors)
    print(f"可导入结论: {'可以导入' if can_import else '不可导入'}")
    for err in built.errors[:20]:
        print(f"  [{err.severity}] {err.code}: {err.message}")


def existing_success_batch(conn, sha):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT batch_id, source_file_name, period_month, status FROM etl_import_batch "
            "WHERE source_file_hash=%s AND source_kind='SALES' AND status='SUCCESS' "
            "ORDER BY batch_id DESC LIMIT 1",
            (sha,),
        )
        return cur.fetchone()


def month_has_success_batch(conn, month):
    with conn.cursor() as cur:
        cur.execute(
            "SELECT batch_id, source_file_name FROM etl_import_batch "
            "WHERE period_month=%s AND source_kind='SALES' AND status='SUCCESS' LIMIT 1",
            (month,),
        )
        return cur.fetchone()


def table_counts(conn):
    names = ["etl_import_batch", "etl_import_error", "dim_store", "dim_employee", "dim_product", "fact_sales_line", "fact_return_line"]
    counts = {}
    with conn.cursor() as cur:
        for name in names:
            cur.execute(f"SELECT COUNT(*) AS c FROM {name}")
            counts[name] = cur.fetchone()["c"]
    return counts


def rollback_month_data(conn, month):
    """回滚指定月份的所有成功批次数据（删除事实表、标记批次为 ROLLED_BACK）"""
    with conn.cursor() as cur:
        cur.execute(
            "SELECT batch_id, source_file_name FROM etl_import_batch "
            "WHERE period_month=%s AND source_kind='SALES' AND status='SUCCESS'",
            (month,),
        )
        old_batches = cur.fetchall()

        if not old_batches:
            return []

        batch_ids = [row["batch_id"] for row in old_batches]
        placeholders = ",".join(["%s"] * len(batch_ids))

        cur.execute(
            f"""
            UPDATE fact_return_line
            SET related_sales_line_id = NULL
            WHERE related_sales_line_id IN (
                SELECT sales_line_id
                FROM fact_sales_line
                WHERE batch_id IN ({placeholders})
            )
            """,
            batch_ids,
        )
        cur.execute(
            f"DELETE FROM fact_return_line WHERE batch_id IN ({placeholders})",
            batch_ids,
        )
        cur.execute(
            f"DELETE FROM fact_sales_line WHERE batch_id IN ({placeholders})",
            batch_ids,
        )

        cur.execute(
            f"UPDATE etl_import_batch SET status='ROLLED_BACK', "
            f"note=CONCAT(IFNULL(note,''), ' | Replaced by batch #', UNIX_TIMESTAMP(NOW())) "
            f"WHERE batch_id IN ({placeholders})",
            batch_ids,
        )
    conn.commit()
    return batch_ids


def create_batch(conn, parsed, built, mode):
    period_month = sorted(built.months)[0] if len(built.months) == 1 else None
    total_rows = (len(parsed.sales.rows) if parsed.sales else 0) + (len(parsed.returns.rows) if parsed.returns else 0)
    with conn.cursor() as cur:
        cur.execute(
            "INSERT INTO etl_import_batch (source_file_name, source_file_path, source_file_hash, source_sheet_name, "
            "source_kind, import_mode, period_month, status, total_rows, started_at, note) "
            "VALUES (%s,%s,%s,%s,'SALES',%s,%s,'RUNNING',%s,NOW(),%s)",
            (
                parsed.path.name,
                str(parsed.path),
                parsed.sha256,
                parsed.sales.sheet_name if parsed.sales else "",
                "APPEND" if mode == "append" else "REPLACE_MONTH",
                period_month,
                total_rows,
                "Includes sales and return sheets",
            ),
        )
        batch_id = cur.lastrowid
    conn.commit()
    return batch_id


def finish_batch(conn, batch_id, status, built, note=None, success_rows_override=None):
    warning_rows = sum(1 for e in built.errors if e.severity == "WARNING")
    error_rows = sum(1 for e in built.errors if e.severity == "ERROR")
    success_rows = success_rows_override if success_rows_override is not None else len(built.sales_rows) + len(built.return_rows)
    with conn.cursor() as cur:
        cur.execute(
            "UPDATE etl_import_batch SET status=%s, success_rows=%s, warning_rows=%s, error_rows=%s, "
            "finished_at=NOW(), note=%s WHERE batch_id=%s",
            (status, success_rows, warning_rows, error_rows, note, batch_id),
        )
    conn.commit()


def save_errors(conn, batch_id, errors):
    if not errors:
        return
    rows = []
    for err in errors:
        raw = {"sheet": err.sheet, "field": err.field, "raw_value": err.raw_value}
        rows.append((batch_id, err.source_row_no, err.severity, err.code, err.message, json_dumps(raw)))
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO etl_import_error (batch_id, source_row_no, severity, error_code, error_message, raw_payload) "
            "VALUES (%s,%s,%s,%s,%s,%s)",
            rows,
        )
    conn.commit()


def upsert_store(cur, batch_id, row):
    cur.execute(
        "INSERT INTO dim_store (store_code, store_name, partner_id, partner_name, first_seen_batch_id, last_seen_batch_id) "
        "VALUES (%s,%s,%s,%s,%s,%s) "
        "ON DUPLICATE KEY UPDATE "
        "store_name=IF(VALUES(store_name)!='',VALUES(store_name),store_name), "
        "partner_id=IF(VALUES(partner_id)!='',VALUES(partner_id),partner_id), "
        "partner_name=IF(VALUES(partner_name)!='',VALUES(partner_name),partner_name), "
        "last_seen_batch_id=VALUES(last_seen_batch_id)",
        (row["store_code"], row["store_name"], row["partner_id"], row["partner_name"], batch_id, batch_id),
    )
    cur.execute("SELECT store_id FROM dim_store WHERE store_code=%s", (row["store_code"],))
    return cur.fetchone()["store_id"]


def upsert_employee(cur, batch_id, row, store_id):
    account = safe_text(row.get("salesperson_account"))
    if not account:
        return None
    cur.execute(
        "INSERT INTO dim_employee (employee_account, employee_name, current_store_id, first_seen_batch_id, last_seen_batch_id) "
        "VALUES (%s,%s,%s,%s,%s) "
        "ON DUPLICATE KEY UPDATE employee_name=IF(VALUES(employee_name)!='',VALUES(employee_name),employee_name), "
        "current_store_id=VALUES(current_store_id), last_seen_batch_id=VALUES(last_seen_batch_id)",
        (account, row["salesperson_name"], store_id, batch_id, batch_id),
    )
    cur.execute("SELECT employee_id FROM dim_employee WHERE employee_account=%s", (account,))
    return cur.fetchone()["employee_id"]


def upsert_product(cur, batch_id, row):
    group = business_group(row.get("category_l1"))
    is_mobile = 1 if group == "手机" else 0
    is_large = 1 if group == "大家电" else 0
    cur.execute(
        "INSERT INTO dim_product (product_sku, product_name, product_source, category_l1, category_l2, category_l3, "
        "business_group, business_subgroup, is_mobile, is_large_appliance, first_seen_batch_id, last_seen_batch_id) "
        "VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) "
        "ON DUPLICATE KEY UPDATE product_name=IF(VALUES(product_name)!='',VALUES(product_name),product_name), "
        "product_source=IF(VALUES(product_source)!='',VALUES(product_source),product_source), "
        "category_l1=IF(VALUES(category_l1)!='',VALUES(category_l1),category_l1), "
        "category_l2=IF(VALUES(category_l2)!='',VALUES(category_l2),category_l2), "
        "category_l3=IF(VALUES(category_l3)!='',VALUES(category_l3),category_l3), "
        "business_group=VALUES(business_group), business_subgroup=VALUES(business_subgroup), "
        "is_mobile=VALUES(is_mobile), is_large_appliance=VALUES(is_large_appliance), last_seen_batch_id=VALUES(last_seen_batch_id)",
        (
            row["product_sku"], row["product_name"], row["product_source"], row["category_l1"], row["category_l2"], row["category_l3"],
            group, "OTHER", is_mobile, is_large, batch_id, batch_id,
        ),
    )
    cur.execute("SELECT product_id FROM dim_product WHERE product_sku=%s", (row["product_sku"],))
    return cur.fetchone()["product_id"]


def find_related_sales_line(cur, return_row, errors):
    sku = return_row["product_sku"]
    candidates = []
    related_od = safe_text(return_row.pop("_related_od_delivery_no", ""))
    if related_od:
        candidates.append(("od_delivery_no=%s AND product_sku=%s", (related_od, sku)))
    if return_row["sa_order_no"]:
        candidates.append(("sa_order_no=%s AND product_sku=%s", (return_row["sa_order_no"], sku)))
    for where, params in candidates:
        cur.execute(f"SELECT sales_line_id FROM fact_sales_line WHERE {where} LIMIT 2", params)
        rows = cur.fetchall()
        if len(rows) == 1:
            return rows[0]["sales_line_id"]
        if len(rows) > 1:
            errors.append(ImportMessage("WARNING", "MULTIPLE_RETURN_MATCHES", "退货匹配到多个销售候选，保留NULL", return_row["source_row_no"]))
            return None
    errors.append(ImportMessage("WARNING", "RETURN_NOT_MATCHED", "退货未匹配到原销售行，保留NULL", return_row["source_row_no"]))
    return None


SALES_INSERT_COLS = [
    "batch_id", "source_row_no", "row_hash", "store_id", "employee_id", "product_id", "partner_name", "partner_id",
    "store_code", "store_name", "sa_order_no", "od_delivery_no", "platform_order_no", "store_coupon_share",
    "pay_time", "delivery_time", "order_type", "order_status", "order_source", "payment_method", "delivery_method",
    "salesperson_name", "salesperson_account", "category_l1", "category_l2", "category_l3", "product_sku", "product_name",
    "product_source", "original_price", "actual_price", "quantity", "shipping_fee", "total_payment", "sn", "barcode_69",
    "imei1", "imei2", "user_paid", "national_subsidy", "channel_discount", "delivery_address", "estimated_delivery_time",
    "energy_efficiency", "payment_method1", "payment_amount1", "payment_method2", "payment_amount2", "payment_method3",
    "payment_amount3", "raw_payload",
]

RETURN_INSERT_COLS = [
    "batch_id", "source_row_no", "row_hash", "related_sales_line_id", "store_id", "employee_id", "product_id",
    "partner_name", "partner_id", "store_code", "store_name", "sa_order_no", "return_order_no", "platform_order_no",
    "return_time", "original_pay_time", "return_status", "return_type", "order_source", "salesperson_name",
    "salesperson_account", "category_l1", "category_l2", "category_l3", "product_sku", "product_name", "product_source",
    "quantity", "refund_total", "refund_user_paid", "refund_national_subsidy", "refund_channel_discount", "sn",
    "barcode_69", "imei1", "imei2", "raw_payload",
]


def insert_rows(cur, table, cols, rows):
    if not rows:
        return
    placeholders = ",".join(["%s"] * len(cols))
    sql = f"INSERT INTO {table} ({','.join(cols)}) VALUES ({placeholders})"
    values = [tuple(row.get(col) for col in cols) for row in rows]
    cur.executemany(sql, values)


def write_data(data_conn, batch_id, built):
    with data_conn.cursor() as cur:
        for row in built.sales_rows:
            store_id = upsert_store(cur, batch_id, row)
            employee_id = upsert_employee(cur, batch_id, row, store_id)
            product_id = upsert_product(cur, batch_id, row)
            row["store_id"] = store_id
            row["employee_id"] = employee_id
            row["product_id"] = product_id
        insert_rows(cur, "fact_sales_line", SALES_INSERT_COLS, built.sales_rows)
        for row in built.return_rows:
            store_id = upsert_store(cur, batch_id, row)
            employee_id = upsert_employee(cur, batch_id, row, store_id)
            product_id = upsert_product(cur, batch_id, row)
            row["store_id"] = store_id
            row["employee_id"] = employee_id
            row["product_id"] = product_id
            row["related_sales_line_id"] = find_related_sales_line(cur, row, built.errors)
        insert_rows(cur, "fact_return_line", RETURN_INSERT_COLS, built.return_rows)


def run_import(path, args):
    parsed = read_workbook(path)
    built = build_rows(parsed, batch_id=0)
    validate_source_filename(parsed, built)
    if args.validate_only:
        print_validation(parsed, built)
        return 0 if not any(e.severity == "ERROR" for e in built.errors) else 2

    control = get_connection(autocommit=False)
    try:
        before_counts = table_counts(control)
        if args.dry_run:
            print_validation(parsed, built)
            print("DRY-RUN预计结果:")
            print(f"  新增/涉及门店数: {len(built.stores)}")
            print(f"  新增/涉及员工数: {len(built.employees)}")
            print(f"  新增/涉及商品数: {len(built.products)}")
            print(f"  销售可写入数: {len(built.sales_rows)}")
            print(f"  退货可写入数: {len(built.return_rows)}")
            print(f"  跳过行数: {built.skipped_rows}")
            print(f"  异常数: {len(built.errors)}")
            after_counts = table_counts(control)
            print(f"  数据库零写入: {before_counts == after_counts}")
            return 0

        # ── replace-month 模式：校验通过后回滚旧数据，再导入 ──
        if args.mode == "replace-month":
            if len(built.months) != 1:
                print("ERROR: replace-month 模式要求文件包含且仅包含一个月份的数据")
                return 3
            replace_month = next(iter(built.months))
            # 有严重错误时拒绝执行回滚，防止丢数据
            if any(e.severity == "ERROR" for e in built.errors):
                print_validation(parsed, built)
                print(f"ERROR: 文件存在致命校验错误，无法执行覆盖导入。请先修正数据。")
                return 2
            rolled = rollback_month_data(control, replace_month)
            if rolled:
                print(f"已回滚月份 {replace_month} 的旧数据 (batch_ids: {rolled})")
            else:
                print(f"月份 {replace_month} 没有需要回滚的旧数据")

        # ── 有严重校验错误时的处理 ──
        if any(e.severity == "ERROR" for e in built.errors):
            print_validation(parsed, built)
            if args.mode != "replace-month":
                existing = existing_success_batch(control, parsed.sha256)
                if existing:
                    print(f"文件已成功导入，拒绝重复写入。已有批次ID: {existing['batch_id']}")
                    return 0
            batch_id = create_batch(control, parsed, built, args.mode)
            save_errors(control, batch_id, built.errors)
            finish_batch(control, batch_id, "FAILED", built, note="Fatal validation error", success_rows_override=0)
            print(f"ERROR: 文件存在致命校验错误，已创建FAILED批次 {batch_id}，未写入事实/维度数据。")
            return 2

        # ── 重复导入检查（replace-month 模式跳过） ──
        if args.mode != "replace-month":
            existing = existing_success_batch(control, parsed.sha256)
            if existing:
                print(f"文件已成功导入，拒绝重复写入。已有批次ID: {existing['batch_id']}")
                return 0
            if len(built.months) == 1 and not args.force:
                existing_month = month_has_success_batch(control, next(iter(built.months)))
                if existing_month:
                    print(f"月份 {next(iter(built.months))} 已存在成功批次 {existing_month['batch_id']}，请使用replace-month。")
                    return 4
        batch_id = create_batch(control, parsed, built, args.mode)
    finally:
        control.close()

    built = build_rows(parsed, batch_id=batch_id)
    data_conn = get_connection(autocommit=False)
    control = get_connection(autocommit=False)
    try:
        write_data(data_conn, batch_id, built)
        data_conn.commit()
        save_errors(control, batch_id, built.errors)
        finish_batch(control, batch_id, "SUCCESS", built, note="Import completed")
        print(f"导入成功: batch_id={batch_id}, sales={len(built.sales_rows)}, returns={len(built.return_rows)}, errors={len(built.errors)}")
        return 0
    except Exception as exc:
        data_conn.rollback()
        built.errors.append(ImportMessage("ERROR", "IMPORT_FAILED", str(exc)[:900]))
        save_errors(control, batch_id, built.errors)
        finish_batch(control, batch_id, "FAILED", built, note=str(exc)[:900])
        print(f"导入失败并已回滚事实/维度数据: batch_id={batch_id}, error={exc.__class__.__name__}")
        return 5
    finally:
        data_conn.close()
        control.close()


def sorted_files(directory):
    files = [p for p in Path(directory).glob("*.xlsx") if not p.name.startswith("~$")]
    return sorted(files, key=lambda p: (safe_text(p.stem) or "", p.name))


def parse_args(argv):
    parser = argparse.ArgumentParser(description="Import xiaomi store Excel files into schema v1.")
    src = parser.add_mutually_exclusive_group()
    src.add_argument("--file", type=Path)
    src.add_argument("--directory", type=Path)
    parser.add_argument("--mode", choices=["append", "replace-month"], default="append")
    parser.add_argument("--validate-only", action="store_true")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    if not args.file and not args.directory:
        parser.print_help()
        raise SystemExit(1)
    return args


def main(argv=None):
    args = parse_args(argv or sys.argv[1:])
    paths = [args.file] if args.file else sorted_files(args.directory)
    if not paths:
        print("未找到可处理的 .xlsx 文件")
        return 1
    exit_code = 0
    for path in paths:
        print("=" * 80)
        print(f"处理文件: {path}")
        code = run_import(path, args)
        exit_code = max(exit_code, code)
        if code >= 5:
            print("当前文件发生严重错误，批量模式继续处理后续文件。")
    return exit_code


if __name__ == "__main__":
    raise SystemExit(main())
