# # utility/dashboard/utils/energy_dashboard_utils.py

# from django.db import connection
# from datetime import date, datetime, timedelta, time
# from django.utils import timezone
# from django.utils.timezone import make_aware
# import logging
# import pytz
# from zoneinfo import ZoneInfo

# logger = logging.getLogger(__name__)
# INDIA_TZ = ZoneInfo("Asia/Kolkata")


# def get_shift_for_timestamp(timestamp, plant_id):
#     """
#     Dynamically calculate which shift a timestamp belongs to.
#     Handles overnight shifts correctly.
#     Returns shift_id or None.
#     """
#     try:
#         time_only = timestamp.time()
        
#         with connection.cursor() as cursor:
#             cursor.execute("""
#                 SELECT id, start_time, end_time
#                 FROM shift_mst
#                 WHERE plant = %s AND is_active = TRUE
#                 ORDER BY start_time
#             """, [plant_id])
#             shifts = cursor.fetchall()
        
#         for shift_id, start_time, end_time in shifts:
#             if end_time > start_time:
#                 # Regular shift (same day)
#                 if start_time <= time_only < end_time:
#                     return shift_id
#             else:
#                 # Overnight shift (crosses midnight)
#                 if time_only >= start_time or time_only < end_time:
#                     return shift_id
        
#         return None
#     except Exception as e:
#         logger.error(f"get_shift_for_timestamp error: {e}")
#         return None


# def get_last_reading_before(date_dt, shift_clause="", shift_params=None, plant_id=1):
#     """
#     Fetch the last cumulative meter reading before the given datetime.
#     Dynamically filters by shift based on timestamp.
#     """
#     try:
#         if shift_params is None:
#             shift_params = []

#         shift_join = ""
#         shift_where = ""
        
#         if shift_params:
#             placeholders = ",".join(["%s"] * len(shift_params))
#             shift_join = """
#                 LEFT JOIN shift_mst sm ON (
#                     sm.plant = %s AND sm.is_active = TRUE
#                     AND (
#                         (sm.end_time > sm.start_time 
#                          AND (ar.timestamp AT TIME ZONE 'Asia/Kolkata')::TIME >= sm.start_time 
#                          AND (ar.timestamp AT TIME ZONE 'Asia/Kolkata')::TIME < sm.end_time)
#                         OR
#                         (sm.end_time <= sm.start_time 
#                          AND ((ar.timestamp AT TIME ZONE 'Asia/Kolkata')::TIME >= sm.start_time 
#                               OR (ar.timestamp AT TIME ZONE 'Asia/Kolkata')::TIME < sm.end_time))
#                     )
#                 )
#             """
#             shift_where = f"AND sm.id IN ({placeholders})"
#             shift_params = [plant_id] + shift_params

#         sql = f"""
#             SELECT ar.value
#             FROM asset_reading ar
#             {shift_join}
#             WHERE ar.timestamp < %s
#             AND ar.parameter_id = 1
#             {shift_where}
#             ORDER BY ar.timestamp DESC, ar.id DESC
#             LIMIT 1
#         """
        
#         params = shift_params + [date_dt] if shift_params else [date_dt]
        
#         with connection.cursor() as cursor:
#             cursor.execute(sql, params)
#             row = cursor.fetchone()
        
#         return row[0] if row else 0.0

#     except Exception as e:
#         logger.error(f"get_last_reading_before error: {e}")
#         return 0.0


# def get_latest_reading_between(start, end, shift_clause="", shift_params=None, plant_id=1):
#     """
#     Fetch the latest cumulative meter reading between start and end timestamps.
#     Dynamically filters by shift based on timestamp.
#     """
#     try:
#         if shift_params is None:
#             shift_params = []

#         shift_join = ""
#         shift_where = ""
        
#         if shift_params:
#             placeholders = ",".join(["%s"] * len(shift_params))
#             shift_join = """
#                 LEFT JOIN shift_mst sm ON (
#                     sm.plant = %s AND sm.is_active = TRUE
#                     AND (
#                         (sm.end_time > sm.start_time 
#                          AND (ar.timestamp AT TIME ZONE 'Asia/Kolkata')::TIME >= sm.start_time 
#                          AND (ar.timestamp AT TIME ZONE 'Asia/Kolkata')::TIME < sm.end_time)
#                         OR
#                         (sm.end_time <= sm.start_time 
#                          AND ((ar.timestamp AT TIME ZONE 'Asia/Kolkata')::TIME >= sm.start_time 
#                               OR (ar.timestamp AT TIME ZONE 'Asia/Kolkata')::TIME < sm.end_time))
#                     )
#                 )
#             """
#             shift_where = f"AND sm.id IN ({placeholders})"
#             shift_params = [plant_id] + shift_params

#         sql = f"""
#             SELECT ar.value
#             FROM asset_reading ar
#             {shift_join}
#             WHERE ar.timestamp >= %s AND ar.timestamp <= %s
#             AND ar.parameter_id = 1
#             {shift_where}
#             ORDER BY ar.timestamp DESC, ar.id DESC
#             LIMIT 1
#         """
        
#         params = shift_params + [start, end] if shift_params else [start, end]
        
#         with connection.cursor() as cursor:
#             cursor.execute(sql, params)
#             row = cursor.fetchone()
        
#         return row[0] if row else 0.0
    
#     except Exception as e:
#         logger.error(f"get_latest_reading_between error: {e}")
#         return 0.0


# def get_monthly_consumption(prev_month_last_date, end_of_month, shift_clause="", shift_params=None, plant_id=1):
#     """
#     Calculate current month's energy consumption from cumulative meters.
#     Dynamically calculates shift membership.
#     """
#     try:
#         if shift_params is None:
#             shift_params = []

#         ist = pytz.timezone("Asia/Kolkata")
#         if prev_month_last_date.tzinfo is None:
#             prev_month_last_date = ist.localize(prev_month_last_date)
#         if end_of_month.tzinfo is None:
#             end_of_month = ist.localize(end_of_month)

#         shift_join = ""
#         shift_where = ""
        
#         if shift_params:
#             placeholders = ",".join(["%s"] * len(shift_params))
#             shift_join = """
#                 LEFT JOIN shift_mst sm ON (
#                     sm.plant = %s AND sm.is_active = TRUE
#                     AND (
#                         (sm.end_time > sm.start_time 
#                          AND (ar.timestamp AT TIME ZONE 'Asia/Kolkata')::TIME >= sm.start_time 
#                          AND (ar.timestamp AT TIME ZONE 'Asia/Kolkata')::TIME < sm.end_time)
#                         OR
#                         (sm.end_time <= sm.start_time 
#                          AND ((ar.timestamp AT TIME ZONE 'Asia/Kolkata')::TIME >= sm.start_time 
#                               OR (ar.timestamp AT TIME ZONE 'Asia/Kolkata')::TIME < sm.end_time))
#                     )
#                 )
#             """
#             shift_where = f"AND sm.id IN ({placeholders})"
#             shift_params = [plant_id] + shift_params

#         sql_latest = f"""
#             SELECT ar.value
#             FROM asset_reading ar
#             {shift_join}
#             WHERE ar.timestamp <= %s
#             AND ar.parameter_id = 1
#             {shift_where}
#             ORDER BY ar.timestamp DESC, ar.id DESC
#             LIMIT 1
#         """

#         sql_prev = f"""
#             SELECT ar.value
#             FROM asset_reading ar
#             {shift_join}
#             WHERE ar.timestamp <= %s
#             AND ar.parameter_id = 1
#             {shift_where}
#             ORDER BY ar.timestamp DESC, ar.id DESC
#             LIMIT 1
#         """

#         with connection.cursor() as cursor:
#             params_latest = shift_params + [end_of_month] if shift_params else [end_of_month]
#             cursor.execute(sql_latest, params_latest)
#             latest_row = cursor.fetchone()

#             params_prev = shift_params + [prev_month_last_date] if shift_params else [prev_month_last_date]
#             cursor.execute(sql_prev, params_prev)
#             prev_row = cursor.fetchone()

#         latest_val = latest_row[0] if latest_row else 0.0
#         prev_val = prev_row[0] if prev_row else 0.0

#         consumption = round(max(0.0, latest_val - prev_val), 2)

#         logger.info(f"Monthly consumption: prev={prev_val}, latest={latest_val}, diff={consumption}")
#         return consumption

#     except Exception as e:
#         logger.error(f"get_monthly_consumption error: {e}")
#         return 0.0


# def get_daily_consumption(start_date, end_date, shift_clause="", shift_params=None, plant_id=1):
#     """
#     Return last cumulative meter reading per day between start_date and end_date.
#     Dynamically calculates shift membership from timestamp.
#     """
#     try:
#         shift_params = shift_params or []

#         start_dt = make_aware(datetime.combine(start_date, time.min))
#         end_dt = make_aware(datetime.combine(end_date, time.max))

#         shift_join = ""
#         shift_where = ""
        
