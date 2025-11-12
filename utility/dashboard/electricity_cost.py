from datetime import datetime, timedelta, date
from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection
import json
import calendar


class EnergyCostView(APIView):
    """
    Combined API for:
      1. Energy cost and production trends
      2. Renewable vs non-renewable usage
      3. Plant-level cost summary
    """

    def post(self, request, *args, **kwargs):
        try:
            body = json.loads(request.body.decode("utf-8"))
            period_type = body.get("period_type", "week").lower()

            today = datetime.now().date()

            # --- Common period handling ---
            if period_type == "day":
                start_date = today
                end_date = today
                group_by_cost = "DATE_TRUNC('hour', dr.timestamp)"
                group_by_usage = "DATE_TRUNC('hour', ar.timestamp)"
            elif period_type == "week":
                start_date = today - timedelta(days=today.weekday())  # Monday
                end_date = today
                group_by_cost = "DATE_TRUNC('day', dr.timestamp)"
                group_by_usage = "DATE_TRUNC('day', ar.timestamp)"
            elif period_type == "month":
                start_date = today.replace(day=1)
                last_day = calendar.monthrange(today.year, today.month)[1]
                end_date = today.replace(day=last_day)
                group_by_cost = "DATE_TRUNC('week', dr.timestamp)"
                group_by_usage = "DATE_TRUNC('week', ar.timestamp)"
            elif period_type == "year":
                start_date = date(today.year, 1, 1)
                end_date = today
                group_by_cost = "DATE_TRUNC('month', dr.timestamp)"
                group_by_usage = "DATE_TRUNC('month', ar.timestamp)"
            else:
                return JsonResponse(
                    {"error": "Invalid period_type. Use 'day', 'week', 'month', or 'year'."},
                    status=400
                )

            # ===========================================================
            # 🟩 1️⃣ ENERGY COST & PRODUCTION DATA
            # ===========================================================
            cost_query = f"""
                WITH energy_data AS (
                    SELECT
                        mm.id AS machine_id,
                        mm.machine_name,
                        {group_by_cost} AS period_date,
                        SUM(dr.value) AS total_energy_kwh
                    FROM asset_reading dr
                    JOIN device_parameter_mst dpm ON dr.device_parameter_id = dpm.id
                    JOIN device_mst dm ON dpm.device_id = dm.id
                    JOIN model_master mm ON dm.asset_id = mm.id
                    JOIN asset_parameter ap ON dpm.parameter_id = ap.id
                    WHERE ap.unit = 'kWh'
                    AND dr.timestamp::date BETWEEN %s AND %s
                    GROUP BY mm.id, mm.machine_name, period_date
                ),
                production_data AS (
                    SELECT
                        pc.machine_id,
                        {group_by_cost.replace("dr.", "pc.")} AS period_date,
                        MAX(pc.production_count) - MIN(pc.production_count) AS total_production
                    FROM ems_production_count pc
                    WHERE pc.timestamp::date BETWEEN %s AND %s
                    GROUP BY pc.machine_id, period_date
                )
                SELECT
                    e.machine_name,
                    e.period_date,
                    SUM(e.total_energy_kwh) AS total_energy,
                    COALESCE(SUM(p.total_production), 0) AS total_production,
                    SUM(e.total_energy_kwh) * es.cost_per_unit AS total_cost,
                    CASE 
                        WHEN COALESCE(SUM(p.total_production), 0) > 0 
                        THEN (SUM(e.total_energy_kwh) * es.cost_per_unit) / SUM(p.total_production)
                        ELSE 0 
                    END AS cost_per_unit_production
                FROM energy_data e
                LEFT JOIN production_data p 
                    ON p.machine_id = e.machine_id AND p.period_date = e.period_date
                CROSS JOIN energy_sources es
                WHERE es.id = 1  -- Electricity
                GROUP BY e.machine_name, e.period_date, es.cost_per_unit
                ORDER BY e.period_date;
            """
            with connection.cursor() as cursor:
                cursor.execute(cost_query, [start_date, end_date, start_date, end_date])
                cost_columns = [col[0] for col in cursor.description]
                cost_rows = [dict(zip(cost_columns, row)) for row in cursor.fetchall()]

            # --- Format cost/production trend data ---
            formatted_cost_data = []
            if period_type == "day":
                group_label = lambda r: r["period_date"].strftime("%H:00")
            elif period_type == "week":
                group_label = lambda r: r["period_date"].strftime("%A")
            elif period_type == "month":
                group_label = lambda r: f"Week {r['period_date'].isocalendar()[1] - start_date.isocalendar()[1] + 1}"
            else:
                group_label = lambda r: r["period_date"].strftime("%b")

            agg = {}
            for row in cost_rows:
                key = group_label(row)
                agg.setdefault(key, {"total_cost": 0, "total_production": 0})
                agg[key]["total_cost"] += float(row["total_cost"])
                agg[key]["total_production"] += int(row["total_production"])

            for k, v in agg.items():
                formatted_cost_data.append({
                    "period": k,
                    "total_cost": round(v["total_cost"], 2),
                    "total_production": v["total_production"]
                })

            # ===========================================================
            # 🟧 2️⃣ PLANT COST SUMMARY
            # ===========================================================
            plant_query = """
                SELECT 
                    pm.plant_id,
                    pm.plant_name,
                    SUM(ar.value * es.cost_per_unit) AS total_cost
                FROM asset_reading ar
                JOIN device_parameter_mst dpm ON ar.device_parameter_id = dpm.id
                JOIN device_mst dm ON dpm.device_id = dm.id
                JOIN model_master mm ON dm.asset_id = mm.id
                JOIN plant_mst pm ON mm.model_plant = pm.plant_id
                JOIN asset_parameter ap ON dpm.parameter_id = ap.id
                CROSS JOIN energy_sources es
                WHERE ap.unit = 'kWh'
                AND es.id = 1
                AND ar.timestamp::date BETWEEN %s AND %s
                GROUP BY pm.plant_id, pm.plant_name
                ORDER BY total_cost DESC;
            """
            with connection.cursor() as cursor:
                cursor.execute(plant_query, [start_date, end_date])
                cols = [col[0] for col in cursor.description]
                plant_rows = [dict(zip(cols, row)) for row in cursor.fetchall()]

            total_cost_all = sum(float(p["total_cost"]) for p in plant_rows)
            for p in plant_rows:
                p["percentage"] = round((float(p["total_cost"]) / total_cost_all) * 100, 2) if total_cost_all > 0 else 0

            highest_plant = max(plant_rows, key=lambda x: x["total_cost"], default=None)

            # ===========================================================
            # 🟦 3️⃣ RENEWABLE VS NON-RENEWABLE SPLIT
            # ===========================================================
            renewable_query = f"""
                SELECT
                    {group_by_usage} AS period_date,
                    SUM(CASE WHEN es.is_renewable THEN ar.value ELSE 0 END) AS renewable_energy,
                    SUM(CASE WHEN NOT es.is_renewable THEN ar.value ELSE 0 END) AS non_renewable_energy,
                    SUM(ar.value) AS total_energy
                FROM asset_reading ar
                JOIN device_parameter_mst dpm ON ar.device_parameter_id = dpm.id
                JOIN device_mst dm ON dpm.device_id = dm.id
                JOIN model_master mm ON dm.asset_id = mm.id
                JOIN energy_sources es ON LOWER(mm.machine_name) = LOWER(es.name)
                JOIN asset_parameter ap ON dpm.parameter_id = ap.id
                WHERE ar.timestamp::date BETWEEN %s AND %s
                AND ap.unit = 'kWh'
                GROUP BY period_date
                ORDER BY period_date;
            """

            with connection.cursor() as cursor:
                cursor.execute(renewable_query, [start_date, end_date])
                rows = cursor.fetchall()

            renewable_data = []
            total_renew = total_nonrenew = total_all = 0

            for row in rows:
                period_date, renew, nonrenew, total = row
                renew = renew or 0
                nonrenew = nonrenew or 0
                total = total or 0
                total_renew += renew
                total_nonrenew += nonrenew
                total_all += total

                if total > 0:
                    renew_pct = round((renew / total) * 100, 2)
                    nonrenew_pct = round((nonrenew / total) * 100, 2)
                else:
                    renew_pct = nonrenew_pct = 0

                if period_type == "day":
                    label = period_date.strftime("%H:%M")
                elif period_type == "week":
                    label = period_date.strftime("%A")
                elif period_type == "month":
                    label = f"Week {period_date.isocalendar()[1] - start_date.isocalendar()[1] + 1}"
                else:
                    label = period_date.strftime("%b")

                renewable_data.append({
                    "period": label,
                    "renewable": round(renew, 2),
                    "non_renewable": round(nonrenew, 2),
                    "renewable_percent": renew_pct,
                    "non_renewable_percent": nonrenew_pct,
                    "total": round(total, 2)
                })

            current_renew_pct = round((total_renew / total_all) * 100, 2) if total_all > 0 else 0

            # ===========================================================
            # ✅ FINAL RESPONSE
            # ===========================================================
            return JsonResponse({
                "period_type": period_type,
                "start_date": str(start_date),
                "end_date": str(end_date),

                "cost_production_data": formatted_cost_data,

                "plant_summary": {
                    "total_cost": round(total_cost_all, 2),
                    "highest_plant": highest_plant,
                    "plants": plant_rows
                },

                "renewable_summary": {
                    "chart_title": "Renewable Energy Usage",
                    "description": f"{period_type.capitalize()} renewable vs non-renewable",
                    "target": 60,
                    "current_renewable": current_renew_pct,
                    "data": renewable_data
                }
            }, safe=False, status=200)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)

        
        
        
        
