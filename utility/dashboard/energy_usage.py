from django.db import connection
from utility.response import ApiResponse  
from django.utils import timezone
from datetime import timedelta
from rest_framework.views import APIView


class DeviceReadings(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                query = """
                SELECT 
                    dm.id AS device_id,
                    dm.name AS device_name,
                    dm.tag AS device_tag,
                    dm.asset_id AS machine_id,
                    mm.model_id AS model_id,
                    mm.machine_name AS machine_name,
                    dm.current_status_id,
                    ast.name AS status_name,
                    ast.display_name AS status_display_name,
                    ast.color_code,
                    SUM(ar.value) AS total_reading_value,
                    MAX(ar.timestamp) AS latest_timestamp
                FROM device_mst dm
                INNER JOIN asset_status ast ON dm.current_status_id = ast.id
                INNER JOIN device_parameter_mst dpm ON dm.id = dpm.device_id
                JOIN model_master mm ON dm.asset_id = mm.id
                INNER JOIN (
                    SELECT 
                        r.device_parameter_id,
                        r.value,
                        r.timestamp
                    FROM asset_reading r
                    INNER JOIN (
                        SELECT 
                            device_parameter_id,
                            MAX(timestamp) AS latest_timestamp
                        FROM asset_reading
                        WHERE DATE(timestamp) = CURRENT_DATE  -- only today's readings
                        GROUP BY device_parameter_id
                    ) latest ON r.device_parameter_id = latest.device_parameter_id 
                             AND r.timestamp = latest.latest_timestamp
                ) ar ON ar.device_parameter_id = dpm.id
                GROUP BY 
                    dm.id, dm.name, dm.tag,dm.asset_id,mm.id,mm.model_id,mm.machine_name,dm.current_status_id, 
                    ast.name, ast.display_name, ast.color_code
                ORDER BY dm.id;
                """
                cursor.execute(query)
                rows = cursor.fetchall()
            devices_data = []
            for row in rows:
                devices_data.append({
                    'device_id': row[0],
                    'device_name': row[1],
                    'device_tag': row[2],
                    'machine_id': row[3],
                    'model_id': row[4],
                    'machine_name': row[5],
                    'current_status_id': row[6],
                    'status_name': row[7],
                    'status_display': row[8],
                    'status_color': row[9],
                    'today_total_reading': float(row[10]) if row[10] is not None else None,
                    'latest_timestamp': row[11],
                })

            return ApiResponse.success(
                message="Today's total device energy readings fetched successfully",
                sucess_type='type_1',
                data={
                    'devices': devices_data,
                    'count': len(devices_data),
                    'timestamp': timezone.now()
                }
            )

        except Exception as e:
            return ApiResponse.exception_error(
                status_msg="Internal Server Error",
                msg=f"Error fetching today's device readings: {str(e)}"
            )

        


# class DeviceReadings(APIView):
#     def get(self, request):
#         try:
#             # Get time range from query parameters
#             minutes = request.GET.get('minutes', 60)
#             try:
#                 minutes = int(minutes)
#             except ValueError:
#                 minutes = 60
            
#             with connection.cursor() as cursor:
#                 query = """
#                 SELECT 
#                     dm.id AS device_id,
#                     dm.name AS device_name,
#                     dm.tag AS device_tag,
#                     dm.current_status_id,
#                     ast.name AS status_name,
#                     ast.display_name AS status_display_name,
#                     ast.color_code,
#                     ar.value AS reading_value,
#                     ar.raw_value,
#                     ar.timestamp,
#                     dpm.id AS parameter_id,
#                     dpm.name AS parameter_name
#                 FROM device_mst dm 
#                 INNER JOIN asset_status ast ON dm.current_status_id = ast.id
#                 INNER JOIN device_parameter_mst dpm ON dm.id = dpm.device_id
#                 INNER JOIN asset_reading ar ON dpm.id = ar.device_parameter_id
#                 WHERE ar.timestamp >= NOW() - INTERVAL %s MINUTE
#                 ORDER BY dm.id, dpm.id, ar.timestamp DESC
#                 """
#                 cursor.execute(query, [minutes])
#                 rows = cursor.fetchall()
            
#             devices_data = {}

#             for row in rows:
#                 device_id = row[0]

#                 if device_id not in devices_data:
#                     devices_data[device_id] = {
#                         'device_id': device_id,
#                         'device_name': row[1],
#                         'device_tag': row[2],
#                         'current_status_id': row[3],
#                         'status_name': row[4],
#                         'status_display': row[5],
#                         'status_color': row[6],
#                         'readings': []
#                     }
                
#                 # Add reading value with parameter info
#                 devices_data[device_id]['readings'].append({
#                     'parameter_id': row[10],
#                     'parameter_name': row[11],
#                     'value': float(row[7]) if row[7] is not None else None,
#                     'raw_value': row[8],
#                     'timestamp': row[9]
#                 })
            
#             result = list(devices_data.values())

#             return ApiResponse.success(
#                 message=f"Device readings from last {minutes} minutes fetched successfully",
#                 sucess_type='type_1',
#                 data={
#                     'devices': result,
#                     'count': len(result),
#                     'time_range_minutes': minutes,
#                     'timestamp': timezone.now()
#                 }
#             )
            
#         except Exception as e:
#             return ApiResponse.exception_error(
#                 status_msg="Internal Server Error",
#                 msg=f"Error fetching device readings: {str(e)}"
#             )