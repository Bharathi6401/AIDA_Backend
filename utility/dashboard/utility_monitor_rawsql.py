from django.db import connection
from datetime import datetime, date

from django.db import connection
from django.utils import timezone

def get_plant_status_summary(plant_ids=None):
    """
    Fetch plant-wise system summary for given plant IDs.
    If plant_ids is None or empty, fetch for all active plants.
    """

    now = timezone.now()

    # Define time ranges
    today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
    month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

    # Calculate last month range
    last_month_end = month_start
    if month_start.month == 1:
        last_month_start = month_start.replace(year=month_start.year - 1, month=12)
    else:
        last_month_start = month_start.replace(month=month_start.month - 1)

    sql_query = f"""
    WITH plant_devices AS (
        SELECT DISTINCT
            pm.plant_id,
            pm.plant_name,
            dm.id AS device_id,
            dm.current_status_id
        FROM plant_mst pm
        LEFT JOIN device_mst dm 
            ON dm.area_id = pm.plant_id OR dm.line_id = pm.plant_id
        WHERE pm.is_active = TRUE
        {"AND pm.plant_id IN %s" if plant_ids else ""}
    ),

    system_readings AS (
        SELECT 
            pd.plant_id,

            -- TOTAL READINGS
            COUNT(CASE WHEN ap.unit IN ('kW','kWh','kVA','kVAR','V','A','Hz','PF','VAH','kVAh') THEN ar.id END) AS total_energy_readings,
            COUNT(CASE WHEN ap.unit IN ('CFM','psi','bar','Pa','kPa','°C','°F','rpm') THEN ar.id END) AS total_air_readings,
            COUNT(CASE WHEN ap.unit IN ('m³','m3','M³','M3','L','Liters','kL') THEN ar.id END) AS total_water_readings,
            COUNT(CASE WHEN ap.unit IN ('L','Liters','mL','ml','kL') THEN ar.id END) AS total_diesel_readings,
            COUNT(CASE WHEN ap.unit IN ('Nm³','Nm3','Sm³','Sm3','m³','m3') THEN ar.id END) AS total_gas_readings,
            COUNT(CASE WHEN ap.unit NOT IN (
                'kW','kWh','kVA','kVAR','V','A','Hz','PF','VAH','kVAh',
                'CFM','psi','bar','Pa','kPa','°C','°F','rpm',
                'm³','m3','M³','M3','L','Liters','mL','ml','kL',
                'Nm³','Nm3','Sm³','Sm3'
            ) THEN ar.id END) AS total_other_readings,

            -- TODAY READINGS
            COUNT(CASE WHEN ar.timestamp >= %s AND ap.unit IN ('kW','kWh','kVA','kVAR','V','A','Hz','PF','VAH','kVAh') THEN ar.id END) AS today_energy_readings,
            COUNT(CASE WHEN ar.timestamp >= %s AND ap.unit IN ('CFM','psi','bar','Pa','kPa','°C','°F','rpm') THEN ar.id END) AS today_air_readings,
            COUNT(CASE WHEN ar.timestamp >= %s AND ap.unit IN ('m³','m3','M³','M3','L','Liters','kL') THEN ar.id END) AS today_water_readings,
            COUNT(CASE WHEN ar.timestamp >= %s AND ap.unit IN ('L','Liters','mL','ml','kL') THEN ar.id END) AS today_diesel_readings,
            COUNT(CASE WHEN ar.timestamp >= %s AND ap.unit IN ('Nm³','Nm3','Sm³','Sm3','m³','m3') THEN ar.id END) AS today_gas_readings,
            COUNT(CASE WHEN ar.timestamp >= %s AND ap.unit NOT IN (
                'kW','kWh','kVA','kVAR','V','A','Hz','PF','VAH','kVAh',
                'CFM','psi','bar','Pa','kPa','°C','°F','rpm',
                'm³','m3','M³','M3','L','Liters','mL','ml','kL',
                'Nm³','Nm3','Sm³','Sm3'
            ) THEN ar.id END) AS today_other_readings,

            -- THIS MONTH READINGS
            COUNT(CASE WHEN ar.timestamp >= %s AND ap.unit IN ('kW','kWh','kVA','kVAR','V','A','Hz','PF','VAH','kVAh') THEN ar.id END) AS month_energy_readings,
            COUNT(CASE WHEN ar.timestamp >= %s AND ap.unit IN ('CFM','psi','bar','Pa','kPa','°C','°F','rpm') THEN ar.id END) AS month_air_readings,
            COUNT(CASE WHEN ar.timestamp >= %s AND ap.unit IN ('m³','m3','M³','M3','L','Liters','kL') THEN ar.id END) AS month_water_readings,
            COUNT(CASE WHEN ar.timestamp >= %s AND ap.unit IN ('L','Liters','mL','ml','kL') THEN ar.id END) AS month_diesel_readings,
            COUNT(CASE WHEN ar.timestamp >= %s AND ap.unit IN ('Nm³','Nm3','Sm³','Sm3','m³','m3') THEN ar.id END) AS month_gas_readings,
            COUNT(CASE WHEN ar.timestamp >= %s AND ap.unit NOT IN (
                'kW','kWh','kVA','kVAR','V','A','Hz','PF','VAH','kVAh',
                'CFM','psi','bar','Pa','kPa','°C','°F','rpm',
                'm³','m3','M³','M3','L','Liters','mL','ml','kL',
                'Nm³','Nm3','Sm³','Sm3'
            ) THEN ar.id END) AS month_other_readings,

            -- LAST MONTH READINGS
            COUNT(CASE WHEN ar.timestamp >= %s AND ar.timestamp < %s AND ap.unit IN ('kW','kWh','kVA','kVAR','V','A','Hz','PF','VAH','kVAh') THEN ar.id END) AS last_month_energy_readings,
            COUNT(CASE WHEN ar.timestamp >= %s AND ar.timestamp < %s AND ap.unit IN ('CFM','psi','bar','Pa','kPa','°C','°F','rpm') THEN ar.id END) AS last_month_air_readings,
            COUNT(CASE WHEN ar.timestamp >= %s AND ar.timestamp < %s AND ap.unit IN ('m³','m3','M³','M3','L','Liters','kL') THEN ar.id END) AS last_month_water_readings,
            COUNT(CASE WHEN ar.timestamp >= %s AND ar.timestamp < %s AND ap.unit IN ('L','Liters','mL','ml','kL') THEN ar.id END) AS last_month_diesel_readings,
            COUNT(CASE WHEN ar.timestamp >= %s AND ar.timestamp < %s AND ap.unit IN ('Nm³','Nm3','Sm³','Sm3','m³','m3') THEN ar.id END) AS last_month_gas_readings,
            COUNT(CASE WHEN ar.timestamp >= %s AND ar.timestamp < %s AND ap.unit NOT IN (
                'kW','kWh','kVA','kVAR','V','A','Hz','PF','VAH','kVAh',
                'CFM','psi','bar','Pa','kPa','°C','°F','rpm',
                'm³','m3','M³','M3','L','Liters','mL','ml','kL',
                'Nm³','Nm3','Sm³','Sm3'
            ) THEN ar.id END) AS last_month_other_readings,

            MAX(ar.timestamp) AS last_reading_time

        FROM plant_devices pd
        LEFT JOIN device_parameter_mst dpm ON dpm.device_id = pd.device_id
        LEFT JOIN asset_parameter ap ON ap.id = dpm.parameter_id
        LEFT JOIN asset_reading ar ON ar.device_parameter_id = dpm.id
        GROUP BY pd.plant_id
    ),

    running_devices AS (
        SELECT 
            pd.plant_id,
            COUNT(pd.device_id) AS running_devices
        FROM plant_devices pd
        WHERE pd.current_status_id = 1
        GROUP BY pd.plant_id
    )

    SELECT 
        pm.plant_id,
        pm.plant_name,
        COALESCE(sr.total_energy_readings, 0) AS total_energy_readings,
        COALESCE(sr.total_air_readings, 0) AS total_air_readings,
        COALESCE(sr.total_water_readings, 0) AS total_water_readings,
        COALESCE(sr.total_diesel_readings, 0) AS total_diesel_readings,
        COALESCE(sr.total_gas_readings, 0) AS total_gas_readings,
        COALESCE(sr.total_other_readings, 0) AS total_other_readings,

        COALESCE(sr.today_energy_readings, 0) AS today_energy_readings,
        COALESCE(sr.today_air_readings, 0) AS today_air_readings,
        COALESCE(sr.today_water_readings, 0) AS today_water_readings,
        COALESCE(sr.today_diesel_readings, 0) AS today_diesel_readings,
        COALESCE(sr.today_gas_readings, 0) AS today_gas_readings,
        COALESCE(sr.today_other_readings, 0) AS today_other_readings,

        COALESCE(sr.month_energy_readings, 0) AS month_energy_readings,
        COALESCE(sr.month_air_readings, 0) AS month_air_readings,
        COALESCE(sr.month_water_readings, 0) AS month_water_readings,
        COALESCE(sr.month_diesel_readings, 0) AS month_diesel_readings,
        COALESCE(sr.month_gas_readings, 0) AS month_gas_readings,
        COALESCE(sr.month_other_readings, 0) AS month_other_readings,

        COALESCE(sr.last_month_energy_readings, 0) AS last_month_energy_readings,
        COALESCE(sr.last_month_air_readings, 0) AS last_month_air_readings,
        COALESCE(sr.last_month_water_readings, 0) AS last_month_water_readings,
        COALESCE(sr.last_month_diesel_readings, 0) AS last_month_diesel_readings,
        COALESCE(sr.last_month_gas_readings, 0) AS last_month_gas_readings,
        COALESCE(sr.last_month_other_readings, 0) AS last_month_other_readings,

        COALESCE(sr.last_reading_time, NULL) AS last_reading_time,
        COALESCE(rd.running_devices, 0) AS running_devices
    FROM plant_mst pm
    LEFT JOIN system_readings sr ON pm.plant_id = sr.plant_id
    LEFT JOIN running_devices rd ON pm.plant_id = rd.plant_id
    WHERE pm.is_active = TRUE
    {"AND pm.plant_id IN %s" if plant_ids else ""}
    ORDER BY pm.plant_id;
    """

    # Parameters (6 for today, 6 for month, 12 for last month)
    params = [today_start] * 6 + [month_start] * 6 + [last_month_start, last_month_end] * 6

    # Add plant filters at the beginning and end if needed
    if plant_ids:
        params = [tuple(plant_ids)] + params
        params.append(tuple(plant_ids))

    with connection.cursor() as cursor:
        cursor.execute(sql_query, params)
        columns = [col[0] for col in cursor.description]
        results = [dict(zip(columns, row)) for row in cursor.fetchall()]

    return {
        "plants": results
    }

