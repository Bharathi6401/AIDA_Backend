from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection
import json
from datetime import datetime
import pytz


class AirMonitoringAPIView(APIView):
    """
    API endpoint to return current readings and historical data
    for Air Monitoring screen.
    """

    def get(self, request):
        query = """
        WITH latest_readings AS (
            SELECT DISTINCT ON (ar.parameter_id)
                ar.parameter_id,
                ar.timestamp,
                ar.value,
                ap.name AS parameter_name,
                ap.unit
            FROM asset_reading ar
            JOIN asset_parameter ap ON ap.id = ar.parameter_id
            WHERE ap.name IN (
                'Air Press Inlet',
                'Air Temp Inlet',
                'Air Press Outlet',
                'Air Temp Outlet',
                'CFM',
                'Air Consumption',
                'Dew Point'
            )
            ORDER BY ar.timestamp DESC
        ),
        latest_json AS (
            SELECT jsonb_object_agg(
                REPLACE(ap.name, ' ', ''),   -- "Air Press Inlet" → "AirPressInlet"
                jsonb_build_object(
                    'parameter_name', ap.name,
                    'current_value', lr.value,
                    'min_limit', NULL,
                    'max_limit', NULL,
                    'unit', ap.unit
                )
            ) AS data
            FROM latest_readings lr
            JOIN asset_parameter ap ON ap.id = lr.parameter_id
        ),
        readings AS (
            SELECT 
                ar.parameter_id,
                ar.timestamp,
                ar.value,
                ap.name AS parameter_name
            FROM asset_reading ar
            JOIN asset_parameter ap ON ap.id = ar.parameter_id
            WHERE ap.name IN (
                'Air Press Inlet',
                'Air Press Outlet',
                'Air Temp Inlet',
                'Air Temp Outlet',
                'Dew Point',
                'CFM'
            )
            ORDER BY ar.timestamp
        ),
        air_pressure AS (
            SELECT jsonb_build_object(
                'Inlet',  COALESCE(jsonb_agg(
                                jsonb_build_object('timestamp', r.timestamp, 'value', r.value)
                          ) FILTER (WHERE r.parameter_name = 'Air Press Inlet'), '[]'::jsonb),
                'Outlet', COALESCE(jsonb_agg(
                                jsonb_build_object('timestamp', r.timestamp, 'value', r.value)
                          ) FILTER (WHERE r.parameter_name = 'Air Press Outlet'), '[]'::jsonb)
            ) AS data
            FROM readings r
        ),
        air_temp AS (
            SELECT jsonb_build_object(
                'Inlet',  COALESCE(jsonb_agg(
                                jsonb_build_object('timestamp', r.timestamp, 'value', r.value)
                          ) FILTER (WHERE r.parameter_name = 'Air Temp Inlet'), '[]'::jsonb),
                'Outlet', COALESCE(jsonb_agg(
                                jsonb_build_object('timestamp', r.timestamp, 'value', r.value)
                          ) FILTER (WHERE r.parameter_name = 'Air Temp Outlet'), '[]'::jsonb)
            ) AS data
            FROM readings r
        ),
        dew_point AS (
            SELECT COALESCE(jsonb_agg(
                jsonb_build_object('timestamp', r.timestamp, 'value', r.value)
                ORDER BY r.timestamp
            ), '[]'::jsonb) AS data
            FROM readings r
            WHERE r.parameter_name = 'Dew Point'
        ),
        cfm AS (
            SELECT COALESCE(jsonb_agg(
                jsonb_build_object('timestamp', r.timestamp, 'value', r.value)
                ORDER BY r.timestamp
            ), '[]'::jsonb) AS data
            FROM readings r
            WHERE r.parameter_name = 'CFM'
        )
        SELECT jsonb_build_object(
            'current_readings', (SELECT data FROM latest_json),
            'historical_data', jsonb_build_object(
                'AirPressure',   (SELECT data FROM air_pressure),
                'AirTemperature',(SELECT data FROM air_temp),
                'DewPoint',      (SELECT data FROM dew_point),
                'CFM',           (SELECT data FROM cfm)
            )
        ) AS final_json;
        """

        with connection.cursor() as cursor:
            cursor.execute(query)
            row = cursor.fetchone()
            result = row[0]
        result_dict = json.loads(result)
        return JsonResponse(result_dict, safe=False)


# class AirMonitoringDashboadrAPIView(APIView):
#     def post(self,request):
#         from_date = request.data.get("from_date")
#         to_date = request.data.get("to_date")
#         area_id = request.data.get("area_id")
#         device_id = request.data.get("device_id")