#         if shift_params:
#             placeholders = ",".join(["%s"] * len(shift_params))
#             shift_join = """
#                 LEFT JOIN shift_mst sm ON (
#                     sm.plant = %s AND sm.is_active = TRUE
#                     AND (
#                         (sm.end_time > sm.start_time 
#                          AND (ar.timestamp AT TIME ZONE 'Asia/Kolkata')::TIME >= sm.start_time 
#                          AND (ar.timestamp AT TIME ZONE 'Asia/Kolkata')::TIME < sm.end_time)
#                         OR
#                         (sm.end_time <= sm.start_time 
#                          AND ((ar.timestamp AT TIME ZONE 'Asia/Kolkata')::TIME >= sm.start_time 
#                               OR (ar.timestamp AT TIME ZONE 'Asia/Kolkata')::TIME < sm.end_time))
#                     )
#                 )
#             """
#             shift_where = f"AND sm.id IN ({placeholders})"
#             shift_params = [plant_id] + shift_params

#         sql = f"""
#             SELECT DISTINCT ON (DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata'))
#                 DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata') AS date,
#                 ar.value AS last_value
#             FROM asset_reading ar
#             {shift_join}
#             WHERE ar.timestamp >= %s
#               AND ar.timestamp <= %s
#               AND ar.parameter_id = 1
#               {shift_where}
#             ORDER BY DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata'),
#                      ar.timestamp DESC
#         """

#         params = shift_params + [start_dt, end_dt] if shift_params else [start_dt, end_dt]

#         with connection.cursor() as cursor:
#             cursor.execute(sql, params)
#             rows = cursor.fetchall()

#         return [{"date": row[0], "total": row[1] or 0.0} for row in rows]

#     except Exception as e:
#         logger.error(f"get_daily_consumption error: {e}")
#         return []


# def convert_to_daily_difference(rows):
#     """Convert cumulative meter readings into daily consumption."""
#     diff_rows = []
#     prev_value = None

#     for r in rows:
#         current_value = r["total"]

#         if prev_value is None:
#             # First day - show 0 consumption (no previous reading)
#             diff_rows.append({
#                 "date": r["date"],
#                 "energy": 0.0
#             })
#         else:
#             # Calculate consumption as difference from previous day
#             diff_rows.append({
#                 "date": r["date"],
#                 "energy": max(0.0, current_value - prev_value)
#             })

#         prev_value = current_value

#     return diff_rows


# def get_daily_energy_table(start_date, shift_clause="", shift_params=None, plant_id=1):
#     """
#     Return meter-style daily table with dynamic shift calculation.
#     """
#     try:
#         shift_params = shift_params or []

#         shift_join = ""
#         shift_where = ""
        
#         if shift_params:
#             placeholders = ",".join(["%s"] * len(shift_params))
#             shift_join = """
#                 LEFT JOIN shift_mst sm ON (
#                     sm.plant = %s AND sm.is_active = TRUE
#                     AND (
#                         (sm.end_time > sm.start_time 
#                          AND (ar.timestamp AT TIME ZONE 'Asia/Kolkata')::TIME >= sm.start_time 
#                          AND (ar.timestamp AT TIME ZONE 'Asia/Kolkata')::TIME < sm.end_time)
#                         OR
#                         (sm.end_time <= sm.start_time 
#                          AND ((ar.timestamp AT TIME ZONE 'Asia/Kolkata')::TIME >= sm.start_time 
#                               OR (ar.timestamp AT TIME ZONE 'Asia/Kolkata')::TIME < sm.end_time))
#                     )
#                 )
#             """
#             shift_where = f"AND sm.id IN ({placeholders})"
#             shift_params = [plant_id] + shift_params

#         sql = f"""
#             WITH daily_last AS (
#                 SELECT DISTINCT ON (DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata'))
#                     DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata') AS date,
#                     ar.value AS last_value
#                 FROM asset_reading ar
#                 {shift_join}
#                 WHERE ar.timestamp >= %s
#                   AND ar.parameter_id = 1
#                   {shift_where}
#                 ORDER BY DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata'),
#                          ar.timestamp DESC
#             ),
#             diff AS (
#                 SELECT
#                     date,
#                     last_value,
#                     COALESCE(
#                         last_value - LAG(last_value) OVER (ORDER BY date),
#                         0
#                     ) AS daily_energy
#                 FROM daily_last
#             ),
#             cumulative AS (
#                 SELECT
#                     date,
#                     daily_energy,
#                     SUM(daily_energy) OVER (ORDER BY date) AS cumulative_total,
#                     SUM(
#                         CASE
#                             WHEN EXTRACT(MONTH FROM date) = EXTRACT(MONTH FROM CURRENT_DATE)
#                             THEN daily_energy ELSE 0
#                         END
#                     ) OVER (ORDER BY date) AS month_total
#                 FROM diff
#             )
#             SELECT
#                 date,
#                 COALESCE(daily_energy, 0) AS daily_total,
#                 COALESCE(month_total, 0) AS month_total,
#                 COALESCE(cumulative_total, 0) AS cumulative_total
#             FROM cumulative
#             ORDER BY date
#         """

#         params = shift_params + [start_date] if shift_params else [start_date]

#         with connection.cursor() as cursor:
#             cursor.execute(sql, params)
#             rows = cursor.fetchall()
#             colnames = [desc[0] for desc in cursor.description]

#         return [dict(zip(colnames, row)) for row in rows]

#     except Exception as e:
#         logger.error(f"get_daily_energy_table error: {e}")
#         return []


# def get_period_range(period_type, start_date=None, end_date=None):
#     """Return start_date and end_date for a given period type."""
#     try:
#         today = timezone.localdate()
#         if not start_date or not end_date:
#             if period_type == "day":
#                 start_date = end_date = today
#             elif period_type == "week":
#                 start_date = today - timedelta(days=today.weekday())
#                 end_date = start_date + timedelta(days=6)
#             elif period_type == "month":
#                 start_date = today.replace(day=1)
#                 next_month = (today.replace(day=28) + timedelta(days=4)).replace(day=1)
#                 end_date = next_month - timedelta(days=1)
#             elif period_type == "year":
#                 start_date = date(today.year, 1, 1)
#                 end_date = date(today.year, 12, 31)
        
#         if isinstance(start_date, str):
#             start_date = datetime.strptime(start_date, "%Y-%m-%d").date()
#         if isinstance(end_date, str):
#             end_date = datetime.strptime(end_date, "%Y-%m-%d").date()
        
#         return start_date, end_date
    
#     except Exception as e:
#         logger.error(f"get_period_range error: {e}")
#         raise Exception(str(e))


# def fetch_all(query, params=None):
#     """Execute query and return rows with column names."""
#     try:
#         with connection.cursor() as cursor:
#             cursor.execute(query, params)
#             rows = cursor.fetchall()
#             columns = [col[0] for col in cursor.description]
#         return rows, columns
#     except Exception as e:
#         logger.error(f"fetch_all error: {e}")
#         raise Exception(f"fetch_all failed: {e}")


# def build_cumulative(rows, label, key_format=str):
#     """Build cumulative energy table with running total."""
#     try:
#         cumulative = 0
#         table = []
#         for r in rows:
#             key = key_format(r[0])
#             value = round(r[1], 2)
#             cumulative += value
#             table.append({
#                 "date": key,
#                 "energy_kwh": value,
#                 f"{label}_total_kwh": value,
#                 "cumulative_kwh": cumulative,
#             })
#         return table
#     except Exception as e:
#         logger.error(f"build_cumulative error: {e}")
#         raise Exception(str(e))


# def build_meter_difference_table(diff_rows, label, key_format=str):
#     """Build table from daily differences with cumulative totals."""
#     output = []
#     cumulative = 0
#     month_total = 0

#     for r in diff_rows:
#         date_val = r["date"]
#         energy = float(r["energy"] or 0)

#         cumulative += energy
#         month_total += energy

#         output.append({
#             "date": key_format(date_val),
#             "energy_kwh": energy,
#             "month_total_kwh": month_total,
#             "cumulative_kwh": cumulative,
#         })

#     return output


# def get_shiftwise(start_dt, end_dt, shift_clause="", shift_params=None, plant_id=1):
#     """
#     Return shiftwise energy table with consumption calculated from cumulative readings.
#     Dynamically calculates shift membership from timestamp.
#     """
#     try:
#         shift_params = shift_params or []

#         fixed_shift_clause = ""
#         sql_params = []

#         if shift_params:
#             placeholders = ",".join(["%s"] * len(shift_params))
#             fixed_shift_clause = f" AND id IN ({placeholders})"
#             sql_params.extend(shift_params)

#         start_date = start_dt.date()
#         end_date = end_dt.date()

#         sql_shift = f"""
#             WITH shifts AS (
#                 SELECT
#                     id,
#                     shift_name,
#                     start_time,
#                     end_time
#                 FROM shift_mst
#                 WHERE plant = {plant_id} {fixed_shift_clause}
#             ),
#             dates AS (
#                 SELECT generate_series(%s::date, %s::date, '1 day') AS shift_date
#             ),
#             shift_readings AS (
#                 SELECT
#                     s.id AS shift_id,
#                     d.shift_date,
#                     s.shift_name,
#                     s.start_time,
#                     s.end_time,
#                     ar.value,
#                     ROW_NUMBER() OVER (
#                         PARTITION BY s.id, d.shift_date
#                         ORDER BY ar.timestamp DESC
#                     ) AS rn
#                 FROM shifts s
#                 CROSS JOIN dates d
#                 LEFT JOIN asset_reading ar ON (
#                     ar.parameter_id = 1
#                     AND (
#                         (s.end_time > s.start_time
#                             AND ar.timestamp >= d.shift_date + s.start_time
#                             AND ar.timestamp <  d.shift_date + s.end_time)
#                         OR
#                         (s.end_time <= s.start_time
#                             AND ar.timestamp >= d.shift_date + s.start_time
#                             AND ar.timestamp <  (d.shift_date + s.end_time + INTERVAL '1 day'))
#                     )
#                 )
#             )
#             SELECT
#                 shift_id,
#                 shift_date,
#                 shift_name,
#                 start_time,
#                 end_time,
#                 COALESCE(value, 0) AS last_value
#             FROM shift_readings
#             WHERE rn = 1
#             ORDER BY shift_date, start_time, shift_id
#         """

