from django.utils import timezone
from datetime import datetime, time, timedelta, date
from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection
from dashboard.utils.energry_dashboard_utils import *
from rest_framework import status
from django.utils.timezone import make_aware
from utility.response import *
from datetime import datetime, timedelta
import logging
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)




# class EnergyDashboardAPIView(APIView):
#     def post(self, request):
#         try:
#             body = request.data or {}
#             shift_ids = body.get("shift", [])
#             period_type = body.get("period_type", "day")

#             # Time setup
#             today = timezone.localdate()
#             now_dt = timezone.now()
#             start_dt = make_aware(datetime.combine(today, time.min))
#             end_dt = make_aware(datetime.combine(today, time.max))

#             # --- Optional Shift filter (not used yet)
#             shift_clause, shift_params = "", []
#             if shift_ids:
#                 if isinstance(shift_ids, list):
#                     placeholders = ",".join(["%s"] * len(shift_ids))
#                     shift_clause = f"AND sm.id IN ({placeholders})"
#                     shift_params.extend(shift_ids)
#                 else:
#                     shift_clause = "AND sm.id = %s"
#                     shift_params.append(shift_ids)

#             with connection.cursor() as cursor:
#                 cursor.execute("""
#                     WITH latest_today AS (
#                         SELECT value AS today_value
#                         FROM asset_reading
#                         WHERE timestamp <= NOW()
#                           AND parameter_id IN (
#                               SELECT id FROM asset_parameter
#                               WHERE unit = 'kWh' AND is_active = TRUE
#                           )
#                         ORDER BY timestamp DESC, id DESC
#                         LIMIT 1
#                     ),
#                     latest_yesterday AS (
#                         SELECT value AS yesterday_value
#                         FROM asset_reading
#                         WHERE timestamp < CURRENT_DATE
#                           AND timestamp >= (CURRENT_DATE - INTERVAL '1 day')
#                           AND parameter_id IN (
#                               SELECT id FROM asset_parameter
#                               WHERE unit = 'kWh' AND is_active = TRUE
#                           )
#                         ORDER BY timestamp DESC, id DESC
#                         LIMIT 1
#                     )
#                     SELECT 
#                         COALESCE(l.today_value, 0) - COALESCE(y.yesterday_value, 0) AS today_consumption
#                     FROM latest_today l
#                     CROSS JOIN latest_yesterday y;
#                 """)
#                 row = cursor.fetchone()
#                 today_consumption = row[0] if row else 0.0

#             return ApiResponse.success(
#                 "true",
#                 {
#                     "today_consumption": float(today_consumption),
#                     "timestamp": str(now_dt),
#                 },
#             )

#         except Exception as e:
#             return ApiResponse.exception_error("false", str(e))



