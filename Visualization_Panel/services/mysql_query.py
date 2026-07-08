from contextlib import contextmanager
from time import perf_counter

from db import get_connection


@contextmanager
def mysql_cursor():
    conn = get_connection()
    try:
        with conn.cursor() as cursor:
            yield cursor
    finally:
        conn.close()


def fetch_one(sql, params=None):
    start = perf_counter()
    with mysql_cursor() as cursor:
        cursor.execute(sql, params or {})
        row = cursor.fetchone() or {}
    return row, round((perf_counter() - start) * 1000, 2)


def fetch_all(sql, params=None):
    start = perf_counter()
    with mysql_cursor() as cursor:
        cursor.execute(sql, params or {})
        rows = cursor.fetchall()
    return rows, round((perf_counter() - start) * 1000, 2)