# def get_plant_status_summary(plant_ids=None, category_ids=None):
#     now = timezone.now()

#     sql_query = """
#         SELECT
#             pm.plant_id,
#             pm.plant_name,
#             mm.id AS machine_id,
#             mm.machine_name,
#             mm.asset_category_id,
#             dm.id AS device_id,
#             dm.name AS device_name,
#             ap.id AS parameter_id,
#             ap.name AS parameter_name,
#             ap.unit AS parameter_unit,
#             SUM(CASE WHEN ar.timestamp::date = CURRENT_DATE THEN ar.value ELSE 0 END) AS today_value,
#             SUM(CASE WHEN date_trunc('month', ar.timestamp) = date_trunc('month', CURRENT_DATE) THEN ar.value ELSE 0 END) AS this_month_value,
#             SUM(CASE WHEN date_trunc('month', ar.timestamp) = date_trunc('month', CURRENT_DATE - INTERVAL '1 month') THEN ar.value ELSE 0 END) AS last_month_value
#         FROM public.asset_reading ar
#         JOIN public.device_parameter_mst dpm ON ar.device_parameter_id = dpm.id
#         JOIN public.device_mst dm ON dpm.device_id = dm.id
#         JOIN public.asset_parameter ap ON dpm.parameter_id = ap.id
#         JOIN public.model_master mm ON dm.asset_id = mm.id
#         JOIN public.plant_mst pm ON mm.model_plant = pm.plant_id
#         WHERE
#             (%s IS NULL OR pm.plant_id = ANY(%s))
#             AND mm.asset_category_id IN %s
#         GROUP BY pm.plant_id, pm.plant_name, mm.id, mm.machine_name, mm.asset_category_id, dm.id, dm.name, ap.id, ap.name, ap.unit
#         ORDER BY pm.plant_name, mm.machine_name, dm.name;
#     """

