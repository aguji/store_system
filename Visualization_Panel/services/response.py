from datetime import date, datetime
from decimal import Decimal


def to_json_value(value):
    if isinstance(value, Decimal):
        return float(value)
    if isinstance(value, (datetime, date)):
        return value.isoformat(sep=" ")
    return value


def normalize_row(row):
    return {key: to_json_value(value) for key, value in row.items()}


def normalize_rows(rows):
    return [normalize_row(row) for row in rows]

