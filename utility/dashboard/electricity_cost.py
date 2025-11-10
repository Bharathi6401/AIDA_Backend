from datetime import datetime
from django.db import connection
from django.http import JsonResponse
from rest_framework.views import APIView
import traceback


class ElectricityCostDashboardAPIView(APIView):
    """
    Dashboard API for Electricity Cost Summary.
    """

    def get(self, request):
        try:
            # --- Define date range (this month) ---
            today = datetime.now().date()
            start_of_month = today.replace(day=1)

            # --- 1️⃣ Total Electricity Consumption (kWh) ---
            sql_kwh = """
                SELECT COALESCE(SUM(value), 0)
                FROM asset_reading
                WHERE parameter_id = (
                    SELECT id FROM asset_parameter
                    WHERE unit = 'kWh' AND is_active = TRUE
                    LIMIT 1
                )
                AND timestamp >= %s
            """
            with connection.cursor() as cursor:
                cursor.execute(sql_kwh, [start_of_month])
                total_kwh = float(cursor.fetchone()[0] or 0.0)

            # --- 2️⃣ Get cost_per_unit for electricity ---
            sql_cost = "SELECT cost_per_unit FROM energy_sources WHERE name = 'Electricity' LIMIT 1"
            with connection.cursor() as cursor:
                cursor.execute(sql_cost)
                row = cursor.fetchone()
                cost_per_unit = float(row[0]) if row else 0.0

            # --- 3️⃣ Compute totals ---
            total_cost = total_kwh * cost_per_unit
            renewable_energy_percent = 38.0  # Placeholder
            co2_emission_tons = (total_kwh * 0.82) / 1000  # kg to tons
            avg_cost_per_unit = total_cost / total_kwh if total_kwh > 0 else 0.0

            # --- 4️⃣ Build JSON Response ---
            return JsonResponse({
                "status": "success",
                "data": {
                    "total_cost": round(total_cost, 2),
                    "renewable_energy_percent": renewable_energy_percent,
                    "co2_emission_tons": round(co2_emission_tons, 2),
                    "cost_per_unit": round(avg_cost_per_unit, 2),
                    "total_consumption_kwh": round(total_kwh, 2),
                    "period_start": str(start_of_month),
                    "period_end": str(today)
                }
            })

        except Exception as e:
            return JsonResponse({
                "status_code": 500,
                "status": "false",
                "error": str(e),
                "traceback": traceback.format_exc()
            }, status=500)