#     with connection.cursor() as cursor:
#         cursor.execute(sql_query, [plant_ids, plant_ids, tuple(category_ids or [2, 4])])
#         cols = [col[0] for col in cursor.description]
#         readings = [dict(zip(cols, row)) for row in cursor.fetchall()]

#     # Group by plant → machine → device → parameter
#     plants_data = {}

#     for row in readings:
#         plant_id = row["plant_id"]
#         machine_id = row["machine_id"]
#         device_id = row["device_id"]

#         if plant_id not in plants_data:
#             plants_data[plant_id] = {
#                 "plant_id": plant_id,
#                 "plant_name": row["plant_name"],
#                 "machines": {},
#             }

#         plant = plants_data[plant_id]

#         if machine_id not in plant["machines"]:
#             plant["machines"][machine_id] = {
#                 "machine_id": machine_id,
#                 "machine_name": row["machine_name"],
#                 "running_device_count": 0,  # Will update later if needed
#                 "machine_totals": {"today": 0, "this_month": 0, "last_month": 0},
#                 "devices": {},
#             }

#         machine = plant["machines"][machine_id]

#         if device_id not in machine["devices"]:
#             machine["devices"][device_id] = {
#                 "device_id": device_id,
#                 "device_name": row["device_name"],
#                 "device_totals": {"today": 0, "this_month": 0, "last_month": 0},
#                 "parameters": [],
#             }

#         device = machine["devices"][device_id]

#         param = {
#             "parameter_id": row["parameter_id"],
#             "parameter_name": row["parameter_name"],
#             "unit": row["parameter_unit"],
#             "today": row["today_value"],
#             "this_month": row["this_month_value"],
#             "last_month": row["last_month_value"],
#         }
#         device["parameters"].append(param)

#         # Totals aggregation
#         device["device_totals"]["today"] += row["today_value"]
#         device["device_totals"]["this_month"] += row["this_month_value"]
#         device["device_totals"]["last_month"] += row["last_month_value"]

#         machine["machine_totals"]["today"] += row["today_value"]
#         machine["machine_totals"]["this_month"] += row["this_month_value"]
#         machine["machine_totals"]["last_month"] += row["last_month_value"]

#     # Build structured response
#     response_data = {
#         "plants": [
#             {
#                 "plant_id": pid,
#                 "plant_name": pdata["plant_name"],
#                 "machines": [
#                     {
#                         "machine_id": mid,
#                         "machine_name": mdata["machine_name"],
#                         "running_device_count": mdata["running_device_count"],
#                         "machine_totals": mdata["machine_totals"],
#                         "devices": list(mdata["devices"].values()),
#                     }
#                     for mid, mdata in pdata["machines"].items()
#                 ],
#             }
#             for pid, pdata in plants_data.items()
#         ]
#     }

#     return response_data

#     now = timezone.now()

#     # Define time ranges
#     today_start = now.replace(hour=0, minute=0, second=0, microsecond=0)
#     month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)

#     last_month_end = month_start
#     if month_start.month == 1:
#         last_month_start = month_start.replace(year=month_start.year - 1, month=12)
#     else:
#         last_month_start = month_start.replace(month=month_start.month - 1)

#     sql_query = """
#         SELECT
#             pm.plant_id,
#             pm.plant_name,
#             mm.id AS machine_id,
#             mm.machine_name,
#             dm.id AS device_id,
#             dm.name AS device_name,
#             ap.id AS parameter_id,
#             ap.name AS parameter_name,
#             ap.unit AS parameter_unit,
#             SUM(CASE WHEN ar.timestamp::date = CURRENT_DATE THEN ar.value ELSE 0 END) AS today_value,
#             SUM(CASE WHEN date_trunc('month', ar.timestamp) = date_trunc('month', CURRENT_DATE) THEN ar.value ELSE 0 END) AS this_month_value,
#             SUM(CASE WHEN date_trunc('month', ar.timestamp) = date_trunc('month', CURRENT_DATE - INTERVAL '1 month') THEN ar.value ELSE 0 END) AS last_month_value
#         FROM public.asset_reading ar
#         JOIN public.device_parameter_mst dpm ON ar.device_parameter_id = dpm.id
#         JOIN public.device_mst dm ON dpm.device_id = dm.id
#         JOIN public.asset_parameter ap ON dpm.parameter_id = ap.id
#         JOIN public.model_master mm ON dm.asset_id = mm.id
#         JOIN public.plant_mst pm ON mm.model_plant = pm.plant_id
#         WHERE (%s IS NULL OR pm.plant_id = ANY(%s))
#         GROUP BY pm.plant_id, pm.plant_name, mm.id, mm.machine_name, dm.id, dm.name, ap.id, ap.name, ap.unit
#         ORDER BY pm.plant_name, mm.machine_name, dm.name;
#     """