#         params = sql_params + [start_date, end_date]
#         rows, colnames = fetch_all(sql_shift, params)

#         results = []
#         prev_last_val = None

#         for row in rows:
#             shift_id = row[0]
#             shift_date = row[1]
#             shift_name = row[2]
#             start_time = row[3]
#             end_time = row[4]
#             last_val = float(row[5] or 0.0)

#             # Calculate shift consumption as difference from previous reading
#             if prev_last_val is None or last_val == 0.0:
#                 energy_kwh = 0.0
#             else:
#                 energy_kwh = max(0.0, last_val - prev_last_val)

#             # Update previous value only if current value is valid
#             if last_val > 0.0:
#                 prev_last_val = last_val

#             results.append({
#                 "shift_id": shift_id,
#                 "date": (
#                     shift_date.strftime("%Y-%m-%d")
#                     if isinstance(shift_date, (datetime, date))
#                     else str(shift_date)
#                 ),
#                 "shift": shift_name,
#                 "start_time": str(start_time),
#                 "end_time": str(end_time),
#                 "energy_kwh": round(energy_kwh, 2),
#                 "cumulative_kwh": round(last_val, 2),
#             })

#         return results

#     except Exception as e:
#         logger.error(f"get_shiftwise error: {e}")
#         return []


# def get_today_consumption(shift_clause="", shift_params=None, plant_id=1):
#     """
#     Return today's consumption from 00:00 to current time.
#     Dynamically calculates shift membership.
#     """
#     try:
#         if shift_params is None:
#             shift_params = []

#         now_local = timezone.localtime(timezone.now(), INDIA_TZ)
#         today_local = now_local.date()
#         start_of_day_local = datetime.combine(today_local, time.min).replace(tzinfo=INDIA_TZ)

#         before_today = get_last_reading_before(start_of_day_local, shift_clause, shift_params, plant_id)
#         latest_today = get_latest_reading_between(start_of_day_local, now_local, shift_clause, shift_params, plant_id)

#         logger.info(f"Today consumption: before={before_today}, latest={latest_today}")
#         return round(max(0.0, latest_today - before_today), 2)

#     except Exception as e:
#         logger.error(f"get_today_consumption error: {e}")
#         return 0.0


# def get_shift_Total_summary(today, shift_clause="", shift_params=None, plant_id=1):
#     """
#     Return today's and month's shift totals.
#     Dynamically calculates shift from timestamp.
#     """
#     try:
#         shift_params = shift_params or []

#         # Get start and end of today
#         start_today = make_aware(datetime.combine(today, time.min))
#         end_today = make_aware(datetime.combine(today, time.max))

#         # Get start of month
#         start_month = today.replace(day=1)
#         start_month_dt = make_aware(datetime.combine(start_month, time.min))

#         # Calculate today's consumption by shift
#         shift_today_data = {}
#         shift_month_data = {}

#         with connection.cursor() as cursor:
#             # Get all shifts for the plant
#             cursor.execute(f"""
#                 SELECT id, shift_name, start_time, end_time
#                 FROM shift_mst
#                 WHERE plant = %s AND is_active = TRUE
#                 ORDER BY start_time
#             """, [plant_id])
#             shifts = cursor.fetchall()

#         for shift_id, shift_name, start_time, end_time in shifts:
#             # Skip if shift filter is applied and this shift is not in the filter
#             if shift_params and shift_id not in shift_params:
#                 continue

#             # Get today's consumption for this shift
#             shift_start_today = datetime.combine(today, start_time).replace(tzinfo=INDIA_TZ)
#             if end_time > start_time:
#                 shift_end_today = datetime.combine(today, end_time).replace(tzinfo=INDIA_TZ)
#             else:
#                 shift_end_today = datetime.combine(today + timedelta(days=1), end_time).replace(tzinfo=INDIA_TZ)

#             # Get readings for this shift today
#             with connection.cursor() as cursor:
#                 cursor.execute("""
#                     SELECT MIN(value), MAX(value)
#                     FROM asset_reading
#                     WHERE parameter_id = 1
#                     AND timestamp >= %s
#                     AND timestamp < %s
#                 """, [shift_start_today, min(shift_end_today, timezone.now())])
#                 row = cursor.fetchone()
                
#                 if row and row[0] is not None and row[1] is not None:
#                     shift_today_data[shift_name] = max(0.0, row[1] - row[0])
#                 else:
#                     shift_today_data[shift_name] = 0.0

#             # Get month's consumption for this shift
#             with connection.cursor() as cursor:
#                 cursor.execute("""
#                     SELECT 
#                         DATE(timestamp AT TIME ZONE 'Asia/Kolkata') AS date,
#                         MIN(value) AS min_val,
#                         MAX(value) AS max_val
#                     FROM asset_reading
#                     WHERE parameter_id = 1
#                     AND timestamp >= %s
#                     AND timestamp <= %s
#                     AND (
#                         (%s > %s AND (timestamp AT TIME ZONE 'Asia/Kolkata')::TIME >= %s 
#                          AND (timestamp AT TIME ZONE 'Asia/Kolkata')::TIME < %s)
#                         OR
#                         (%s <= %s AND ((timestamp AT TIME ZONE 'Asia/Kolkata')::TIME >= %s 
#                               OR (timestamp AT TIME ZONE 'Asia/Kolkata')::TIME < %s))
#                     )
#                     GROUP BY DATE(timestamp AT TIME ZONE 'Asia/Kolkata')
#                 """, [
#                     start_month_dt, end_today,
#                     end_time, start_time, start_time, end_time,
#                     end_time, start_time, start_time, end_time
#                 ])
#                 rows = cursor.fetchall()
                
#                 month_consumption = sum(max(0.0, row[2] - row[1]) for row in rows if row[1] and row[2])
#                 shift_month_data[shift_name] = month_consumption

#         # Calculate totals
#         shift_today_total = sum(shift_today_data.values())
#         shift_month_total = sum(shift_month_data.values())

#         # Format shiftwise data
#         shiftwise = {f"shift_{name.lower().replace(' ', '_')}": round(val, 2) 
#                      for name, val in shift_today_data.items()}

#         return round(shift_today_total, 2), round(shift_month_total, 2), shiftwise

#     except Exception as e:
#         logger.error(f"get_shift_Total_summary error: {e}")
#         return 0.0, 0.0, {}


# def get_last_shift_data(today, now_time, shift_clause="", shift_params=None, plant_id=1):
#     """
#     Fetch the latest kWh reading for each shift.
#     Dynamically calculates shift from timestamp.
#     """
#     try:
#         shift_params = shift_params or []

#         with connection.cursor() as cursor:
#             cursor.execute(f"""
#                 SELECT id, shift_name, start_time, end_time
#                 FROM shift_mst
#                 WHERE plant = %s {shift_clause}
#                 ORDER BY start_time
#             """, [plant_id] + shift_params)
#             shifts = cursor.fetchall()

#         india_tz = ZoneInfo("Asia/Kolkata")
#         now_dt = timezone.localtime().astimezone(india_tz)
#         today_date = now_dt.date()

#         shift_data = {}

#         for shift_id, shift_name, start_time, end_time in shifts:
#             start_dt = datetime.combine(today_date, start_time).replace(tzinfo=india_tz)
            
#             if end_time > start_time:
#                 end_dt = datetime.combine(today_date, end_time).replace(tzinfo=india_tz)
#             else:
#                 end_dt = datetime.combine(today_date + timedelta(days=1), end_time).replace(tzinfo=india_tz)

#             if now_dt < start_dt:
#                 shift_data[shift_name] = 0.0
#                 continue

#             query_end = min(end_dt, now_dt)

#             # Get start and end readings for this shift
#             with connection.cursor() as cursor:
#                 cursor.execute("""
#                     SELECT MIN(value), MAX(value)
#                     FROM asset_reading
#                     WHERE parameter_id = 1
#                     AND timestamp >= %s
#                     AND timestamp <= %s
#                 """, [start_dt, query_end])
#                 row = cursor.fetchone()

#             if row and row[0] is not None and row[1] is not None:
#                 shift_data[shift_name] = round(max(0.0, row[1] - row[0]), 2)
#             else:
#                 shift_data[shift_name] = 0.0

#         return shift_data

#     except Exception as e:
#         logger.error(f"get_last_shift_data error: {e}")
#         return {}












# working code snippets

# utility/dashboard/utils/energry_dashboard_utils.py


