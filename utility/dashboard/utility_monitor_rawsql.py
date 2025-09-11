# utility_monitor_rawsql.py
from django.db import connection
from datetime import datetime, date

def get_all_companies():
    """Get all active companies"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT id, name, address AS description, created_at 
            FROM company_mst 
            WHERE is_active = TRUE
        """)
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
        result = [dict(zip(columns, row)) for row in rows]
    return result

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

def get_plant_by_id(plant_id):
    """Get plant by ID with company info"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT p.plant_id AS id, p.plant_name AS name, p.address, p.company_id,
                   c.name as company_name
            FROM plant_mst p
            JOIN company_mst c ON p.company_id = c.id
            WHERE p.plant_id = %s AND p.is_active = TRUE AND c.is_active = TRUE
        """, [plant_id])
        row = cursor.fetchone()
        if row:
            columns = [col[0] for col in cursor.description]
            return dict(zip(columns, row))
    return None

def get_plants_by_company(company_id):
    """Get all plants under a company"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT p.plant_id AS id, p.plant_name AS name, p.address, p.company_id
            FROM plant_mst p
            WHERE p.company_id = %s AND p.is_active = TRUE
            ORDER BY p.plant_name
        """, [company_id])
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
        result = [dict(zip(columns, row)) for row in rows]
    return result

def get_all_plants():
    """Get all active plants with company info (company may be null/inactive)"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT p.plant_id AS id, p.plant_name AS name, p.address, p.company_id,
                   c.name as company_name, c.address as company_description
            FROM plant_mst p
            LEFT JOIN company_mst c ON p.company_id = c.id
            WHERE p.is_active = TRUE
            ORDER BY COALESCE(c.name, ''), p.plant_name
        """)
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
        result = [dict(zip(columns, row)) for row in rows]
    return result

def get_transformer_assets(plant_id):
    """Get transformer/EB assets for energy meter tree"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT mm.id, mm.machine_name AS name,
                   COALESCE(ast.display_name, 'Unknown') as status_name
            FROM model_master mm
            LEFT JOIN device_mst dm ON mm.id = dm.asset_id
            LEFT JOIN asset_status ast ON dm.current_status_id = ast.id
            WHERE dm.plant_id = %s 
            AND mm.status = TRUE
            AND (LOWER(mm.machine_name) LIKE '%%transformer%%' OR LOWER(mm.machine_name) LIKE '%%eb%%')
            ORDER BY mm.machine_name
        """, [plant_id])
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
        result = [dict(zip(columns, row)) for row in rows]
    return result

def get_dg_assets(plant_id):
    """Get DG/generator assets for energy meter tree"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT mm.id, mm.machine_name AS name,
                   COALESCE(ast.display_name, 'Unknown') as status_name
            FROM model_master mm
            LEFT JOIN device_mst dm ON mm.id = dm.asset_id
            LEFT JOIN asset_status ast ON dm.current_status_id = ast.id
            WHERE dm.plant_id = %s 
            AND mm.status = TRUE
            AND (LOWER(mm.machine_name) LIKE '%%dg%%' OR LOWER(mm.machine_name) LIKE '%%generator%%')
            ORDER BY mm.machine_name
        """, [plant_id])
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
        result = [dict(zip(columns, row)) for row in rows]
    return result