class EnergyDashboardAPIView(APIView):
    def post(self, request):
        try:
            
            body = request.data or {}
            print(request.data,'request.data')
            shift_clause, shift_params = "", []   # <--- add this

            shift_ids = body.get("shift", [])
            plant_ids = body.get("plant_ids", [])
            print(shift_ids,'shift_ids-------')
            print(plant_ids,'plant_ids-------')
            period_type = body.get("period_type", "day")
            start_date, end_date = get_period_range(
                period_type, body.get("start_date"), body.get("end_date")
            )

            today = timezone.localdate()
            now_dt = timezone.now()
            start_dt = make_aware(datetime.combine(start_date, time.min))
            end_dt = make_aware(datetime.combine(end_date, time.max))

            logger.info(request.user.id)

            logger_user_id = request.META.get("HTTP_X_USER_ID")
            logger_user = request.META.get("HTTP_X_USERNAME", "System")

            usertype = request.META.get("HTTP_X_USERTYPE")
            user_id = request.META.get("HTTP_X_USER_ID")

            print(usertype,'usertype')
            print(user_id,'user_id')

            if plant_ids:
                with connection.cursor() as cursor:
                    cursor.execute(
                        "SELECT id, shift_name, start_time, end_time FROM shift_mst WHERE plant IN %s",
                        [tuple(plant_ids)]
                    )
                    shift_results = cursor.fetchall()
                    plant_shift_ids = [row[0] for row in shift_results]

                    if shift_ids:  # frontend gave specific shifts
                        # make sure they belong to this plant
                        shift_ids = [sid for sid in shift_ids if sid in plant_shift_ids]
                    else:
                        # no shift filter from frontend → use all shifts of this plant
                        shift_ids = plant_shift_ids

                    print("Final Shift IDs used:", shift_ids)

                    print("Frontend Shift IDs:", shift_ids)
                    print(plant_shift_ids, 'auto_shift_ids---')
                    print(shift_results, 'shift_results---')

                    print(auto_shift_ids, 'auto_shift_ids---')
                    print(shift_results, 'shift_results---')

                    # ✅ Always include all shifts
                    # shift_ids = auto_shift_ids  

                    print("All shifts for this plant:", shift_ids)

                    # # --- Shift filter
                    # shift_clause, shift_params = "", []
                    # if shift_ids:
                    #     placeholders = ",".join(["%s"] * len(shift_ids))
                    #     shift_clause = f"AND sm.id IN ({placeholders})"
                    #     shift_params.extend(shift_ids)

                    # print(shift_ids, 'shift_ids---final')

                    # print(shift_ids,'shift_ids----g')
                    # --- Shift filter
                    # --- Build shift filter once
                    shift_clause, shift_params = "", []

                    if shift_ids:
                        if isinstance(shift_ids, list) and shift_ids:
                            placeholders = ",".join(["%s"] * len(shift_ids))
                            shift_clause = f"AND sm.id IN ({placeholders})"
                            shift_params = shift_ids  # pass list directly
                        else:
                            shift_clause = "AND sm.id = %s"
                            shift_params = [shift_ids]

                    print(shift_ids,'shift_ids---333')
                    print(shift_params,'shift_params---333')
                    print(shift_clause,'shift_clause---a')

            # --- Default Data (if no filters)
            if not body or (
                not body.get("period_type")
                and not body.get("start_date")
                and not body.get("end_date")
            ):
                # Same as previous GET method
                today_consumption = get_today_consumption(shift_clause, shift_params)
                start_of_month = make_aware(datetime(now_dt.year, now_dt.month, 1))
                end_of_month = now_dt
    
                
                now = datetime.now()
                first_day_current_month = datetime(now.year, now.month, 1)
                prev_month_last_date = first_day_current_month - timedelta(seconds=1)
                end_of_month = now_dt

                month_consumption = get_monthly_consumption(prev_month_last_date, end_of_month,shift_clause, shift_params)

                

                # shift_today_total, shift_month_total, shiftwise = get_shift_Total_summary(today)
                shift_today_total, shift_month_total, shiftwise = get_shift_Total_summary(today, shift_clause, shift_params)

                now_time = timezone.localtime().time()
                shiftwise_latest = get_last_shift_data(today, now_time, shift_clause, shift_params)
                
                print(shift_params,'shift_paramsdailyconsump')
                daily_consumption = get_daily_consumption(today.replace(day=1), shift_clause, shift_params)
                daily_data = [
                    {"date": d["date"].isoformat(), "energy": round(d["total"], 2)}
                    for d in daily_consumption
                ]

                start_date_30 = now_dt - timedelta(days=30)
                daily_table = get_daily_energy_table(start_date_30, shift_clause, shift_params)
                daily_table_rows = [
                    {
                        "date": row["date"].isoformat(),
                        "energy_kwh": round(row["daily_total"], 2),
                        "month_total_kwh": round(row["month_total"], 2),
                        "cumulative_kwh": round(row["cumulative_total"], 2),
                    }
                    for row in daily_table
                ]

                shift_table = get_shiftwise_energy_table(shift_clause, shift_params)
                shift_table_rows = [
                    {
                        "shift_id": row["id"],
                        "date": row["date"].isoformat(),
                        "shift": row["shift_name"],
                        "start_time": str(row["start_time"]),
                        "end_time": str(row["end_time"]),
                        "energy_kwh": round(row["energy"], 2),
                        "cumulative_kwh": round(row["cumulative"], 2),
                    }
                    for row in shift_table
                ]

                response_data = {
                    "today": {"date": str(today), "consumption_kwh": round(today_consumption, 2)},
                    "month": {
                        "month": now_dt.strftime("%Y-%m"),
                        "consumption_kwh": round(month_consumption, 2),
                    },
                    "usertype":usertype,
                    "shiftwise_summary": {
                        "today_consumption": shift_today_total,
                        "month_consumption": shift_month_total,
                        "shiftwise_Total": shiftwise,
                        "shiftwise": shiftwise_latest
                    },
                    "daily_consumption": daily_data,
                    "daily_energy_table": daily_table_rows,
                    "shiftwise_energy_table": shift_table_rows,
                }
                return ApiResponse.success("true", "type_2", response_data)



            # --- Filter by only start_date and end_date (no period_type)
            if body.get("start_date") and body.get("end_date") and not body.get("period_type"):
                sql_date_filter = f"""
                    SELECT DATE(ar.timestamp) AS date, SUM(ar.value) AS total
                    FROM asset_reading ar
                    LEFT JOIN shift_mst sm ON DATE(ar.timestamp) = DATE(sm.created_at)
                    WHERE ar.timestamp BETWEEN %s AND %s {shift_clause}
                    GROUP BY DATE(ar.timestamp)
                    ORDER BY DATE(ar.timestamp)
                """
                rows, _ = fetch_all(sql_date_filter, [start_dt, end_dt] + shift_params)
                
                daily_consumption = [
                    {"date": r[0].strftime("%Y-%m-%d"), "energy": round(r[1], 2)} for r in rows
                ]
                daily_energy_table = build_cumulative(
                    rows, "custom", key_format=lambda d: d.strftime("%Y-%m-%d")
                )

                # --- Shiftwise and Summary (same as other filters)

                print(shift_params,'shift_params---nn')
                shiftwise_energy_table = get_shiftwise(start_dt, end_dt, shift_clause, shift_params)
                # today_consumption = get_today_consumption(today)
                today_consumption = get_today_consumption(shift_clause, shift_params)

                
                # month_consumption = get_monthly_consumption(
                #     make_aware(datetime(now_dt.year, now_dt.month, 1))
                # )

                now = datetime.now()
                first_day_current_month = datetime(now.year, now.month, 1)
                prev_month_last_date = first_day_current_month - timedelta(seconds=1)
                end_of_month = now_dt

                month_consumption = get_monthly_consumption(prev_month_last_date, end_of_month,shift_clause, shift_params)

                # month_consumption = get_monthly_consumption(prev_month_last_date, end_of_month)

                # shift_today_total, shift_month_total, shiftwise = get_shift_Total_summary(today)
                shift_today_total, shift_month_total, shiftwise = get_shift_Total_summary(today, shift_clause, shift_params)
                now_time = timezone.localtime().time()
                shiftwise_latest = get_last_shift_data(today, now_time, shift_clause, shift_params)
                
                response_data = {
                    "today": {"date": str(today), "consumption_kwh": round(today_consumption, 2)},
                    "month": {
                        "month": now_dt.strftime("%Y-%m"),
                        "consumption_kwh": round(month_consumption, 2),
                    },
                    "usertype":usertype,
                    "shiftwise_summary": {
                        "today_consumption": shift_today_total,
                        "month_consumption": shift_month_total,
                        "shiftwise_Total": shiftwise,
                        "shiftwise": shiftwise_latest
                    },
                    "daily_consumption": daily_consumption,
                    "daily_energy_table": daily_energy_table,
                    "shiftwise_energy_table": shiftwise_energy_table,
                }
                return ApiResponse.success("true", "type_2", response_data)

            # --- Filtered Data (same as previous POST)
            daily_consumption, daily_energy_table = [], []

            if period_type == "day":
                
                if body.get("start_date") and body.get("end_date"):
                    print('111')
                    sql_daily_range = f"""
                        SELECT DATE(ar.timestamp) AS date, SUM(ar.value) AS total
                        FROM asset_reading ar
                        LEFT JOIN shift_mst sm ON DATE(ar.timestamp) = DATE(sm.created_at)
                        WHERE ar.timestamp BETWEEN %s AND %s {shift_clause}
                        GROUP BY DATE(ar.timestamp)
                        ORDER BY DATE(ar.timestamp)
                    """
                    rows, _ = fetch_all(sql_daily_range, [start_dt, end_dt] + shift_params)
                    daily_consumption = [
                        {"date": r[0].strftime("%Y-%m-%d"), "energy": round(r[1], 2)} for r in rows
                    ]
                    daily_energy_table = build_cumulative(
                        rows, "day", key_format=lambda d: d.strftime("%Y-%m-%d")
                    )
                else:
                    print('222')
                    sql_hourly = """
                        SELECT EXTRACT(HOUR FROM ar.timestamp AT TIME ZONE 'Asia/Kolkata') AS hour,
                            SUM(ar.value) AS total
                        FROM asset_reading ar
                        WHERE ar.timestamp BETWEEN %s AND %s
                        GROUP BY EXTRACT(HOUR FROM ar.timestamp AT TIME ZONE 'Asia/Kolkata')
                        ORDER BY hour;
                    """
                    rows, _ = fetch_all(sql_hourly, [start_dt, end_dt])
                    daily_consumption = [
                        {"hour": int(r[0]), "energy": round(r[1], 2)} for r in rows
                    ]
                    daily_energy_table = build_cumulative(
                        rows, "day", key_format=lambda h: f"{today} {int(h):02d}:00"
                    )

            elif period_type == "week":
                print(f"🕒 WEEK RANGE: {start_dt} → {end_dt}")

                sql_weekly = f"""
                    SELECT DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata') AS date, SUM(ar.value) AS total
                    FROM asset_reading ar
                    LEFT JOIN shift_mst sm ON TRUE
                    WHERE ar.timestamp BETWEEN %s AND %s {shift_clause}
                    GROUP BY DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata')
                    ORDER BY DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata')
                """
                rows, _ = fetch_all(sql_weekly, [start_dt, end_dt] + shift_params)
                print(f"🧮 Rows fetched: {len(rows)}")

                daily_consumption = [
                    {"date": r[0].strftime("%Y-%m-%d"), "energy": round(r[1], 2)} for r in rows
                ]
                daily_energy_table = build_cumulative(rows, "week", key_format=lambda d: d.strftime("%Y-%m-%d"))


            elif period_type == "month":
                sql_monthly = f"""
                    SELECT DATE(ar.timestamp) AS date, SUM(ar.value) AS total
                    FROM asset_reading ar
                    LEFT JOIN shift_mst sm ON TRUE
                    WHERE ar.timestamp BETWEEN %s AND %s {shift_clause}
                    GROUP BY DATE(ar.timestamp)
                    ORDER BY DATE(ar.timestamp)
                """
                rows, _ = fetch_all(sql_monthly, [start_dt, end_dt] + shift_params)
                daily_consumption = [
                    {"date": r[0].strftime("%Y-%m-%d"), "energy": round(r[1], 2)} for r in rows
                ]
                daily_energy_table = build_cumulative(rows, "month", key_format=lambda d: d.strftime("%Y-%m-%d"))

            elif period_type == "year":
                sql_yearly = f"""
                    SELECT 
                        TO_CHAR(DATE_TRUNC('month', ar.timestamp), 'Mon') AS month_name,
                        EXTRACT(MONTH FROM ar.timestamp) AS month_num,
                        SUM(ar.value) AS total
                    FROM asset_reading ar
                    LEFT JOIN shift_mst sm ON TRUE
                    WHERE ar.timestamp BETWEEN %s AND %s {shift_clause}
                    GROUP BY month_name, month_num
                    ORDER BY month_num
                """
                rows, _ = fetch_all(sql_yearly, [start_dt, end_dt] + shift_params)

                # Convert to clean output (e.g., Jan, Feb, Mar, …)
                daily_consumption = [
                    {"month": r[0], "energy": round(r[2], 2)} for r in rows
                ]

                # You can also build cumulative by numeric month order
                daily_energy_table = build_cumulative(
                    [(datetime(2000, int(r[1]), 1), r[2]) for r in rows],  # use dummy year for key order
                    "year",
                    key_format=lambda d: d.strftime("%b")  # “Jan”, “Feb”, “Mar”, …
                )


            # --- Shiftwise and Summary
            shiftwise_energy_table = get_shiftwise(start_dt, end_dt, shift_clause, shift_params)
            # today_consumption = get_today_consumption(today)
            today_consumption = get_today_consumption(shift_clause, shift_params)
            
            # month_consumption = get_monthly_consumption(
            #     make_aware(datetime(now_dt.year, now_dt.month, 1))
            # )

            now = datetime.now()
            first_day_current_month = datetime(now.year, now.month, 1)
            prev_month_last_date = first_day_current_month - timedelta(seconds=1)
            end_of_month = now_dt

            # month_consumption = get_monthly_consumption(prev_month_last_date, end_of_month)

            month_consumption = get_monthly_consumption(prev_month_last_date, end_of_month,shift_clause, shift_params)

            # shift_today_total, shift_month_total, shiftwise = get_shift_Total_summary(today)
            shift_today_total, shift_month_total, shiftwise = get_shift_Total_summary(today, shift_clause, shift_params)
            now_time = timezone.localtime().time()
            shiftwise_latest = get_last_shift_data(today, now_time, shift_clause, shift_params)
            
            response_data = {
                "today": {"date": str(today), "consumption_kwh": round(today_consumption, 2)},
                "month": {
                    "month": now_dt.strftime("%Y-%m"),
                    "consumption_kwh": round(month_consumption, 2),
                },
                "usertype": usertype,
                "shiftwise_summary": {
                    "today_consumption": shift_today_total,
                    "month_consumption": shift_month_total,
                    "shiftwise_Total": shiftwise,
                    "shiftwise": shiftwise_latest,
                },
                "daily_consumption": daily_consumption,
                "daily_energy_table": daily_energy_table,
                "shiftwise_energy_table": shiftwise_energy_table,
            }
            return ApiResponse.success("true", "type_2", response_data)

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))





