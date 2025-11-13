from .alerts import *
from django.db import connection
from django.utils import timezone
from rest_framework import status
from collections import defaultdict
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import transaction, connection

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

# Gell all Machine with Devices Data Functions ::
# class GetAllMachineWithDevicesDataAPI(APIView):
#     def get(self, request):
#         try:
#             with connection.cursor() as cursor:
#                 cursor.execute("""
#                     SELECT 
#                         mm.id,
#                         mm.model_id,
#                         mm.machine_name,
#                         mm.status,
#                         lm.line_name
#                     FROM model_master mm
#                     INNER JOIN line_mst lm ON mm.model_line = lm.line_id
#                     ORDER BY mm.id
#                 """)

#                 machines = cursor.fetchall()
#                 machine_map = {
#                     mid: {
#                         "machine_id": mid,
#                         "model_id": model_id,
#                         "machine_name": name,
#                         "status": status,
#                         "line_name": line_name,
#                         "machine_total_devices_count":"",
#                         "devices": []
#                     }
#                     for (mid, model_id, name, status, line_name) in machines
#                 }
#                 machine_ids = list(machine_map.keys())
#                 print('=====machine_idsmachine_ids=============',machine_ids)

#                 if not machine_ids:
#                     return ApiResponse.success('True', 'type_2', {
#                         "status": True,
#                         "message": "No machines found",
#                         "count": 0,
#                         "data": []
#                     })

#                 cursor.execute("""
#                     SELECT 
#                         d.id,
#                         d.name,
#                         d.tag,
#                         d.current_status_id,
#                         d.asset_id
#                     FROM device_mst d
#                     WHERE d.asset_id IN %s
#                     ORDER BY d.asset_id, d.id
#                 """, [tuple(machine_ids)])
#                 devices = cursor.fetchall()

#                 device_map = {}
#                 machine_device_groups = defaultdict(list)

#                 for dev in devices:
#                     dev_id, dev_name, tag, status_id, asset_id = dev
#                     device_obj = {
#                         "device_id": dev_id,
#                         "device_name": dev_name,
#                         "tag": tag,
#                         "current_status_id": status_id,
#                         "device_total_parameter_count": 0,
#                         "parameters": []
#                     }
#                     device_map[dev_id] = device_obj
#                     machine_device_groups[asset_id].append(device_obj)

#                 for mid in machine_ids:
#                     machine_map[mid]["machine_total_devices_count"] = len(machine_device_groups[mid])
#                     machine_map[mid]["devices"] = machine_device_groups[mid]

#                 device_ids = list(device_map.keys())

#                 if device_ids:
#                     cursor.execute("""
#                         SELECT DISTINCT
#                             dpm.device_id,
#                             ap.id AS parameter_id,
#                             ap.name AS parameter_name,
#                             ap.unit AS parameter_unit
#                         FROM device_parameter_mst dpm
#                         INNER JOIN asset_parameter ap ON dpm.parameter_id = ap.id
#                         WHERE dpm.device_id IN %s
#                         ORDER BY dpm.device_id, ap.id
#                     """, [tuple(device_ids)])
#                     params = cursor.fetchall()

#                     device_param_groups = defaultdict(list)
#                     for row in params:
#                         dev_id, pid, pname, punit = row
#                         device_param_groups[dev_id].append({
#                             "parameter_id": pid,
#                             "name": pname,
#                             "unit": punit
#                         })

#                     for dev_id, param_list in device_param_groups.items():
#                         if dev_id in device_map:
#                             device_map[dev_id]["parameters"] = param_list
#                             device_map[dev_id]["device_total_parameter_count"] = len(param_list)
                
#                 if machine_ids:
#                     cursor.execute("""
#                         SELECT id, asset_id
#                         FROM alert_config
#                         WHERE asset_id IN %s
#                     """, [tuple(machine_ids)])
#                     alert_configs = cursor.fetchall()
#                     alert_config_ids = [ac[0] for ac in alert_configs]

#                     configured_params = set()
#                     if alert_config_ids:
#                         cursor.execute("""
#                             SELECT DISTINCT device_id, parameter_id
#                             FROM alert_config_parameter_limits
#                             WHERE alert_config_id IN %s
#                         """, [tuple(alert_config_ids)])
#                         alert_limits = cursor.fetchall()
#                         configured_params = set((d_id, p_id) for d_id, p_id in alert_limits)

#                     for dev_id, param_list in device_param_groups.items():
#                         for param in param_list:
#                             param_id = param["parameter_id"]
#                             param["config_parameter_limits"] = (dev_id, param_id) in configured_params

#                 results = list(machine_map.values())
#                 response_data = {
#                     "status": True,
#                     "message": "Machine device-parameter configuration fetched successfully.",
#                     "count": len(results),
#                     "data": results
#                 }
#                 return ApiResponse.success('True', 'type_2', response_data)

#         except Exception as e:
#             return ApiResponse.exception_error('false', str(e))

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

                        # Check if exists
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

                    return Response({
                        "status_code": status.HTTP_201_CREATED if was_created else status.HTTP_200_OK,
                        "message": "Alert configuration processed successfully",
                        "alert_config_id": alert_config_id,
                        "parameters_inserted": inserted_count,
                        "parameters_updated": updated_count,
                        "total_parameters": inserted_count + updated_count
                    }, status=status.HTTP_201_CREATED if was_created else status.HTTP_200_OK)

        except Exception as e:
            return ApiResponse.exception_error('false', str(e))
        
# Get Machine Alert Configurations Parameter ::
class GetMachineAlertConfigParameters(APIView):
    def post(self, request):
        try:
            device_id = request.data.get("device_id")
            if device_id is None:
                return ApiResponse.response_data("device_id is required", status.HTTP_400_BAD_REQUEST)

            try:
                device_id = int(device_id)
            except (ValueError, TypeError):
                return ApiResponse.response_data("device_id must be an integer", status.HTTP_400_BAD_REQUEST)

            with connection.cursor() as cursor:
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
                    WHERE acpl.device_id = %s
                    ORDER BY acpl.device_id, acpl.parameter_id
                    """,
                    [device_id]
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

                response_data = {
                    "status_code": status.HTTP_200_OK,
                    "message": "Device Parameter limits fetched successfully",
                    "total_device_parameters": len(device_parameters),
                    "device_parameters": device_parameters,
                }
                return ApiResponse.success('True', 'type_2', response_data)

        except Exception as e:
            return ApiResponse.exception_error('false', str(e))
        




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

                # Extra Validations
                # cursor.execute("""
                #     SELECT id, asset_id
                #     FROM alert_config
                #     WHERE asset_id IN %s
                # """, [tuple(machine_ids)])
                # alert_configs = cursor.fetchall()
                # alert_config_ids = [ac[0] for ac in alert_configs]

                # configured_params = set()
                # if alert_config_ids:
                #     cursor.execute("""
                #         SELECT DISTINCT device_id, parameter_id
                #         FROM alert_config_parameter_limits
                #         WHERE alert_config_id IN %s
                #     """, [tuple(alert_config_ids)])
                #     alert_limits = cursor.fetchall()
                #     configured_params = set((d_id, p_id) for d_id, p_id in alert_limits)

                # for dev_id, param_list in device_param_groups.items():
                #     for param in param_list:
                #         param_id = param["parameter_id"]
                #         param["config_parameter_limits"] = (dev_id, param_id) in configured_params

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