def get_asset_energy_reading(asset_id):
    """Get latest energy reading for an asset"""
    with connection.cursor() as cursor:
        # 1) Prefer latest Power (kW) via device linkage
        cursor.execute("""
            SELECT ar.value
            FROM device_mst dm
            JOIN asset_connection ac ON ac.device_id = dm.id
            JOIN parameter_mapping pm ON pm.asset_connection_id = ac.id
            JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
            JOIN asset_reading ar ON ar.parameter_mapping_id = pm.id
            WHERE dm.asset_id = %s
              AND (
                LOWER(ap.name) LIKE '%%power%%' OR LOWER(COALESCE(ap.unit,'')) = 'kw'
              )
            ORDER BY ar.timestamp DESC
            LIMIT 1
        """, [asset_id])
        row = cursor.fetchone()
        if row:
            return row[0]

        # 2) Fallback: latest Power (kW) via asset_id linkage
        cursor.execute("""
            SELECT ar.value
            FROM asset_connection ac
            JOIN parameter_mapping pm ON pm.asset_connection_id = ac.id
            JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
            JOIN asset_reading ar ON ar.parameter_mapping_id = pm.id
            WHERE ac.asset_id = %s
              AND (
                LOWER(ap.name) LIKE '%%power%%' OR LOWER(COALESCE(ap.unit,'')) = 'kw'
              )
            ORDER BY ar.timestamp DESC
            LIMIT 1
        """, [asset_id])
        row = cursor.fetchone()
        if row:
            return row[0]

        # 3) Next try Energy (kWh) from asset_current_value (legacy)
        cursor.execute("""
            SELECT acv.value
            FROM asset_current_value acv
            JOIN asset_parameter ap ON acv.parameter_id = ap.id
            WHERE acv.asset_id = %s 
              AND (LOWER(ap.name) LIKE '%%energy%%' OR LOWER(COALESCE(ap.unit,'')) = 'kwh')
            ORDER BY acv.timestamp DESC
            LIMIT 1
        """, [asset_id])
        row = cursor.fetchone()
        if row:
            return row[0]

        # 4) Final fallback: Energy (kWh) via asset_id linkage
        cursor.execute("""
            SELECT ar.value
            FROM asset_reading ar
            JOIN parameter_mapping pm ON ar.parameter_mapping_id = pm.id
            JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
            JOIN asset_connection ac ON pm.asset_connection_id = ac.id
            WHERE ac.asset_id = %s 
              AND (LOWER(ap.name) LIKE '%%energy%%' OR LOWER(COALESCE(ap.unit,'')) = 'kwh')
            ORDER BY ar.timestamp DESC
            LIMIT 1
        """, [asset_id])
        row = cursor.fetchone()
        return row[0] if row else 0

def get_daily_energy_consumption(plant_id, target_date):
    """Get daily energy consumption for a plant (timeseriesaggregate fallback to daily_consumption)"""
    with connection.cursor() as cursor:
        try:
            cursor.execute("""
                SELECT SUM(ta.sum_value) as total_energy
                FROM timeseries_aggregate ta
                JOIN parameter_mapping pm ON ta.parameter_mapping_id = pm.id
                JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
                JOIN asset_connection ac ON pm.asset_connection_id = ac.id
                JOIN model_master mm ON ac.asset_id = mm.id
                LEFT JOIN device_mst dm ON mm.id = dm.asset_id
                WHERE dm.plant_id = %s 
                AND LOWER(ap.unit) LIKE '%%kwh%%'
                AND DATE(ta.bucket) = %s
                AND ta.granularity = 'daily'
            """, [plant_id, target_date])
            row = cursor.fetchone()
            return row[0] if row and row[0] else 0
        except Exception:
            cursor.execute("""
                SELECT SUM(dc.sum_value) as total_energy
                FROM daily_consumption dc
                JOIN parameter_mapping pm ON dc.parameter_mapping_id = pm.id
                JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
                JOIN asset_connection ac ON pm.asset_connection_id = ac.id
                JOIN model_master mm ON ac.asset_id = mm.id
                LEFT JOIN device_mst dm ON mm.id = dm.asset_id
                WHERE dm.plant_id = %s 
                AND LOWER(ap.unit) LIKE '%%kwh%%'
                AND DATE(dc.bucket) = %s
            """, [plant_id, target_date])
            row = cursor.fetchone()
            return row[0] if row and row[0] else 0

def get_monthly_energy_consumption(plant_id, month_start):
    """Get monthly energy consumption for a plant (timeseriesaggregate fallback to daily_consumption)"""
    with connection.cursor() as cursor:
        try:
            cursor.execute("""
                SELECT SUM(ta.sum_value) as total_energy
                FROM timeseries_aggregate ta
                JOIN parameter_mapping pm ON ta.parameter_mapping_id = pm.id
                JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
                JOIN asset_connection ac ON pm.asset_connection_id = ac.id
                JOIN model_master mm ON ac.asset_id = mm.id
                LEFT JOIN device_mst dm ON mm.id = dm.asset_id
                WHERE dm.plant_id = %s 
                AND LOWER(ap.unit) LIKE '%%kwh%%'
                AND DATE(ta.bucket) >= %s
                AND ta.granularity = 'daily'
            """, [plant_id, month_start])
            row = cursor.fetchone()
            return row[0] if row and row[0] else 0
        except Exception:
            cursor.execute("""
                SELECT SUM(dc.sum_value) as total_energy
                FROM daily_consumption dc
                JOIN parameter_mapping pm ON dc.parameter_mapping_id = pm.id
                JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
                JOIN asset_connection ac ON pm.asset_connection_id = ac.id
                JOIN model_master mm ON ac.asset_id = mm.id
                LEFT JOIN device_mst dm ON mm.id = dm.asset_id
                WHERE dm.plant_id = %s 
                AND LOWER(ap.unit) LIKE '%%kwh%%'
                AND DATE(dc.bucket) >= %s
            """, [plant_id, month_start])
            row = cursor.fetchone()
            return row[0] if row and row[0] else 0