# # Energy Dashboard API View ::
# class EnergyDashboardAPIView(APIView):
#     def post(self, request):
#         try:
#             body = request.data
#             shift_ids = body.get("shift_id", [])
#             period_type = body.get("period_type", "day")
#             start_date, end_date = get_period_range(
#                 period_type, body.get("start_date"), body.get("end_date")
#             )

#             today = timezone.localdate()
#             now_dt = timezone.now()
#             start_dt = make_aware(datetime.combine(start_date, time.min))
#             end_dt = make_aware(datetime.combine(end_date, time.max))

#             # --- Shift filter
#             shift_clause, shift_params = "", []
#             if shift_ids:
#                 if isinstance(shift_ids, list):
#                     placeholders = ",".join(["%s"] * len(shift_ids))
#                     shift_clause = f"AND sm.id IN ({placeholders})"
#                     shift_params.extend(shift_ids)
#                 else:
#                     shift_clause = "AND sm.id = %s"
#                     shift_params.append(shift_ids)

#             daily_consumption, daily_energy_table = [], []

#             # --- Period specific queries
#             if period_type == "day":
#                 if body.get("start_date") and body.get("end_date"):  # date range → daily totals
#                     sql_daily_range = f"""
#                         SELECT DATE(ar.timestamp) AS date, SUM(ar.value) AS total
#                         FROM asset_reading ar
#                         LEFT JOIN shift_mst sm ON DATE(ar.timestamp) = DATE(sm.created_at)
#                         WHERE ar.timestamp BETWEEN %s AND %s {shift_clause}
#                         GROUP BY DATE(ar.timestamp)
#                         ORDER BY DATE(ar.timestamp)
#                     """
#                     rows, _ = fetch_all(sql_daily_range, [start_dt, end_dt] + shift_params)
#                     daily_consumption = [
#                         {"date": r[0].strftime("%Y-%m-%d"), "energy": round(r[1], 2)} for r in rows
#                     ]
#                     daily_energy_table = build_cumulative(
#                         rows, "day", key_format=lambda d: d.strftime("%Y-%m-%d")
#                     )
#                 else:  # single day → hourly breakdown
#                     sql_hourly = """
#                         SELECT EXTRACT(HOUR FROM ar.timestamp AT TIME ZONE 'Asia/Kolkata') AS hour,
#                             SUM(ar.value) AS total
#                         FROM asset_reading ar
#                         WHERE ar.timestamp BETWEEN %s AND %s
#                         GROUP BY EXTRACT(HOUR FROM ar.timestamp AT TIME ZONE 'Asia/Kolkata')
#                         ORDER BY hour;
#                     """
#                     rows, _ = fetch_all(sql_hourly, [start_dt, end_dt])
#                     daily_consumption = [
#                         {"hour": int(r[0]), "energy": round(r[1], 2)} for r in rows
#                     ]
#                     daily_energy_table = build_cumulative(
#                         rows, "day", key_format=lambda h: f"{today} {int(h):02d}:00"
#                     )


