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
from collections import defaultdict
from calendar import monthrange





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

                month_start = today.replace(day=1)
                daily_consumption = get_daily_consumption(month_start, today, shift_clause, shift_params)
                # daily_consumption = get_daily_consumption(today.replace(day=1), shift_clause, shift_params)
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

                today_start_dt = make_aware(datetime.combine(today, time.min))
                today_end_dt   = make_aware(datetime.combine(today, time.max))

                # get_shiftwise already returns properly shaped dicts
                shiftwise_energy_table = get_shiftwise(today_start_dt, today_end_dt, shift_clause, shift_params)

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
                    "shiftwise_energy_table": shiftwise_energy_table,
                }
                return ApiResponse.success("true", "type_2", response_data)



            # --- Filter by only start_date and end_date (no period_type)
            if body.get("start_date") and body.get("end_date") and not body.get("period_type"):

                daily_rows = get_daily_consumption(start_date, end_date, shift_clause, shift_params)
                daily_consumption = [
                    {"date": r["date"].strftime("%Y-%m-%d"), "energy": round(r["total"], 2)}
                    for r in daily_rows
                ]



                daily_energy_table = build_meter_difference_table(
                    daily_rows,
                    "custom",
                    key_format=lambda d: d.strftime("%Y-%m-%d"),
                )


                # daily_energy_table = build_cumulative(
                #     [(r["date"], r["total"]) for r in daily_rows],
                #     "custom",
                #     key_format=lambda d: d.strftime("%Y-%m-%d"),
                # )

                # sql_date_filter = f"""
                #     SELECT DATE(ar.timestamp) AS date, SUM(ar.value) AS total
                #     FROM asset_reading ar
                #     LEFT JOIN shift_mst sm ON DATE(ar.timestamp) = DATE(sm.created_at)
                #     WHERE ar.timestamp BETWEEN %s AND %s {shift_clause}
                #     GROUP BY DATE(ar.timestamp)
                #     ORDER BY DATE(ar.timestamp)
                # """
                # rows, _ = fetch_all(sql_date_filter, [start_dt, end_dt] + shift_params)
                
                # daily_consumption = [
                #     {"date": r[0].strftime("%Y-%m-%d"), "energy": round(r[1], 2)} for r in rows
                # ]
                # daily_energy_table = build_cumulative(
                #     rows, "custom", key_format=lambda d: d.strftime("%Y-%m-%d")
                # )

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

            daily_rows_for_period = get_daily_consumption(start_date, end_date, shift_clause, shift_params)
            daily_consumption = [
                {"date": r["date"].strftime("%Y-%m-%d"), "energy": round(r["total"], 2)}
                for r in daily_rows_for_period
            ]

            if period_type == "day":
                
                if body.get("start_date") and body.get("end_date"):
                    print('111')
                    # sql_daily_range = f"""
                    #     SELECT DATE(ar.timestamp) AS date, SUM(ar.value) AS total
                    #     FROM asset_reading ar
                    #     LEFT JOIN shift_mst sm ON DATE(ar.timestamp) = DATE(sm.created_at)
                    #     WHERE ar.timestamp BETWEEN %s AND %s {shift_clause}
                    #     GROUP BY DATE(ar.timestamp)
                    #     ORDER BY DATE(ar.timestamp)
                    # """
                    # rows, _ = fetch_all(sql_daily_range, [start_dt, end_dt] + shift_params)
                    # daily_consumption = [
                    #     {"date": r[0].strftime("%Y-%m-%d"), "energy": round(r[1], 2)} for r in rows
                    # ]
                    # daily_energy_table = build_cumulative(
                    #     rows, "day", key_format=lambda d: d.strftime("%Y-%m-%d")
                    # )

                    # daily_energy_table = build_cumulative(
                    #     [(r["date"], r["total"]) for r in daily_rows_for_period],
                    #     "day",
                    #     key_format=lambda d: d.strftime("%Y-%m-%d"),
                    # )

                    daily_energy_table = build_meter_difference_table(
                        daily_rows_for_period,
                        "day",
                        key_format=lambda d: d.strftime("%Y-%m-%d"),
                    )

                else:
                    print('222')
                    sql_hourly = """
                        SELECT EXTRACT(HOUR FROM ar.timestamp AT TIME ZONE 'Asia/Kolkata') AS hour,
                            SUM(ar.value) AS total
                        FROM asset_reading ar
                        WHERE ar.timestamp BETWEEN %s AND %s
                        AND ar.parameter_id IN (
                            SELECT id FROM asset_parameter
                            WHERE unit = 'kWh' AND is_active = TRUE
                        )
                    """

                    params = [start_dt, end_dt]

                    if shift_params:
                        placeholders = ",".join(["%s"] * len(shift_params))
                        sql_hourly += f" AND ar.shift_id IN ({placeholders})"
                        params += shift_params

                    sql_hourly += """
                        GROUP BY EXTRACT(HOUR FROM ar.timestamp AT TIME ZONE 'Asia/Kolkata')
                        ORDER BY hour;
                    """

                    print("sql_hourly =", sql_hourly)
                    print("params_hourly =", params)

                    rows, _ = fetch_all(sql_hourly, params)

                    # rows, _ = fetch_all(sql_hourly, [start_dt, end_dt])
                    daily_consumption = [
                        {"hour": int(r[0]), "energy": round(r[1], 2)} for r in rows
                    ]
                    daily_energy_table = build_cumulative(
                        rows, "day", key_format=lambda h: f"{today} {int(h):02d}:00"
                    )

            elif period_type == "week":
                print(f"🕒 WEEK RANGE: {start_dt} → {end_dt}")

                # sql_weekly = f"""
                #     SELECT DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata') AS date, SUM(ar.value) AS total
                #     FROM asset_reading ar
                #     LEFT JOIN shift_mst sm ON TRUE
                #     WHERE ar.timestamp BETWEEN %s AND %s {shift_clause}
                #     GROUP BY DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata')
                #     ORDER BY DATE(ar.timestamp AT TIME ZONE 'Asia/Kolkata')
                # """
                # rows, _ = fetch_all(sql_weekly, [start_dt, end_dt] + shift_params)
                # print(f"🧮 Rows fetched: {len(rows)}")

                # daily_consumption = [
                #     {"date": r[0].strftime("%Y-%m-%d"), "energy": round(r[1], 2)} for r in rows
                # ]
                # daily_energy_table = build_cumulative(rows, "week", key_format=lambda d: d.strftime("%Y-%m-%d"))

                # daily_energy_table = build_cumulative(
                #         [(r["date"], r["total"]) for r in daily_rows_for_period],
                #         "week",
                #         key_format=lambda d: d.strftime("%Y-%m-%d"),
                #     )

                daily_energy_table = build_meter_difference_table(
                    daily_rows_for_period,
                    "week",
                    key_format=lambda d: d.strftime("%Y-%m-%d"),
                )

            elif period_type == "month":
                # sql_monthly = f"""
                #     SELECT DATE(ar.timestamp) AS date, SUM(ar.value) AS total
                #     FROM asset_reading ar
                #     LEFT JOIN shift_mst sm ON TRUE
                #     WHERE ar.timestamp BETWEEN %s AND %s {shift_clause}
                #     GROUP BY DATE(ar.timestamp)
                #     ORDER BY DATE(ar.timestamp)
                # """
                # rows, _ = fetch_all(sql_monthly, [start_dt, end_dt] + shift_params)
                # daily_consumption = [
                #     {"date": r[0].strftime("%Y-%m-%d"), "energy": round(r[1], 2)} for r in rows
                # ]
                # daily_energy_table = build_cumulative(rows, "month", key_format=lambda d: d.strftime("%Y-%m-%d"))

                # daily_energy_table = build_cumulative(
                #     [(r["date"], r["total"]) for r in daily_rows_for_period],
                #     "month",
                #     key_format=lambda d: d.strftime("%Y-%m-%d"),
                # )

                daily_energy_table = build_meter_difference_table(
                    daily_rows_for_period,
                    "month",
                    key_format=lambda d: d.strftime("%Y-%m-%d"),
                )

            elif period_type == "year":
                

                # Build month-wise consumption using meter logic:
                #   (last value of this month - last value of previous month)
                month_rows = []

                # Start from the first month in the selected range
                current_month = date(start_date.year, start_date.month, 1)
                last_month = date(end_date.year, end_date.month, 1)

                while current_month <= last_month:
                    # 1) Compute this month's logical end date (not after end_date, not after today)
                    days_in_month = monthrange(current_month.year, current_month.month)[1]
                    natural_month_end = date(current_month.year, current_month.month, days_in_month)

                    # Limit to selected end_date
                    logical_end_date = min(natural_month_end, end_date)

                    # Also, if this month is the current month, don't go beyond "today"
                    today_local = timezone.localdate()
                    logical_end_date = min(logical_end_date, today_local)

                    # 2) Datetimes for prev_month_last and end_of_month (aware)
                    month_start_dt = make_aware(datetime.combine(current_month, time.min))
                    prev_month_last_dt = month_start_dt - timedelta(seconds=1)  # last sec of previous month
                    end_of_month_dt = make_aware(datetime.combine(logical_end_date, time.max))

                    # 3) Use your existing helper (shift filters already applied)
                    month_kwh = get_monthly_consumption(
                        prev_month_last_dt,
                        end_of_month_dt,
                        shift_clause,
                        shift_params,
                    )

                    month_rows.append((current_month, month_kwh))

                    # 4) Move to next month
                    if current_month.month == 12:
                        current_month = date(current_month.year + 1, 1, 1)
                    else:
                        current_month = date(current_month.year, current_month.month + 1, 1)

                # 5) API output: month-wise response
                daily_consumption = [
                    {"month": d.strftime("%b"), "energy": round(val, 2)}
                    for d, val in month_rows
                ]

                # 6) Yearly cumulative table (cumulative by month)
                daily_energy_table = build_cumulative(
                    [(datetime(2000, d.month, 1), val) for d, val in month_rows],  # dummy year
                    "year",
                    key_format=lambda d: d.strftime("%b"),  # “Jan”, “Feb”, “Mar”, …
                )


            # --- Shiftwise and Summary
            shiftwise_energy_table = get_shiftwise(start_dt, end_dt, shift_clause, shift_params)
            # today_consumption = get_today_consumption(today)
            today_consumption = get_today_consumption(shift_clause, shift_params)
            
            now = datetime.now()
            first_day_current_month = datetime(now.year, now.month, 1)
            prev_month_last_date = first_day_current_month - timedelta(seconds=1)
            end_of_month = now_dt

            month_consumption = get_monthly_consumption(
                prev_month_last_date,
                end_of_month,
                shift_clause,
                shift_params,
            )

            # month_consumption = get_monthly_consumption(prev_month_last_date, end_of_month)

            # month_consumption = get_monthly_consumption(prev_month_last_date, end_of_month,shift_clause, shift_params)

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
        