def get_online_meters_count(plant_id):
    """Get count of online meters for a plant"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT COUNT(*) as meter_count
            FROM asset_connection ac
            JOIN model_master mm ON ac.asset_id = mm.id
            LEFT JOIN device_mst dm ON mm.id = dm.asset_id
            LEFT JOIN asset_category cat ON dm.asset_category_id = cat.id
            WHERE dm.plant_id = %s 
            AND ac.is_active = TRUE
            AND (LOWER(mm.machine_name) LIKE '%%meter%%' OR LOWER(cat.name) LIKE '%%meter%%')
        """, [plant_id])
        row = cursor.fetchone()
        return row[0] if row else 0

def get_dg_diesel_consumption(plant_id, target_date):
    """Get diesel consumption by DG for a plant (timeseriesaggregate fallback to daily_consumption)"""
    with connection.cursor() as cursor:
        try:
            cursor.execute("""
                SELECT mm.machine_name as dg_name,
                       COALESCE(SUM(ta.sum_value), 0) as consumption
                FROM model_master mm
                LEFT JOIN device_mst dm ON mm.id = dm.asset_id
                INNER JOIN asset_connection ac ON mm.id = ac.asset_id
                INNER JOIN parameter_mapping pm ON ac.id = pm.asset_connection_id
                INNER JOIN timeseriesaggregate ta ON pm.id = ta.parameter_mapping_id AND DATE(ta.bucket) = %s AND ta.granularity = 'daily'
                INNER JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
                LEFT JOIN asset_category cat ON dm.asset_category_id = cat.id
                WHERE dm.plant_id = %s 
                AND mm.status = TRUE
                AND (LOWER(mm.machine_name) LIKE '%%dg%%' OR LOWER(cat.name) LIKE '%%generator%%')
                AND LOWER(ap.unit) LIKE '%%l%%'
                GROUP BY mm.id, mm.machine_name
                ORDER BY mm.machine_name
            """, [target_date, plant_id])
            rows = cursor.fetchall()
        except Exception:
            cursor.execute("""
                SELECT mm.machine_name as dg_name,
                       COALESCE(SUM(dc.sum_value), 0) as consumption
                FROM model_master mm
                LEFT JOIN device_mst dm ON mm.id = dm.asset_id
                INNER JOIN asset_connection ac ON mm.id = ac.asset_id
                INNER JOIN parameter_mapping pm ON ac.id = pm.asset_connection_id
                INNER JOIN daily_consumption dc ON pm.id = dc.parameter_mapping_id AND DATE(dc.bucket) = %s
                INNER JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
                LEFT JOIN asset_category cat ON dm.asset_category_id = cat.id
                WHERE dm.plant_id = %s 
                AND mm.status = TRUE
                AND (LOWER(mm.machine_name) LIKE '%%dg%%' OR LOWER(cat.name) LIKE '%%generator%%')
                AND LOWER(ap.unit) LIKE '%%l%%'
                GROUP BY mm.id, mm.machine_name
                ORDER BY mm.machine_name
            """, [target_date, plant_id])
            rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
        result = [dict(zip(columns, row)) for row in rows]
    return result