from django.db import connection
from datetime import date, datetime, timedelta, time
from django.utils import timezone
from django.utils.timezone import make_aware,localdate
from utility.response import *
import logging
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)
import zoneinfo
import pytz
from django.conf import settings
from zoneinfo import ZoneInfo
INDIA_TZ = ZoneInfo("Asia/Kolkata")


print(timezone.now(),'1--')          # UTC
print(timezone.localtime(),'2---')    # Asia/Kolkata
print("settings.TIME_ZONE:", settings.TIME_ZONE)


now_local = timezone.localtime()
print(now_local, "now_local")


# get last reading before a given datetime WITH optional shift filter
def get_last_reading_before(date: datetime, shift_clause: str = "", shift_params=None) -> float:
    print(shift_params,'shift_params--gg11')

    """
    Fetch the last value reading before the given date, optionally filtered by shift.
    """
    try:
        if shift_params is None:
            shift_params = []

        sql = f"""
            SELECT ar.value
            FROM asset_reading ar
            LEFT JOIN shift_mst sm ON sm.id = ar.shift_id
            WHERE ar.timestamp < %s
            AND ar.parameter_id IN (
                SELECT id FROM asset_parameter
                WHERE unit = 'kWh' AND is_active = TRUE
            )
            {shift_clause}
            ORDER BY ar.timestamp DESC, ar.id DESC
            LIMIT 1
        """
        params = [date] + shift_params
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            row = cursor.fetchone()
            print(row, 'row--get_last_reading_before')
        return row[0] if row else 0.0

    except Exception as e:
        raise Exception(str(e))


# get latest reading between two datetimes WITH optional shift filter
def get_latest_reading_between(start: datetime, end: datetime, shift_clause: str = "", shift_params=None) -> float:

    print(shift_params,'shift_params--gg22')
    """
    Fetch the latest value reading between start and end timestamps, optionally filtered by shift.
    """
    try:
        if shift_params is None:
            shift_params = []

        sql = f"""
            SELECT ar.value
            FROM asset_reading ar
            LEFT JOIN shift_mst sm ON sm.id = ar.shift_id
            WHERE ar.timestamp >= %s AND ar.timestamp <= %s
            AND ar.parameter_id IN (
                SELECT id FROM asset_parameter
                WHERE unit = 'kWh' AND is_active = TRUE
            )
            {shift_clause}
            ORDER BY ar.timestamp DESC, ar.id DESC
            LIMIT 1
        """
        params = [start, end] + shift_params
        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            row = cursor.fetchone()
            print(row,'row---pp')
        return row[0] if row else 0.0
    
    except Exception as e:
        raise Exception(str(e))



def get_monthly_consumption(prev_month_last_date: datetime, end_of_month: datetime,shift_clause: str = "",shift_params=None) -> float:

    """Calculate current month's energy consumption as:
       (current reading value - previous month's last reading value)
    """
    try:

        if shift_params is None:
            shift_params = []

        # --- Ensure both datetimes are timezone-aware in IST
        ist = pytz.timezone("Asia/Kolkata")
        if prev_month_last_date.tzinfo is None:
            prev_month_last_date = ist.localize(prev_month_last_date)
        if end_of_month.tzinfo is None:
            end_of_month = ist.localize(end_of_month)

        print("==== Monthly Consumption Debug ====")
        print("Prev month last date:", prev_month_last_date)
        print("End of month:", end_of_month)
        print("Shift clause:", shift_clause)
        print("Shift params:", shift_params)

        # --- SQL to get latest (current) reading
        sql_latest = f"""
            SELECT ar.value
            FROM asset_reading ar
            LEFT JOIN shift_mst sm ON sm.id = ar.shift_id
            WHERE ar.timestamp <= %s
            AND ar.parameter_id IN (
                SELECT id FROM asset_parameter
                WHERE unit = 'kWh' AND is_active = TRUE
            )
            {shift_clause}
            ORDER BY ar.timestamp DESC, ar.id DESC
            LIMIT 1
        """

        # --- SQL to get previous month's last reading
        sql_prev = f"""
            SELECT ar.value
            FROM asset_reading ar
            LEFT JOIN shift_mst sm ON sm.id = ar.shift_id
            WHERE ar.timestamp <= %s
            AND ar.parameter_id IN (
                SELECT id FROM asset_parameter
                WHERE unit = 'kWh' AND is_active = TRUE
            )
            {shift_clause}
            ORDER BY ar.timestamp DESC, ar.id DESC
            LIMIT 1
        """

        with connection.cursor() as cursor:
            # Get current reading (latest up to now)
            cursor.execute(sql_latest, [end_of_month] + shift_params)
            latest_row = cursor.fetchone()

            # Get last reading from previous month
            cursor.execute(sql_prev, [prev_month_last_date] + shift_params)
            prev_row = cursor.fetchone()

        latest_val = latest_row[0] if latest_row else 0.0
        prev_val = prev_row[0] if prev_row else 0.0

        consumption = round(latest_val - prev_val, 2)

        # consumption = round(max(0.0, latest_val - prev_val), 2)

        print(f"Previous Month Value: {prev_val}")
        print(f"Current Month Value: {latest_val}")
        print(f"Monthly {latest_val - prev_val}")
        print(f"Monthly Consumption (kWh): {consumption}")

        return consumption

    except Exception as e:
        print("Error in get_monthly_consumption:", e)
        return 0.0




def get_daily_consumption(start_date, end_date, shift_clause="", shift_params=None):
    """
    Return last reading per day between start_date and end_date (inclusive),
    filtered by shift_ids (which are already plant-wise via shift_mst).
    """
    print('shift_params-z', shift_params)

    try:
        shift_params = shift_params or []

        # Convert date → aware datetime range
        start_dt = make_aware(datetime.combine(start_date, time.min))
        end_dt   = make_aware(datetime.combine(end_date,   time.max))

        sql = """
            SELECT DISTINCT ON (DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata'))
                DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata') AS date,
                ar.value AS last_value
            FROM asset_reading ar
            WHERE ar.timestamp >= %s
              AND ar.timestamp <= %s
        """

        sql_params = [start_dt, end_dt]   # ALWAYS first

        # Shift filter
        if shift_params:
            placeholders = ",".join(["%s"] * len(shift_params))
            sql += f" AND ar.shift_id IN ({placeholders})"
            sql_params += shift_params
            print(sql_params, 'sql_params---')

        sql += """
              AND ar.parameter_id IN (
                  SELECT id FROM asset_parameter
                  WHERE unit = 'kWh' AND is_active = TRUE
              )
            ORDER BY DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata'),
                     ar.timestamp DESC;
        """

        with connection.cursor() as cursor:
            cursor.execute(sql, sql_params)
            rows = cursor.fetchall()
            print(rows, 'rows')

        return [{"date": row[0], "total": row[1] or 0.0} for row in rows]

    except Exception as e:
        raise Exception(f"get_daily_consumption failed: {e}")





def convert_to_daily_difference(rows):
    """
    Convert cumulative readings into daily consumption.
    Show the first day's meter value directly.
    """
    diff_rows = []
    prev_value = None

    for r in rows:
        current_value = r["total"]

        if prev_value is None:
            # First day's energy = meter value itself
            diff_rows.append({
                "date": r["date"],
                "energy": current_value
            })
        else:
            diff_rows.append({
                "date": r["date"],
                "energy": current_value - prev_value
            })

        prev_value = current_value

    return diff_rows



def get_daily_energy_table(start_date, shift_clause="", shift_params=None):
    """
    Return meter-style daily table where daily_total = today_last - yesterday_last.
    First day's value = meter last_value itself.
    Also returns running cumulative_total and month_total (for current month).
    """
    try:
        shift_params = shift_params or []

        # Build shift filter on asset_reading
        if shift_params:
            shift_filter = f"AND ar.shift_id IN ({','.join(['%s'] * len(shift_params))})"
        else:
            shift_filter = ""

        sql = f"""
            WITH daily_last AS (
                -- last meter value per day (DISTINCT ON choosing latest timestamp of day)
                SELECT DISTINCT ON (DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata'))
                    DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata') AS date,
                    ar.value AS last_value
                FROM asset_reading ar
                WHERE ar.timestamp >= %s
                  AND ar.parameter_id IN (
                      SELECT id FROM asset_parameter
                      WHERE unit = 'kWh' AND is_active = TRUE
                  )
                  {shift_filter}
                ORDER BY DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata'),
                         ar.timestamp DESC
            ),

            diff AS (
                -- compute per-day difference using LAG (no nesting here)
                SELECT
                    date,
                    last_value,
                    COALESCE(
                        last_value - LAG(last_value) OVER (ORDER BY date),
                        last_value
                    ) AS daily_energy
                FROM daily_last
            ),

            cumulative AS (
                -- now compute running sums over daily_energy (separate window)
                SELECT
                    date,
                    daily_energy,
                    SUM(daily_energy) OVER (ORDER BY date) AS cumulative_total,
                    SUM(
                        CASE
                            WHEN EXTRACT(MONTH FROM date) = EXTRACT(MONTH FROM CURRENT_DATE)
                            THEN daily_energy ELSE 0
                        END
                    ) OVER (ORDER BY date) AS month_total
                FROM diff
            )

            SELECT
                date,
                COALESCE(daily_energy, 0) AS daily_total,
                COALESCE(month_total, 0) AS month_total,
                COALESCE(cumulative_total, 0) AS cumulative_total
            FROM cumulative
            ORDER BY date;
        """

        # params: start_date then shift ids
        params = [start_date] + shift_params

        with connection.cursor() as cursor:
            cursor.execute(sql, params)
            rows = cursor.fetchall()
            colnames = [desc[0] for desc in cursor.description]

        # return list of dicts with keys: date, daily_total, month_total, cumulative_total
        return [dict(zip(colnames, row)) for row in rows]

    except Exception as e:
        raise Exception(f"get_daily_energy_table failed: {e}")




