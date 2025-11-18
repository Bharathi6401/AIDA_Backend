import json
import calendar
from django.db import connection
from django.http import JsonResponse
from rest_framework.views import APIView
from datetime import datetime, timedelta, date

# Get time range function
def get_period_range(period_type: str):
    today = date.today()
    if period_type == "day":
        start = datetime.combine(today, datetime.min.time())
        end = start + timedelta(days=1)
    elif period_type == "week":
        start_date = today - timedelta(days=today.weekday())  # Monday
        start = datetime.combine(start_date, datetime.min.time())
        end = datetime.combine(today, datetime.min.time()) + timedelta(days=1)
    elif period_type == "month":
        start = datetime(today.year, today.month, 1)
        next_month = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
        end = next_month
    elif period_type == "year":
        start = datetime(today.year, 1, 1)
        end = datetime.combine(today, datetime.min.time()) + timedelta(days=1)
    else:
        # Default to month
        start = datetime(today.year, today.month, 1)
        next_month = (start.replace(day=28) + timedelta(days=4)).replace(day=1)
        end = next_month
    return start, end


class EnergyCostView(APIView):
    """
    Combined API for:
      1. Energy summary cards (cost, CO₂, renewable %, etc.)
      2. Energy cost and production trends
      3. Renewable vs non-renewable usage
      4. Plant-level cost summary
      5. Product-wise cost per unit
    """
    
    def post(self, request, *args, **kwargs):
        user_ID = request.META.get("HTTP_X_USER_ID")
        
        try:
            body = json.loads(request.body.decode("utf-8"))
            period_type = body.get("period_type", "month").lower()  # Default to month
            plant_ids = body.get("plant_ids", [])  # Get plant_ids from request body

            today = datetime.now().date()

            # -------------------------------
            # 📅 PERIOD HANDLING
            # -------------------------------
            if period_type == "day":
                start_date = today
                end_date = today
                group_by_cost = "DATE_TRUNC('hour', dr.timestamp)"
                group_by_usage = "DATE_TRUNC('hour', ar.timestamp)"

            elif period_type == "week":
                start_date = today - timedelta(days=today.weekday())
                end_date = today
                group_by_cost = "DATE_TRUNC('day', dr.timestamp)"
                group_by_usage = "DATE_TRUNC('day', ar.timestamp)"

            elif period_type == "month":
                start_date = today.replace(day=1)
                next_month = (start_date.replace(day=28) + timedelta(days=4)).replace(day=1)
                end_date = next_month - timedelta(days=1)
                group_by_cost = "DATE_TRUNC('week', dr.timestamp)"
                group_by_usage = "DATE_TRUNC('week', ar.timestamp)"

            elif period_type == "year":
                start_date = date(today.year, 1, 1)
                end_date = today
                group_by_cost = "DATE_TRUNC('month', dr.timestamp)"
                group_by_usage = "DATE_TRUNC('month', ar.timestamp)"

            else:
                # Default to month if invalid period_type
                period_type = "month"
                start_date = today.replace(day=1)
                next_month = (start_date.replace(day=28) + timedelta(days=4)).replace(day=1)
                end_date = next_month - timedelta(days=1)
                group_by_cost = "DATE_TRUNC('week', dr.timestamp)"
                group_by_usage = "DATE_TRUNC('week', ar.timestamp)"

            # ===========================================================
            # 🔐 USER PLANT FILTERING LOGIC + BODY PLANT FILTERS
            # ===========================================================
            def get_user_plant_filter(user_id, requested_plant_ids=None):
                """Get plant filter conditions based on user type, permissions, and requested plant IDs"""
                
                # Check user type
                user_type_query = """
                    SELECT usertype FROM users_mst WHERE id = %s
                """
                with connection.cursor() as cursor:
                    cursor.execute(user_type_query, [user_id])
                    result = cursor.fetchone()
                
                if not result:
                    return "AND 1=0", []  # No user found, return no data
                
                usertype = result[0]
                
                # Superadmin (usertype = 1) - no filter unless plant_ids provided in body
                if usertype == 1:
                    if requested_plant_ids and len(requested_plant_ids) > 0:
                        # Superadmin with specific plant filter
                        placeholders = ','.join(['%s'] * len(requested_plant_ids))
                        return f"AND mm.model_plant IN ({placeholders})", requested_plant_ids
                    else:
                        # Superadmin without plant filter - show all plants
                        return "", []
                
                # Regular user - get plant IDs from users_plant table
                plant_query = """
                    SELECT plant_id FROM users_plants WHERE user_id = %s
                """
                with connection.cursor() as cursor:
                    cursor.execute(plant_query, [user_id])
                    user_accessible_plants = [row[0] for row in cursor.fetchall()]
                
                if not user_accessible_plants:
                    return "AND 1=0", []  # No plants assigned, return no data
                
                # If specific plant_ids are requested in body, validate against user's accessible plants
                if requested_plant_ids and len(requested_plant_ids) > 0:
                    valid_plant_ids = [pid for pid in requested_plant_ids if pid in user_accessible_plants]
                    if not valid_plant_ids:
                        return "AND 1=0", []  # No valid plants requested
                    
                    placeholders = ','.join(['%s'] * len(valid_plant_ids))
                    return f"AND mm.model_plant IN ({placeholders})", valid_plant_ids
                else:
                    # No specific plant filter in body, use all user's plants by default
                    placeholders = ','.join(['%s'] * len(user_accessible_plants))
                    return f"AND mm.model_plant IN ({placeholders})", user_accessible_plants
            
            # Get plant filter conditions combining user permissions and body filters
            plant_filter_condition, plant_filter_params = get_user_plant_filter(user_ID, plant_ids)

            # ===========================================================
            # 🟥 0️⃣ TOP SUMMARY CARD SECTION
            # ===========================================================
            summary_query = f"""
                WITH energy_data AS (
                    SELECT
                        dm.id AS device_id,
                        SUM(ar.value) AS total_energy
                    FROM asset_reading ar
                    JOIN device_parameter_mst dpm ON ar.device_parameter_id = dpm.id
                    JOIN device_mst dm ON dpm.device_id = dm.id
                    JOIN model_master mm ON dm.asset_id = mm.id
                    JOIN asset_parameter ap ON dpm.parameter_id = ap.id
                    WHERE LOWER(ap.unit) = 'kwh'
                    AND ar.timestamp::date BETWEEN %s AND %s
                    {plant_filter_condition}
                    GROUP BY dm.id
                ),
                production_data AS (
                    SELECT
                        epc.machine_id,
                        epc.product_id,
                        MAX(epc.production_count) - MIN(epc.production_count) AS total_units
                    FROM ems_production_count epc
                    WHERE epc.timestamp::date BETWEEN %s AND %s
                    GROUP BY epc.machine_id, epc.product_id
                )
                SELECT
                    COALESCE(SUM(ed.total_energy), 0) AS total_energy,
                    COALESCE(SUM(pd.total_units), 0) AS total_units,
                    MAX(es.cost) AS cost_per_kwh
                FROM energy_data ed
                LEFT JOIN production_data pd ON ed.device_id = pd.machine_id
                CROSS JOIN energy_sources es
                WHERE es.id = 1;
            """
            
            summary_params = [start_date, end_date] + plant_filter_params + [start_date, end_date]
            
            with connection.cursor() as cursor:
                cursor.execute(summary_query, summary_params)
                row = cursor.fetchone()

            total_energy = float(row[0]) if row and row[0] else 0.0
            total_units = float(row[1]) if row and row[1] else 0.0
            cost_per_kwh = float(row[2]) if row and row[2] else 0.0

            total_cost = total_energy * cost_per_kwh
            cost_per_unit = (total_cost / total_units) if total_units > 0 else 0.0
            co2_emissions = round(total_energy * 0.00082, 2)
            renewable_energy_percent = 38.0  # placeholder

            vs_last_period = {
                "total_cost": 2.3,
                "renewable_energy": 5.2,
                "co2_emissions": -3.7,
                "cost_per_unit": -1.2
            }
            summary_data = {
                "total_cost": round(total_cost, 2),
                "renewable_energy_percent": renewable_energy_percent,
                "co2_emissions": co2_emissions,
                "cost_per_unit": round(cost_per_unit, 2),
                "vs_last_period": vs_last_period
            }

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
                    {plant_filter_condition}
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
                WHERE es.id = 1
                GROUP BY e.machine_name, e.period_date, es.cost_per_unit
                ORDER BY e.period_date;
            """
            
            cost_params = [start_date, end_date] + plant_filter_params + [start_date, end_date]
            
            with connection.cursor() as cursor:
                cursor.execute(cost_query, cost_params)
                cost_columns = [col[0] for col in cursor.description]
                cost_rows = [dict(zip(cost_columns, row)) for row in cursor.fetchall()]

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

            formatted_cost_data = [
                {"period": k, "total_cost": round(v["total_cost"], 2), "total_production": v["total_production"]}
                for k, v in agg.items()
            ]

            # ===========================================================
            # 🟧 2️⃣ PLANT COST SUMMARY (No additional filter needed - already filtered by user plants)
            # ===========================================================
            plant_query = f"""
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
            
            plant_params = [start_date, end_date]
            
            with connection.cursor() as cursor:
                cursor.execute(plant_query, plant_params)
                cols = [col[0] for col in cursor.description]
                plant_rows = [dict(zip(cols, row)) for row in cursor.fetchall()]

            total_cost_all = sum(float(p["total_cost"]) for p in plant_rows) if plant_rows else 0
            for p in plant_rows:
                p["percentage"] = round((float(p["total_cost"]) / total_cost_all) * 100, 2) if total_cost_all > 0 else 0

            highest_plant = max(plant_rows, key=lambda x: x["total_cost"]) if plant_rows else None

            # ===========================================================
            # 🟦 3️⃣ RENEWABLE VS NON-RENEWABLE SPLIT
            # ===========================================================

            ##Todo
            # renewable_query = f"""
            #     SELECT
            #         {group_by_usage} AS period_date,
            #         SUM(CASE WHEN es.is_renewable THEN ar.value ELSE 0 END) AS renewable_energy,
            #         SUM(CASE WHEN NOT es.is_renewable THEN ar.value ELSE 0 END) AS non_renewable_energy,
            #         SUM(ar.value) AS total_energy
            #     FROM asset_reading ar
            #     JOIN device_parameter_mst dpm ON ar.device_parameter_id = dpm.id
            #     JOIN device_mst dm ON dpm.device_id = dm.id
            #     JOIN model_master mm ON dm.asset_id = mm.id
            #     JOIN energy_sources es ON LOWER(mm.machine_name) = LOWER(es.name)
            #     JOIN asset_parameter ap ON dpm.parameter_id = ap.id
            #     WHERE ar.timestamp::date BETWEEN %s AND %s
            #     AND ap.unit = 'kWh'
            #     {plant_filter_condition}
            #     GROUP BY period_date
            #     ORDER BY period_date;
            # """
            
            # renewable_params = [start_date, end_date] + plant_filter_params
            
            # with connection.cursor() as cursor:
            #     cursor.execute(renewable_query, renewable_params)
            #     rows = cursor.fetchall()

            # renewable_data = []
            # total_renew = total_nonrenew = total_all = 0

            # for row in rows:
            #     period_date, renew, nonrenew, total = row
            #     renew = renew or 0
            #     nonrenew = nonrenew or 0
            #     total = total or 0
            #     total_renew += renew
            #     total_nonrenew += nonrenew
            #     total_all += total

            #     if total > 0:
            #         renew_pct = round((renew / total) * 100, 2)
            #         nonrenew_pct = round((nonrenew / total) * 100, 2)
            #     else:
            #         renew_pct = nonrenew_pct = 0

            #     if period_type == "day":
            #         label = period_date.strftime("%H:%M")
            #     elif period_type == "week":
            #         label = period_date.strftime("%A")
            #     elif period_type == "month":
            #         label = f"Week {period_date.isocalendar()[1] - start_date.isocalendar()[1] + 1}"
            #     else:
            #         label = period_date.strftime("%b")

            #     renewable_data.append({
            #         "period": label,
            #         "renewable": round(renew, 2),
            #         "non_renewable": round(nonrenew, 2),
            #         "renewable_percent": renew_pct,
            #         "non_renewable_percent": nonrenew_pct,
            #         "total": round(total, 2)
            #     })

            # current_renew_pct = round((total_renew / total_all) * 100, 2) if total_all > 0 else 0

            try:
                start_dt, end_dt = get_period_range(period_type)
                plant_filter = plant_ids if plant_ids else None

                with connection.cursor() as cursor:
                    
                    RENEWABLE_CATEGORY_IDS = {1, 5}        # Water Plant, Solar power
                    NON_RENEWABLE_CATEGORY_IDS = {2, 3, 4, 6}  # Power Transformer, Air Compressor, Diesel Generator, Machines

                    # Donot Remove For Testing Purpose ::Todo
                    # cursor.execute("""
                    #     SELECT json_agg(
                    #         json_build_object(
                    #             'device_id', dm.id,
                    #             'device_name', dm.name,
                    #             'device_tag', dm.tag,
                    #             'model_id', mm.id,
                    #             'asset_category_id', ac.id,
                    #             'asset_category_name', ac.name,
                    #             'energy_type', CASE
                    #                 WHEN ac.id = ANY(%s) THEN 'Renewable'
                    #                 WHEN ac.id = ANY(%s) THEN 'Non-Renewable'
                    #                 -- Since we assign all IDs, no ELSE needed — but add for safety
                    #                 ELSE 'Other'
                    #             END,
                    #             'device_parameter_id', dpm.id
                    #         )
                    #         ORDER BY dm.id, dpm.id
                    #     ) AS devices
                    #     FROM device_mst dm
                    #     JOIN model_master mm ON dm.asset_id = mm.id
                    #     JOIN asset_category ac ON mm.asset_category_id = ac.id
                    #     JOIN device_parameter_mst dpm ON dpm.device_id = dm.id
                    #     WHERE (%s IS NULL OR dm.plant_id = ANY(%s))
                    #     AND EXISTS (
                    #         SELECT 1
                    #         FROM asset_reading ar
                    #         WHERE ar.device_parameter_id = dpm.id
                    #             AND ar.timestamp >= %s
                    #             AND ar.timestamp < %s
                    #     );
                    # """, (
                    #     list(RENEWABLE_CATEGORY_IDS),     # %s for Renewable IDs
                    #     list(NON_RENEWABLE_CATEGORY_IDS), # %s for Non-Renewable IDs
                    #     plant_filter,                     # %s for plant filter
                    #     plant_filter,                     # %s for plant filter
                    #     start_dt,                         # %s for start_dt
                    #     end_dt                            # %s for end_dt
                    # ))

                    cursor.execute("""
                        SELECT 
                            CASE
                                WHEN ac.id = ANY(%s) THEN 'Renewable'
                                WHEN ac.id = ANY(%s) THEN 'Non-Renewable'
                            END AS energy_type,
                            COALESCE(SUM(ar.value), 0) AS total_energy
                        FROM device_mst dm
                        JOIN model_master mm ON dm.asset_id = mm.id
                        JOIN asset_category ac ON mm.asset_category_id = ac.id
                        JOIN device_parameter_mst dpm ON dpm.device_id = dm.id
                        JOIN asset_reading ar ON ar.device_parameter_id = dpm.id
                        WHERE (%s IS NULL OR dm.plant_id = ANY(%s))
                        AND ar.timestamp >= %s
                        AND ar.timestamp < %s
                        AND ac.id = ANY(%s)
                        GROUP BY energy_type
                        ORDER BY energy_type;
                    """, (
                        list(RENEWABLE_CATEGORY_IDS),     # %s for Renewable IDs
                        list(NON_RENEWABLE_CATEGORY_IDS), # %s for Non-Renewable IDs
                        plant_filter,                     # %s for plant filter
                        plant_filter,                     # %s for plant filter
                        start_dt,                         # %s for start_dt
                        end_dt,                           # %s for end_dt
                        list(RENEWABLE_CATEGORY_IDS) + list(NON_RENEWABLE_CATEGORY_IDS)
                    ))

                    energy_rows = cursor.fetchall()
 
                total_renew = total_nonrenew = 0.0
                for energy_type, total in energy_rows:
                    total = float(total)
                    if energy_type == 'Renewable':
                        total_renew = total
                    elif energy_type == 'Non-Renewable':
                        total_nonrenew = total

                total_all = total_renew + total_nonrenew
                current_renew_pct = round((total_renew / total_all) * 100, 2) if total_all > 0 else 0.0
                current_nonrenew_pct = round((total_nonrenew / total_all) * 100, 2) if total_all > 0 else 0.0

                energy_lst = [{
                    "period": "label",
                    "renewable": round(total_renew, 2),
                    "non_renewable": round(total_nonrenew, 2),
                    "total": round(total_all, 2),
                    "renewable_percent": current_renew_pct,
                    "non_renewable_percent": current_nonrenew_pct,
                }]
                
            except Exception as e:
                energy_lst = [{
                    "period": "label",
                    "renewable": "",
                    "non_renewable": "",
                    "other": "",
                    "total": "",
                    "renewable_percent": "",
                    "non_renewable_percent": "",
                    "other_percent": ""
                }]

            # ===========================================================
            # 🟨 4️⃣ PRODUCT-WISE COST PER UNIT
            # ===========================================================
            product_query = f"""
                WITH energy_data AS (
                    SELECT
                        dm.id AS device_id,
                        SUM(ar.value) AS total_energy
                    FROM asset_reading ar
                    JOIN device_parameter_mst dpm ON ar.device_parameter_id = dpm.id
                    JOIN device_mst dm ON dpm.device_id = dm.id
                    JOIN model_master mm ON dm.asset_id = mm.id
                    JOIN asset_parameter ap ON dpm.parameter_id = ap.id
                    WHERE LOWER(ap.unit) = 'kwh'
                    AND ar.timestamp BETWEEN %s AND %s
                    {plant_filter_condition}
                    GROUP BY dm.id
                ),
                production_data AS (
                    SELECT
                        epc.machine_id,
                        epc.product_id,
                        MAX(epc.production_count) - MIN(epc.production_count) AS total_units
                    FROM ems_production_count epc
                    WHERE epc.timestamp BETWEEN %s AND %s
                    GROUP BY epc.machine_id, epc.product_id
                )
                SELECT
                    epm.id AS product_id,
                    epm.name AS product_name,
                    COALESCE(SUM(pd.total_units), 0) AS total_units,
                    COALESCE(SUM(ed.total_energy), 0) AS total_energy,
                    (COALESCE(SUM(ed.total_energy), 0) * es.cost) AS energy_cost,
                    CASE WHEN COALESCE(SUM(pd.total_units), 0) > 0
                        THEN (COALESCE(SUM(ed.total_energy), 0) * es.cost) / SUM(pd.total_units)
                        ELSE 0
                    END AS cost_per_unit
                FROM ems_products_mst epm
                LEFT JOIN production_data pd ON epm.id = pd.product_id
                LEFT JOIN energy_data ed ON ed.device_id = pd.machine_id
                CROSS JOIN energy_sources es
                WHERE es.id = 1
                GROUP BY epm.id, epm.name, es.cost
                ORDER BY epm.id;
            """
            
            product_params = [start_date, end_date] + plant_filter_params + [start_date, end_date]
            
            with connection.cursor() as cursor:
                cursor.execute(product_query, product_params)
                rows = cursor.fetchall()

            product_data = []
            total_cost_per_unit = []
            for row in rows:
                product_data.append({
                    "product_name": row[1],
                    "units_produced": float(row[2]),
                    "energy_cost": float(row[4]),
                    "cost_per_unit": float(row[5]),
                })
                if row[5] > 0:
                    total_cost_per_unit.append(row[5])

            avg_cost_unit = round(sum(total_cost_per_unit) / len(total_cost_per_unit), 2) if total_cost_per_unit else 0
            most_efficient = min(product_data, key=lambda x: x["cost_per_unit"])["product_name"] if product_data else None

            # ===========================================================
            # ✅ FINAL RESPONSE (with Summary)
            # ===========================================================
            
            return JsonResponse({
                "period_type": period_type,
                "start_date": str(start_date),
                "end_date": str(end_date),
                "user_plant_filter_applied": plant_filter_condition != "",
                "requested_plant_ids": plant_ids,  # Include requested plant IDs in response
                "applied_plant_ids": plant_filter_params,  # Include actual applied plant IDs
                "summary_cards": summary_data,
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
                    "data": energy_lst
                },
                "product_cost_summary": {
                    "avg_cost_per_unit": avg_cost_unit,
                    "most_efficient_product": most_efficient,
                    "data": product_data
                }
            }, safe=False, status=200)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)


