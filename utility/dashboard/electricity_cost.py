from datetime import datetime, timedelta, date
from django.db import connection
from django.http import JsonResponse
from rest_framework.views import APIView
import traceback


class ElectricityCostDashboardAPIView(APIView):
    """
    Dashboard API for Electricity Cost Summary with time-period filter.
    """

    def post(self, request):
        try:
            # --- 1️⃣ Read filter from request body ---
            time_period = request.data.get("time_period", "month")  # options: day/week/month/year

            today = datetime.now().date()

            # --- 2️⃣ Calculate date range ---
            if time_period == "day":
                start_date = today
            elif time_period == "week":
                start_date = today - timedelta(days=today.weekday())  # Monday of this week
            elif time_period == "year":
                start_date = date(today.year, 1, 1)
            else:  # Default to this month
                start_date = date(today.year, today.month, 1)

            # --- 3️⃣ Total Electricity Consumption (kWh) ---
            sql_kwh = """
                SELECT COALESCE(SUM(value), 0)
                FROM asset_reading
                WHERE parameter_id = (
                    SELECT id FROM asset_parameter
                    WHERE unit = 'kWh' AND is_active = TRUE
                    LIMIT 1
                )
                AND timestamp >= %s
                AND timestamp < %s
            """
            with connection.cursor() as cursor:
                cursor.execute(sql_kwh, [start_date, today + timedelta(days=1)])
                total_kwh = float(cursor.fetchone()[0] or 0.0)

            # --- 4️⃣ Get Electricity cost_per_unit ---
            sql_cost = """
                SELECT cost_per_unit FROM energy_sources 
                WHERE name ILIKE 'Electricity' LIMIT 1
            """
            with connection.cursor() as cursor:
                cursor.execute(sql_cost)
                row = cursor.fetchone()
                cost_per_unit = float(row[0]) if row else 0.0

            # --- 5️⃣ Compute KPI values ---
            total_cost = total_kwh * cost_per_unit
            renewable_energy_percent = 38.0  # Example static value; replace with real data later
            co2_emission_tons = (total_kwh * 0.82) / 1000  # kg to tons
            avg_cost_per_unit = total_cost / total_kwh if total_kwh > 0 else 0.0

            # --- 6️⃣ Build Response ---
            return JsonResponse({
                "status": "success",
                "filters": {
                    "time_period": time_period,
                    "start_date": str(start_date),
                    "end_date": str(today)
                },
                "data": {
                    "total_cost": round(total_cost, 2),
                    "renewable_energy_percent": renewable_energy_percent,
                    "co2_emission_tons": round(co2_emission_tons, 2),
                    "cost_per_unit": round(avg_cost_per_unit, 2),
                    "total_consumption_kwh": round(total_kwh, 2)
                }
            }, status=200)

        except Exception as e:
            return JsonResponse({
                "status_code": 500,
                "status": "false",
                "error": str(e),
                "traceback": traceback.format_exc()
            }, status=500)