# get period range
def get_period_range(period_type, start_date=None, end_date=None):
    """Return start_date and end_date for a given period type."""
    
    try:
        today = timezone.localdate()
        if not start_date or not end_date:
            if period_type == "day":
                start_date = end_date = today
            elif period_type == "week":
                start_date = today - timedelta(days=today.weekday())
                end_date = start_date + timedelta(days=6)
            elif period_type == "month":
                start_date = today.replace(day=1)
                next_month = (today.replace(day=28) + timedelta(days=4)).replace(day=1)
                end_date = next_month - timedelta(days=1)
            elif period_type == "year":
                start_date = date(today.year, 1, 1)
                end_date = date(today.year, 12, 31)
        if isinstance(start_date, str):
            start_date = datetime.strptime(start_date, "%Y-%m-%d").date()
        if isinstance(end_date, str):
            end_date = datetime.strptime(end_date, "%Y-%m-%d").date()
        return start_date, end_date
    
    except Exception as e:
        return Exception('false',str(e))


def fetch_all(query, params=None):
    try:
        with connection.cursor() as cursor:
            cursor.execute(query, params)
            rows = cursor.fetchall()
            columns = [col[0] for col in cursor.description]
            print(rows, columns,'rows, columns')
            return rows, columns
    except Exception as e:
        print("❌ fetch_all error:", e)
        raise Exception(f"fetch_all failed: {e}")


# build cumulative table
def build_cumulative(rows, label, key_format=str):
    """Build cumulative energy table with running total."""
    
    try:
        cumulative = 0
        table = []
        for r in rows:
            key = key_format(r[0])
            value = round(r[1], 2)
            cumulative += value
            table.append({
                "date": key,
                "energy_kwh": value,
                f"{label}_total_kwh": value,
                "cumulative_kwh": cumulative,
            })

        print(table,'table--')

        return table
    
    except Exception as e:
        raise Exception(str(e))





def build_meter_difference_table(diff_rows, label, key_format=str):
    """
    diff_rows already contain the real daily consumption.
    Just build cumulative table.
    """
    output = []
    cumulative = 0
    month_total = 0

    print(diff_rows,'diff_rows----')

    for r in diff_rows:
        date = r["date"]
        energy = float(r["energy"] or 0)

        cumulative += energy
        month_total += energy

        output.append({
            "date": key_format(date),
            "energy_kwh": energy,          # already correct daily value
            "month_total_kwh": month_total,
            "cumulative_kwh": cumulative,
        })

    return output


# get shiftwise energy for a date range ---- > cheking

# def get_shiftwise(start_dt, end_dt, shift_clause="", shift_params=None):
#     print('11ss----shift_clause', shift_clause)
#     print(shift_params, 'shift_params----ff')

#     """Return shiftwise energy table for given date range (last reading per shift/date)."""

#     try:
#         shift_params = shift_params or []

#         # Build shift filter for shift_mst.id using the passed shift_ids
#         fixed_shift_clause = ""
#         sql_params = []

#         if shift_params:
#             placeholders = ",".join(["%s"] * len(shift_params))
#             fixed_shift_clause = f" AND id IN ({placeholders})"
#             sql_params.extend(shift_params)

#         # Use only date part for generate_series
#         start_date = start_dt.date()
#         end_date = end_dt.date()

#         sql_shift = f"""
#             WITH shifts AS (
#                 SELECT
#                     id,
#                     shift_name,
#                     start_time,
#                     end_time
#                 FROM shift_mst
#                 WHERE 1=1 {fixed_shift_clause}
#             ),
#             dates AS (
#                 SELECT generate_series(%s::date, %s::date, '1 day') AS shift_date
#             ),
#             shift_readings AS (
#                 SELECT
#                     s.id AS shift_id,
#                     d.shift_date,
#                     s.shift_name,
#                     s.start_time,
#                     s.end_time,
#                     ar.value,
#                     ROW_NUMBER() OVER (
#                         PARTITION BY s.id, d.shift_date
#                         ORDER BY ar.timestamp DESC
#                     ) AS rn
#                 FROM shifts s
#                 CROSS JOIN dates d
#                 LEFT JOIN asset_reading ar
#                     ON ar.shift_id = s.id                -- 👈 IMPORTANT: tie reading to that shift
#                     AND (
#                         -- Day shift (start < end)
#                         (s.end_time > s.start_time
#                             AND ar.timestamp >= d.shift_date + s.start_time
#                             AND ar.timestamp <  d.shift_date + s.end_time)
#                         OR
#                         -- Overnight shift (start >= end)
#                         (s.end_time <= s.start_time
#                             AND ar.timestamp >= d.shift_date + s.start_time
#                             AND ar.timestamp <  (d.shift_date + s.end_time + INTERVAL '1 day'))
#                     )
#                     AND ar.parameter_id IN (
#                         SELECT id FROM asset_parameter
#                         WHERE unit = 'kWh' AND is_active = TRUE
#                     )
#             )
#             SELECT
#                 shift_id,
#                 shift_date,
#                 shift_name,
#                 start_time,
#                 end_time,
#                 COALESCE(value, 0) AS last_value
#             FROM shift_readings
#             WHERE rn = 1
#             ORDER BY shift_date, start_time, shift_id;
#         """

#         # params order: shift_ids (for shifts CTE), start_date, end_date
#         params = sql_params + [start_date, end_date]
#         print("get_shiftwise SQL params:", params)

#         rows, colnames = fetch_all(sql_shift, params)
#         print(rows,'rows----shiftwise')

#         results = []
#         prev_last_val = None

#         for row in rows:
#             shift_id   = row[0]
#             shift_date = row[1]
#             shift_name = row[2]
#             start_time = row[3]
#             end_time   = row[4]
#             last_val   = float(row[5] or 0.0)

#             # energy_kwh = last meter reading of this shift
#             energy_kwh = last_val

#             # cumulative_kwh = difference vs previous last reading (your logic)
#             if prev_last_val is None:
#                 cumulative_kwh = last_val
#             else:
#                 cumulative_kwh = max(0.0, last_val - prev_last_val)

#             prev_last_val = last_val

#             print(prev_last_val,'prev_last_val')

#             results.append({
#                 "shift_id": shift_id,
#                 "date": (
#                     shift_date.strftime("%Y-%m-%d")
#                     if isinstance(shift_date, (datetime, date))
#                     else str(shift_date)
#                 ),
#                 "shift": shift_name,
#                 "start_time": str(start_time),
#                 "end_time": str(end_time),
#                 "energy_kwh": round(energy_kwh, 2),
#                 "cumulative_kwh": round(cumulative_kwh, 2),
#             })

#         return results

#     except Exception as e:
#         raise Exception(str(e))


#-----------------correctly fetched data----------------
def get_shiftwise(start_dt, end_dt, shift_clause="", shift_params=None):
    """
    Return shiftwise energy table for given datetime range.
    Uses LAST kWh reading within each shift window.
    """

    try:
        shift_params = shift_params or []

        # ---- shift filter
        fixed_shift_clause = ""
        sql_params = []

        if shift_params:
            placeholders = ",".join(["%s"] * len(shift_params))
            fixed_shift_clause = f" AND id IN ({placeholders})"
            sql_params.extend(shift_params)

        # ---- dates only
        start_date = start_dt.date()
        end_date = end_dt.date()

        sql_shift = f"""
            WITH shifts AS (
                SELECT id, shift_name, start_time, end_time
                FROM shift_mst
                WHERE 1=1 {fixed_shift_clause}
            ),
            dates AS (
                SELECT generate_series(%s::date, %s::date, '1 day') AS shift_date
            ),
            shift_readings AS (
                SELECT
                    s.id AS shift_id,
                    d.shift_date,
                    s.shift_name,
                    s.start_time,
                    s.end_time,
                    ar.value,
                    ROW_NUMBER() OVER (
                        PARTITION BY s.id, d.shift_date
                        ORDER BY ar.timestamp DESC
                    ) AS rn
                FROM shifts s
                CROSS JOIN dates d
                LEFT JOIN asset_reading ar
                  ON ar.shift_id = s.id
                 AND (
                    -- Day shift
                    (s.end_time > s.start_time
                     AND (ar.timestamp AT TIME ZONE 'Asia/Kolkata')
                         >= (d.shift_date + s.start_time)
                     AND (ar.timestamp AT TIME ZONE 'Asia/Kolkata')
                         <  (d.shift_date + s.end_time)
                    )
                    OR
                    -- Night shift
                    (s.end_time <= s.start_time
                     AND (ar.timestamp AT TIME ZONE 'Asia/Kolkata')
                         >= (d.shift_date + s.start_time)
                     AND (ar.timestamp AT TIME ZONE 'Asia/Kolkata')
                         <  (d.shift_date + s.end_time + INTERVAL '1 day')
                    )
                 )
                 AND ar.parameter_id IN (
                    SELECT id FROM asset_parameter
                    WHERE unit = 'kWh' AND is_active = TRUE
                 )
            )
            SELECT
                shift_id,
                shift_date,
                shift_name,
                start_time,
                end_time,
                COALESCE(value, 0) AS last_value
            FROM shift_readings
            WHERE rn = 1
            ORDER BY shift_date, start_time, shift_id;
        """

        params = sql_params + [start_date, end_date]
        rows, _ = fetch_all(sql_shift, params)

        results = []
        prev_last_val = None

        for row in rows:
            shift_id, shift_date, shift_name, start_time, end_time, last_val = row
            last_val = float(last_val or 0.0)

            if prev_last_val is None:
                cumulative_kwh = last_val
            else:
                cumulative_kwh = max(0.0, last_val - prev_last_val)

            prev_last_val = last_val

            results.append({
                "shift_id": shift_id,
                "date": shift_date.strftime("%Y-%m-%d"),
                "shift": shift_name,
                "start_time": str(start_time),
                "end_time": str(end_time),
                "energy_kwh": round(last_val, 2),
                "cumulative_kwh": round(cumulative_kwh, 2),
            })

        return results

    except Exception as e:
        raise Exception(f"get_shiftwise error: {str(e)}")