#     with connection.cursor() as cursor:
#         cursor.execute(sql_query, [plant_ids, plant_ids])
#         cols = [col[0] for col in cursor.description]
#         readings = [dict(zip(cols, row)) for row in cursor.fetchall()]

#     # Fetch running status
#     status_query = """
#         SELECT
#             mm.machine_name,
#             COUNT(*) AS running_device_count
#         FROM public.device_mst dm
#         JOIN public.model_master mm ON dm.asset_id = mm.id
#         JOIN public.asset_status ast ON dm.current_status_id = ast.id
#         JOIN public.plant_mst pm ON mm.model_plant = pm.plant_id
#         WHERE (%s IS NULL OR pm.plant_id = ANY(%s)) AND LOWER(ast.name) = 'running'
#         GROUP BY mm.machine_name;
#     """
#     with connection.cursor() as cursor:
#         cursor.execute(status_query, [plant_ids, plant_ids])
#         running_status = {r[0]: r[1] for r in cursor.fetchall()}

#     plants_data = {}

#     for row in readings:
#         plant_id = row["plant_id"]
#         plant_name = row["plant_name"]
#         machine_id = row["machine_id"]
#         machine_name = row["machine_name"]
#         device_id = row["device_id"]
#         device_name = row["device_name"]

#         # --- PLANT LEVEL ---
#         if plant_id not in plants_data:
#             plants_data[plant_id] = {
#                 "plant_id": plant_id,
#                 "plant_name": plant_name,
#                 "machines": {},
#             }

#         plant = plants_data[plant_id]

#         # --- MACHINE LEVEL ---
#         if machine_id not in plant["machines"]:
#             plant["machines"][machine_id] = {
#                 "machine_id": machine_id,
#                 "machine_name": machine_name,
#                 "running_device_count": running_status.get(machine_name, 0),
#                 "devices": {},
#                 "machine_totals": {"today": 0, "this_month": 0, "last_month": 0},
#             }

#         machine = plant["machines"][machine_id]

#         # --- DEVICE LEVEL ---
#         if device_id not in machine["devices"]:
#             machine["devices"][device_id] = {
#                 "device_id": device_id,
#                 "device_name": device_name,
#                 "parameters": [],
#                 "device_totals": {"today": 0, "this_month": 0, "last_month": 0},
#             }

#         device = machine["devices"][device_id]

#         # --- PARAMETER LEVEL ---
#         device["parameters"].append({
#             "parameter_id": row["parameter_id"],
#             "parameter_name": row["parameter_name"],
#             "unit": row["parameter_unit"],
#             "today": row["today_value"],
#             "this_month": row["this_month_value"],
#             "last_month": row["last_month_value"],
#         })

#         # Aggregate totals
#         device["device_totals"]["today"] += row["today_value"]
#         device["device_totals"]["this_month"] += row["this_month_value"]
#         device["device_totals"]["last_month"] += row["last_month_value"]

#         machine["machine_totals"]["today"] += row["today_value"]
#         machine["machine_totals"]["this_month"] += row["this_month_value"]
#         machine["machine_totals"]["last_month"] += row["last_month_value"]

#     # --- FORMAT RESPONSE ---
#     return {
#         "plants": [
#             {
#                 "plant_id": pid,
#                 "plant_name": pdata["plant_name"],
#                 "machines": [
#                     {
#                         "machine_id": m["machine_id"],
#                         "machine_name": m["machine_name"],
#                         "running_device_count": m["running_device_count"],
#                         "machine_totals": m["machine_totals"],
#                         "devices": [
#                             {
#                                 "device_id": d["device_id"],
#                                 "device_name": d["device_name"],
#                                 "device_totals": d["device_totals"],
#                                 "parameters": d["parameters"],
#                             }
#                             for d in m["devices"].values()
#                         ],
#                     }
#                     for m in pdata["machines"].values()
#                 ],
#             }
#             for pid, pdata in plants_data.items()
#         ]
#     }



# Get all companies
def get_all_companies():
    """Get all active companies"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, name, address AS description, created_at 
            FROM company_mst 
            WHERE is_active = TRUE
            ORDER BY name
        """)
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
        result = [dict(zip(columns, row)) for row in rows]
    return result

# Get company by ID
def get_company_by_id(company_id):
    """Get company by ID"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, name, address AS description, created_at 
            FROM company_mst 
            WHERE id = %s AND is_active = TRUE
        """, [company_id])
        row = cursor.fetchone()
        if row:
            columns = [col[0] for col in cursor.description]
            return dict(zip(columns, row))
    return None

# Get plant by ID
def get_plant_by_id(plant_id):
    """Get plant by ID with company info"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT p.plant_id AS id, p.plant_name AS name, p.address
            FROM plant_mst p
            WHERE p.plant_id = %s AND p.is_active = TRUE
        """, [plant_id])
        row = cursor.fetchone()
        if row:
            columns = [col[0] for col in cursor.description]
            return dict(zip(columns, row))
    return None

