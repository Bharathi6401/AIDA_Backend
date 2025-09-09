# utility/utils.py
from django.db import connection

def fetch_latest_readings(asset_id):
    """Fetch latest readings for all parameters of an asset"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT ap.name, ap.unit, ar.value, ar.timestamp
            FROM asset_reading ar
            JOIN parameter_mapping pm ON ar.parameter_mapping_id = pm.id
            JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
            WHERE pm.asset_connection_id IN (
                SELECT id FROM asset_connection WHERE asset_id = %s
            )
            AND ar.timestamp = (
                SELECT MAX(timestamp)
                FROM asset_reading
                WHERE parameter_mapping_id = pm.id
            )
            ORDER BY ap.name
        """, [asset_id])
        return cursor.fetchall()


def fetch_latest_values(asset_id):
    """Fetch latest parameter values (used for averages)"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT ap.name, ar.value
            FROM asset_reading ar
            JOIN parameter_mapping pm ON ar.parameter_mapping_id = pm.id
            JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
            WHERE pm.asset_connection_id IN (
                SELECT id FROM asset_connection WHERE asset_id = %s
            )
            AND ar.timestamp = (
                SELECT MAX(timestamp)
                FROM asset_reading
                WHERE parameter_mapping_id = pm.id
            )
        """, [asset_id])
        return cursor.fetchall()
    

def fetch_trends(asset_id):
    """Fetch aggregated hourly average trends for a given asset"""
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT ta.bucket, ap.name, ROUND(ta.avg_value::numeric, 2), ap.unit
            FROM hourly_consumption ta
            JOIN parameter_mapping pm ON ta.parameter_mapping_id = pm.id
            JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
            WHERE pm.asset_connection_id IN (
                SELECT id FROM asset_connection WHERE asset_id = %s
            )
            ORDER BY ta.bucket, ap.name
        """, [asset_id])
        return cursor.fetchall()
    

    
