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

def get_daily_energy_table(start_date):
    """
    Fetch daily energy readings with:
    - daily total
    - cumulative total
    - month total for current month
    """
    sql = """
        WITH daily AS (
            SELECT 
                DATE(timestamp) AS date,
                SUM(value) AS daily_total
            FROM asset_reading
            WHERE timestamp >= %s
            GROUP BY DATE(timestamp)
            ORDER BY DATE(timestamp)
        ),
        cumulative AS (
            SELECT 
                date,
                daily_total,
                SUM(daily_total) OVER (ORDER BY date) AS cumulative_total,
                SUM(CASE WHEN EXTRACT(MONTH FROM date) = EXTRACT(MONTH FROM CURRENT_DATE)
                         THEN daily_total ELSE 0 END) OVER (ORDER BY date) AS month_total
            FROM daily
        )
        SELECT *
        FROM cumulative
        ORDER BY date;
    """
    with connection.cursor() as cursor:
        cursor.execute(sql, [start_date])
        rows = cursor.fetchall()
        colnames = [desc[0] for desc in cursor.description]

    # Convert rows to list of dicts
    result = [dict(zip(colnames, row)) for row in rows]
    return result



def get_shiftwise_energy_table():
    """
    Fetch shiftwise energy with cumulative totals using raw SQL.
    Skips shifts with 0 energy for cleaner dashboard.
    """
    sql = """
        SELECT
            id,
            DATE(created_at) AS date,
            shift_name,
            start_time,
            end_time,
            energy,
            SUM(energy) OVER (ORDER BY created_at, id) AS cumulative
        FROM shift_mst
        WHERE energy > 0
        ORDER BY created_at, id;
    """
    with connection.cursor() as cursor:
        cursor.execute(sql)
        rows = cursor.fetchall()
        colnames = [desc[0] for desc in cursor.description]

    result = [dict(zip(colnames, row)) for row in rows]
    return result
