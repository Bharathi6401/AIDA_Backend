import traceback
from datetime import datetime
from django.db import connection
from django.utils import timezone
from django.http import JsonResponse
from rest_framework.views import APIView
from utility.response import ApiResponse  
from rest_framework.response import Response
from rest_framework import status
from typing import Optional

# Get system_id from base url ::
def get_system_id_from_path(path: str) -> Optional[int]:
    if not path:
        return None
    
    clean_path = '/' + str(path).strip('/').lower()
    try:
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, base_url FROM base_url_master WHERE base_url = %s",
                [clean_path]
            )
            result = cursor.fetchone()
            if not result:
                return None
            base_url_id = result[0] 
            base_url_path = result[1]

    except Exception as e:
        return None

    match (base_url_id, base_url_path):
        case (22, "/energy_alert_configuration"):
            return 1
        case (26, "/gas_alert_configuration"):
            return 2
        case (31, "/water_alert_configuration"):
            return 3
        case (43, "/air_alert_configuration"):
            return 4
        case (44, "/chiller_alert_configuration"):
            return 5
        case _:
            return None
        
# Get Machine Data ::Todo Hold
class GetMachineData(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                query = """
                SELECT 
                    m.machine_name,
                    dm.name AS device_name,
                    ap.name AS parameter_name,
                    ap.unit,
                    ar.timestamp,
                    ar.value,
                    ar.raw_value
                FROM model_master m
                INNER JOIN device_mst dm 
                    ON dm.asset_id = m.id
                INNER JOIN device_parameter_mst dpm 
                    ON dpm.device_id = dm.id
                INNER JOIN asset_parameter ap 
                    ON ap.id = dpm.parameter_id
                INNER JOIN asset_reading ar 
                    ON ar.device_parameter_id = dpm.id
                INNER JOIN (
                    SELECT 
                        device_parameter_id,
                        MAX(timestamp) AS latest_ts
                    FROM asset_reading
                    GROUP BY device_parameter_id
                ) latest ON latest.device_parameter_id = ar.device_parameter_id
                        AND latest.latest_ts = ar.timestamp
                ORDER BY m.machine_name, dm.name, ap.name;
                """

                cursor.execute(query)
                rows = cursor.fetchall()

            results = []
            for row in rows:
                results.append({
                    "machine_name": row[0],
                    "device_name": row[1],
                    "parameter_name": row[2],
                    "unit": row[3],
                    "timestamp": row[4],
                    "value": float(row[5]) if row[5] is not None else None,
                    "raw_value": row[6]
                })
            return Response({
                "status": True,
                "message": "Latest machine parameter alerts fetched successfully",
                "count": len(results),
                "data": results
            })

        except Exception as e:
            return Response({
                "status": False,
                "error": str(e),
                "message": "Error while fetching alerts"
            }, status=500)
        
# POST & PUT API Function ::Todo Hold
class ShiftBasedAlertApi(APIView):
    def post(self, request):

        data = request.data
        shift_energy_id = data.get("shift_energy_id")
        plant_id = data.get("plant")
        shift_id = data.get("shift")
        shift_limit = data.get("shift_limit")
        incharge = data.get("incharge")
        is_active = data.get("is_active")
        base_url_path = data.get("base_url_path")

        if not plant_id:
            return ApiResponse.response_data("Plant id is missing", status.HTTP_400_BAD_REQUEST)
        if not shift_id:
            return ApiResponse.response_data("Shift id is missing", status.HTTP_400_BAD_REQUEST)
        if not shift_limit:
            return ApiResponse.response_data("shift_limit is missing", status.HTTP_400_BAD_REQUEST)
        if not incharge:
            return ApiResponse.response_data("incharge is missing", status.HTTP_400_BAD_REQUEST)
        
        status_value = is_active if is_active is not None else True

        valid_path = get_system_id_from_path(base_url_path)
        if valid_path is None:
            return ApiResponse.response_data("base url path is mismatch", status.HTTP_400_BAD_REQUEST)
        else:
            system_id = get_system_id_from_path(base_url_path)

        updated_at = timezone.now()

        try:
            with connection.cursor() as cursor:
                if shift_energy_id:
                    
                    cursor.execute(
                        """
                        SELECT plant, shift, shift_limit FROM shift_based_alert 
                        WHERE id = %s
                        """,
                        [shift_energy_id],
                    )
                    existing_record = cursor.fetchone()
                    
                    if not existing_record:
                        return ApiResponse.response_data('Shift Based Alert not found', status.HTTP_404_NOT_FOUND)
                    
                    cursor.execute(
                        """
                        SELECT id FROM shift_based_alert
                        WHERE id != %s AND plant = %s AND shift = %s AND shift_limit = %s
                        """,
                        [shift_energy_id, plant_id, shift_id, shift_limit],
                    )

                    duplicate = cursor.fetchone()
                    if duplicate:
                        message = f"Shift Based Alert with same plant ({plant_id}), shift ({shift_id}) and shift limit ({shift_limit}) already exists"
                        return ApiResponse.response_data(message, status.HTTP_409_CONFLICT)
                    
                    cursor.execute(
                        """
                        UPDATE shift_based_alert
                        SET plant = %s,
                            shift = %s,
                            shift_limit = %s,
                            incharge = %s,
                            system_id = %s,
                            updated_at = %s,
                            status = %s
                        WHERE id = %s
                        """,
                        [
                            plant_id,
                            shift_id,
                            shift_limit,
                            incharge,
                            system_id,
                            updated_at,
                            status_value,
                            shift_energy_id
                        ],
                    )
                    response_data = {
                        'status_code':200,
                        "message": 'Shift Based alert is updated successfully',
                    }
                    return ApiResponse.created('True','type_2',response_data)
                    
                else:
                    cursor.execute(
                        """
                        SELECT id FROM shift_based_alert
                        WHERE plant = %s AND shift = %s AND shift_limit = %s
                        """,
                        [plant_id, shift_id, shift_limit],
                    )

                    duplicate = cursor.fetchone()
                    if duplicate:
                        message = f"Shift Based Alert with plant_id-{plant_id}, shift_id-{shift_id} and shift limit-{shift_limit} is already exists"
                        return ApiResponse.response_data(message, status.HTTP_409_CONFLICT)
                    
                    created_at = timezone.now()
                    cursor.execute(
                        """
                        INSERT INTO shift_based_alert 
                        (plant, shift, shift_limit, incharge, created_at, system_id, status)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        RETURNING id
                        """,
                        [
                            plant_id,
                            shift_id,
                            shift_limit,
                            incharge,
                            created_at,
                            system_id,
                            status_value
                        ],
                    )
                    cursor.fetchall()
                    response_data = {
                        'status_code':201,
                        "message": 'Shift Based Energy created successfully',
                    }
                    return ApiResponse.created('True','type_2',response_data)
                   
        except Exception as e:
            return ApiResponse.exception_error('false', str(e))

# Get Shift Alerts Function ::Todo Hold
class GetShiftBasedAlertList(APIView):
    def post(self, request):

        data = request.data
        base_url_path = request.data.get("base_url_path")
        valid_path = get_system_id_from_path(base_url_path)

        if valid_path is None:
            return ApiResponse.response_data("base url path is mismatch", status.HTTP_400_BAD_REQUEST)
        else:
            system_id = get_system_id_from_path(base_url_path)
        
        if not system_id:
            return ApiResponse.response_data("system_id is missing", status.HTTP_400_BAD_REQUEST)
           
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 
                        sba.id,
                        sba.shift_limit,
                        sba.incharge AS incharge_user_id,
                        u.username AS incharge_username,
                        sba.plant AS plant_id,
                        pm.plant_name,
                        sm.shift_name,
                        sm.start_time,
                        sm.end_time,
                        sba.created_at,
                        sba.updated_at,
                        sba.status
                    FROM shift_based_alert sba
                    JOIN shift_mst sm ON sba.shift = sm.id
                    JOIN users_mst u ON sba.incharge = u.id
                    JOIN plant_mst pm ON sba.plant = pm.plant_id
                    WHERE sba.system_id = %s
                    ORDER BY sba.id ASC
                """, [system_id])

                rows = cursor.fetchall()
                columns = [
                    'id', 'shift_limit', 'incharge_user_id', 'incharge_username',
                    'plant_id','plant_name','shift_name', 'start_time', 'end_time',
                    'created_at', 'updated_at', 'status'
                ]

                results = []
                for row in rows:
                    record = dict(zip(columns, row))
                    record['created_at'] = record['created_at'].isoformat() if record['created_at'] else None
                    record['updated_at'] = record['updated_at'].isoformat() if record['updated_at'] else None
                    results.append(record)

                response_data = {
                    "status": "success",
                    "message": f"Found {len(results)} records for system_id={system_id}",
                    "data": results
                }
                return ApiResponse.success('True','type_2',response_data)

        except Exception as e:
            return ApiResponse.exception_error('false', str(e))

# Get Shift Incharge Function ::Todo Hold
class GetShiftIncharges(APIView):
   
    def post(self, request):
        data = request.data
        shift_id = request.data.get('shift_id')
        
        if not shift_id:
            return ApiResponse.response_data("shift_id is required", status.HTTP_400_BAD_REQUEST)
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 
                        asi.id,
                        asi.shift_id,
                        asi.user_master_id AS user_id,
                        um.username
                    FROM asset_shift_incharge asi
                    JOIN users_mst um ON asi.user_master_id = um.id
                    WHERE asi.shift_id = %s
                    ORDER BY asi.id ASC
                """, [shift_id])
                
                rows = cursor.fetchall()
                columns = ['id', 'shift_id', 'user_id', 'username']
                
                results = []
                for row in rows:
                    record = dict(zip(columns, row))
                    results.append(record)
                
                response_data = {
                    "status": "success",
                    "message": f"Found {len(results)} incharge(s) for shift_id={shift_id}",
                    "data": results
                }
                return ApiResponse.success('True','type_2',response_data)
                
        except Exception as e:
            return ApiResponse.exception_error('false', str(e))