#             elif period_type == "week":
#                 sql_weekly = f"""
#                     SELECT DATE(ar.timestamp) AS date, SUM(ar.value) AS total
#                     FROM asset_reading ar
#                     LEFT JOIN shift_mst sm ON DATE(ar.timestamp) = DATE(sm.created_at)
#                     WHERE ar.timestamp BETWEEN %s AND %s {shift_clause}
#                     GROUP BY DATE(ar.timestamp)
#                     ORDER BY DATE(ar.timestamp)
#                 """
#                 rows, _ = fetch_all(sql_weekly, [start_dt, end_dt] + shift_params)
#                 daily_consumption = [
#                     {"date": r[0].strftime("%Y-%m-%d"), "energy": round(r[1], 2)} for r in rows
#                 ]
#                 daily_energy_table = build_cumulative(
#                     rows, "week", key_format=lambda d: d.strftime("%Y-%m-%d")
#                 )

#             elif period_type == "month":
#                 sql_monthly = f"""
#                     SELECT EXTRACT(MONTH FROM ar.timestamp) AS month, SUM(ar.value) AS total
#                     FROM asset_reading ar
#                     LEFT JOIN shift_mst sm ON DATE(ar.timestamp) = DATE(sm.created_at)
#                     WHERE ar.timestamp BETWEEN %s AND %s {shift_clause}
#                     GROUP BY EXTRACT(MONTH FROM ar.timestamp)
#                     ORDER BY EXTRACT(MONTH FROM ar.timestamp)
#                 """
#                 start_of_year = today.replace(month=1, day=1)
#                 end_of_today = make_aware(datetime.combine(today, time.max))
#                 rows, _ = fetch_all(sql_monthly, [start_of_year, end_of_today] + shift_params)
#                 daily_consumption = [{"month": int(r[0]), "energy": round(r[1], 2)} for r in rows]
#                 daily_energy_table = build_cumulative(
#                     rows, "month", key_format=lambda m: f"{int(m)}-01"
#                 )

