from django.utils import timezone
from datetime import datetime, time, timedelta, date
from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection
from dashboard.utils.energry_dashboard_utils import *
from rest_framework import status


class EnergyDashboardAPIView(APIView):
    def post(self, request):
        body = request.data
        shift_ids = body.get("shift_id", [])
        period_type = body.get("period_type", "day")
        start_date = body.get("start_date")
        end_date = body.get("end_date")
        now = timezone.now().date()
        daily_energy_table = []
        daily_consumption = []
        if not start_date or not end_date:
            if period_type == "day":
                start_date = end_date = now
            elif period_type == "week":
                start_date = now - timedelta(days=now.weekday())
                end_date = start_date + timedelta(days=6)
            elif period_type == "month":
                start_date = now.replace(day=1)
                next_month = (now.replace(day=28) + timedelta(days=4)).replace(day=1)
                end_date = next_month - timedelta(days=1)
            elif period_type == "year":
                start_date = date(now.year, 1, 1)
                end_date = date(now.year, 12, 31)
            else:
                raise ValueError("Custom range requires start_date and end_date")

        if isinstance(start_date, str):
            start_date = datetime.strptime(start_date, "%Y-%m-%d").date()
        if isinstance(end_date, str):
            end_date = datetime.strptime(end_date, "%Y-%m-%d").date()

        start_dt = datetime.combine(start_date, time.min)
        end_dt = datetime.combine(end_date, time.max)

        shift_clause = ""
        shift_params = []
        if shift_ids:
            if isinstance(shift_ids, list):
                placeholders = ",".join(["%s"] * len(shift_ids))
                shift_clause = f"AND sm.id IN ({placeholders})"
                shift_params.extend(shift_ids)
            else:
                shift_clause = "AND sm.id = %s"
                shift_params.append(shift_ids)

        sql_daily = f"""
            SELECT DATE(ar.timestamp) AS date, SUM(ar.value) AS total
            FROM asset_reading ar
            JOIN shift_mst sm ON DATE(ar.timestamp) = DATE(sm.created_at)
            WHERE ar.timestamp BETWEEN %s AND %s {shift_clause}
            GROUP BY DATE(ar.timestamp)
            ORDER BY DATE(ar.timestamp)
        """
        with connection.cursor() as cursor:
            cursor.execute(sql_daily, [start_dt, end_dt] + shift_params)
            rows = cursor.fetchall()
        daily_consumption = [
            {"date": r[0].isoformat(), "energy": round(r[1], 2)} for r in rows
        ]

        if period_type == "week":
            today = timezone.localdate()
            start_date = today - timedelta(days=today.weekday())
            end_date = today

            start_dt = datetime.combine(start_date, time.min)
            end_dt = datetime.combine(end_date, time.max)

            sql_weekly = f"""
                SELECT DATE(ar.timestamp) AS date,
                    SUM(ar.value) AS total
                FROM asset_reading ar
                LEFT JOIN shift_mst sm ON DATE(ar.timestamp) = DATE(sm.created_at)
                WHERE ar.timestamp BETWEEN %s AND %s {shift_clause}
                GROUP BY DATE(ar.timestamp)
                ORDER BY DATE(ar.timestamp)
            """
            with connection.cursor() as cursor:
                cursor.execute(sql_weekly, [start_dt, end_dt] + shift_params)
                rows = cursor.fetchall()

            daily_consumption = [
                {"date": r[0].strftime("%Y-%m-%d"), "energy": round(r[1], 2)}
                for r in rows
            ]

            cumulative = 0
            daily_energy_table = []
            for r in rows:
                row_date = r[0].strftime("%Y-%m-%d")
                energy = round(r[1], 2)
                cumulative += energy
                daily_energy_table.append(
                    {
                        "date": row_date,
                        "energy_kwh": energy,
                        "week_total_kwh": energy,
                        "cumulative_kwh": cumulative,
                    }
                )

        elif period_type == "day":
            today = timezone.localdate()
            start_dt = datetime.combine(today, time.min)
            end_dt = datetime.combine(today, time.max)

            sql_hourly = f"""
            SELECT EXTRACT(HOUR FROM ar.timestamp AT TIME ZONE 'Asia/Kolkata') AS hour,
                SUM(ar.value) AS total
            FROM asset_reading ar
            LEFT JOIN shift_mst sm ON DATE(ar.timestamp) = DATE(sm.created_at)
            WHERE ar.timestamp BETWEEN %s AND %s {shift_clause}
            GROUP BY EXTRACT(HOUR FROM ar.timestamp AT TIME ZONE 'Asia/Kolkata')
            ORDER BY hour;
        """

            with connection.cursor() as cursor:
                cursor.execute(sql_hourly, [start_dt, end_dt] + shift_params)
                rows = cursor.fetchall()

            daily_consumption = [
                {"hour": int(r[0]), "energy": round(r[1], 2)} for r in rows
            ]

            cumulative = 0
            daily_energy_table = []
            for r in rows:
                hour = int(r[0])
                energy = round(r[1], 2)
                cumulative += energy
                daily_energy_table.append(
                    {
                        "date": f"{today} {hour:02d}:00",
                        "energy_kwh": energy,
                        "day_total_kwh": energy,
                        "cumulative_kwh": cumulative,
                    }
                )

        elif period_type == "month":
            today = timezone.localdate()
            start_of_year = today.replace(month=1, day=1)
            end_of_today = timezone.make_aware(datetime.combine(today, time.max))

            sql_monthly = f"""
                SELECT EXTRACT(MONTH FROM ar.timestamp) AS month, 
                    SUM(ar.value) AS total
                FROM asset_reading ar
                LEFT JOIN shift_mst sm ON DATE(ar.timestamp) = DATE(sm.created_at)
                WHERE ar.timestamp BETWEEN %s AND %s {shift_clause}
                GROUP BY EXTRACT(MONTH FROM ar.timestamp)
                ORDER BY EXTRACT(MONTH FROM ar.timestamp)
            """
            with connection.cursor() as cursor:
                cursor.execute(
                    sql_monthly, [start_of_year, end_of_today] + shift_params
                )
                rows = cursor.fetchall()
            daily_consumption = [
                {"month": int(r[0]), "energy": round(r[1], 2)} for r in rows
            ]

            cumulative = 0
            daily_energy_table = []
            for r in rows:
                month = int(r[0])
                energy = round(r[1], 2)
                cumulative += energy
                daily_energy_table.append(
                    {
                        "date": f"{month}-01",
                        "energy_kwh": energy,
                        "month_total_kwh": energy,
                        "cumulative_kwh": cumulative,
                    }
                )

        elif period_type == "year":
            today = timezone.localdate()

            sql_yearly = f"""
                SELECT EXTRACT(YEAR FROM ar.timestamp) AS year,
                    SUM(ar.value) AS total
                FROM asset_reading ar
                LEFT JOIN shift_mst sm ON DATE(ar.timestamp) = DATE(sm.created_at)
                WHERE 1=1 {shift_clause}
                GROUP BY EXTRACT(YEAR FROM ar.timestamp)
                ORDER BY EXTRACT(YEAR FROM ar.timestamp)
            """
            with connection.cursor() as cursor:
                cursor.execute(sql_yearly, shift_params)
                rows = cursor.fetchall()

            daily_consumption = [
                {"year": int(r[0]), "energy": round(r[1], 2)} for r in rows
            ]

            cumulative = 0
            daily_energy_table = []
            for r in rows:
                year = int(r[0])
                energy = round(r[1], 2)
                cumulative += energy
                daily_energy_table.append(
                    {
                        "date": f"{year}-01-01",
                        "energy_kwh": energy,
                        "year_total_kwh": energy,
                        "cumulative_kwh": cumulative,
                    }
                )

        sql_shift = f"""
        WITH shift_energy AS (
            SELECT
                sm.id,
                DATE(sm.created_at) AS shift_date,
                sm.shift_name,
                sm.start_time,
                sm.end_time,
                COALESCE(SUM(ar.value), 0) AS energy
            FROM shift_mst sm
            LEFT JOIN asset_reading ar
                ON ar.timestamp >= (DATE(sm.created_at) + sm.start_time)
            AND ar.timestamp <  (DATE(sm.created_at) + sm.end_time)
            WHERE sm.created_at BETWEEN %s AND %s {shift_clause}
            GROUP BY sm.id, DATE(sm.created_at), sm.shift_name, sm.start_time, sm.end_time
        )
        SELECT
            id,
            shift_date AS date,
            shift_name,
            start_time,
            end_time,
            energy,
            SUM(energy) OVER (ORDER BY shift_date, start_time, id) AS cumulative
        FROM shift_energy
        ORDER BY shift_date, start_time, id;
        """

        with connection.cursor() as cursor:
            cursor.execute(sql_shift, [start_dt, end_dt] + shift_params)
            rows = cursor.fetchall()
            colnames = [desc[0] for desc in cursor.description]
        shiftwise_energy_table = [dict(zip(colnames, row)) for row in rows]
        shiftwise_energy_table = [
            {
                "shift_id": row["id"],
                "date": row["date"].isoformat(),
                "shift": row["shift_name"],
                "start_time": str(row["start_time"]),
                "end_time": str(row["end_time"]),
                "energy_kwh": round(row["energy"], 2),
                "cumulative_kwh": round(row["cumulative"], 2),
            }
            for row in shiftwise_energy_table
        ]

        today = timezone.localdate()
        start_of_day = timezone.make_aware(datetime.combine(today, time.min))
        end_of_day = timezone.make_aware(datetime.combine(today, time.max))
        now_dt = timezone.now()

        before_today_value = get_last_reading_before(start_of_day)
        today_latest_value = get_latest_reading_between(start_of_day, end_of_day)
        today_consumption = max(0, today_latest_value - before_today_value)

        start_of_month = today.replace(day=1)
        start_of_month_dt = timezone.make_aware(datetime(now_dt.year, now_dt.month, 1))
        month_consumption = get_monthly_consumption(start_of_month_dt)

        with connection.cursor() as cursor:
            cursor.execute(
                """SELECT COALESCE(SUM(ar.value), 0)
                            FROM shift_mst sm
                            LEFT JOIN asset_reading ar
                            ON ar.timestamp >= (DATE(sm.created_at) + sm.start_time)
                            AND ar.timestamp <  (DATE(sm.created_at) + sm.end_time)
                            WHERE DATE(sm.created_at) = %s""",
                [today],
            )
            shift_today_total = cursor.fetchone()[0]

        with connection.cursor() as cursor:
            cursor.execute(
                """SELECT COALESCE(SUM(ar.value), 0)
                            FROM shift_mst sm
                            LEFT JOIN asset_reading ar
                            ON ar.timestamp >= (DATE(sm.created_at) + sm.start_time)
                            AND ar.timestamp <  (DATE(sm.created_at) + sm.end_time)
                            WHERE DATE(sm.created_at) >= %s""",
                [start_of_month],
            )
            shift_month_total = cursor.fetchone()[0]

        with connection.cursor() as cursor:
            cursor.execute(
                """SELECT sm.shift_name, COALESCE(SUM(ar.value), 0)
                            FROM shift_mst sm
                            LEFT JOIN asset_reading ar
                            ON ar.timestamp >= (DATE(sm.created_at) + sm.start_time)
                            AND ar.timestamp <  (DATE(sm.created_at) + sm.end_time)
                            WHERE DATE(sm.created_at) = %s
                            GROUP BY sm.shift_name""",
                [today],
            )
            today_shifts = cursor.fetchall()

        with connection.cursor() as cursor:
            cursor.execute("SELECT DISTINCT shift_name FROM shift_mst")
            all_shifts = [row[0] for row in cursor.fetchall()]

        shiftwise = {f"shift_{s.lower().replace(' ', '_')}": 0 for s in all_shifts}

        for shift_name, total in today_shifts:
            shiftwise[f"shift_{shift_name.lower().replace(' ', '_')}"] = total or 0

        return JsonResponse(
            {
                "today": {
                    "date": str(today),
                    "consumption_kwh": round(today_consumption, 2),
                },
                "month": {
                    "month": now_dt.strftime("%Y-%m"),
                    "consumption_kwh": round(month_consumption, 2),
                },
                "shiftwise_summary": {
                    "today_consumption": shift_today_total,
                    "month_consumption": shift_month_total,
                    "shiftwise": shiftwise,
                },
                "daily_consumption": daily_consumption,
                "daily_energy_table": daily_energy_table,
                "shiftwise_energy_table": shiftwise_energy_table,
            }
        )

    def get(self, request):
        now = timezone.now()
        today = timezone.localdate()
        start_of_day = timezone.make_aware(datetime.combine(today, time.min))
        end_of_day = timezone.make_aware(datetime.combine(today, time.max))

        start_of_month = today.replace(day=1)
        before_today_value = get_last_reading_before(start_of_day)
        today_latest_value = get_latest_reading_between(start_of_day, end_of_day)
        today_consumption = max(0, today_latest_value - before_today_value)

        # today_consumption = get_today_consumption(start_of_day, end_of_day)

        start_of_month_dt = timezone.make_aware(datetime(now.year, now.month, 1))
        month_consumption = get_monthly_consumption(start_of_month_dt)

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT COALESCE(SUM(ar.value), 0)
                FROM shift_mst sm
                LEFT JOIN asset_reading ar
                    ON ar.timestamp >= (DATE(sm.created_at) + sm.start_time)
                AND ar.timestamp <  (DATE(sm.created_at) + sm.end_time)
                WHERE DATE(sm.created_at) = %s
            """,
                [today],
            )
            shift_today_total = cursor.fetchone()[0]

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT COALESCE(SUM(ar.value), 0)
                FROM shift_mst sm
                LEFT JOIN asset_reading ar
                    ON ar.timestamp >= (DATE(sm.created_at) + sm.start_time)
                AND ar.timestamp <  (DATE(sm.created_at) + sm.end_time)
                WHERE DATE(sm.created_at) >= %s
            """,
                [start_of_month],
            )
            shift_month_total = cursor.fetchone()[0]

        with connection.cursor() as cursor:
            cursor.execute("SELECT DISTINCT shift_name FROM shift_mst")
            all_shifts = [row[0] for row in cursor.fetchall()]

        shiftwise = {f"shift_{s.lower().replace(' ', '_')}": 0 for s in all_shifts}

        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT sm.shift_name, COALESCE(SUM(ar.value), 0) as total
                FROM shift_mst sm
                LEFT JOIN asset_reading ar
                    ON ar.timestamp >= (DATE(sm.created_at) + sm.start_time)
                AND ar.timestamp <  (DATE(sm.created_at) + sm.end_time)
                WHERE DATE(sm.created_at) = %s
                GROUP BY sm.shift_name
            """,
                [today],
            )
            today_shifts = cursor.fetchall()

        for shift_name, total in today_shifts:
            shiftwise[f"shift_{shift_name.lower().replace(' ', '_')}"] = total or 0

        daily_consumption = get_daily_consumption(start_of_month)
        daily_data = [
            {"date": d["date"].isoformat(), "energy": round(d["total"], 2)}
            for d in daily_consumption
        ]

        start_date_30 = now - timedelta(days=30)
        daily_table = get_daily_energy_table(start_date_30)
        daily_table_rows = [
            {
                "date": row["date"].isoformat(),
                "energy_kwh": round(row["daily_total"], 2),
                "month_total_kwh": round(row["month_total"], 2),
                "cumulative_kwh": round(row["cumulative_total"], 2),
            }
            for row in daily_table
        ]

        shift_table = get_shiftwise_energy_table()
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

        return JsonResponse(
            {
                "today": {
                    "date": str(today),
                    "consumption_kwh": round(today_consumption, 2),
                },
                "month": {
                    "month": now.strftime("%Y-%m"),
                    "consumption_kwh": round(month_consumption, 2),
                },
                "shiftwise_summary": {
                    "today_consumption": shift_today_total,
                    "month_consumption": shift_month_total,
                    "shiftwise": shiftwise,
                },
                "daily_consumption": daily_data,
                "daily_energy_table": daily_table_rows,
                "shiftwise_energy_table": shift_table_rows,
            }
        )


class ShiftByPlant(APIView):
    def post(self, request, *args, **kwargs):
        plant_id = request.data.get("plant_id")
        if not plant_id:
            return JsonResponse(
                {"error": "Plant ID is required"}, status=status.HTTP_400_BAD_REQUEST
            )

        try:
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

            return JsonResponse({"shifts": shift_data}, status=status.HTTP_200_OK)

        except Exception as e:
            return JsonResponse(
                {"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class plantDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT plant_id, plant_name FROM plant_mst WHERE is_active = true ORDER BY plant_name ASC"
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)
