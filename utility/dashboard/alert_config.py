from .alerts import *
from django.db import connection
from django.utils import timezone
from rest_framework import status
from collections import defaultdict
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import transaction, connection
from datetime import datetime, time
import pytz

class AlertConfigView(APIView):
    def post(self, request):
        try:
            data = request.data
            alert_id = data.get("alert_id") 
            asset_id = data.get("asset_id")
            incharge = data.get("incharge")
            line = data.get("line")
            idle_limit = data.get("idle_limit")
            over_load_limit = data.get("over_load_limit")
            is_active = data.get("is_active", True)  
            idle_time = data.get("idle_time")
            base_url_path = data.get("base_url_path")

            if not asset_id:
                return ApiResponse.response_data("Asset is missing", status.HTTP_400_BAD_REQUEST)
            if not line:
                return ApiResponse.response_data("Line is missing", status.HTTP_400_BAD_REQUEST)
            if not over_load_limit:
                return ApiResponse.response_data("over_load_limit is missing", status.HTTP_400_BAD_REQUEST)
            if not incharge:
                return ApiResponse.response_data("incharge is missing", status.HTTP_400_BAD_REQUEST)

            system_id = get_system_id_from_path(base_url_path)
            if system_id is None:
                return ApiResponse.response_data("Base URL path is mismatch", status.HTTP_400_BAD_REQUEST)

            now = timezone.now()

            with connection.cursor() as cursor:
                if alert_id:
                    cursor.execute("SELECT id FROM alert_config WHERE id = %s", [alert_id])
                    existing = cursor.fetchone()
                    if not existing:
                        return ApiResponse.response_data('Machine Based Alert not found', status.HTTP_404_NOT_FOUND)

                    cursor.execute("""
                        SELECT id FROM alert_config 
                        WHERE id != %s AND asset_id = %s AND line = %s AND overload_limit = %s
                    """, [alert_id, asset_id, line, over_load_limit])
                    duplicate = cursor.fetchone()
                    if duplicate:
                        message = f"Alert for machine ({asset_id}), line({line}) and overload_limit ({over_load_limit}) already exists"
                        return ApiResponse.response_data(message, status.HTTP_409_CONFLICT)

                    cursor.execute("""
                        UPDATE alert_config
                        SET asset_id = %s,
                            incharge = %s,
                            line = %s,
                            idle_limit = %s,
                            overload_limit = %s,
                            status = %s,
                            system_id = %s,
                            idle_time = %s,
                            updated_at = %s
                        WHERE id = %s
                    """, [
                        asset_id, incharge, line, idle_limit, over_load_limit,
                        is_active, system_id, idle_time, now, alert_id
                    ])

                    response_data = {
                        'status_code': 200,
                        "message": 'Machine alert updated successfully',
                    }
                    return ApiResponse.success('True', 'type_2', response_data)
                else:
                    cursor.execute("""
                        SELECT id FROM alert_config
                        WHERE asset_id = %s AND line = %s AND overload_limit = %s
                    """, [asset_id, line, over_load_limit])
                    duplicate = cursor.fetchone()
                    if duplicate:
                        message = f"Alert for machine ({asset_id}), line({line}) and overload_limit ({over_load_limit}) already exists"
                        return ApiResponse.response_data(message, status.HTTP_409_CONFLICT)

                    created_at = timezone.now()
                    updated_at = timezone.now()

                    cursor.execute("""
                        INSERT INTO alert_config (asset_id, incharge, line, idle_limit, overload_limit,
                        status, system_id, idle_time, created_at, updated_at)
                        VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        RETURNING id
                    """, [
                        asset_id, incharge, line, idle_limit, over_load_limit,
                        is_active, system_id, idle_time, created_at, updated_at
                    ])
                    new_id = cursor.fetchone()[0]

                    response_data = {
                        'status_code': 201,
                        "message": 'Machine alert created successfully',
                        'id': new_id
                    }
                    return ApiResponse.created('True', 'type_2', response_data)

        except Exception as e:
            return ApiResponse.exception_error('false', str(e))
        