#             elif period_type == "year":
#                 sql_yearly = f"""
#                     SELECT EXTRACT(YEAR FROM ar.timestamp) AS year, SUM(ar.value) AS total
#                     FROM asset_reading ar
#                     LEFT JOIN shift_mst sm ON DATE(ar.timestamp) = DATE(sm.created_at)
#                     WHERE 1=1 {shift_clause}
#                     GROUP BY EXTRACT(YEAR FROM ar.timestamp)
#                     ORDER BY EXTRACT(YEAR FROM ar.timestamp)
#                 """
#                 rows, _ = fetch_all(sql_yearly, shift_params)
#                 daily_consumption = [{"year": int(r[0]), "energy": round(r[1], 2)} for r in rows]
#                 daily_energy_table = build_cumulative(
#                     rows, "year", key_format=lambda y: f"{int(y)}-01-01"
#                 )

#             # --- Shiftwise Energy & Summary
#             shiftwise_energy_table = get_shiftwise(start_dt, end_dt, shift_clause, shift_params)
#             today_consumption = get_today_consumption(today)
#             month_consumption = get_monthly_consumption(
#                 make_aware(datetime(now_dt.year, now_dt.month, 1))
#             )
#             shift_today_total, shift_month_total, shiftwise = get_shift_summary(today)