# Get plants by a list of IDs
def get_plant_by_ids(plant_ids):
    """
    Get plant(s) by ID list with company info.
    Example:
        plant_ids = [1, 2, 3, 4]
    Returns:
        list of dicts (each plant info)
    """
    if not plant_ids:
        return []

    # Ensure it's always a list, even if a single ID is passed
    if isinstance(plant_ids, (int, str)):
        plant_ids = [plant_ids]

    # Convert all IDs to int safely
    plant_ids = [int(pid) for pid in plant_ids]

    # Build dynamic placeholders for IN clause
    placeholders = ', '.join(['%s'] * len(plant_ids))
    
    sql = f"""
        SELECT 
            p.plant_id AS id,
            p.plant_name AS name,
            p.address
        FROM plant_mst p
        WHERE p.plant_id IN ({placeholders})
          AND p.is_active = TRUE
        ORDER BY p.plant_id;
    """

    with connection.cursor() as cursor:
        cursor.execute(sql, plant_ids)
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]

    return [dict(zip(columns, row)) for row in rows]

# Get plants by company ID
def get_plants_by_company(company_id):
    """Get all plants under a company"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT p.plant_id AS id, p.plant_name AS name, p.address
            FROM plant_mst p
            WHERE p.is_active = TRUE
            ORDER BY p.plant_name
        """, [company_id])
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
        result = [dict(zip(columns, row)) for row in rows]
    return result

# def get_all_plants():
#     """Get all active plants with company info"""
#     with connection.cursor() as cursor:
#         cursor.execute("""
#             SELECT p.plant_id AS id, p.plant_name AS name, p.address, p.company_id,
#                    c.name as company_name, c.address as company_description
#             FROM plant_mst p
#             LEFT JOIN company_mst c ON p.company_id = c.id
#             WHERE p.is_active = TRUE
#             ORDER BY COALESCE(c.name, ''), p.plant_name
#         """)
#         rows = cursor.fetchall()
#         columns = [col[0] for col in cursor.description]
#         result = [dict(zip(columns, row)) for row in rows]
#     return result