def get_plant_diesel_summary(plant_id, target_date):
    """Get diesel system summary for a plant (timeseriesaggregate fallback to daily_consumption)"""
    with connection.cursor() as cursor:
        # Daily consumption
        try:
            cursor.execute("""
                SELECT COALESCE(SUM(ta.sum_value), 0) as daily_consumption
                FROM timeseriesaggregate ta
                JOIN parameter_mapping pm ON ta.parameter_mapping_id = pm.id
                JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
                JOIN asset_connection ac ON pm.asset_connection_id = ac.id
                JOIN model_master mm ON ac.asset_id = mm.id
                LEFT JOIN device_mst dm ON mm.id = dm.asset_id
                WHERE dm.plant_id = %s 
                AND LOWER(ap.unit) LIKE '%%l%%'
                AND DATE(ta.bucket) = %s
                AND ta.granularity = 'daily'
            """, [plant_id, target_date])
            daily_row = cursor.fetchone()
            daily_consumption = daily_row[0] if daily_row else 0
            # Inlet
            cursor.execute("""
                SELECT COALESCE(SUM(ta.sum_value), 0) as inlet_consumption
                FROM timeseriesaggregate ta
                JOIN parameter_mapping pm ON ta.parameter_mapping_id = pm.id
                JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
                JOIN asset_connection ac ON pm.asset_connection_id = ac.id
                JOIN model_master mm ON ac.asset_id = mm.id
                LEFT JOIN device_mst dm ON mm.id = dm.asset_id
                WHERE dm.plant_id = %s 
                AND LOWER(ap.unit) LIKE '%%l%%'
                AND (LOWER(mm.machine_name) LIKE '%%inlet%%' OR LOWER(mm.machine_name) LIKE '%%tank%%')
                AND ta.granularity = 'daily'
            """, [plant_id])
            inlet_row = cursor.fetchone()
            inlet_consumption = inlet_row[0] if inlet_row else 0
            # Outlet
            cursor.execute("""
                SELECT COALESCE(SUM(ta.sum_value), 0) as outlet_consumption
                FROM timeseriesaggregate ta
                JOIN parameter_mapping pm ON ta.parameter_mapping_id = pm.id
                JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
                JOIN asset_connection ac ON pm.asset_connection_id = ac.id
                JOIN model_master mm ON ac.asset_id = mm.id
                LEFT JOIN device_mst dm ON mm.id = dm.asset_id
                WHERE dm.plant_id = %s 
                AND LOWER(ap.unit) LIKE '%%l%%'
                AND (LOWER(mm.machine_name) LIKE '%%outlet%%' OR LOWER(mm.machine_name) LIKE '%%supply%%')
                AND ta.granularity = 'daily'
            """, [plant_id])
            outlet_row = cursor.fetchone()
            outlet_consumption = outlet_row[0] if outlet_row else inlet_consumption * 0.99
        except Exception:
            cursor.execute("""
                SELECT COALESCE(SUM(dc.sum_value), 0) as daily_consumption
                FROM daily_consumption dc
                JOIN parameter_mapping pm ON dc.parameter_mapping_id = pm.id
                JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
                JOIN asset_connection ac ON pm.asset_connection_id = ac.id
                JOIN model_master mm ON ac.asset_id = mm.id
                LEFT JOIN device_mst dm ON mm.id = dm.asset_id
                WHERE dm.plant_id = %s 
                AND LOWER(ap.unit) LIKE '%%l%%'
                AND DATE(dc.bucket) = %s
            """, [plant_id, target_date])
            daily_row = cursor.fetchone()
            daily_consumption = daily_row[0] if daily_row else 0
            cursor.execute("""
                SELECT COALESCE(SUM(dc.sum_value), 0) as inlet_consumption
                FROM daily_consumption dc
                JOIN parameter_mapping pm ON dc.parameter_mapping_id = pm.id
                JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
                JOIN asset_connection ac ON pm.asset_connection_id = ac.id
                JOIN model_master mm ON ac.asset_id = mm.id
                LEFT JOIN device_mst dm ON mm.id = dm.asset_id
                WHERE dm.plant_id = %s 
                AND LOWER(ap.unit) LIKE '%%l%%'
                AND (LOWER(mm.machine_name) LIKE '%%inlet%%' OR LOWER(mm.machine_name) LIKE '%%tank%%')
            """, [plant_id])
            inlet_row = cursor.fetchone()
            inlet_consumption = inlet_row[0] if inlet_row else 0
            cursor.execute("""
                SELECT COALESCE(SUM(dc.sum_value), 0) as outlet_consumption
                FROM daily_consumption dc
                JOIN parameter_mapping pm ON dc.parameter_mapping_id = pm.id
                JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
                JOIN asset_connection ac ON pm.asset_connection_id = ac.id
                JOIN model_master mm ON ac.asset_id = mm.id
                LEFT JOIN device_mst dm ON mm.id = dm.asset_id
                WHERE dm.plant_id = %s 
                AND LOWER(ap.unit) LIKE '%%l%%'
                AND (LOWER(mm.machine_name) LIKE '%%outlet%%' OR LOWER(mm.machine_name) LIKE '%%supply%%')
            """, [plant_id])
            outlet_row = cursor.fetchone()
            outlet_consumption = outlet_row[0] if outlet_row else inlet_consumption * 0.99
        return {
            'daily_consumption': daily_consumption,
            'inlet_consumption': inlet_consumption,
            'outlet_consumption': outlet_consumption
        }