#             # --- Final Response
#             response_data = {
#                 "today": {"date": str(today), "consumption_kwh": round(today_consumption, 2)},
#                 "month": {"month": now_dt.strftime("%Y-%m"), "consumption_kwh": round(month_consumption, 2)},
#                 "shiftwise_summary": {
#                     "today_consumption": shift_today_total,
#                     "month_consumption": shift_month_total,
#                     "shiftwise": shiftwise,
#                 },
#                 "daily_consumption": daily_consumption,
#                 "daily_energy_table": daily_energy_table,
#                 "shiftwise_energy_table": shiftwise_energy_table,
#             }
#             return ApiResponse.success('true','type_2',response_data)
        
#         except Exception as e:
#             return ApiResponse.exception_error('false',str(e))
        
#     def get(self, request):
#         try:
#             now = timezone.now()
#             today = timezone.localdate()

#             today_consumption = get_today_consumption(today)
#             month_consumption = get_monthly_consumption(
#                 make_aware(datetime(now.year, now.month, 1))
#             )
#             shift_today_total, shift_month_total, shiftwise = get_shift_summary(today)

#             daily_consumption = get_daily_consumption(today.replace(day=1))
#             daily_data = [
#                 {"date": d["date"].isoformat(), "energy": round(d["total"], 2)}
#                 for d in daily_consumption
#             ]

