from django.db import connection
from datetime import date, datetime, timedelta


def get_today_consumption(start: datetime, end: datetime) -> float:
    """
    Calculate today's consumption by summing all positive increments.
    """
    sql = """
        SELECT value
        FROM asset_reading
        WHERE timestamp >= %s AND timestamp <= %s
        ORDER BY timestamp ASC
    """
    with connection.cursor() as cursor:
        cursor.execute(sql, [start, end])
        rows = [r[0] for r in cursor.fetchall()]

    if not rows:
        return 0.0

    total = 0.0
    prev = rows[0]
    for val in rows[1:]:
        delta = val - prev
        if delta > 0:
            total += delta
        prev = val

    return total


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
    Fetch shiftwise energy from asset_reading using shift_mst shift timings.
    Uses created_at::date + start_time/end_time to build timestamp ranges.
    """
    sql = """
        WITH shift_energy AS (
            SELECT sm.id,
                   DATE(sm.created_at) AS shift_date,
                   sm.shift_name,
                   sm.start_time,
                   sm.end_time,
                   COALESCE(SUM(ar.value), 0) AS energy
            FROM shift_mst sm
            LEFT JOIN asset_reading ar
                ON ar.timestamp >= (DATE(sm.created_at) + sm.start_time)
               AND ar.timestamp <  (DATE(sm.created_at) + sm.end_time)
            GROUP BY sm.id, DATE(sm.created_at), sm.shift_name, sm.start_time, sm.end_time
        ),
        cumulative AS (
            SELECT id,
                   shift_date,
                   shift_name,
                   start_time,
                   end_time,
                   energy,
                   SUM(energy) OVER (ORDER BY shift_date, start_time, id) AS cumulative
            FROM shift_energy
        )
        SELECT id, shift_date AS date, shift_name, start_time, end_time, energy, cumulative
        FROM cumulative
        WHERE energy > 0
        ORDER BY shift_date, start_time, id;
    """
    with connection.cursor() as cursor:
        cursor.execute(sql)
        rows = cursor.fetchall()
        colnames = [desc[0] for desc in cursor.description]

    result = [dict(zip(colnames, row)) for row in rows]
    return result