class GetAlertConfig(APIView):
    
    def post(self, request):
        try:
            base_url_path = request.data.get("base_url_path")

            # Step 1: Validate path
            if not base_url_path:
                return ApiResponse.response_data("base_url_path is missing", status.HTTP_400_BAD_REQUEST)

            # Step 2: Get system_id from path
            system_id = get_system_id_from_path(base_url_path)
            if not system_id:
                return ApiResponse.response_data("Base URL path is mismatch", status.HTTP_400_BAD_REQUEST)

            # Step 3: Query data
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 
                        ac.id,
                        ac.asset_id,
                        ac.incharge,
                        ac.line,
                        ac.idle_limit,
                        ac.overload_limit,
                        ac.status,
                        ac.system_id,
                        ac.idle_time,
                        ac.created_at,
                        ac.updated_at
                    FROM alert_config ac
                    WHERE ac.system_id = %s
                    ORDER BY ac.id ASC
                """, [system_id])

                rows = cursor.fetchall()

                columns = [
                    'id',
                    'asset_id',
                    'incharge',
                    'line',
                    'idle_limit',
                    'overload_limit',
                    'status',
                    'system_id',
                    'idle_time',
                    'created_at',
                    'updated_at',
                ]

                results = [dict(zip(columns, row)) for row in rows]

            # Step 4: Response
            response_data = {
                "status": "success",
                "message": f"Found {len(results)} alert configuration(s) for system_id={system_id}",
                "data": results
            }

            return ApiResponse.success('True', 'type_2', response_data)

        except Exception as e:
            return ApiResponse.exception_error('false', str(e))

# Pass Machine id and Device id to Get Limits
def get_device_paramenter_config_limits(asset_id, device_id):

    if not asset_id:
        return ApiResponse.response_data("asset_id is missing", status.HTTP_400_BAD_REQUEST)
    if not device_id:
        return ApiResponse.response_data("device_id is missing", status.HTTP_400_BAD_REQUEST)

    with connection.cursor() as cursor:
        cursor.execute(
            """
            SELECT id 
            FROM alert_config 
            WHERE asset_id = %s
            """,
            [asset_id]
        )
        alert_config_row = cursor.fetchone()
        if not alert_config_row:
            return []

        alert_config_id = alert_config_row[0]
        cursor.execute(
            """
            SELECT 
                acpl.device_id,
                dm.name,
                acpl.parameter_id,
                ap.name,
                acpl.idle_limit,
                acpl.overload_limit
            FROM alert_config_parameter_limits acpl
            JOIN device_mst dm ON acpl.device_id = dm.id
            JOIN asset_parameter ap ON acpl.parameter_id = ap.id
            WHERE acpl.alert_config_id = %s
              AND acpl.device_id = %s
            ORDER BY acpl.device_id, acpl.parameter_id
            """,
            [alert_config_id, device_id]
        )
        rows = cursor.fetchall()

        device_parameters = [
            {
                "device_id": row[0],
                "device_name": row[1],
                "parameter_id": row[2],   
                "parameter_name": row[3],
                "idle_limit": float(row[4]) if row[4] is not None else None,
                "overload_limit": float(row[5]) if row[5] is not None else None,
            }
            for row in rows
        ]
    return device_parameters

# Get Machine Alert Configurations Parameter ::
class GetMachineAlertConfigParameters(APIView):
    def post(self, request):
        try:
            device_id = request.data.get("device_id")
            asset_id = request.data.get("asset_id")

            if asset_id is None:
                return ApiResponse.response_data("asset_id is required", status.HTTP_400_BAD_REQUEST)
            if device_id is None:
                return ApiResponse.response_data("device_id is required", status.HTTP_400_BAD_REQUEST)
            
            try:
                device_id = int(device_id)
            except (ValueError, TypeError):
                return ApiResponse.response_data("device_id must be an integer", status.HTTP_400_BAD_REQUEST)

            device_parameters = get_device_paramenter_config_limits(asset_id, device_id)

            response_data = {
                "device_parameters": device_parameters,
            }
            return ApiResponse.success('True', 'type_2', response_data)

        except Exception as e:
            return ApiResponse.exception_error('false', str(e))

# Create and Update Machine Based Alert Config Parameter ::
class MachineBasedAlertConfigParameter(APIView):
    def post(self, request):
        data = request.data

        idempotency_key = request.META.get('HTTP_X_IDEMPOTENCY_KEY') or data.get('idempotency_key')
        if idempotency_key:
            with connection.cursor() as cursor:
                cursor.execute(
                    "SELECT 1 FROM alert_config WHERE idempotency_key = %s LIMIT 1",
                    [idempotency_key]
                )
                if cursor.fetchone():
                    return Response({
                        "message": "Request already processed (idempotent)",
                        "status_code": status.HTTP_200_OK
                    }, status=status.HTTP_200_OK)

        asset_id = data.get("asset_id")
        #asset_device_id = data.get("device_id") #:Todo

        base_url_path = data.get("base_url_path")
        device_parameter_array = data.get("device_parameter_array", [])

        errors = []
        if not isinstance(asset_id, int) or asset_id <= 0:
            errors.append("asset_id must be a positive integer")
        if not base_url_path or not isinstance(base_url_path, str):
            errors.append("base_url_path is required and must be a non-empty string")
        if not isinstance(device_parameter_array, list) or not device_parameter_array:
            errors.append("device_parameter_array must be a non-empty list")

        if errors:
            return Response({"error": "; ".join(errors)}, status=status.HTTP_400_BAD_REQUEST)

        for idx, param in enumerate(device_parameter_array):
            if not isinstance(param, dict):
                errors.append(f"Item {idx} must be an object")
                continue
            required = {"device_id", "parameter_id", "idle_limit", "overload_limit"}
            missing = required - param.keys()
            if missing:
                errors.append(f"Item {idx} missing keys: {missing}")
                continue
            if not all(isinstance(param[k], (int, float)) for k in required):
                errors.append(f"Item {idx}: all values must be numeric")

        if errors:
            return Response({"error": "; ".join(errors)}, status=status.HTTP_400_BAD_REQUEST)

        system_id = get_system_id_from_path(base_url_path)
        if system_id is None:
            return Response({"error": "Base URL path is invalid or mismatched"}, status=status.HTTP_400_BAD_REQUEST)

        status_value = data.get("status", True)
        now = timezone.now().isoformat() 

        try:
            with transaction.atomic():
                with connection.cursor() as cursor:

                    cursor.execute(
                        "SELECT id FROM alert_config WHERE asset_id = %s AND system_id = %s",
                        [asset_id, system_id]
                    )
                    row = cursor.fetchone()
                    if row:
                        alert_config_id = row[0]
                        cursor.execute(
                            "UPDATE alert_config SET status = %s, updated_at = %s WHERE id = %s",
                            [status_value, now, alert_config_id]
                        )
                        was_created = False
                    else:
                        idempotency_vals = [idempotency_key] if idempotency_key else []
                        idempotency_cols = ", idempotency_key" if idempotency_key else ""
                        idempotency_placeholder = ", %s" if idempotency_key else ""
                        cursor.execute(
                            f"""
                            INSERT INTO alert_config 
                            (asset_id, system_id, status, created_at, updated_at{idempotency_cols})
                            VALUES (%s, %s, %s, %s, %s{idempotency_placeholder})
                            RETURNING id
                            """,
                            [asset_id, system_id, status_value, now, now] + idempotency_vals
                        )
                        alert_config_id = cursor.fetchone()[0]
                        was_created = True

                    inserted_count = 0
                    updated_count = 0

                    for param in device_parameter_array:
                        device_id = param["device_id"]
                        parameter_id = param["parameter_id"]
                        idle_limit = param["idle_limit"]
                        overload_limit = param["overload_limit"]

                        cursor.execute(
                            """
                            SELECT 1 FROM alert_config_parameter_limits
                            WHERE alert_config_id = %s AND device_id = %s AND parameter_id = %s
                            """,
                            [alert_config_id, device_id, parameter_id]
                        )

                        if cursor.fetchone():
                            # UPDATE Action 
                            cursor.execute(
                                """
                                UPDATE alert_config_parameter_limits
                                SET idle_limit = %s, overload_limit = %s, updated_at = %s
                                WHERE alert_config_id = %s AND device_id = %s AND parameter_id = %s
                                """,
                                [idle_limit, overload_limit, now, alert_config_id, device_id, parameter_id]
                            )
                            updated_count += 1
                        else:
                            # INSERT Action
                            cursor.execute(
                                """
                                INSERT INTO alert_config_parameter_limits
                                (alert_config_id, device_id, parameter_id, idle_limit, overload_limit, created_at, updated_at)
                                VALUES (%s, %s, %s, %s, %s, %s, %s)
                                """,
                                [alert_config_id, device_id, parameter_id, idle_limit, overload_limit, now, now]
                            )
                            inserted_count += 1

                        # device_parameters = get_device_paramenter_config_limits(asset_id, asset_device_id)

                    return Response({
                        "status_code": status.HTTP_201_CREATED if was_created else status.HTTP_200_OK,
                        "message": "Alert configuration processed successfully",
                        "alert_config_id": alert_config_id,
                        "parameters_inserted": inserted_count,
                        "parameters_updated": updated_count,
                        "total_parameters": inserted_count + updated_count,
                        # "device_parameters": device_parameters,
                    }, status=status.HTTP_201_CREATED if was_created else status.HTTP_200_OK)

        except Exception as e:
            return ApiResponse.exception_error('false', str(e))
        
# Get All Machine Device With Parameter ::
class GetAllMachineWithDevicesDataAPI(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 
                        mm.id,
                        mm.model_id,
                        mm.machine_name,
                        mm.status,
                        lm.line_name
                    FROM model_master mm
                    LEFT JOIN line_mst lm ON mm.model_line = lm.line_id
                    ORDER BY mm.id
                """)

                machines = cursor.fetchall()
                machine_map = {}
                for row in machines:
                    mid, model_id, name, status, line_name = row
                    machine_map[mid] = {
                        "machine_id": mid,
                        "model_id": model_id,
                        "machine_name": name,
                        "status": status,
                        "line_name": line_name or "-",
                        "machine_total_devices_count": 0,
                        "devices": []
                    }

                machine_ids = list(machine_map.keys())
                if not machine_ids:
                    return ApiResponse.success('True', 'type_2', {
                        "status": True,
                        "message": "No machines found",
                        "count": 0,
                        "data": []
                    })

                cursor.execute("""
                    SELECT 
                        d.id,
                        d.name,
                        d.tag,
                        d.current_status_id,
                        d.asset_id
                    FROM device_mst d
                    WHERE d.asset_id IN %s
                    ORDER BY d.asset_id, d.id
                """, [tuple(machine_ids)])
                devices = cursor.fetchall()

                device_map = {}
                machine_device_groups = defaultdict(list)

                for dev in devices:
                    dev_id, dev_name, tag, status_id, asset_id = dev
                    device_obj = {
                        "device_id": dev_id,
                        "device_name": dev_name,
                        "tag": tag,
                        "current_status_id": status_id,
                        "device_total_parameter_count": 0,
                        "parameters": []
                    }
                    device_map[dev_id] = device_obj
                    if asset_id in machine_map:
                        machine_device_groups[asset_id].append(device_obj)

                for mid in machine_ids:
                    machine_map[mid]["devices"] = machine_device_groups[mid]
                    machine_map[mid]["machine_total_devices_count"] = len(machine_device_groups[mid])

                device_ids = list(device_map.keys())
                if device_ids:
                    cursor.execute("""
                        SELECT 
                            dpm.device_id,
                            ap.id AS parameter_id,
                            ap.name AS parameter_name,
                            ap.unit AS parameter_unit
                        FROM device_parameter_mst dpm
                        INNER JOIN asset_parameter ap ON dpm.parameter_id = ap.id
                        WHERE dpm.device_id IN %s
                        GROUP BY dpm.device_id, ap.id, ap.name, ap.unit
                        ORDER BY dpm.device_id, ap.id
                    """, [tuple(device_ids)])
                    params = cursor.fetchall()

                    device_param_groups = defaultdict(list)
                    for row in params:
                        dev_id, pid, pname, punit = row
                        device_param_groups[dev_id].append({
                            "parameter_id": pid,
                            "name": pname,
                            "unit": punit
                        })

                    for dev_id, param_list in device_param_groups.items():
                        if dev_id in device_map:
                            device_map[dev_id]["parameters"] = param_list
                            device_map[dev_id]["device_total_parameter_count"] = len(param_list)

                results = list(machine_map.values())
                response_data = {
                    "status": True,
                    "message": "Machine device-parameter configuration fetched successfully.",
                    "count": len(results),
                    "data": results
                }
                return ApiResponse.success('True', 'type_2', response_data)

        except Exception as e:
            return ApiResponse.exception_error('false', str(e))
        