# get today's consumption
def get_today_consumption(shift_clause: str = "", shift_params=None):

    print(shift_params,'shift_params--cc')
    """
    Return today's consumption from today 00:00 up to *current time*.
    If shift_clause / shift_params are given, it is shift-wise.
    If not, it is overall (all shifts).
    """
    try:
        if shift_params is None:
            shift_params = []


        now_local = timezone.localtime(timezone.now(), INDIA_TZ)
        today_local = now_local.date()
        start_of_day_local = datetime.combine(today_local, time.min).replace(tzinfo=INDIA_TZ)    

        print(start_of_day_local, 'start_of_day_local')
        print(now_local, 'now_local (end_of_range, exact current time)')
        
        # start_of_day = make_aware(datetime.combine(today, time.min))
        # now_dt = timezone.localtime()
        # now_dt = timezone.now()  # current time (aware)


        # print(start_of_day, 'start_of_day')
        # print(now_dt, 'now_dt (end_of_range)')

        before_today = get_last_reading_before(start_of_day_local, shift_clause, shift_params)
        latest_today = get_latest_reading_between(start_of_day_local, now_local, shift_clause, shift_params)


        # last value before today 00:00 (yesterday's last)
        # before_today = get_last_reading_before(start_of_day, shift_clause, shift_params)

        # # latest value between today 00:00 and now
        # latest_today = get_latest_reading_between(start_of_day, now_dt, shift_clause, shift_params)

        print(before_today, 'before_today', latest_today, 'latest_today')
        print(latest_today - before_today,'latest_today - before_today')

        return round(latest_today - before_today, 2)

        # return max(0, latest_today - before_today)
    
    except Exception as e:
        raise Exception(str(e))






def get_shift_Total_summary(today, shift_clause="", shift_params=None):
    print(shift_params,'shift_params---jj')
    """Return today’s and month’s shift totals + shiftwise dict (handles overnight shifts)."""
    try:
        # --- 1️⃣ Today's shift-wise total (handles cross-midnight) ---
        rows, _ = fetch_all(f"""
            SELECT 
                sm.shift_name,
                COALESCE(SUM(ar.value), 0) AS total
            FROM shift_mst sm
            LEFT JOIN asset_reading ar
                ON (
                    (
                        sm.end_time > sm.start_time
                        AND ar.timestamp >= (DATE(%s) + sm.start_time)
                        AND ar.timestamp <  (DATE(%s) + sm.end_time)
                    )
                    OR
                    (
                        sm.end_time < sm.start_time
                        AND ar.timestamp >= (DATE(%s) + sm.start_time)
                        AND ar.timestamp <  (DATE(%s) + INTERVAL '1 day' + sm.end_time)
                    )
                )
            WHERE 
                (
                    -- include both the date and the next day for night shifts
                    DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata') IN (%s, %s)
                    OR (
                        sm.end_time < sm.start_time
                        AND DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata') = %s + INTERVAL '1 day'
                    )
                )
                AND ar.parameter_id IN (
                    SELECT id FROM asset_parameter
                    WHERE unit = 'kWh' AND is_active = TRUE
                )
                {shift_clause}
            GROUP BY sm.shift_name
            ORDER BY sm.shift_name
        """, [today, today, today, today, today, today, today] + (shift_params or []))

        shift_today_total = sum(r[1] for r in rows)

        # --- 2️⃣ Monthly totals (first of month → today, handle overnight) ---
        start_month = today.replace(day=1)
        rows_month, _ = fetch_all(f"""
            SELECT 
                sm.shift_name,
                COALESCE(SUM(ar.value), 0) AS total
            FROM shift_mst sm
            LEFT JOIN asset_reading ar
                ON (
                    (
                        sm.end_time > sm.start_time
                        AND ar.timestamp >= (DATE(%s) + sm.start_time)
                        AND ar.timestamp <  (DATE(%s) + sm.end_time)
                    )
                    OR
                    (
                        sm.end_time < sm.start_time
                        AND ar.timestamp >= (DATE(%s) + sm.start_time)
                        AND ar.timestamp <  (DATE(%s) + INTERVAL '1 day' + sm.end_time)
                    )
                )
            WHERE 
                DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata') 
                    BETWEEN %s AND (%s + INTERVAL '1 day')
                AND ar.parameter_id IN (
                    SELECT id FROM asset_parameter
                    WHERE unit = 'kWh' AND is_active = TRUE
                )
                {shift_clause}
            GROUP BY sm.shift_name
            ORDER BY sm.shift_name
        """, [start_month, start_month, start_month, start_month, start_month, today] + (shift_params or []))

        shift_month_total = sum(r[1] for r in rows_month)

        # --- 3️⃣ Get all shifts for output dictionary ---
        safe_shift_clause = shift_clause.replace("sm.", "shift_mst.")
        all_shifts_rows, _ = fetch_all(
            f"SELECT shift_name FROM shift_mst WHERE 1=1 {safe_shift_clause}",
            shift_params or [],
        )
        all_shifts = [r[0] for r in all_shifts_rows]

        # --- 4️⃣ Prepare output dict ---
        shiftwise = {f"shift_{s.lower().replace(' ', '_')}": 0 for s in all_shifts}
        for shift_name, total in rows:
            key = f"shift_{shift_name.lower().replace(' ', '_')}"
            shiftwise[key] = round(total or 0, 2)

        return round(shift_today_total, 2), round(shift_month_total, 2), shiftwise

    except Exception as e:
        raise Exception(f"get_shift_summary failed: {e}")



def get_last_shift_data(today, now_time, shift_clause="", shift_params=None):

    print(shift_params,'shift_params---gg')
    """
    Fetch the latest kWh reading recorded for each shift window.
    - For ongoing shifts → include readings up to now_time.
    - For shifts that haven't started yet → "".
    - Handles overnight (cross-midnight) shifts correctly.
    """
    try:
        shift_params = shift_params or []

        # 1️⃣ Fetch all relevant shifts
        with connection.cursor() as cursor:
            cursor.execute(f"""
                SELECT id, shift_name, start_time, end_time
                FROM shift_mst sm
                WHERE 1=1 {shift_clause}
                ORDER BY sm.start_time
            """, shift_params)
            shifts = cursor.fetchall()  # [(id, name, start_time, end_time), ...]

            print(shifts,'shifts---44')
        india_tz = zoneinfo.ZoneInfo("Asia/Kolkata")
        now_dt = timezone.localtime().astimezone(india_tz)
        today_date = now_dt.date()

        shift_data = {}

        # 2️⃣ Loop over each shift
        for shift_id, shift_name, start_time, end_time in shifts:

            india_tz = zoneinfo.ZoneInfo("Asia/Kolkata")  # ensure all datetimes in IST

            # Start datetime of shift in IST
            start_dt = datetime.combine(today_date, start_time).replace(tzinfo=india_tz)
            
            print(start_dt,'start_dt----')
            # Handle overnight shifts
            if end_time > start_time:
                end_dt = datetime.combine(today_date, end_time).replace(tzinfo=india_tz)
            else:
                end_dt = datetime.combine(today_date + timedelta(days=1), end_time).replace(tzinfo=india_tz)

            # Shift hasn’t started yet (optional, keeps empty string for not-started shifts)
            if now_dt < start_dt:
                shift_data[shift_name] = 0
                continue


            # Limit query to current time for ongoing shifts
            query_end = min(end_dt, now_dt)

            print(query_end,'query_end---')
            # 3️⃣ Fetch latest kWh reading within shift window
            sql_last = """
                SELECT ar.value
                FROM asset_reading ar
                JOIN asset_parameter ap ON ar.parameter_id = ap.id
                WHERE ap.unit = 'kWh'
                  AND ap.is_active = TRUE
                  AND ar.shift_id = %s
                  AND ar.timestamp >= %s
                  AND ar.timestamp <= %s
                ORDER BY ar.timestamp DESC
                LIMIT 1
            """


            with connection.cursor() as cursor:
                cursor.execute(sql_last, [shift_id,start_dt, query_end])
                print(cursor,'cursor')
                row = cursor.fetchone()
                print(row,'row')

                print(f"Shift: {shift_name}, start: {start_dt}, end: {end_dt}, now: {now_dt}")
                print(f"Querying DB between {start_dt} and {query_end}")

            shift_data[shift_name] = float(row[0]) if row else 0

        return shift_data

    except Exception as e:
        raise Exception(f"get_last_shift_data failed: {e}")