from datetime import datetime, timedelta, date
from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection
import json
import calendar


class EnergyUsageSplitView(APIView):
    """
    API to return renewable vs non-renewable energy usage
    grouped by day/week/month/year
    """

    def post(self, request, *args, **kwargs):
        try:
            body = json.loads(request.body.decode("utf-8"))
            period_type = body.get("period_type", "week").lower()

            today = datetime.now().date()

            # --- Determine date range & grouping ---
            if period_type == "day":
                start_date = today
                end_date = today
                group_by = "DATE_TRUNC('hour', ar.timestamp)"
            elif period_type == "week":
                start_date = today - timedelta(days=today.weekday())
                end_date = today
                group_by = "DATE_TRUNC('day', ar.timestamp)"
            elif period_type == "month":
                start_date = today.replace(day=1)
                last_day = calendar.monthrange(today.year, today.month)[1]
                end_date = today.replace(day=last_day)
                group_by = "DATE_TRUNC('week', ar.timestamp)"
            elif period_type == "year":
                start_date = date(today.year, 1, 1)
                end_date = today
                group_by = "DATE_TRUNC('month', ar.timestamp)"
            else:
                return JsonResponse({"error": "Invalid period_type. Use 'day', 'week', 'month', or 'year'."}, status=400)

            # --- Main Query ---
            query = f"""
                SELECT
                    {group_by} AS period_date,
                    SUM(CASE WHEN es.is_renewable THEN ar.value ELSE 0 END) AS renewable_energy,
                    SUM(CASE WHEN NOT es.is_renewable THEN ar.value ELSE 0 END) AS non_renewable_energy,
                    SUM(ar.value) AS total_energy
                FROM asset_reading ar
                JOIN device_parameter_mst dpm ON ar.device_parameter_id = dpm.id
                JOIN device_mst dm ON dpm.device_id = dm.id
                JOIN model_master mm ON dm.asset_id = mm.id
                JOIN energy_sources es ON LOWER(mm.machine_name) = LOWER(es.name)  -- ✅ match by name
                JOIN asset_parameter ap ON dpm.parameter_id = ap.id
                WHERE ar.timestamp::date BETWEEN %s AND %s
                AND ap.unit = 'kWh'
                GROUP BY period_date
                ORDER BY period_date;

            """

            with connection.cursor() as cursor:
                cursor.execute(query, [start_date, end_date])
                rows = cursor.fetchall()

            formatted_data = []
            total_renewable = total_nonrenewable = total_all = 0

            for row in rows:
                period_date, renewable, non_renewable, total = row
                renewable = renewable or 0
                non_renewable = non_renewable or 0
                total = total or 0

                total_renewable += renewable
                total_nonrenewable += non_renewable
                total_all += total

                if total > 0:
                    renewable_pct = round((renewable / total) * 100, 2)
                    non_renewable_pct = round((non_renewable / total) * 100, 2)
                else:
                    renewable_pct = non_renewable_pct = 0

                # Label formatting
                if period_type == "day":
                    period_label = period_date.strftime("%H:%M")
                elif period_type == "week":
                    period_label = period_date.strftime("%A")
                elif period_type == "month":
                    period_label = f"Week {period_date.isocalendar()[1] - start_date.isocalendar()[1] + 1}"
                else:
                    period_label = period_date.strftime("%b")

                formatted_data.append({
                    "period": period_label,
                    "renewable": round(renewable, 2),
                    "non_renewable": round(non_renewable, 2),
                    "renewable_percent": renewable_pct,
                    "non_renewable_percent": non_renewable_pct,
                    "total": round(total, 2)
                })

            # --- Calculate overall renewable percentage ---
            if total_all > 0:
                current_renewable_pct = round((total_renewable / total_all) * 100, 2)
            else:
                current_renewable_pct = 0

            # --- Response ---
            return JsonResponse({
                "chart_title": "Renewable Energy Usage",
                "description": "Weekly renewable vs non-renewable",
                "target": 60,
                "current_renewable": current_renewable_pct,
                "data": formatted_data
            }, safe=False, status=200)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)
        
        
        
        
        
        
        
     
        
        