############################## Testing ######################################################

class GetTestMachineAlertConfigParameters(APIView):
    def post(self, request):
        
        device_id = request.data.get("device_id")
        asset_id = request.data.get("asset_id")

        if asset_id is None:
            return ApiResponse.response_data("asset_id is required", status.HTTP_400_BAD_REQUEST)
        if device_id is None:
            return ApiResponse.response_data("device_id is required", status.HTTP_400_BAD_REQUEST)

        try:
            device_id = int(device_id)
            asset_id = int(asset_id)
        except (ValueError, TypeError):
            return ApiResponse.response_data(
                "Both device_id and asset_id must be integers",
                status.HTTP_400_BAD_REQUEST
            )

        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 
                        d.id,
                        d.name,
                        d.tag,
                        d.current_status_id,
                        d.asset_id
                    FROM device_mst d
                    WHERE d.asset_id = %s AND d.id = %s
                """, [asset_id, device_id])

                row = cursor.fetchone()
                if not row:
                    return ApiResponse.response_data(
                        "Device not found for the given asset_id and device_id",
                        status.HTTP_404_NOT_FOUND
                    )

                dev_id, dev_name, tag, status_id, asset_id_db = row
                device_obj = {
                    "device_id": dev_id,
                    "device_name": dev_name,
                    "tag": tag,
                    "current_status_id": status_id,
                    "device_total_parameter_count": 0,
                    "parameters": []
                }

                cursor.execute("""
                    SELECT DISTINCT ON (ap.id)
                        ap.id AS parameter_id,
                        ap.name AS parameter_name,
                        ap.unit AS parameter_unit
                    FROM device_parameter_mst dpm
                    INNER JOIN asset_parameter ap ON dpm.parameter_id = ap.id
                    WHERE dpm.device_id = %s
                    ORDER BY ap.id
                """, [dev_id])

                params = cursor.fetchall()
                param_list = [
                    {
                        "parameter_id": pid,
                        "name": pname,
                        "unit": punit
                    }
                    for pid, pname, punit in params
                ]

                device_obj["parameters"] = param_list
                device_obj["device_total_parameter_count"] = len(param_list)

                device_parameters = get_device_paramenter_config_limits(asset_id, device_id)
                device_obj["available_device_parameters_limit_count"] = len(device_parameters)
                device_obj["device_parameters"] = device_parameters

                response_data = [device_obj]
                return ApiResponse.success('True', 'type_2', response_data)

        except Exception as e:
            return ApiResponse.exception_error('false', str(e))
        

# class AlertStatusByConfigAPIView(APIView):
   
#     def get(self, request, *args, **kwargs):
#         try:
#             with connection.cursor() as cursor:
#                 # Step 1: Get all alert configs
#                 cursor.execute("""
#                     SELECT 
#                         device_id,
#                         parameter_id,
#                         idle_limit::FLOAT8,
#                         overload_limit::FLOAT8
#                     FROM alert_config_parameter_limits
#                     ORDER BY device_id, parameter_id
#                 """)
#                 configs = cursor.fetchall()

