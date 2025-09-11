from django.utils import timezone
from datetime import datetime, time, timedelta
from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection
from dashboard.utils.energry_dashboard_utils import *
from rest_framework import status


class EnergyDashboardAPIView(APIView):
    
    def post(self, request):
        """
        Filtered energy dashboard (multi-shift + time period).
        
        Example body:
        {
            "shift_id": [77, 78],
            "period_type": "week",   # options: day, week, month, year, custom
            "start_date": "2025-09-01",
            "end_date": "2025-09-11"
        }
        """
        body = request.data
        shift_ids = body.get("shift_id", [])
        period_type = body.get("period_type", "day")  # default = today
        start_date = body.get("start_date")
        end_date = body.get("end_date")

        now = timezone.now().date()

        # ---- Time Period Handling ----
        if not start_date or not end_date:
            if period_type == "day":
                start_date = end_date = now
            elif period_type == "week":
                start_date = now - timedelta(days=now.weekday())  # Monday
                end_date = start_date + timedelta(days=6)
            elif period_type == "month":
                start_date = now.replace(day=1)
                # next month - 1 day
                next_month = (now.replace(day=28) + timedelta(days=4)).replace(day=1)
                end_date = next_month - timedelta(days=1)
            elif period_type == "year":
                start_date = date(now.year, 1, 1)
                end_date = date(now.year, 12, 31)
            else:
                # fallback custom: require user input
                raise ValueError("Custom range requires start_date and end_date")

        # Convert to datetime for queries
        # Ensure start_date / end_date are date objects
        if isinstance(start_date, str):
            start_date = datetime.strptime(start_date, "%Y-%m-%d").date()
        if isinstance(end_date, str):
            end_date = datetime.strptime(end_date, "%Y-%m-%d").date()

        start_dt = datetime.combine(start_date, time.min)
        end_dt = datetime.combine(end_date, time.max)

        # ---- SHIFT filter clause ----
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

        # ---- Daily Consumption (filtered by shifts & date range) ----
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
        daily_consumption = [{"date": r[0].isoformat(), "energy": round(r[1], 2)} for r in rows]

        # ---- Daily Energy Table ----
        sql_daily_table = f"""
            WITH daily AS (
                SELECT 
                    DATE(ar.timestamp) AS date,
                    SUM(ar.value) AS daily_total
                FROM asset_reading ar
                JOIN shift_mst sm ON DATE(ar.timestamp) = DATE(sm.created_at)
                WHERE ar.timestamp BETWEEN %s AND %s {shift_clause}
                GROUP BY DATE(ar.timestamp)
                ORDER BY DATE(ar.timestamp)
            ),
            cumulative AS (
                SELECT 
                    date,
                    daily_total,
                    SUM(daily_total) OVER (ORDER BY date) AS cumulative_total,
                    SUM(daily_total) OVER (PARTITION BY EXTRACT(MONTH FROM date)) AS month_total
                FROM daily
            )
            SELECT * FROM cumulative ORDER BY date;
        """
        with connection.cursor() as cursor:
            cursor.execute(sql_daily_table, [start_dt, end_dt] + shift_params)
            rows = cursor.fetchall()
            colnames = [desc[0] for desc in cursor.description]
        daily_energy_table = [dict(zip(colnames, row)) for row in rows]
        daily_energy_table = [
            {
                'date': row['date'].isoformat(),
                'energy_kwh': round(row['daily_total'], 2),
                'month_total_kwh': round(row['month_total'], 2),
                'cumulative_kwh': round(row['cumulative_total'], 2),
            }
            for row in daily_energy_table
        ]

        # ---- Shiftwise Energy Table ----
        sql_shift = f"""
            SELECT
                sm.id,
                DATE(sm.created_at) AS date,
                sm.shift_name,
                sm.start_time,
                sm.end_time,
                sm.energy,
                SUM(sm.energy) OVER (ORDER BY sm.created_at, sm.id) AS cumulative
            FROM shift_mst sm
            WHERE sm.created_at BETWEEN %s AND %s
            {shift_clause}
            ORDER BY sm.created_at, sm.id;
        """
        with connection.cursor() as cursor:
            cursor.execute(sql_shift, [start_dt, end_dt] + shift_params)
            rows = cursor.fetchall()
            colnames = [desc[0] for desc in cursor.description]
        shiftwise_energy_table = [dict(zip(colnames, row)) for row in rows]
        shiftwise_energy_table = [
            {
                "shift_id": row['id'],
                "date": row['date'].isoformat(),
                "shift": row['shift_name'],
                "start_time": str(row['start_time']),
                "end_time": str(row['end_time']),
                "energy_kwh": round(row['energy'], 2),
                "cumulative_kwh": round(row['cumulative'], 2),
            }
            for row in shiftwise_energy_table
        ]

        return JsonResponse({
            "filters": {
                "shift_id": shift_ids,
                "period_type": period_type,
                "start_date": str(start_date),
                "end_date": str(end_date)
            },
            "daily_consumption": daily_consumption,
            "daily_energy_table": daily_energy_table,
            "shiftwise_energy_table": shiftwise_energy_table
        })


    def get(self, request):
        now = timezone.now()
        today = timezone.localdate()
        start_of_day = datetime.combine(today, time.min)
        end_of_day = datetime.combine(today, time.max)
        start_of_month = today.replace(day=1)

        # ---- Today's consumption ----
        before_today_value = get_last_reading_before(start_of_day)
        today_latest_value = get_latest_reading_between(start_of_day, end_of_day)
        today_consumption = max(0, today_latest_value - before_today_value)

        # ---- Monthly consumption ----
        start_of_month_dt = timezone.make_aware(datetime(now.year, now.month, 1))
        month_consumption = get_monthly_consumption(start_of_month_dt)

        # ---- Shiftwise totals ----
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT COALESCE(SUM(energy), 0)
                FROM shift_mst
                WHERE DATE(created_at) = %s
            """, [today])
            shift_today_total = cursor.fetchone()[0]

        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT COALESCE(SUM(energy), 0)
                FROM shift_mst
                WHERE DATE(created_at) >= %s
            """, [start_of_month])
            shift_month_total = cursor.fetchone()[0]

        with connection.cursor() as cursor:
            cursor.execute("SELECT DISTINCT shift_name FROM shift_mst")
            all_shifts = [row[0] for row in cursor.fetchall()]

        shiftwise = {f"shift_{s.lower().replace(' ', '_')}": 0 for s in all_shifts}
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT shift_name, COALESCE(SUM(energy), 0) as total
                FROM shift_mst
                WHERE DATE(created_at) = %s
                GROUP BY shift_name
            """, [today])
            today_shifts = cursor.fetchall()
        for shift_name, total in today_shifts:
            shiftwise[f"shift_{shift_name.lower().replace(' ', '_')}"] = total or 0

        # ---- Daily consumption ----
        days = int(request.GET.get('days', 7))
        start_date = now - timedelta(days=days)
        start_date = start_date.replace(hour=0, minute=0, second=0, microsecond=0)

        daily_consumption = get_daily_consumption(start_date)
        daily_data = [
            {"date": d['date'].isoformat(), "energy": round(d['total'], 2)}
            for d in daily_consumption
        ]

        # ---- Daily energy table ----
        start_date_30 = now - timedelta(days=30)
        daily_table = get_daily_energy_table(start_date_30)
        daily_table_rows = [
            {
                'date': row['date'].isoformat(),
                'energy_kwh': round(row['daily_total'], 2),
                'month_total_kwh': round(row['month_total'], 2),
                'cumulative_kwh': round(row['cumulative_total'], 2),
            }
            for row in daily_table
        ]

        # ---- Shiftwise energy table ----
        shift_table = get_shiftwise_energy_table()
        shift_table_rows = [
            {
                "shift_id": row['id'],
                "date": row['date'].isoformat(),
                "shift": row['shift_name'],
                "start_time": str(row['start_time']),
                "end_time": str(row['end_time']),
                "energy_kwh": round(row['energy'], 2),
                "cumulative_kwh": round(row['cumulative'], 2),
            }
            for row in shift_table
        ]

        # ---- Final Response ----
        return JsonResponse({
            "today": {
                "date": str(today),
                "consumption_kwh": round(today_consumption, 2)
            },
            "month": {
                "month": now.strftime("%Y-%m"),
                "consumption_kwh": round(month_consumption, 2)
            },
            "shiftwise_summary": {
                "today_consumption": shift_today_total,
                "month_consumption": shift_month_total,
                "shiftwise": shiftwise
            },
            "daily_consumption": daily_data,
            "daily_energy_table": daily_table_rows,
            "shiftwise_energy_table": shift_table_rows,
        })


class ShiftByPlant(APIView):
    def post(self, request, *args, **kwargs):
        plant_id = request.data.get('plant_id')  # Get plant_id from request body

        if not plant_id:
            return JsonResponse({"error": "Plant ID is required"}, status=status.HTTP_400_BAD_REQUEST)

        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT id, shift_name
                    FROM shift_mst
                    WHERE plant = %s
                      AND is_active = true
                """, [plant_id])

                shifts = cursor.fetchall()

            shift_data = [
                {"shift_id": shift[0], "shift_name": shift[1]}
                for shift in shifts
            ]

            return JsonResponse({"shifts": shift_data}, status=status.HTTP_200_OK)

        except Exception as e:
            # Optionally log the error before returning
            return JsonResponse({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
        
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