# from datetime import datetime, timedelta, date
# from django.db import connection
# from django.http import JsonResponse
# from rest_framework.views import APIView
# import traceback


# class ElectricityCostDashboardAPIView(APIView):
#     """
#     Dashboard API for Electricity Cost Summary with time-period filter.
#     """

#     def post(self, request):
#         try:
#             # --- 1️⃣ Read filter from request body ---
#             time_period = request.data.get("time_period", "month")  # options: day/week/month/year

#             today = datetime.now().date()

#             # --- 2️⃣ Calculate date range ---
#             if time_period == "day":
#                 start_date = today
#             elif time_period == "week":
#                 start_date = today - timedelta(days=today.weekday())  # Monday of this week
#             elif time_period == "year":
#                 start_date = date(today.year, 1, 1)
#             else:  # Default to this month
#                 start_date = date(today.year, today.month, 1)

#             # --- 3️⃣ Total Electricity Consumption (kWh) ---
#             sql_kwh = """
#                 SELECT COALESCE(SUM(value), 0)
#                 FROM asset_reading
#                 WHERE parameter_id = (
#                     SELECT id FROM asset_parameter
#                     WHERE unit = 'kWh' AND is_active = TRUE
#                     LIMIT 1
#                 )
#                 AND timestamp >= %s
#                 AND timestamp < %s
#             """
#             with connection.cursor() as cursor:
#                 cursor.execute(sql_kwh, [start_date, today + timedelta(days=1)])
#                 total_kwh = float(cursor.fetchone()[0] or 0.0)