# Get all plants (no company reference)
def get_all_plants():
    """Get all active plants (no company reference)."""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT 
                p.plant_id AS id,
                p.plant_name AS name,
                p.address
            FROM plant_mst p
            WHERE p.is_active = TRUE
            ORDER BY p.plant_name;
        """)
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
        result = [dict(zip(columns, row)) for row in rows]
    
    return result

# Get transformer/EB assets for energy meter tree
def get_transformer_assets(plant_id):
    """Get transformer/EB assets for energy meter tree - deduplicated per asset with best status"""
    with connection.cursor() as cursor:
        cursor.execute("""
            WITH ranked AS (
                SELECT DISTINCT ON (mm.id)
                    mm.id,
                    mm.machine_name AS name,
                    COALESCE(ast.display_name, 'Unknown') AS status_name,
                    CASE LOWER(COALESCE(ast.display_name, 'unknown'))
                        WHEN 'running' THEN 4
                        WHEN 'under maintenance' THEN 2
                        WHEN 'maintenance' THEN 2
                        WHEN 'idle' THEN 1
                        WHEN 'stopped' THEN 0
                        ELSE 3 -- default OK/active
                    END AS status_priority
                FROM model_master mm
                LEFT JOIN device_mst dm ON mm.id = dm.asset_id
                LEFT JOIN asset_status ast ON dm.current_status_id = ast.id
                WHERE dm.plant_id = %s 
                  AND mm.status = TRUE
                  AND (
                      LOWER(mm.machine_name) LIKE '%%transformer%%' 
                   OR LOWER(mm.machine_name) LIKE '%%eb%%'
                   OR LOWER(mm.machine_name) LIKE '%%energy%%meter%%'
                   OR LOWER(mm.machine_name) LIKE '%%switchgear%%'
                   OR LOWER(mm.machine_name) LIKE '%%busbar%%'
                  )
                ORDER BY mm.id, status_priority DESC, dm.id DESC
            )
            SELECT id, name, status_name FROM ranked ORDER BY name
        """, [plant_id])
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
        result = [dict(zip(columns, row)) for row in rows]
    return result

# Get DG/generator assets for energy meter tree
def get_dg_assets(plant_id):
    """Get DG/generator assets for energy meter tree - deduplicated per asset with best status"""
    with connection.cursor() as cursor:
        cursor.execute("""
            WITH ranked AS (
                SELECT DISTINCT ON (mm.id)
                    mm.id,
                    mm.machine_name AS name,
                    COALESCE(ast.display_name, 'Unknown') AS status_name,
                    CASE LOWER(COALESCE(ast.display_name, 'unknown'))
                        WHEN 'running' THEN 4
                        WHEN 'under maintenance' THEN 2
                        WHEN 'maintenance' THEN 2
                        WHEN 'idle' THEN 1
                        WHEN 'stopped' THEN 0
                        ELSE 3
                    END AS status_priority
                FROM model_master mm
                LEFT JOIN device_mst dm ON mm.id = dm.asset_id
                LEFT JOIN asset_status ast ON dm.current_status_id = ast.id
                WHERE dm.plant_id = %s 
                  AND mm.status = TRUE
                  AND (
                      LOWER(mm.machine_name) LIKE '%%dg%%' 
                   OR LOWER(mm.machine_name) LIKE '%%generator%%'
                   OR LOWER(mm.machine_name) LIKE '%%diesel%%'
                  )
                ORDER BY mm.id, status_priority DESC, dm.id DESC
            )
            SELECT id, name, status_name FROM ranked ORDER BY name
        """, [plant_id])
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
        result = [dict(zip(columns, row)) for row in rows]
    return result

# Get latest power/energy reading for an asset
def get_asset_energy_reading(asset_id):
    """Get latest power/energy reading for an asset - prefers kW (power)"""
    with connection.cursor() as cursor:
        # Prefer latest Power (kW) via device -> device_parameter -> asset_reading
        cursor.execute("""
            SELECT ar.value
            FROM device_mst dm
            JOIN device_parameter_mst dpm ON dm.id = dpm.device_id
            JOIN asset_parameter ap ON dpm.parameter_id = ap.id
            JOIN asset_reading ar ON dpm.id = ar.device_parameter_id
            WHERE dm.asset_id = %s
              AND (
                LOWER(ap.name) LIKE '%%power%%' 
                OR LOWER(COALESCE(ap.code,'')) IN ('alt_power_active','comp_power_cons')
                OR LOWER(COALESCE(ap.unit,'')) = 'kw'
              )
            ORDER BY ar.timestamp DESC
            LIMIT 1
        """, [asset_id])
        row = cursor.fetchone()
        if row:
            return row[0]

        # Fallback: try energy reading (kWh)
        cursor.execute("""
            SELECT ar.value
            FROM device_mst dm
            JOIN device_parameter_mst dpm ON dm.id = dpm.device_id
            JOIN asset_parameter ap ON dpm.parameter_id = ap.id
            JOIN asset_reading ar ON dpm.id = ar.device_parameter_id
            WHERE dm.asset_id = %s
              AND (LOWER(ap.name) LIKE '%%energy%%' OR LOWER(COALESCE(ap.unit,'')) = 'kwh')
            ORDER BY ar.timestamp DESC
            LIMIT 1
        """, [asset_id])
        row = cursor.fetchone()
        return row[0] if row else 0

# Get daily energy consumption (kWh) from cumulative kWh
def get_daily_energy_consumption(plant_id, target_date):
    """Get daily energy consumption (kWh) from cumulative kWh: sum of (max - min) per meter for the date"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT COALESCE(SUM(day_delta), 0) AS total_energy
            FROM (
                SELECT (MAX(ar.value) - MIN(ar.value)) AS day_delta
                FROM device_mst dm
                JOIN device_parameter_mst dpm ON dm.id = dpm.device_id
                JOIN asset_parameter ap ON dpm.parameter_id = ap.id
                JOIN asset_reading ar ON dpm.id = ar.device_parameter_id
                WHERE dm.plant_id = %s 
                  AND (LOWER(ap.unit) LIKE '%%kwh%%' OR LOWER(ap.code) LIKE '%%energy%%')
                  AND DATE(ar.timestamp) = %s
                GROUP BY dpm.id
            ) t
        """, [plant_id, target_date])
        row = cursor.fetchone()
        return row[0] if row and row[0] else 0
    
# Get monthly energy consumption (kWh) from cumulative kWh
def get_monthly_energy_consumption(plant_id, month_start):
    """Get monthly energy consumption (kWh) from cumulative kWh: sum of (max - min) per meter for the month"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT COALESCE(SUM(month_delta), 0) AS total_energy
            FROM (
                SELECT (MAX(ar.value) - MIN(ar.value)) AS month_delta
                FROM device_mst dm
                JOIN device_parameter_mst dpm ON dm.id = dpm.device_id
                JOIN asset_parameter ap ON dpm.parameter_id = ap.id
                JOIN asset_reading ar ON dpm.id = ar.device_parameter_id
                WHERE dm.plant_id = %s 
                  AND (LOWER(ap.unit) LIKE '%%kwh%%' OR LOWER(ap.code) LIKE '%%energy%%')
                  AND DATE(ar.timestamp) >= %s
                GROUP BY dpm.id
            ) t
        """, [plant_id, month_start])
        row = cursor.fetchone()
        return row[0] if row and row[0] else 0

# Get count of devices with readings in the last hour for a plant (online devices)
def get_online_meters_count(plant_id):
    """Get count of devices with readings in the last hour for a plant (online devices)."""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT COUNT(DISTINCT dm.id) AS meter_count
            FROM device_mst dm
            WHERE dm.plant_id = %s 
              AND EXISTS (
                SELECT 1 
                FROM device_parameter_mst dpm 
                JOIN asset_reading ar ON dpm.id = ar.device_parameter_id
                WHERE dpm.device_id = dm.id 
                  AND ar.timestamp >= NOW() - INTERVAL '1 hour'
              )
        """, [plant_id])
        row = cursor.fetchone()
        return row[0] if row else 0
    
# Get daily diesel consumption (L) by DG from dedicated daily parameter only (FUEL_DAILY_CONS)
def get_dg_diesel_consumption(plant_id, target_date):
    """Get daily diesel consumption (L) by DG from dedicated daily parameter only (FUEL_DAILY_CONS)"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT mm.machine_name AS dg_name,
                   COALESCE(SUM(ar.value), 0) AS consumption
            FROM model_master mm
            JOIN device_mst dm ON mm.id = dm.asset_id
            JOIN device_parameter_mst dpm ON dm.id = dpm.device_id
            JOIN asset_parameter ap ON dpm.parameter_id = ap.id
            JOIN asset_reading ar ON dpm.id = ar.device_parameter_id
            WHERE dm.plant_id = %s
              AND mm.status = TRUE
              AND (LOWER(mm.machine_name) LIKE '%%dg%%' OR LOWER(mm.machine_name) LIKE '%%generator%%')
              AND (LOWER(ap.code) = 'fuel_daily_cons' OR LOWER(ap.name) LIKE '%%daily fuel%%')
              AND DATE(ar.timestamp) = %s
            GROUP BY mm.id, mm.machine_name
            ORDER BY mm.machine_name
        """, [plant_id, target_date])
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
        result = [dict(zip(columns, row)) for row in rows]
    return result