# def get_daily_consumption(start_date, shift_clause="", shift_params=None):

#     print('shift_params-z',shift_params)
#     """
#     Fetch daily totals up to *end of today* (no future/tomorrow data).
#     """
#     try:
#         today = localdate()  
#         end_of_today = make_aware(datetime.combine(today, time.max))  

#         # --- Build shift filter ---
#         if shift_params:
#             shift_clause = f"AND sm.id IN ({','.join(['%s'] * len(shift_params))})"
#         else:
#             shift_clause = ""

#         sql = f"""
#             SELECT DISTINCT ON (DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata'))
#                 DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata') AS date,
#                 ar.value AS last_value
#             FROM asset_reading ar
#             WHERE ar.timestamp >= %s
#             AND ar.timestamp <= %s
#             AND ar.parameter_id IN (
#                 SELECT id FROM asset_parameter
#                 WHERE unit = 'kWh' AND is_active = TRUE
#             )
#             ORDER BY DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata'), ar.timestamp DESC, ar.id DESC;
#         """


#         params = []
#         if shift_params:
#             params.extend(shift_params)
#         params.extend([start_date, end_of_today])

#         with connection.cursor() as cursor:
#             cursor.execute(sql, [start_date, end_of_today])
#             rows = cursor.fetchall()

#         return [{"date": row[0], "total": row[1] or 0.0} for row in rows]


#     except Exception as e:
#         raise Exception(f"get_daily_consumption failed: {e}")



# # get today's consumption
# def get_today_consumption(today,shift_clause, shift_params):
#     """Return today's consumption (00:00–23:59)."""
    
#     try:
#         start_of_day = make_aware(datetime.combine(today, time.min))
#         print(start_of_day,'start_of_day')
#         end_of_day = make_aware(datetime.combine(today, time.max))
#         print(end_of_day,'end_of_day')
#         before_today = get_last_reading_before(start_of_day,shift_clause,shift_params)
#         latest_today = get_latest_reading_between(start_of_day, end_of_day,shift_clause,shift_params)
#         print(before_today,'before_today',latest_today,'latest_today')
#         return max(0, latest_today - before_today)
    
#     except Exception as e:
#         raise Exception(str(e))




# # get last reading before a given datetime
# def get_last_reading_before(date: datetime) -> float:
#     """
#     Fetch the last value reading before the given date.
#     """
#     try:
#         sql = f"""
#             SELECT value
#             FROM asset_reading
#             WHERE timestamp < %s
#             AND parameter_id IN (
#                 SELECT id FROM asset_parameter
#                 WHERE unit = 'kWh' AND is_active = TRUE
#             )
#             ORDER BY timestamp DESC, id DESC
#             LIMIT 1
#         """
#         print(sql,'sql--1')
#         with connection.cursor() as cursor:
#             cursor.execute(sql, [date])
#             print(cursor,'cursor---a')
#             row = cursor.fetchone()
#             print(row,'row--a')
#         return row[0] if row else 0.0

#     except Exception as e:
#         raise Exception(str(e))


# # get latest reading between two datetimes
# def get_latest_reading_between(start: datetime, end: datetime) -> float:
#     """
#     Fetch the latest value reading between start and end timestamps.
#     """
#     try:
#         sql = f"""
#             SELECT value
#             FROM asset_reading
#             WHERE timestamp >= %s AND timestamp <= %s
#             AND parameter_id IN (
#                 SELECT id FROM asset_parameter
#                 WHERE unit = 'kWh' AND is_active = TRUE
#             )
#             ORDER BY timestamp DESC, id DESC
#             LIMIT 1
#         """
#         with connection.cursor() as cursor:
#             cursor.execute(sql, [start, end])
#             row = cursor.fetchone()
#         return row[0] if row else 0.0
    
#     except Exception as e:
#         raise Exception(str(e))





# # Functions to fetch energy readings and calculate consumption
# def get_today_consumption(start: datetime, end: datetime) -> float:
#     """
#     Calculate today's consumption by summing all positive increments.
#     """
#     try:
#         sql = f"""
#             SELECT value
#             FROM asset_reading
#             WHERE timestamp >= %s AND timestamp <= %s
#             AND parameter_id IN (
#                 SELECT id FROM asset_parameter
#                 WHERE unit = 'kWh' AND is_active = TRUE
#             )

#             ORDER BY timestamp ASC
#         """
#         with connection.cursor() as cursor:
#             cursor.execute(sql, [start, end])
#             rows = [r[0] for r in cursor.fetchall()]

#         if not rows:
#             return 0.0

#         total = 0.0
#         prev = rows[0]
#         for val in rows[1:]:
#             delta = val - prev
#             if delta > 0:
#                 total += delta
#             prev = val

#         return total
    
#     except Exception as e:
#         return ApiResponse.exception_error('false',str(e))



# get shiftwise energy for a date range

# def get_shiftwise(start_dt, end_dt, shift_clause="", shift_params=None):
#     """Return shiftwise energy table for given date range."""
    
#     try:
#         sql_shift = f"""
#             WITH shift_energy AS (
#                 SELECT
#                     sm.id,
#                     DATE(sm.created_at) AS shift_date,
#                     sm.shift_name,
#                     sm.start_time,
#                     sm.end_time,
#                     COALESCE(SUM(ar.value), 0) AS energy
#                 FROM shift_mst sm
#                 LEFT JOIN asset_reading ar
#                     ON ar.timestamp >= (DATE(sm.created_at) + sm.start_time)
#                 AND ar.timestamp <  (DATE(sm.created_at) + sm.end_time)
#                 WHERE sm.created_at BETWEEN %s AND %s {shift_clause}
#                 AND parameter_id IN (
#                 SELECT id FROM asset_parameter
#                 WHERE unit = 'kWh' AND is_active = TRUE
#             )
#                 GROUP BY sm.id, DATE(sm.created_at), sm.shift_name, sm.start_time, sm.end_time
#             )
#             SELECT
#                 id,
#                 shift_date AS date,
#                 shift_name,
#                 start_time,
#                 end_time,
#                 energy,
#                 SUM(energy) OVER (ORDER BY shift_date, start_time, id) AS cumulative
#             FROM shift_energy
#             ORDER BY shift_date, start_time, id;
#         """
#         rows, colnames = fetch_all(sql_shift, [start_dt, end_dt] + (shift_params or []))
#         return [
#             {
#                 "shift_id": row[0],
#                 "date": row[1].isoformat(),
#                 "shift": row[2],
#                 "start_time": str(row[3]),
#                 "end_time": str(row[4]),
#                 "energy_kwh": round(row[5], 2),
#                 "cumulative_kwh": round(row[6], 2),
#             }
#             for row in rows
#         ]
        
#     except Exception as e:
#         return ApiResponse.exception_error('false',str(e))





# get shiftwise energy table

