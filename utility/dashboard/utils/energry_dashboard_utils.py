from django.db import connection
from datetime import date, datetime, timedelta


def get_last_reading_before(date: datetime) -> float:
    """
    Fetch the last value reading before the given date.
    """
    sql = """
        SELECT value
        FROM asset_reading
        WHERE timestamp < %s
        ORDER BY timestamp DESC, id DESC
        LIMIT 1
    """
    with connection.cursor() as cursor:
        cursor.execute(sql, [date])
        row = cursor.fetchone()
    return row[0] if row else 0.0


def get_latest_reading_between(start: datetime, end: datetime) -> float:
    """
    Fetch the latest value reading between start and end timestamps.
    """
    sql = """
        SELECT value
        FROM asset_reading
        WHERE timestamp >= %s AND timestamp <= %s
        ORDER BY timestamp DESC, id DESC
        LIMIT 1
    """
    with connection.cursor() as cursor:
        cursor.execute(sql, [start, end])
        row = cursor.fetchone()
    return row[0] if row else 0.0


def get_monthly_consumption(start_of_month: datetime) -> float:
    """
    Fetch total consumption (sum of values) for the current month.
    Uses raw SQL on asset_reading table.
    """
    sql = """
        SELECT COALESCE(SUM(value), 0)
        FROM asset_reading
        WHERE timestamp >= %s
    """
    with connection.cursor() as cursor:
        cursor.execute(sql, [start_of_month])
        row = cursor.fetchone()
    return row[0] if row else 0.0


def get_daily_consumption(start_date):
    """
    Fetch daily energy consumption from asset_reading table using raw SQL.
    Groups readings by date and sums their values.
    """
    sql = """
        SELECT DATE(timestamp) AS date, SUM(value) AS total
        FROM asset_reading
        WHERE timestamp >= %s
        GROUP BY DATE(timestamp)
        ORDER BY DATE(timestamp)
    """
    with connection.cursor() as cursor:
        cursor.execute(sql, [start_date])
        rows = cursor.fetchall()

    # Convert rows to list of dicts
    result = [{"date": row[0], "total": row[1]} for row in rows]
    return result