# Get diesel system summary (L) - uses daily fuel consumption parameter; inlet/outlet optional
def get_plant_diesel_summary(plant_id, target_date):
    """Get diesel system summary (L) - uses daily fuel consumption parameter; inlet/outlet optional"""
    with connection.cursor() as cursor:
        # Daily diesel consumption: sum of dedicated daily parameter only
        cursor.execute("""
            SELECT COALESCE(SUM(ar.value), 0) as daily_consumption
            FROM device_mst dm
            JOIN device_parameter_mst dpm ON dm.id = dpm.device_id
            JOIN asset_parameter ap ON dpm.parameter_id = ap.id
            JOIN asset_reading ar ON dpm.id = ar.device_parameter_id
            WHERE dm.plant_id = %s 
              AND (LOWER(ap.code) = 'fuel_daily_cons' OR LOWER(ap.name) LIKE '%%daily fuel%%')
              AND DATE(ar.timestamp) = %s
        """, [plant_id, target_date])
        daily_row = cursor.fetchone()
        daily_consumption = daily_row[0] if daily_row else 0

        # Optional: inlet/outlet (best-effort, may be absent in schema)
        cursor.execute("""
            SELECT COALESCE(SUM(ar.value), 0) as inlet_consumption
            FROM device_mst dm
            JOIN device_parameter_mst dpm ON dm.id = dpm.device_id
            JOIN asset_parameter ap ON dpm.parameter_id = ap.id
            JOIN asset_reading ar ON dpm.id = ar.device_parameter_id
            WHERE dm.plant_id = %s 
              AND (LOWER(ap.name) LIKE '%%inlet%%' OR LOWER(ap.code) LIKE '%%inlet%%')
        """, [plant_id])
        inlet_row = cursor.fetchone()
        inlet_consumption = inlet_row[0] if inlet_row and inlet_row[0] else 0

        cursor.execute("""
            SELECT COALESCE(SUM(ar.value), 0) as outlet_consumption
            FROM device_mst dm
            JOIN device_parameter_mst dpm ON dm.id = dpm.device_id
            JOIN asset_parameter ap ON dpm.parameter_id = ap.id
            JOIN asset_reading ar ON dpm.id = ar.device_parameter_id
            WHERE dm.plant_id = %s 
              AND (LOWER(ap.name) LIKE '%%outlet%%' OR LOWER(ap.code) LIKE '%%outlet%%')
        """, [plant_id])
        outlet_row = cursor.fetchone()
        outlet_consumption = outlet_row[0] if outlet_row and outlet_row[0] else 0

        return {
            'daily_consumption': daily_consumption,
            'inlet_consumption': inlet_consumption,
            'outlet_consumption': outlet_consumption
        }

# Get compressor and dryer assets for a plant - Updated for new schema
def get_compressor_assets(plant_id):
    """Get compressor and dryer assets for a plant - Updated for new schema"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT mm.id,
                   mm.machine_name AS name,
                   COALESCE(ast.display_name, 'Unknown') AS status_name
            FROM model_master mm
            LEFT JOIN device_mst dm ON mm.id = dm.asset_id
            LEFT JOIN asset_status ast ON dm.current_status_id = ast.id
            WHERE dm.plant_id = %s 
              AND mm.status = TRUE
              AND (LOWER(mm.machine_name) LIKE '%%compressor%%' 
                   OR LOWER(mm.machine_name) LIKE '%%dryer%%'
                   OR LOWER(mm.machine_name) LIKE '%%hp%%'
                   OR LOWER(mm.machine_name) LIKE '%%lp%%')
            ORDER BY mm.machine_name
        """, [plant_id])
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
        result = [dict(zip(columns, row)) for row in rows]
    return result

# Get gas bank assets for a plant - New function for gas systems
def get_gas_bank_assets(plant_id):
    """Get gas bank assets for a plant - New function for gas systems"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT mm.id,
                   mm.machine_name AS name,
                   COALESCE(ast.display_name, 'Unknown') AS status_name
            FROM model_master mm
            LEFT JOIN device_mst dm ON mm.id = dm.asset_id
            LEFT JOIN asset_status ast ON dm.current_status_id = ast.id
            WHERE dm.plant_id = %s 
              AND mm.status = TRUE
              AND (LOWER(mm.machine_name) LIKE '%%gas%%' 
                   OR LOWER(mm.machine_name) LIKE '%%bank%%'
                   OR LOWER(mm.machine_name) LIKE '%%cylinder%%'
                   OR LOWER(mm.machine_name) LIKE '%%storage%%')
            ORDER BY mm.machine_name
        """, [plant_id])
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
        result = [dict(zip(columns, row)) for row in rows]
    return result

# Get current parameter values for an asset - Updated for new schema
def get_asset_parameter_values(asset_id):
    """Get current parameter values for an asset - Updated for new schema"""
    with connection.cursor() as cursor:
        # Get latest readings via new schema: asset -> device -> device_parameter -> readings
        cursor.execute("""
            SELECT ap.name as parameter_name,
                   COALESCE(ap.unit, '') AS unit,
                   ar.value,
                   ar.timestamp,
                   dm.name as device_name
            FROM device_mst dm
            JOIN device_parameter_mst dpm ON dm.id = dpm.device_id
            JOIN asset_parameter ap ON dpm.parameter_id = ap.id
            JOIN asset_reading ar ON dpm.id = ar.device_parameter_id
            WHERE dm.asset_id = %s
              AND ar.timestamp = (
                SELECT MAX(ar2.timestamp)
                FROM asset_reading ar2
                WHERE ar2.device_parameter_id = dpm.id
              )
            ORDER BY ap.name, dm.name
        """, [asset_id])
        readings = cursor.fetchall()

        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in readings]