class EnergySummaryView(APIView):
    """
    POST API to get summary of energy cost, renewable %, CO2 emissions, and cost per unit.
    period_type options: 'day', 'week', 'month', 'year'
    """

    def post(self, request, *args, **kwargs):
        try:
            body = json.loads(request.body.decode("utf-8"))
            period_type = body.get("period_type", "day").lower()

            today = datetime.now().date()

            # ---- Period Handling ----
            if period_type == "day":
                start_date = today
                end_date = today
            elif period_type == "week":
                start_date = today - timedelta(days=today.weekday())
                end_date = today
            elif period_type == "month":
                start_date = today.replace(day=1)
                next_month = (start_date.replace(day=28) + timedelta(days=4)).replace(day=1)
                end_date = next_month - timedelta(days=1)
            elif period_type == "year":
                start_date = today.replace(month=1, day=1)
                end_date = today
            else:
                return JsonResponse({"error": "Invalid period_type"}, status=400)

            # ---- Energy + Production Query ----
            query = f"""
                WITH energy_data AS (
                    SELECT
                        dm.id AS device_id,
                        SUM(ar.value) AS total_energy
                    FROM asset_reading ar
                    JOIN device_parameter_mst dpm ON ar.device_parameter_id = dpm.id
                    JOIN device_mst dm ON dpm.device_id = dm.id
                    JOIN asset_parameter ap ON dpm.parameter_id = ap.id
                    WHERE LOWER(ap.unit) = 'kwh'
                    AND ar.timestamp::date BETWEEN '{start_date}' AND '{end_date}'
                    GROUP BY dm.id
                ),
                production_data AS (
                    SELECT
                        epc.machine_id,
                        epc.product_id,
                        MAX(epc.production_count) - MIN(epc.production_count) AS total_units
                    FROM ems_production_count epc
                    WHERE epc.timestamp::date BETWEEN '{start_date}' AND '{end_date}'
                    GROUP BY epc.machine_id, epc.product_id
                )
                SELECT
                    COALESCE(SUM(ed.total_energy), 0) AS total_energy,
                    COALESCE(SUM(pd.total_units), 0) AS total_units,
                    MAX(es.cost) AS cost_per_kwh
                FROM energy_data ed
                LEFT JOIN production_data pd ON ed.device_id = pd.machine_id
                CROSS JOIN energy_sources es
                WHERE es.id = 1;
            """

            with connection.cursor() as cursor:
                cursor.execute(query)
                row = cursor.fetchone()

            total_energy = float(row[0]) if row and row[0] else 0.0
            total_units = float(row[1]) if row and row[1] else 0.0
            cost_per_kwh = float(row[2]) if row and row[2] else 0.0

            # ---- Derived Metrics ----
            total_cost = total_energy * cost_per_kwh
            cost_per_unit = (total_cost / total_units) if total_units > 0 else 0.0
            co2_emissions = round(total_energy * 0.00082, 2)  # tons CO₂ per kWh
            renewable_energy_percent = 38.0  # placeholder until renewable split added

            # ---- Previous Period Comparison (Placeholder values for now) ----
            vs_last_period = {
                "total_cost": 2.3,
                "renewable_energy": 5.2,
                "co2_emissions": -3.7,
                "cost_per_unit": -1.2
            }

            return JsonResponse({
                "total_cost": round(total_cost, 2),
                "renewable_energy_percent": renewable_energy_percent,
                "co2_emissions": co2_emissions,
                "cost_per_unit": round(cost_per_unit, 2),
                "vs_last_period": vs_last_period
            }, status=200)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)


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