#         def parse_date_safe(date_str, is_end=False):
#             try:
#                 dt = datetime.fromisoformat(date_str)
#             except ValueError:
#                 dt = datetime.strptime(date_str, "%Y-%m-%d")
#                 if is_end:
#                     dt = dt.replace(hour=23, minute=59, second=59)
#                 else:
#                     dt = dt.replace(hour=0, minute=0, second=0)
#             if dt.tzinfo is None:
#                 dt = pytz.UTC.localize(dt)
#             else:
#                 dt = dt.astimezone(pytz.UTC)
#             return dt
        
#         now = datetime.now(pytz.UTC)
#         if from_date and to_date:
#             start_date = parse_date_safe(from_date, is_end=False)
#             end_date = parse_date_safe(to_date, is_end=True)
#         else:
#             start_date = now.replace(hour=0, minute=0, second=0, microsecond=0)
#             end_date = now

#         ist = pytz.timezone("Asia/Kolkata")

#         with connection.cursor() as cursor:
#             cursor.execute("SELECT id FROM model_master ORDER BY id")
#             model_columns = [col[0] for col in cursor.description]
#             model_rows = cursor.fetchall()
#             machines = [dict(zip(model_columns, row)) for row in model_rows]
#             model_ids = [m["id"] for m in machines]

#             devices, device_ids = [], []
#             if model_ids:
#                 format_ids = ','.join(['%s'] * len(model_ids))
#                 cursor.execute(
#                     f"""
#                     SELECT id, name, asset_id,area_id
#                     FROM device_mst dm
#                     JOIN area_mst am on dm.area_id = am.area_id
#                     WHERE asset_id IN ({format_ids})
#                     ORDER BY id
#                     """,
#                     [model_ids,area_id,device_id]
#                 )
#                 device_columns = [col[0] for col in cursor.description]
#                 device_rows = cursor.fetchall()
#                 devices = [dict(zip(device_columns, row)) for row in device_rows]
#                 device_ids = [d["id"] for d in devices]
#         data = {
#             "machines": machines,
#             "devices": devices,
#         }
#         return JsonResponse(data, status=200)