# Get all devices for an asset - New function
def get_asset_devices(asset_id):
    """Get all devices for an asset - New function"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT dm.id, dm.name, dm.tag,
                   COALESCE(ast.display_name, 'Unknown') as status_name,
                   COUNT(dpm.id) as parameter_count
            FROM device_mst dm
            LEFT JOIN asset_status ast ON dm.current_status_id = ast.id
            LEFT JOIN device_parameter_mst dpm ON dm.id = dpm.device_id
            WHERE dm.asset_id = %s
            GROUP BY dm.id, dm.name, dm.tag, ast.display_name
            ORDER BY dm.name
        """, [asset_id])
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
        result = [dict(zip(columns, row)) for row in rows]
    return result

# Get all parameters for a device - New function
def get_device_parameters(device_id):
    """Get all parameters for a device - New function"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT ap.id, ap.name, ap.code, ap.unit,
                   dpm.id as device_parameter_id
            FROM device_parameter_mst dpm
            JOIN asset_parameter ap ON dpm.parameter_id = ap.id
            WHERE dpm.device_id = %s
            AND ap.is_active = TRUE
            ORDER BY ap.name
        """, [device_id])
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
        result = [dict(zip(columns, row)) for row in rows]
    return result

# Get latest reading for a device parameter - New function
def get_parameter_latest_reading(device_parameter_id):
    """Get latest reading for a device parameter - New function"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT value, timestamp, raw_value
            FROM asset_reading
            WHERE device_parameter_id = %s
            ORDER BY timestamp DESC
            LIMIT 1
        """, [device_parameter_id])
        row = cursor.fetchone()
        if row:
            columns = [col[0] for col in cursor.description]
            return dict(zip(columns, row))
    return None

# Get active asset count for a plant - Updated for new schema
def get_plant_asset_count(plant_id):
    """Get active asset count for a plant - Updated for new schema"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT COUNT(DISTINCT mm.id) as asset_count
            FROM model_master mm
            LEFT JOIN device_mst dm ON mm.id = dm.asset_id
            WHERE dm.plant_id = %s AND mm.status = true
        """, [plant_id])
        row = cursor.fetchone()
        return row[0] if row else 0

# Get active plant count for a company
def get_company_plant_count(company_id):
    """Get active plant count for a company"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT COUNT(*) as plant_count
            FROM plant_mst 
            WHERE is_active = true
        """, [company_id])
        row = cursor.fetchone()
        return row[0] if row else 0

# Get complete Plant -> Machine -> Device -> Parameters hierarchy
def get_plant_machines_hierarchy(plant_id):
    """Get complete Plant -> Machine -> Device -> Parameters hierarchy"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT 
                mm.id as machine_id,
                mm.machine_name,
                mm.oem,
                dm.id as device_id,
                dm.name as device_name,
                dm.tag as device_tag,
                COALESCE(ast.display_name, 'Unknown') as device_status,
                ap.id as parameter_id,
                ap.name as parameter_name,
                ap.code as parameter_code,
                ap.unit as parameter_unit,
                dpm.id as device_parameter_id
            FROM model_master mm
            LEFT JOIN device_mst dm ON mm.id = dm.asset_id
            LEFT JOIN asset_status ast ON dm.current_status_id = ast.id
            LEFT JOIN device_parameter_mst dpm ON dm.id = dpm.device_id
            LEFT JOIN asset_parameter ap ON dpm.parameter_id = ap.id
            WHERE dm.plant_id = %s 
            AND mm.status = TRUE
            AND (ap.is_active = TRUE OR ap.is_active IS NULL)
            ORDER BY mm.machine_name, dm.name, ap.name
        """, [plant_id])
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
        result = [dict(zip(columns, row)) for row in rows]
    return result

# Get summary of live readings for a plant
def get_live_readings_summary(plant_id, hours_back=1):
    """Get summary of live readings for a plant"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT 
                COUNT(DISTINCT dm.id) as active_devices,
                COUNT(DISTINCT dpm.id) as monitored_parameters,
                COUNT(ar.id) as total_readings,
                MAX(ar.timestamp) as latest_reading_time
            FROM device_mst dm
            LEFT JOIN device_parameter_mst dpm ON dm.id = dpm.device_id
            LEFT JOIN asset_reading ar ON dpm.id = ar.device_parameter_id
            WHERE dm.plant_id = %s
            AND ar.timestamp >= NOW() - INTERVAL '%s hours'
        """, [plant_id, hours_back])
        row = cursor.fetchone()
        if row:
            columns = [col[0] for col in cursor.description]
            return dict(zip(columns, row))
    return {
        'active_devices': 0,
        'monitored_parameters': 0, 
        'total_readings': 0,
        'latest_reading_time': None
    }

# manual functions
def get_asset_id_to_device_parameter(asset_id):
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT 
                dm.id AS device_id,
                dm.name AS device_name,
                dm.tag AS device_tag,
                ap.name AS parameter_name,
                COALESCE(ast.display_name, 'Unknown') AS status_name,
                COUNT(DISTINCT dpm.id) AS parameter_count
            FROM 
                device_mst dm
            LEFT JOIN 
                asset_status ast ON dm.current_status_id = ast.id
            LEFT JOIN 
                device_parameter_mst dpm ON dm.id = dpm.device_id
            LEFT JOIN 
                asset_parameter ap ON dpm.parameter_id = ap.id
            WHERE 
                dm.asset_id = %s
            GROUP BY dm.id, dm.name, dm.tag, ap.name, ast.display_name
            ORDER BY dm.name;
            """, [asset_id])
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
        result = [dict(zip(columns, row)) for row in rows]
    return result