#             # --- 4️⃣ Get Electricity cost_per_unit ---
#             sql_cost = """
#                 SELECT cost_per_unit FROM energy_sources 
#                 WHERE name ILIKE 'Electricity' LIMIT 1
#             """
#             with connection.cursor() as cursor:
#                 cursor.execute(sql_cost)
#                 row = cursor.fetchone()
#                 cost_per_unit = float(row[0]) if row else 0.0

#             # --- 5️⃣ Compute KPI values ---
#             total_cost = total_kwh * cost_per_unit
#             renewable_energy_percent = 38.0  # Example static value; replace with real data later
#             co2_emission_tons = (total_kwh * 0.82) / 1000  # kg to tons
#             avg_cost_per_unit = total_cost / total_kwh if total_kwh > 0 else 0.0

#             # --- 6️⃣ Build Response ---
#             return JsonResponse({
#                 "status": "success",
#                 "filters": {
#                     "time_period": time_period,
#                     "start_date": str(start_date),
#                     "end_date": str(today)
#                 },
#                 "data": {
#                     "total_cost": round(total_cost, 2),
#                     "renewable_energy_percent": renewable_energy_percent,
#                     "co2_emission_tons": round(co2_emission_tons, 2),
#                     "cost_per_unit": round(avg_cost_per_unit, 2),
#                     "total_consumption_kwh": round(total_kwh, 2)
#                 }
#             }, status=200)

#         except Exception as e:
#             return JsonResponse({
#                 "status_code": 500,
#                 "status": "false",
#                 "error": str(e),
#                 "traceback": traceback.format_exc()
#             }, status=500)
# views.py