#                 results = []
#                 # Step 2: For each config, get latest reading
#                 for device_id, param_id, idle_lim, overload_lim in configs:
#                     cursor.execute("""
#                         SELECT raw_value::FLOAT8
#                         FROM asset_reading
#                         WHERE parameter_id = %s
#                           AND raw_value IS NOT NULL
#                         ORDER BY id DESC
#                         LIMIT 1
#                     """, [param_id])

#                     row = cursor.fetchone()
#                     raw_value = row[0] if row else None

#                     if raw_value is None:
#                         status_label = "NO_DATA"
#                     elif idle_lim is not None and raw_value < idle_lim:
#                         status_label = "IDLE"
#                     elif overload_lim is not None and raw_value > overload_lim:
#                         status_label = "OVERLOAD"
#                     else:
#                         status_label = "NORMAL"

#                     results.append({
#                         "device_id": device_id,
#                         "parameter_id": param_id,
#                         "idle_limit": idle_lim,
#                         "overload_limit": overload_lim,
#                         "raw_value": raw_value,
#                         "status": status_label
#                     })

#             return Response({
#                 "success": True,
#                 "count": len(results),
#                 "data": results
#             }, status=status.HTTP_200_OK)

#         except Exception as e:
#             return ApiResponse.exception_error('false', str(e))