def get_compressor_assets(plant_id):
    """Get compressor and dryer assets for a plant"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT mm.id,
                   mm.machine_name AS name,
                   COALESCE(ast.display_name, 'Unknown') AS status_name,
                   COALESCE(ag.display_order, 0) AS group_order
            FROM model_master mm
            LEFT JOIN device_mst dm ON mm.id = dm.asset_id
            LEFT JOIN asset_status ast ON dm.current_status_id = ast.id
            LEFT JOIN asset_group ag ON dm.asset_group_id = ag.id
            WHERE dm.plant_id = %s 
              AND mm.status = TRUE
              AND (LOWER(mm.machine_name) LIKE '%%compressor%%' OR LOWER(mm.machine_name) LIKE '%%dryer%%')
            ORDER BY COALESCE(ag.display_order, 0), mm.machine_name
        """, [plant_id])
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
        result = [dict(zip(columns, row)) for row in rows]
    return result

def get_asset_parameter_values(asset_id):
    """Get current parameter values for an asset"""
    with connection.cursor() as cursor:
        # First try asset_current_value (legacy path)
        cursor.execute("""
            SELECT ap.name as parameter_name,
                   CASE
                     WHEN ap.unit IS NULL OR ap.unit = '' OR LOWER(ap.unit) IN ('n/a','na') THEN pm.raw_unit
                     ELSE ap.unit
                   END AS unit,
                   acv.value,
                   acv.timestamp
            FROM asset_current_value acv
            JOIN asset_parameter ap ON acv.parameter_id = ap.id
            LEFT JOIN parameter_mapping pm ON pm.asset_parameter_id = ap.id
            WHERE acv.asset_id = %s
            ORDER BY ap.name
        """, [asset_id])
        current_values = cursor.fetchall()

        if current_values:
            columns = [col[0] for col in cursor.description]
            return [dict(zip(columns, row)) for row in current_values]

        # Fallback to latest readings via device_mst linkage (preferred path)
        cursor.execute("""
            SELECT ap.name AS parameter_name,
                   CASE
                     WHEN ap.unit IS NULL OR ap.unit = '' OR LOWER(ap.unit) IN ('n/a','na') THEN pm.raw_unit
                     ELSE ap.unit
                   END AS unit,
                   ar.value,
                   ar.timestamp
            FROM device_mst dm
            JOIN asset_connection ac ON ac.device_id = dm.id
            JOIN parameter_mapping pm ON pm.asset_connection_id = ac.id
            JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
            JOIN asset_reading ar ON ar.parameter_mapping_id = pm.id
            WHERE dm.asset_id = %s
              AND ar.timestamp = (
                SELECT MAX(ar2.timestamp)
                FROM asset_reading ar2
                JOIN parameter_mapping pm2 ON ar2.parameter_mapping_id = pm2.id
                WHERE pm2.asset_parameter_id = pm.asset_parameter_id
                  AND pm2.asset_connection_id = pm.asset_connection_id
              )
            ORDER BY ap.name
        """, [asset_id])
        readings = cursor.fetchall()

        if readings:
            columns = [col[0] for col in cursor.description]
            return [dict(zip(columns, row)) for row in readings]

        # Final fallback: latest readings joined by asset_connection.asset_id (no device linkage)
        cursor.execute("""
            SELECT ap.name AS parameter_name,
                   CASE
                     WHEN ap.unit IS NULL OR ap.unit = '' OR LOWER(ap.unit) IN ('n/a','na') THEN pm.raw_unit
                     ELSE ap.unit
                   END AS unit,
                   ar.value,
                   ar.timestamp
            FROM asset_connection ac
            JOIN parameter_mapping pm ON pm.asset_connection_id = ac.id
            JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
            JOIN asset_reading ar ON ar.parameter_mapping_id = pm.id
            WHERE ac.asset_id = %s
              AND ar.timestamp = (
                SELECT MAX(ar2.timestamp)
                FROM asset_reading ar2
                JOIN parameter_mapping pm2 ON ar2.parameter_mapping_id = pm2.id
                WHERE pm2.asset_parameter_id = pm.asset_parameter_id
                  AND pm2.asset_connection_id = pm.asset_connection_id
              )
            ORDER BY ap.name
        """, [asset_id])
        readings = cursor.fetchall()

        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in readings]

def get_plant_asset_count(plant_id):
    """Get active asset count for a plant"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT COUNT(*) as asset_count
            FROM model_master mm
            LEFT JOIN device_mst dm ON mm.id = dm.asset_id
            WHERE dm.plant_id = %s AND mm.status = true
        """, [plant_id])
        row = cursor.fetchone()
        return row[0] if row else 0

def get_company_plant_count(company_id):
    """Get active plant count for a company"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT COUNT(*) as plant_count
            FROM plant_mst 
            WHERE company_id = %s AND is_active = true
        """, [company_id])
        row = cursor.fetchone()
        return row[0] if row else 0