#             start_date_30 = now - timedelta(days=30)
#             daily_table = get_daily_energy_table(start_date_30)
#             daily_table_rows = [
#                 {
#                     "date": row["date"].isoformat(),
#                     "energy_kwh": round(row["daily_total"], 2),
#                     "month_total_kwh": round(row["month_total"], 2),
#                     "cumulative_kwh": round(row["cumulative_total"], 2),
#                 }
#                 for row in daily_table
#             ]

#             shift_table = get_shiftwise_energy_table()
#             shift_table_rows = [
#                 {
#                     "shift_id": row["id"],
#                     "date": row["date"].isoformat(),
#                     "shift": row["shift_name"],
#                     "start_time": str(row["start_time"]),
#                     "end_time": str(row["end_time"]),
#                     "energy_kwh": round(row["energy"], 2),
#                     "cumulative_kwh": round(row["cumulative"], 2),
#                 }
#                 for row in shift_table
#             ]

#             response_data = {
#                 "today": {"date": str(today), "consumption_kwh": round(today_consumption, 2)},
#                 "month": {"month": now.strftime("%Y-%m"), "consumption_kwh": round(month_consumption, 2)},
#                 "shiftwise_summary": {
#                     "today_consumption": shift_today_total,
#                     "month_consumption": shift_month_total,
#                     "shiftwise": shiftwise,
#                 },
#                 "daily_consumption": daily_data,
#                 "daily_energy_table": daily_table_rows,
#                 "shiftwise_energy_table": shift_table_rows,
#             }
#             return ApiResponse.success('true','type_2',response_data)
            
#         except Exception as e:
#             return ApiResponse.exception_error('false',str(e))








# Shift By Plant ::
class ShiftByPlant(APIView):
    def post(self, request, *args, **kwargs):
        try:
            plant_id = request.data.get("plant_id")
            if not plant_id:
                return ApiResponse.validation_error('False', 'plant_id format is required')
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT id, shift_name
                    FROM shift_mst
                    WHERE plant = %s
                    AND is_active = true
                """,
                    [plant_id],
                )
                shifts = cursor.fetchall()
            shift_data = [
                {"shift_id": shift[0], "shift_name": shift[1]} for shift in shifts
            ]
            response_data = {"shifts": shift_data}
            return ApiResponse.success('true','type_2',response_data)
          
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))

# Plant Dropdown ::
class plantDropDown(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT plant_id, plant_name FROM plant_mst WHERE is_active = true ORDER BY plant_name ASC"
                )
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()
            data = [dict(zip(columns, row)) for row in rows]
            return ApiResponse.success('true','type_2',data)
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))
        