class AirMonitoringDashboardAPIView(APIView):
    def post(self, request):
       
        # 🧾 1️⃣ Read input parameters
        from_date = request.data.get("from_date")
        to_date = request.data.get("to_date")
        area_ids = request.data.get("area_ids") or []
        device_ids_filter = request.data.get("device_ids") or []

        print(area_ids,'area_ids')
        print(device_ids_filter,'device_ids_filter')

        # ✅ Ensure they are lists even if single value is sent
        if isinstance(area_ids, (int, str)):
            area_ids = [area_ids]
        if isinstance(device_ids_filter, (int, str)):
            device_ids_filter = [device_ids_filter]

        # 🕒 2️⃣ Date parsing helper
        def parse_date_safe(date_str, is_end=False):
            try:
                dt = datetime.fromisoformat(date_str)
            except ValueError:
                dt = datetime.strptime(date_str, "%Y-%m-%d")
                if is_end:
                    dt = dt.replace(hour=23, minute=59, second=59)
                else:
                    dt = dt.replace(hour=0, minute=0, second=0)
            if dt.tzinfo is None:
                dt = pytz.UTC.localize(dt)
            else:
                dt = dt.astimezone(pytz.UTC)
            return dt

        # 🧭 3️⃣ Default to today if not provided
        now = datetime.now(pytz.UTC)
        if from_date and to_date:
            start_date = parse_date_safe(from_date, is_end=False)
            end_date = parse_date_safe(to_date, is_end=True)
        else:
            start_date = now.replace(hour=0, minute=0, second=0, microsecond=0)
            end_date = now
        
        ist = pytz.timezone("Asia/Kolkata")

        with connection.cursor() as cursor:
            # 4️⃣ Fetch all models
            cursor.execute("SELECT id FROM model_master ORDER BY id")
            model_rows = cursor.fetchall()
            model_ids = [row[0] for row in model_rows]

            if not model_ids:
                return JsonResponse({"devices": [], "readings": [], "parameter_summary": {}})

            # 5️⃣ Build device query dynamically
            base_query = """
                SELECT 
                    dm.id AS device_id,
                    dm.name AS device_name,
                    dm.asset_id,
                    dm.created_at,
                    am.area_id,
                    am.area_name
                FROM device_mst dm
                JOIN area_mst am ON dm.area_id = am.area_id
                WHERE dm.asset_id IN %s
            """
            params = [tuple(model_ids)]

            # ✅ Multiple area filters
            if area_ids:
                area_placeholders = ",".join(["%s"] * len(area_ids))
                base_query += f" AND dm.area_id IN ({area_placeholders})"
                params.extend(area_ids)

            # ✅ Multiple device filters
            if device_ids_filter:
                device_placeholders = ",".join(["%s"] * len(device_ids_filter))
                base_query += f" AND dm.id IN ({device_placeholders})"
                params.extend(device_ids_filter)

            # ✅ Filter devices by created_at if dates provided
            if from_date and to_date:
                base_query += " AND dm.created_at BETWEEN %s AND %s"
                params.extend([start_date, end_date])

            base_query += " ORDER BY dm.id"

            cursor.execute(base_query, params)
            device_columns = [col[0] for col in cursor.description]
            device_rows = cursor.fetchall()
            devices = [dict(zip(device_columns, row)) for row in device_rows]
            device_ids = [d["device_id"] for d in devices]

            # 6️⃣ Fetch latest readings for those devices within date range
            readings = []
            if device_ids:

                device_placeholders = ",".join(["%s"] * len(device_ids))
                cursor.execute(
                    f"""
                    SELECT 
                        dpm.device_id,
                        ap.id AS parameter_id,
                        ap.name,
                        ap.unit,
                        ar.value,
                        ar.timestamp
                    FROM device_parameter_mst dpm
                    JOIN asset_parameter ap ON ap.id = dpm.parameter_id
                    JOIN asset_reading ar ON ar.device_parameter_id = dpm.id
                                        AND ar.parameter_id = ap.id
                                        AND ar.timestamp BETWEEN %s AND %s
                    WHERE dpm.device_id IN ({device_placeholders})
                    AND ap.name IN (
                        'Air Pressure Inlet',
                        'Air Temp Inlet',
                        'Air Pressure Outlet',
                        'Air Temp Outlet',
                        'CFM',
                        'Air Consumption',
                        'Dew Point'
                    )
                    ORDER BY dpm.device_id, ap.id, ar.timestamp DESC
                    """,
                    [start_date, end_date, *device_ids],
                )

                reading_columns = [col[0] for col in cursor.description]
                reading_rows = cursor.fetchall()
                readings = [dict(zip(reading_columns, row)) for row in reading_rows]

            parameter_summary = {}

            for r in readings:
                name = r["name"]
                value = r["value"]
                unit = r["unit"]
                timestamp = r["timestamp"]

                if value is None:
                    continue

                value = float(value)

                if name not in parameter_summary:
                    parameter_summary[name] = {
                        "sum": value,
                        "min": value,
                        "max": value,
                        "unit": unit,
                        "latest_value": value,
                        "latest_timestamp": timestamp,
                    }
                else:
                    data = parameter_summary[name]
                    data["sum"] += value
                    data["min"] = min(data["min"], value)
                    data["max"] = max(data["max"], value)


                    if not data.get("unit"):
                        data["unit"] = unit

                    # Update latest value if timestamp is newer
                    if timestamp > data["latest_timestamp"]:
                        data["latest_value"] = value
                        data["latest_timestamp"] = timestamp

            for p in parameter_summary.values():
                if isinstance(p["latest_timestamp"], datetime):
                    p["latest_timestamp"] = (
                        p["latest_timestamp"]
                        .astimezone(ist).strftime("%Y-%m-%d %H:%M:%S%z")
                    )
            for r in readings:
                ts = r.get("timestamp")
                if isinstance(ts, datetime):
                    r["timestamp"] = (
                        ts.astimezone(ist)
                        .strftime("%Y-%m-%d %H:%M:%S%z")
                    )


            air_pressure_readings = []
            if device_ids:
                print(device_ids, 'device_ids')
                device_placeholders = ",".join(["%s"] * len(device_ids))
                print('device_placeholders', device_placeholders)

                cursor.execute(f"""
                    SELECT dpm.device_id, ar.id, ar.value, ar.raw_value, ar.timestamp,
                            ap.code, ap.name,ap.unit
                    FROM asset_reading ar
                    JOIN device_parameter_mst dpm ON  dpm.id = ar.device_parameter_id
                    JOIN asset_parameter ap ON ar.parameter_id = ap.id
                    WHERE 
                        dpm.device_id IN ({device_placeholders})
                        AND (
                            LOWER(ap.code) = 'psi' 
                            OR LOWER(ap.name) IN ('air pressure inlet','air pressure outlet')
                        )
                        AND ar.timestamp BETWEEN %s AND %s
                    
                    ORDER BY ar.timestamp DESC
                    LIMIT 50
                """, [*device_ids, start_date, end_date])

                rows = cursor.fetchall()
                print(rows, 'rows')

                for r in rows:
                    ts_local = r[4].astimezone(ist).strftime("%Y-%m-%d %H:%M:%S%z")
                    air_pressure_readings.append({
                        "device_id": r[0],
                        "reading_id": r[1],
                        "value": float(r[2]) if r[2] is not None else None,
                        "raw_value": int(r[3]) if r[3] is not None else None,
                        "timestamp": ts_local,
                        "parameter_name": r[6] or r[5]
                    })




            air_Temperature_readings = []
            if device_ids:
                device_placeholders = ",".join(["%s"] * len(device_ids))

                cursor.execute(f"""
                    SELECT dpm.device_id, ar.id, ar.value, ar.raw_value, ar.timestamp, 
                        ap.code, ap.name,ap.unit
                    FROM asset_reading ar
                    JOIN device_parameter_mst dpm ON dpm.id = ar.device_parameter_id
                    JOIN asset_parameter ap ON ar.parameter_id = ap.id
                    WHERE 
                        dpm.device_id IN ({device_placeholders})
                    AND (
                    LOWER(ap.code) = '°C' 
                    OR LOWER(ap.name) = 'air temp inlet' OR LOWER(ap.name) = 'air temp outlet')
                    AND ar.timestamp BETWEEN %s AND %s
                    ORDER BY ar.timestamp DESC
                    LIMIT 15
                """, [*device_ids, start_date, end_date])

                rows = cursor.fetchall()
                parameter_name = None

                for r in rows:
                    ts_local = r[4].astimezone(ist).strftime("%Y-%m-%d %H:%M:%S%z")
                    air_Temperature_readings.append({
                        "device_id": r[0],
                        "reading_id": r[1],
                        "value": float(r[2]) if r[2] is not None else None,
                        "raw_value": int(r[3]) if r[3] is not None else None,
                        "timestamp": ts_local
                    })
                    if not parameter_name:
                        parameter_name = r[6] or r[5]
                
                
            DewPoint_readings = []
            if device_ids:
                device_placeholders = ",".join(["%s"] * len(device_ids))

                cursor.execute(f"""
                    SELECT dpm.device_id, ar.id, ar.value, ar.raw_value, ar.timestamp, ap.code, ap.name
                    FROM asset_reading ar
                    JOIN device_parameter_mst dpm ON dpm.id = ar.device_parameter_id
                    JOIN asset_parameter ap ON ar.parameter_id = ap.id
                    WHERE 
                        dpm.device_id IN ({device_placeholders})
                        AND (
                        LOWER(ap.code) = '°C' OR LOWER(ap.name) = 'dew point') 
                    AND ar.timestamp BETWEEN %s AND %s
                    ORDER BY ar.timestamp DESC
                    LIMIT 15
                """, [*device_ids, start_date, end_date])

                rows = cursor.fetchall()
                parameter_name = None

                for r in rows:
                    ts_local = r[4].astimezone(ist).strftime("%Y-%m-%d %H:%M:%S%z")
                    DewPoint_readings.append({
                        "device_id": r[0],
                        "reading_id": r[1],
                        "value": float(r[2]) if r[2] is not None else None,
                        "raw_value": int(r[3]) if r[3] is not None else None,
                        "timestamp": ts_local
                    })
                    if not parameter_name:
                        parameter_name = r[6] or r[5]

            Cfm_readings = []
            if device_ids:
                device_placeholders = ",".join(["%s"] * len(device_ids))

                cursor.execute(f"""
                    SELECT dpm.device_id, ar.id, ar.value, ar.raw_value, ar.timestamp, 
                        ap.code, ap.name, ap.unit
                    FROM asset_reading ar
                    JOIN device_parameter_mst dpm ON dpm.id = ar.device_parameter_id
                    JOIN asset_parameter ap ON dpm.parameter_id = ap.id
                    WHERE 
                        dpm.device_id IN ({device_placeholders})
                        AND (
                            LOWER(ap.code) = 'cfm' OR LOWER(ap.name) = 'cfm'
                        )
                        AND ar.timestamp BETWEEN %s AND %s
                    ORDER BY ar.timestamp DESC
                    LIMIT 15
                """, [*device_ids, start_date, end_date])

                rows = cursor.fetchall()
                parameter_name = None

                for r in rows:
                    ts_local = r[4].astimezone(ist).strftime("%Y-%m-%d %H:%M:%S%z")
                    Cfm_readings.append({
                        "device_id": r[0],
                        "reading_id": r[1],
                        "value": float(r[2]) if r[2] is not None else None,
                        "raw_value": int(r[3]) if r[3] is not None else None,
                        "timestamp": ts_local,
                        "parameter_name": r[6] or r[5],
                        "unit": r[7]
                    })
                    if not parameter_name:
                        parameter_name = r[6] or r[5]




        # 8️⃣ Return combined response
        return JsonResponse({
            "from_date": start_date.isoformat(),
            "to_date": end_date.isoformat(),
            # "devices": devices,
            # "readings": readings,
            "parameter_summary": parameter_summary,
            "air_pressure": air_pressure_readings,
            "air_temperature": air_Temperature_readings,
            "dew_point_readings": DewPoint_readings,
            "cfm_readings": Cfm_readings,
        }, safe=False)





































