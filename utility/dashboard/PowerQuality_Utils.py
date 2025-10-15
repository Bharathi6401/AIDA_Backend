from django.db import connection
from utility.response import *

# Fetch latest readings or aggregated readings based on granularity
def fetch_readings(device_id, granularity="realtime"):
    """
    Fetch latest readings or aggregated readings based on granularity
    device_id is from device_mst
    """
    
    try:
        with connection.cursor() as cursor:
            if granularity == "realtime":
                cursor.execute("""
                    SELECT ar.timestamp, ap.name, ph.name AS phase, ar.value, ap.unit
                    FROM asset_reading ar
                    JOIN parameter_mapping pm ON ar.parameter_mapping_id = pm.id
                    JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
                    JOIN phase_mst ph ON pm.phase_id = ph.id
                    WHERE ap.device_id = %s
                    AND ar.timestamp = (
                        SELECT MAX(timestamp)
                        FROM asset_reading
                        WHERE parameter_mapping_id = pm.id
                    )
                    ORDER BY ap.name, ph.name
                """, [device_id])
            else:
                cursor.execute(f"""
                    SELECT ta.bucket, ap.name, ph.name AS phase, ROUND(ta.avg_value::numeric, 2), ap.unit
                    FROM {granularity}_consumption ta
                    JOIN parameter_mapping pm ON ta.parameter_mapping_id = pm.id
                    JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
                    JOIN phase_mst ph ON pm.phase_id = ph.id
                    WHERE ap.device_id = %s
                    ORDER BY ta.bucket, ap.name, ph.name
                """, [device_id])
            return cursor.fetchall()
        
    except Exception as e:
        return ApiResponse.exception_error('false',str(e))

def fetch_trends(device_id, granularity="hourly"):
    
    try:
        with connection.cursor() as cursor:
            cursor.execute(f"""
                SELECT ta.bucket, ap.name, ph.name AS phase, ROUND(ta.avg_value::numeric, 2), ap.unit
                FROM {granularity}_consumption ta
                JOIN parameter_mapping pm ON ta.parameter_mapping_id = pm.id
                JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
                JOIN phase_mst ph ON pm.phase_id = ph.id
                WHERE ap.device_id = %s
                ORDER BY ta.bucket, ap.name, ph.name
            """, [device_id])
            return cursor.fetchall()

    except Exception as e:
        return ApiResponse.exception_error('false',str(e))

# def fetch_trends(asset_id, granularity):
#     """Fetch aggregated trends for a given asset at selected granularity"""

#     # Map quarterly & yearly manually if not partitioned
#     table_map = {
#         "hourly": "hourly_consumption",
#         "daily": "daily_consumption",
#         "monthly": "monthly_consumption"
#     }

#     with connection.cursor() as cursor:
#         if granularity in table_map:
#             table = table_map[granularity]
#             cursor.execute(f"""
#                 SELECT ta.bucket, ap.name, ph.name as phase, ROUND(ta.avg_value::numeric, 2), ap.unit
#                 FROM {table} ta
#                 JOIN parameter_mapping pm ON ta.parameter_mapping_id = pm.id
#                 JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
#                 JOIN phase_mst ph ON pm.phase_id = ph.id
#                 WHERE pm.asset_connection_id IN (
#                     SELECT id FROM asset_connection WHERE asset_id = %s
#                 )
#                 ORDER BY ta.bucket, ap.name, ph.name
#             """, [asset_id])
#         elif granularity == "realtime":
#             cursor.execute("""
#                 SELECT ar.timestamp, ap.name, ph.name as phase, ar.value, ap.unit
#                 FROM asset_reading ar
#                 JOIN parameter_mapping pm ON ar.parameter_mapping_id = pm.id
#                 JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
#                 JOIN phase_mst ph ON pm.phase_id = ph.id
#                 WHERE pm.asset_connection_id IN (
#                     SELECT id FROM asset_connection WHERE asset_id = %s
#                 )
#                 AND ar.timestamp = (
#                     SELECT MAX(timestamp) FROM asset_reading
#                     WHERE parameter_mapping_id = pm.id
#                 )
#                 ORDER BY ap.name, ph.name
#             """, [asset_id])
#         else:
#             # quarterly/yearly aggregation on-the-fly
#             cursor.execute(f"""
#                 SELECT DATE_TRUNC(%s, ta.bucket) as bucket, ap.name, ph.name as phase,
#                        ROUND(AVG(ta.avg_value)::numeric, 2), ap.unit
#                 FROM daily_consumption ta
#                 JOIN parameter_mapping pm ON ta.parameter_mapping_id = pm.id
#                 JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
#                 JOIN phase_mst ph ON pm.phase_id = ph.id
#                 WHERE pm.asset_connection_id IN (
#                     SELECT id FROM asset_connection WHERE asset_id = %s
#                 )
#                 GROUP BY DATE_TRUNC(%s, ta.bucket), ap.name, ph.name, ap.unit
#                 ORDER BY bucket, ap.name, ph.name
#             """, ["quarter" if granularity=="quarterly" else "year", asset_id,
#                   "quarter" if granularity=="quarterly" else "year"])

#         return cursor.fetchall()

# def fetch_latest_readings(asset_id):
#     """Fetch latest readings for all parameters of an asset"""
#     with connection.cursor() as cursor:
#         cursor.execute("""
#             SELECT ap.name, ap.unit, ar.value, ar.timestamp
#             FROM asset_reading ar
#             JOIN parameter_mapping pm ON ar.parameter_mapping_id = pm.id
#             JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
#             WHERE pm.asset_connection_id IN (
#                 SELECT id FROM asset_connection WHERE asset_id = %s
#             )
#             AND ar.timestamp = (
#                 SELECT MAX(timestamp)
#                 FROM asset_reading
#                 WHERE parameter_mapping_id = pm.id
#             )
#             ORDER BY ap.name
#         """, [asset_id])
#         return cursor.fetchall()


# def fetch_latest_values(asset_id):
#     """Fetch latest parameter values (used for averages)"""
#     with connection.cursor() as cursor:
#         cursor.execute("""
#             SELECT ap.name, ar.value
#             FROM asset_reading ar
#             JOIN parameter_mapping pm ON ar.parameter_mapping_id = pm.id
#             JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
#             WHERE pm.asset_connection_id IN (
#                 SELECT id FROM asset_connection WHERE asset_id = %s
#             )
#             AND ar.timestamp = (
#                 SELECT MAX(timestamp)
#                 FROM asset_reading
#                 WHERE parameter_mapping_id = pm.id
#             )
#         """, [asset_id])
#         return cursor.fetchall()



# def fetch_trends(asset_id):
#     """Fetch aggregated hourly average trends for a given asset"""
#     with connection.cursor() as cursor:
#         cursor.execute("""
#             SELECT ta.bucket, ap.name, ROUND(ta.avg_value::numeric, 2), ap.unit
#             FROM hourly_consumption ta
#             JOIN parameter_mapping pm ON ta.parameter_mapping_id = pm.id
#             JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
#             WHERE pm.asset_connection_id IN (
#                 SELECT id FROM asset_connection WHERE asset_id = %s
#             )
#             ORDER BY ta.bucket, ap.name
#         """, [asset_id])
#         return cursor.fetchall()
    