def get_shiftwise_energy_table(shift_clause="", shift_params=None):

    """
    Fetch shiftwise energy from asset_reading using shift_mst shift timings.
    Uses created_at::date + start_time/end_time to build timestamp ranges.
    """
    try:
        sql = f"""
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
                AND parameter_id IN (
                SELECT id FROM asset_parameter
                WHERE unit = 'kWh' AND is_active = TRUE
            )
                WHERE 1=1 {shift_clause}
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

        print(shift_params,'shift_params----ghkjkjk')

        with connection.cursor() as cursor:
            cursor.execute(sql, shift_params or [])
            rows = cursor.fetchall()
            print(rows,'rows---sdd')
            colnames = [desc[0] for desc in cursor.description]

        result = [dict(zip(colnames, row)) for row in rows]
        return result
    
    except Exception as e:
        raise Exception(f"get_daily_consumption failed: {e}")

        # return ApiResponse.exception_error('false',str(e))



def get_shift_summary(today, shift_clause="", shift_params=None):
    """
    Return today's and month's shift totals for finished or current shifts.
    Handles cross-midnight shifts correctly using shift_id linkage.
    """
    try:
        now = timezone.localtime()
        now_time = now.time()

        # 1️⃣ Fetch all active shifts
        all_shifts, _ = fetch_all(
            f"""
            SELECT id, shift_name, start_time, end_time
            FROM shift_mst
            WHERE is_active = TRUE {shift_clause}
            ORDER BY start_time
            """,
            shift_params or [],
        )

        if not all_shifts:
            return 0.0, 0.0, {}

        # 2️⃣ Determine which shifts are active/finished
        active_shift_ids = []
        for sid, sname, start_t, end_t in all_shifts:
            if start_t < end_t:  # Normal shift (e.g., 06:00–14:00)
                if now_time >= end_t:
                    active_shift_ids.append(sid)  # finished
                elif start_t <= now_time < end_t:
                    active_shift_ids.append(sid)  # running
            else:  # Cross-midnight shift (e.g., 22:30–06:00)
                if now_time >= start_t or now_time < end_t:
                    active_shift_ids.append(sid)

        if not active_shift_ids:
            return 0.0, 0.0, {}

        placeholders = ",".join(["%s"] * len(active_shift_ids))
        active_clause = f"AND sm.id IN ({placeholders})"
        params = (shift_params or []) + active_shift_ids

        # 3️⃣ Today's totals (match using shift_id)
        rows, _ = fetch_all(f"""
            SELECT 
                sm.shift_name,
                sm.start_time,
                sm.end_time,
                COALESCE(SUM(ar.value), 0) AS total
            FROM shift_mst sm
            LEFT JOIN asset_reading ar 
                ON ar.shift_id = sm.id
            WHERE sm.is_active = TRUE {active_clause}
              AND (
                    (
                        sm.end_time > sm.start_time
                        AND ar.timestamp >= (DATE(%s) + sm.start_time)
                        AND ar.timestamp <  (DATE(%s) + sm.end_time)
                    )
                    OR
                    (
                        sm.end_time < sm.start_time
                        AND (
                            (ar.timestamp >= (DATE(%s) + sm.start_time)
                             AND ar.timestamp <  (DATE(%s) + INTERVAL '1 day'))
                            OR
                            (ar.timestamp >= (DATE(%s) + INTERVAL '1 day')
                             AND ar.timestamp <  (DATE(%s) + INTERVAL '1 day' + sm.end_time))
                        )
                    )
                )
            GROUP BY sm.shift_name, sm.start_time, sm.end_time
            ORDER BY sm.start_time
        """, [today, today, today, today, today, today] + params)

        shift_today_total = sum(r[3] for r in rows)

        # 4️⃣ Monthly totals (based on asset_reading.timestamp)
        start_month = today.replace(day=1)
        rows_month, _ = fetch_all(f"""
            SELECT 
                sm.shift_name,
                sm.start_time,
                sm.end_time,
                COALESCE(SUM(ar.value), 0) AS total
            FROM shift_mst sm
            LEFT JOIN asset_reading ar 
                ON ar.shift_id = sm.id
            WHERE sm.is_active = TRUE {active_clause}
              AND DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata')
                    BETWEEN %s AND %s
            GROUP BY sm.shift_name, sm.start_time, sm.end_time
            ORDER BY sm.start_time
        """, [start_month, today] + params)

        shift_month_total = sum(r[3] for r in rows_month)

        # 5️⃣ Format output
        shiftwise = {
            f"shift_{r[0].lower().replace(' ', '_')}": round(r[3] or 0, 2)
            for r in rows
        }

        return round(shift_today_total, 2), round(shift_month_total, 2), shiftwise

    except Exception as e:
        raise Exception(f"get_shift_summary failed: {e}")





# # get total consumption for the current month
# def get_monthly_consumption(start_of_month: datetime) -> float:
#     """
#     Fetch total consumption (sum of values) for the current month.
#     Uses raw SQL on asset_reading table.
#     """
#     try:
#         sql = f"""
#             SELECT COALESCE(SUM(value), 0)
#             FROM asset_reading
#             WHERE timestamp >= %s
#             AND parameter_id IN (
#                 SELECT id FROM asset_parameter
#                 WHERE unit = 'kWh' AND is_active = TRUE
#             )
#         """
#         with connection.cursor() as cursor:
#             cursor.execute(sql, [start_of_month])
#             row = cursor.fetchone()
#         return row[0] if row else 0.0
    
#     except Exception as e:
#         print("Error in get_monthly_consumption:", e)
#         return 0.0


# def get_daily_consumption(start_date, shift_clause="", shift_params=None):
    
#     print(start_date,'start_date----1')
#     print(shift_clause, 'shift_clause-------1')
#     print(shift_params, 'shift_params-----1')

#     try:
#         # Build proper shift filter
#         if shift_params:
#             shift_clause = f"AND sm.id IN ({','.join(['%s'] * len(shift_params))})"
#         else:
#             shift_clause = ""

#         sql = f"""
#             SELECT 
#                 DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata') AS date,
#                 SUM(ar.value) AS total
#             FROM asset_reading ar
#             JOIN shift_mst sm
#                 ON TRUE
#                 AND (
#                     (
#                         sm.end_time > sm.start_time
#                         AND ar.timestamp >= (DATE(ar.timestamp) + sm.start_time)
#                         AND ar.timestamp <  (DATE(ar.timestamp) + sm.end_time)
#                     )
#                     OR
#                     (
#                         sm.end_time < sm.start_time
#                         AND ar.timestamp >= (DATE(ar.timestamp) + sm.start_time)
#                         AND ar.timestamp <  (DATE(ar.timestamp) + INTERVAL '1 day' + sm.end_time)
#                     )
#                 )
#                 {shift_clause}
#             WHERE ar.timestamp >= %s
#             AND ar.parameter_id IN (
#                 SELECT id FROM asset_parameter
#                 WHERE unit = 'kWh' AND is_active = TRUE
#             )
#             GROUP BY DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata')
#             ORDER BY DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata')
#         """

#         with connection.cursor() as cursor:
#             cursor.execute(sql, shift_params + [start_date] if shift_params else [start_date])
#             rows = cursor.fetchall()

#         return [{"date": row[0], "total": row[1]} for row in rows]

#     except Exception as e:
#         raise Exception(f"get_daily_consumption failed: {e}")




# get daily energy table with totals
def get_daily_energy_table(start_date,shift_clause="", shift_params=None):
    """
    Fetch daily energy readings with:
    - daily total
    - cumulative total
    - month total for current month
    """
    try:
        sql = f"""
            WITH daily AS (
                SELECT 
                    DATE(timestamp) AS date,
                    SUM(value) AS daily_total 
                FROM asset_reading ar
                LEFT JOIN shift_mst sm ON TRUE
                WHERE timestamp >= %s
                AND parameter_id IN (
                SELECT id FROM asset_parameter
                WHERE unit = 'kWh' AND is_active = TRUE
            )
                {shift_clause}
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
            cursor.execute(sql, [start_date] + (shift_params or []))
            rows = cursor.fetchall()
            colnames = [desc[0] for desc in cursor.description]

        # Convert rows to list of dicts
        result = [dict(zip(colnames, row)) for row in rows]
        return result
    
    except Exception as e:
        raise Exception(f"get_daily_consumption failed: {e}")

        # return ApiResponse.exception_error('false',str(e))



# fetch all helper
def fetch_all(sql, params=None):
    """Run raw SQL and return rows + column names."""
    try:
        with connection.cursor() as cursor:
            cursor.execute(sql, params or [])
            rows = cursor.fetchall()
            colnames = [desc[0] for desc in cursor.description]
        return rows, colnames
    
    except Exception as e:
        return ApiResponse.exception_error('false',str(e))




# get shift summary
def get_shift_summary(today):

    print(today,'today----')
    """Return today’s and month’s shift totals + shiftwise dict."""
    try:
        

        rows, _ = fetch_all("""
            SELECT 
            sm.shift_name,
            COALESCE(SUM(ar.value), 0)
            FROM shift_mst sm
            LEFT JOIN asset_reading ar
                ON (
                    (
                        sm.end_time > sm.start_time
                        AND ar.timestamp >= (DATE(%s) + sm.start_time)
                        AND ar.timestamp <  (DATE(%s) + sm.end_time)
                    )
                    OR
                    (
                        sm.end_time < sm.start_time
                        AND ar.timestamp >= (DATE(%s) + sm.start_time)
                        AND ar.timestamp <  (DATE(%s) + INTERVAL '1 day' + sm.end_time)
                    )
                )
                AND DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata') IN (%s, %s)
                AND ar.parameter_id IN (
                    SELECT id FROM asset_parameter
                    WHERE unit = 'kWh' AND is_active = TRUE
                )
            GROUP BY sm.shift_name
        """, [today, today, today, today, today, today])

        print(rows, 'rows----222')

        shift_today_total = sum(r[1] for r in rows)

        rows_month, _ = fetch_all("""
            SELECT sm.shift_name, COALESCE(SUM(ar.value), 0)
            FROM shift_mst sm
            LEFT JOIN asset_reading ar
                ON ar.timestamp >= (DATE(%s) + sm.start_time)
                AND ar.timestamp <  (CURRENT_DATE + INTERVAL '1 day' + sm.end_time)
                AND parameter_id IN (
                SELECT id FROM asset_parameter
                WHERE unit = 'kWh' AND is_active = TRUE
            )
            GROUP BY sm.shift_name
        """, [today.replace(day=1)])
        
        shift_month_total = sum(r[1] for r in rows_month)

        # all shift names
        rows_shifts, _ = fetch_all("SELECT DISTINCT shift_name FROM shift_mst")
        all_shifts = [r[0] for r in rows_shifts]
        shiftwise = {f"shift_{s.lower().replace(' ', '_')}": 0 for s in all_shifts}

        for shift_name, total in rows:
            shiftwise[f"shift_{shift_name.lower().replace(' ', '_')}"] = total or 0

        return shift_today_total, shift_month_total, shiftwise

    except Exception as e:
        raise Exception(f"get_shift_summary failed: {e}")

    






    