class AlertConfigForDevicesAPIView(APIView):
    def get(self, request, *args, **kwargs):
        try:
            now_utc = timezone.now()
            today_utc_date = now_utc.date()

            start_utc = timezone.make_aware(
                timezone.datetime.combine(today_utc_date, time.min),
                timezone=timezone.utc
            )
            end_utc = timezone.make_aware(
                timezone.datetime.combine(today_utc_date, time.max),
                timezone=timezone.utc
            )

            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 
                        ar.id,
                        ar.device_parameter_id,
                        dpm.device_id,
                        dpm.parameter_id,
                        ar.raw_value::FLOAT8,
                        acpl.idle_limit::FLOAT8,
                        acpl.overload_limit::FLOAT8,
                        dm.name AS device_name, 
                        ap.name AS parameter_name 
                    FROM asset_reading ar
                    INNER JOIN device_parameter_mst dpm 
                        ON ar.device_parameter_id = dpm.id
                    INNER JOIN alert_config_parameter_limits acpl 
                        ON dpm.device_id = acpl.device_id 
                        AND dpm.parameter_id = acpl.parameter_id
                    INNER JOIN device_mst dm  
                        ON dpm.device_id = dm.id
                    INNER JOIN asset_parameter ap 
                        ON dpm.parameter_id = ap.id            
                    WHERE ar.raw_value IS NOT NULL
                    AND ar.timestamp >= %s
                    AND ar.timestamp <= %s
                    AND acpl.overload_limit IS NOT NULL
                    AND ar.raw_value > acpl.overload_limit
                    ORDER BY ar.id ASC
                """, [start_utc, end_utc])

                rows = cursor.fetchall()
            
            results = []
            for row in rows:
                (
                    id, dparam_id, dev_id, param_id,
                    raw_val, idle, overload,
                    device_name, parameter_name
                ) = row

                results.append({
                    "asset_reading_id": id,
                    "device_parameter_id": dparam_id,
                    "device_id": dev_id,
                    "device_name": device_name,
                    "parameter_id": param_id,
                    "parameter_name": parameter_name, 
                    "raw_value": raw_val,
                    "idle_limit": idle,
                    "overload_limit": overload,
                    "status": "OVERLOAD"
                })

            if not results:
                return Response({
                    "success": True,
                    "message": "No device parameter is high reading found",
                    "device_parameter_alert_count":0,
                    "data": []
                }, status=status.HTTP_200_OK)
            else:
                return Response({
                    "success": True,
                    "message": "High reading(s) found",
                    "device_parameter_alert_count": len(results),
                    "data": results
                }, status=status.HTTP_200_OK)

        except Exception as e:
            return ApiResponse.exception_error('false', str(e))