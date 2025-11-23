from rest_framework.views import APIView
from django.db import connection
from django.http import JsonResponse
from django.utils.timezone import localtime
import pytz
from datetime import datetime, timedelta
from collections import defaultdict
from statistics import mean
from utility.response import *
from rest_framework import status
import random
# Asset List API 
class AssetListAPIView(APIView):
    """
    Fetch all devices
    """
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT id, name
                    FROM device_mst
                    ORDER BY id
                """)
                rows = cursor.fetchall()

            data = [{"id": row[0], "name": row[1]} for row in rows]
            return ApiResponse.success('true','type_2',data)

        except Exception as e:
            return ApiResponse.exception_error('false',str(e))

# Device Parameters API
class DeviceParametersAPIView(APIView):
    """
    Fetch all parameters of a given device with their latest phase-wise values
    """

    def post(self, request):
        try:
            device_id = request.data.get("device_id")
            if not device_id:
                return ApiResponse.validation_error('False', 'device_id is required')
            data = {}

            with connection.cursor() as cursor:
                # 1. Fetch device info
                cursor.execute("""
                    SELECT id, name
                    FROM device_mst
                    WHERE id = %s
                """, [device_id])
                device_row = cursor.fetchone()
                if not device_row:
                    return ApiResponse.not_found_error('False','Device not found')
                    
                data["device"] = {"id": device_row[0], "name": device_row[1]}

                # 2. Fetch latest parameter values with phases
                cursor.execute("""
                    SELECT 
                        ap.id AS parameter_id,
                        ap.name AS parameter_name,
                        ap.unit,
                        ph.name AS phase_name,
                        ar.value,
                        ar.timestamp
                    FROM asset_parameter ap
                    JOIN parameter_mapping pm 
                        ON ap.id = pm.asset_parameter_id
                    JOIN phase_mst ph 
                        ON pm.phase_id = ph.id
                    JOIN asset_reading ar 
                        ON ar.parameter_mapping_id = pm.id
                    WHERE ap.device_id = %s
                    AND ar.timestamp = (
                        SELECT MAX(ar2.timestamp)
                        FROM asset_reading ar2
                        WHERE ar2.parameter_mapping_id = pm.id
                    )
                    ORDER BY ph.name, ap.name
                """, [device_id])

                rows = cursor.fetchall()

                parameters = []
                for param_id, param_name, unit, phase_name, value, ts in rows:
                    parameters.append({
                        "parameter_id": param_id,
                        "name": param_name,
                        "phase": phase_name,
                        "unit": unit,
                        "value": value,
                        "timestamp": ts
                    })

                data["parameters"] = parameters
            return ApiResponse.success('true','type_2',data)
            
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))

# Device Average Current & Voltage API
class DeviceAverageCurrentVoltageAPIView(APIView):
    """
    Fetch average Current and Voltage for a given device
    """
    def post(self, request):
        
        try:
            device_id = request.data.get("device_id")
            if not device_id:
                return ApiResponse.validation_error('False', 'device_id is required')
               
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT
                        AVG(CASE WHEN ap.code = 'CURR' THEN ar.value END) AS avg_current,
                        AVG(CASE WHEN ap.code = 'VOLT' THEN ar.value END) AS avg_voltage
                    FROM asset_reading ar
                    JOIN parameter_mapping pm ON ar.parameter_mapping_id = pm.id
                    JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
                    WHERE ap.device_id = %s;
                """, [device_id])

                row = cursor.fetchone()

            data = {
                "device_id": device_id,
                "avg_current": round(float(row[0]), 2) if row[0] is not None else None,  # 2 decimal places
                "avg_voltage": round(float(row[1]), 2) if row[1] is not None else None,
                # "avg_current": float(row[0]) if row[0] is not None else None,
                # "avg_voltage": float(row[1]) if row[1] is not None else None
            }
            return ApiResponse.success('true','type_2',data)
        
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))

# Phase-wise Total Current & Voltage API
class PhaseWiseTotalCurrentVoltageAPIView(APIView):
    """
    Fetch total Current and Voltage (sum) per phase for a given device
    """

    def post(self, request):
        try:
            
            device_id = request.data.get("device_id")
            if not device_id:
                return ApiResponse.validation_error('False', 'device_id is required')

            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT
                        ph.name AS phase,
                        SUM(CASE WHEN ap.code = 'CURR' THEN ar.value END) AS total_current,
                        SUM(CASE WHEN ap.code = 'VOLT' THEN ar.value END) AS total_voltage
                    FROM asset_reading ar
                    JOIN parameter_mapping pm ON ar.parameter_mapping_id = pm.id
                    JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
                    JOIN phase_mst ph ON pm.phase_id = ph.id
                    WHERE ap.device_id = %s
                    GROUP BY ph.name
                    ORDER BY ph.name;
                """, [device_id])

                rows = cursor.fetchall()

            phases = []
            for phase_name, total_current, total_voltage in rows:
                phases.append({
                    "phase": phase_name,
                    "total_current": float(total_current) if total_current is not None else None,
                    "total_voltage": float(total_voltage) if total_voltage is not None else None,
                })

            data = {
                "device_id": device_id,
                "phases": phases
            }
            return ApiResponse.success('true','type_2',data)
           
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))

# KVAH History API
class KvahHistoryAPIView(APIView):
    """
    Fetch last 5 readings for the latest parameter_mapping 
    of a given device where parameter is KVAH
    """

    def post(self, request):
        
        try:
            device_id = request.data.get("device_id")
            if not device_id:
                return ApiResponse.validation_error('False', 'device_id is required')
               
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 
                        ar.id,
                        ar.value,
                        ar.raw_value,
                        ar.timestamp,
                        ap.code,
                        ap.name
                    FROM asset_reading ar
                    JOIN parameter_mapping pm 
                        ON ar.parameter_mapping_id = pm.id
                    JOIN asset_parameter ap 
                        ON pm.asset_parameter_id = ap.id
                    WHERE ap.device_id = %s
                    AND (LOWER(ap.code) = 'kvah' OR LOWER(ap.name) = 'kvah')
                    AND pm.id = (
                        SELECT pm2.id 
                        FROM parameter_mapping pm2
                        JOIN asset_parameter ap2 ON pm2.asset_parameter_id = ap2.id
                        WHERE ap2.device_id = %s
                            AND (LOWER(ap2.code) = 'kvah' OR LOWER(ap2.name) = 'kvah')
                        ORDER BY pm2.created_at DESC
                        LIMIT 1
                    )
                    ORDER BY ar.timestamp DESC
                    LIMIT 5;
                """, [device_id, device_id])

                rows = cursor.fetchall()

            readings = []
            parameter_name = None
            ist = pytz.timezone("Asia/Kolkata")

            for r_id, value, raw_value, ts, code, name in rows:
                ts_local = ts.astimezone(ist).strftime("%Y-%m-%d %H:%M:%S%z")
                readings.append({
                    "reading_id": r_id,
                    "value": float(value),
                    "raw_value": int(raw_value),
                    "timestamp": ts_local
                })
                if not parameter_name:
                    # Prefer code if present, else fall back to name
                    parameter_name = code or name

            response_data = {
                "device_id": device_id,
                "parameter": parameter_name,
                "last_readings": readings
            }
            return ApiResponse.success('true','type_2',response_data)
        
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))

# Current and Voltage Trend APIs
class CurrentDataView(APIView):
    def get(self, request, *args, **kwargs):
        
        try:
            # Raw SQL to fetch the desired data
            sql_query = """
            SELECT ar.timestamp, ar.value, pm.phase_id, ph.name as phase_name
            FROM asset_reading ar
            JOIN parameter_mapping pm ON ar.parameter_mapping_id = pm.id
            JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
            LEFT JOIN phase_mst ph ON pm.phase_id = ph.id  
            WHERE ap.id = 4
            ORDER BY ar.timestamp
            """
            # Execute the SQL query
            with connection.cursor() as cursor:
                cursor.execute(sql_query)
                rows = cursor.fetchall()

            # Format the results into a response
            data = []
            for row in rows:
                data.append({
                    "timestamp": row[0].isoformat(),  # Ensure the timestamp is formatted correctly
                    "value": row[1],
                        "phase_id": row[2], 
                    "phase_name": row[3]
                })
            return ApiResponse.success('true','type_2',data)
 
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))

# Voltage Trend API
class VoltageDataView(APIView):
    def get(self, request, *args, **kwargs):
        
        try:
            # Raw SQL to fetch the voltage (VOLT) data
            sql_query = """
            SELECT ar.timestamp, ar.value, pm.phase_id, ph.name as phase_name
            FROM asset_reading ar
            JOIN parameter_mapping pm ON ar.parameter_mapping_id = pm.id
            JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
            LEFT JOIN phase_mst ph ON pm.phase_id = ph.id  
            WHERE ap.id = 3
            ORDER BY ar.timestamp
            """
            # Execute the SQL query
            with connection.cursor() as cursor:
                cursor.execute(sql_query)
                rows = cursor.fetchall()
            
            # Format the results into a response
            data = []
            for row in rows:
                data.append({
                    "timestamp": row[0],  # Ensure the timestamp is formatted correctly
                    "value": row[1],
                    "phase_id": row[2], 
                    "phase_name": row[3]
                })
            return ApiResponse.success('true','type_2',data)
           
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))
        
# Power Factor API
class PowerFactor(APIView):
    def get(self,request):
        try:
            # Raw SQL to fetch the desired data
                with connection.cursor() as cursor:
                    cursor.execute(
                        """SELECT 
                        ar.id,
                        ar.value,
                        ar.raw_value,
                        ar.timestamp,
                        pm.phase_id,
                        phm.name AS phase
                        FROM asset_reading ar
                        INNER JOIN parameter_mapping pm ON ar.parameter_mapping_id = pm.id
                        INNER JOIN asset_parameter ap ON pm.asset_parameter_id=ap.id
                        INNER JOIN phase_mst phm ON pm.phase_id=phm.id
                        WHERE ap.id=%s
                        """,[7]
                    )
                    columns=[col[0]for col in cursor.description]
                    rows=cursor.fetchall()
                result=[dict(zip(columns,row))for row in rows]
                return ApiResponse.success('true','type_2',result)

        except Exception as e:
            return ApiResponse.exception_error('false',str(e))

#--------With Filter----------
# Device List API
class DeviceListAPIView(APIView):
    """
    GET → List all devices
    """
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT id, name FROM device_mst ORDER BY id")
                rows = cursor.fetchall()
            devices = [{"id": r[0], "name": r[1]} for r in rows]
            data = {"devices": devices}
            return ApiResponse.success('true','type_2',data)  
        
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))
    
# Area List API
class AreaListAPIView(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("SELECT area_id, area_name FROM area_mst ORDER BY area_id")
                rows = cursor.fetchall()
            Areas = [{"id": r[0], "name": r[1]} for r in rows]
            response_data = {
                "areas": Areas
            }
            return ApiResponse.success('true','type_2',response_data)
          
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))

# Total Phase List API
class TotalPhaseListAPIView(APIView):
    """
    API to fetch all phases from phase_mst table
    """
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT id, name
                    FROM phase_mst
                    ORDER BY id
                """)
                rows = cursor.fetchall()

            data = [
                {"id": row[0], "name": row[1]}
                for row in rows
            ]
            return ApiResponse.success('true','type_2',data)
        
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))

# Power Quality Dashboard API
class PowerQualityDashboardAPIView(APIView):

    def post(self, request):
        
        try:
            device_id = request.data.get("device_id")
            from_date = request.data.get("from_date")
            to_date = request.data.get("to_date")
            phase_id = request.data.get("phase_id")

            if not device_id:
                return ApiResponse.validation_error('False', 'device_id is required')
              
            def parse_date_safe(date_str, is_end=False):
                """
                Safely parse date string. Supports:
                - "YYYY-MM-DD"
                - "YYYY-MM-DDTHH:MM:SS"
                """
                try:
                    # Case 1: Full datetime provided
                    dt = datetime.fromisoformat(date_str)
                except ValueError:
                    # Case 2: Only date (YYYY-MM-DD)
                    dt = datetime.strptime(date_str, "%Y-%m-%d")
                    if is_end:
                        # For end date → set to 23:59:59
                        dt = dt.replace(hour=23, minute=59, second=59)
                    else:
                        # For start date → set to 00:00:00
                        dt = dt.replace(hour=0, minute=0, second=0)

                # Ensure timezone aware
                if dt.tzinfo is None:
                    dt = pytz.UTC.localize(dt)
                else:
                    dt = dt.astimezone(pytz.UTC)

                return dt

            # --- Date Range Logic ---
            now = datetime.now(pytz.UTC)

            if from_date and to_date:
                start_date = parse_date_safe(from_date, is_end=False)
                end_date = parse_date_safe(to_date, is_end=True)
            else:
                start_date = now.replace(hour=0, minute=0, second=0, microsecond=0)
                end_date = now

            if isinstance(device_id, list):
                device_ids = [int(d) for d in device_id]
            else:
                device_ids = [int(device_id)]   

            ist = pytz.timezone("Asia/Kolkata")
            data = {
                "device_id": device_ids if len(device_ids) > 1 else device_ids[0],
                "from_date": start_date.astimezone(ist).strftime("%Y-%m-%d %H:%M:%S%z"),
                "to_date": end_date.astimezone(ist).strftime("%Y-%m-%d %H:%M:%S%z"),
            }

            print('-------------------0',data)


            

            with connection.cursor() as cursor:

                placeholders = ",".join(["%s"] * len(device_ids))

                print(placeholders,'placeholders-------------')

                # ---- Device Info ----
                cursor.execute(f"SELECT id, name FROM device_mst WHERE id IN ({placeholders})",tuple(device_ids),)
                # row = cursor.fetchone()
                row = cursor.fetchall()

                print(row,'row-------------------1')
                if not row:
                    return JsonResponse({"error": "Device not found"}, status=404)
                # data["device"] = {"id": row[0], "name": row[1]}
                data["device"] = [{"id": r[0], "name": r[1]} for r in row]


                print('-------------------2',data)


                # ---- Parameters (latest per parameter) ----
                cursor.execute(f"""
                    SELECT DISTINCT ON (dpm.device_id,ap.id)
                        dpm.device_id,
                        ap.id AS parameter_id,
                        ap.name,
                        ap.unit,
                        ar.value,
                        ar.timestamp
                    FROM device_parameter_mst dpm
                    JOIN asset_parameter ap 
                        ON ap.id = dpm.parameter_id
                    LEFT JOIN LATERAL (
                        SELECT value, timestamp
                        FROM asset_reading ar
                        WHERE ar.parameter_id = ap.id
                            AND ar.device_parameter_id = dpm.id
                            AND ar.timestamp BETWEEN %s AND %s
                        ORDER BY ar.timestamp DESC
                        LIMIT 1
                    ) ar ON TRUE
                    WHERE dpm.device_id IN ({placeholders})
                    ORDER BY dpm.device_id, ap.id, ar.timestamp DESC
                """, [start_date, end_date, *device_ids])
                rows = cursor.fetchall()
                print('-------------------3',data)
                print('-------------------3',rows)

                raw_parameters = [
                    {
                        "device_id": r[0],
                        "parameter_id": r[1],
                        "name": r[2],
                        "unit": r[3],
                        "value": float(r[4]) if r[4] is not None else None,
                        "timestamp": r[5].astimezone(ist).strftime("%Y-%m-%d %H:%M:%S%z") if r[5] else None,
                    }
                    for r in rows
                ]

                # Group parameters by name
                param_groups = defaultdict(list)
                for p in raw_parameters:
                    param_groups[p["parameter_id"]].append(p)

                merged_parameters = []
                for param_id, plist in param_groups.items():
                    if len(plist) > 1:  # same param exists in multiple devices
                        values = [p["value"] for p in plist if p["value"] is not None]
                        avg_val = sum(values) if values else None
                        merged_parameters.append({
                            "parameter_id": param_id,
                            "name": plist[0]["name"],
                            "unit": plist[0]["unit"],
                            "value": avg_val,
                            "timestamp": None  # merged, so timestamp is ambiguous
                        })
                    else:  # unique param → keep as-is
                        merged_parameters.append({
                            "parameter_id": plist[0]["parameter_id"],
                            "name": plist[0]["name"],
                            "unit": plist[0]["unit"],
                            "value": plist[0]["value"],
                            "timestamp": plist[0]["timestamp"]
                        })

                data["parameters"] = merged_parameters
                print('-------------------4',data,'----------------------')

                # ---- Average Current & Voltage ----
                cursor.execute(f"""
                    SELECT 
                        dpm.device_id,
                        AVG(CASE WHEN LOWER(ap.code) = 'curr' THEN ar.value END) AS avg_current,
                        AVG(CASE WHEN LOWER(ap.code) = 'volt' THEN ar.value END) AS avg_voltage
                    FROM device_parameter_mst dpm
                    JOIN asset_parameter ap 
                        ON ap.id = dpm.parameter_id
                    JOIN asset_reading ar 
                        ON ar.device_parameter_id = dpm.id
                    WHERE dpm.device_id IN ({placeholders})
                    AND ar.timestamp BETWEEN %s AND %s
                    GROUP BY dpm.device_id
                """, [*device_ids, start_date, end_date])

                rows = cursor.fetchall()
                print(rows, "row-------------")

                raw_averages = [
                    {
                        "device_id": r[0],
                        "avg_current": float(r[1]) if r[1] is not None else None,
                        "avg_voltage": float(r[2]) if r[2] is not None else None,
                    }
                    for r in rows  # <-- second query result
                ]

                if len(raw_averages) > 1:  # multiple devices → merge
                    currents = [a["avg_current"] for a in raw_averages if a["avg_current"] is not None]
                    voltages = [a["avg_voltage"] for a in raw_averages if a["avg_voltage"] is not None]
                    data["averages"] = [{
                        "avg_current": round(mean(currents), 2) if currents else None,
                        "avg_voltage": round(mean(voltages), 2) if voltages else None,
                    }]
                else:  # single device → keep as-is
                    data["averages"] = raw_averages




                print('-------------------5',data,'------------')


                # ---- Phase Totals ----


                query = f"""
                    SELECT 
                        
                        ph.name,
                        SUM(CASE WHEN LOWER(ap.code) = 'curr' THEN ar.value END) AS total_current,
                        SUM(CASE WHEN LOWER(ap.code) = 'volt' THEN ar.value END) AS total_voltage
                    FROM asset_reading ar
                    JOIN device_parameter_mst dpm 
                        ON ar.device_parameter_id = dpm.id        
                    JOIN asset_parameter ap 
                        ON dpm.parameter_id = ap.id               
                    JOIN phase_mst ph 
                        ON dpm.phase_id = ph.id 
                    WHERE dpm.device_id IN ({placeholders})
                    AND ar.timestamp BETWEEN %s AND %s
                """

                params = [*device_ids, start_date, end_date]

                if phase_id:
                    if isinstance(phase_id, list):   
                        phase_placeholders = ",".join(["%s"] * len(phase_id))
                        query += f" AND dpm.phase_id IN ({phase_placeholders})"
                        params.extend(phase_id)
                    else:  
                        query += " AND dpm.phase_id = %s"
                        params.append(phase_id)

                query += " GROUP BY ph.name ORDER BY ph.name"


            
                cursor.execute(query, params)
                rows = cursor.fetchall()

                print("111111111111111111111111111111",rows)

                data["phase_totals"] = [
                    {
                        "phase": r[0],
                        "total_current": float(r[1]) if r[1] is not None else None,
                        "total_voltage": float(r[2]) if r[2] is not None else None
                    }
                    for r in rows
                ]


                print(data,'data----------------6')


                


                # ---- Trends: Current ----
                
                # ✅ Current Trend (supports single + multiple phase_id)
            
            
                query = f"""
                    SELECT dpm.device_id, ar.timestamp, ar.value, dpm.phase_id, ph.name
                    FROM asset_reading ar
                    JOIN device_parameter_mst dpm ON ar.device_parameter_id = dpm.id
                    JOIN asset_parameter ap ON dpm.parameter_id = ap.id
                    LEFT JOIN phase_mst ph ON dpm.phase_id = ph.id
                    WHERE dpm.device_id IN ({placeholders})
                    AND (LOWER(ap.code) = 'curr' OR LOWER(ap.name) = 'current')
                    AND ar.timestamp BETWEEN %s AND %s
                """
                params = [*device_ids, start_date, end_date]



                if phase_id:
                    print("AAAAAAAAAAAAAAAAAAA", phase_id)
                    if isinstance(phase_id, list):   # ✅ multiple phases
                        phase_placeholders = ",".join(["%s"] * len(phase_id))
                        query += f" AND dpm.phase_id IN ({phase_placeholders})"
                        params.extend(phase_id)
                    else:   # ✅ single phase
                        query += " AND dpm.phase_id = %s"
                        params.append(phase_id)

                query += " ORDER BY dpm.device_id, ar.timestamp"

            
                cursor.execute(query, params)
                rows = cursor.fetchall()



                data["current_trend"] = [
                    {
                        "device_id": r[0],
                        "timestamp": r[1].astimezone(ist).strftime("%Y-%m-%d %H:%M:%S%z"),
                        "value": float(r[2]) if r[2] is not None else None,
                        "phase_id": r[3],
                        "phase_name": r[4]
                    }
                    for r in rows
                ]



                print('-------------------6',data)


                # ---- Trends: Voltage ----
                
                query = f"""
                    SELECT dpm.device_id, ar.timestamp, ar.value, dpm.phase_id, ph.name
                    FROM asset_reading ar
                    JOIN device_parameter_mst dpm ON ar.device_parameter_id = dpm.id
                    JOIN asset_parameter ap ON ar.parameter_id = ap.id
                    LEFT JOIN phase_mst ph ON dpm.phase_id = ph.id
                    WHERE dpm.device_id IN ({placeholders})
                    AND (LOWER(ap.code) = 'volt' OR LOWER(ap.name) = 'voltage')
                    AND ar.timestamp BETWEEN %s AND %s
                """
                params = [*device_ids, start_date, end_date]

                if phase_id:
                    if isinstance(phase_id, list):   # ✅ multiple phases
                        phase_placeholders = ",".join(["%s"] * len(phase_id))
                        query += f" AND dpm.phase_id IN ({phase_placeholders})"
                        params.extend(phase_id)
                    else:   # ✅ single phase
                        query += " AND dpm.phase_id = %s"
                        params.append(phase_id)

                query += " ORDER BY dpm.device_id, ar.timestamp"

                cursor.execute(query, params)
                rows = cursor.fetchall()
                data["voltage_trend"] = [
                    {
                        "device_id": r[0],
                        "timestamp": r[1].astimezone(ist).strftime("%Y-%m-%d %H:%M:%S%z"),
                        "value": float(r[2]) if r[2] is not None else None,
                        "phase_id": r[3],
                        "phase_name": r[4]
                    }
                    for r in rows
                ]



                # ---- KVAH History ----
                
                
                cursor.execute(f"""
                    SELECT dpm.device_id, ar.id, ar.value, ar.raw_value, ar.timestamp, ap.code, ap.name
                    FROM asset_reading ar
                    JOIN device_parameter_mst dpm ON dpm.parameter_id = ar.parameter_id
                    JOIN asset_parameter ap ON ar.parameter_id = ap.id
                    WHERE dpm.device_id IN ({placeholders})
                    AND (LOWER(ap.code) = 'kvah' OR LOWER(ap.name) = 'kvah')
                    AND ar.timestamp BETWEEN %s AND %s
                    ORDER BY ar.timestamp DESC
                    LIMIT 50
                """, [*device_ids, start_date, end_date])
                rows = cursor.fetchall()
                readings, parameter_name = [], None
                for r in rows:
                    
                    ts_local = r[4].astimezone(ist).strftime("%Y-%m-%d %H:%M:%S%z")
                    readings.append({
                        "device_id": r[0],
                        "reading_id": r[1],
                        "value": float(r[2]) if r[2] is not None else None,
                        "raw_value": int(r[3]) if r[3] is not None else None, 
                        "timestamp": ts_local
                    })

                    if not parameter_name:
                        parameter_name = r[6] or r[5]

                data["kvah_history"] = {
                    "parameter": parameter_name,
                    "last_readings": readings
                }    


                # ---- Power Factor ----
                
                query = f"""
                    SELECT dpm.device_id, ar.id, ar.value, ar.raw_value, ar.timestamp, ap.code, ap.name
                    FROM asset_reading ar
                    JOIN device_parameter_mst dpm ON dpm.parameter_id = ar.parameter_id
                    JOIN asset_parameter ap ON ar.parameter_id = ap.id
                    WHERE dpm.device_id IN ({placeholders})
                    AND (LOWER(ap.code) = 'pf' OR LOWER(ap.name) = 'power factor')
                    AND ar.timestamp BETWEEN %s AND %s
                """
                params = [*device_ids, start_date, end_date]

                if phase_id:
                    if isinstance(phase_id, list):   # ✅ multiple phases
                        phase_placeholders = ",".join(["%s"] * len(phase_id))
                        query += f" AND dpm.phase_id IN ({phase_placeholders})"
                        params.extend(phase_id)
                    else:   # ✅ single phase
                        query += " AND dpm.phase_id = %s"
                        params.append(phase_id)

                query += " ORDER BY ar.timestamp DESC LIMIT 50"

                cursor.execute(query, params)
                rows = cursor.fetchall()
                columns = [col[0] for col in cursor.description]
                data["power_factor"] = []
                for r in rows:
                    row_dict = dict(zip(columns, r))
                    if row_dict["timestamp"]:
                        row_dict["timestamp"] = row_dict["timestamp"].astimezone(ist).strftime("%Y-%m-%d %H:%M:%S%z")
                    data["power_factor"].append(row_dict)

            return ApiResponse.success('true','type_2',data)
            
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))



class NewPowerQualityDashboardAPIView(APIView):
    def post(self, request):
        
        try:
            from_date = request.data.get("from_date")
            to_date = request.data.get("to_date")
            phase_id = request.data.get("phase_id")

            # --- Safe date parser ---
            def parse_date_safe(date_str, is_end=False):
                try:
                    dt = datetime.fromisoformat(date_str)
                except ValueError:
                    dt = datetime.strptime(date_str, "%Y-%m-%d")

                if dt.hour == 0 and dt.minute == 0 and dt.second == 0:    
                    if is_end:
                        dt = dt.replace(hour=23, minute=59, second=59)
                    else:
                        dt = dt.replace(hour=0, minute=0, second=0)
                        
                if dt.tzinfo is None:
                    dt = pytz.UTC.localize(dt)
                else:
                    dt = dt.astimezone(pytz.UTC)
                return dt

            now = datetime.now(pytz.UTC)
            if from_date and to_date:
                start_date = parse_date_safe(from_date, is_end=False)
                end_date = parse_date_safe(to_date, is_end=True)
            else:
                start_date = now.replace(hour=0, minute=0, second=0, microsecond=0)
                end_date = now

            print(start_date,'333----------')  
            print(end_date,'-------2')  

            ist = pytz.timezone("Asia/Kolkata")

            with connection.cursor() as cursor:
                # 1️⃣ Get all model_master IDs
                cursor.execute("SELECT id FROM model_master ORDER BY id")
                model_columns = [col[0] for col in cursor.description]
                model_rows = cursor.fetchall()
                machines = [dict(zip(model_columns, row)) for row in model_rows]
                model_ids = [m["id"] for m in machines]

                devices, device_ids = [], []
                if model_ids:
                    format_ids = ','.join(['%s'] * len(model_ids))
                    cursor.execute(
                        f"""
                        SELECT id, name, asset_id
                        FROM device_mst
                        WHERE asset_id IN ({format_ids})
                        ORDER BY id
                        """,
                        model_ids
                    )
                    device_columns = [col[0] for col in cursor.description]
                    device_rows = cursor.fetchall()
                    devices = [dict(zip(device_columns, row)) for row in device_rows]
                    device_ids = [d["id"] for d in devices]

                # 3️⃣ Fetch readings for Power, PF, VAH, KVAH
                readings = []
                if device_ids:
                    format_device_ids = ','.join(['%s'] * len(device_ids))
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
                        LEFT JOIN LATERAL (
                            SELECT value, timestamp
                            FROM asset_reading ar
                            WHERE ar.parameter_id = ap.id
                            AND ar.device_parameter_id = dpm.id
                            AND ar.timestamp BETWEEN %s AND %s
                            ORDER BY ar.timestamp DESC
                            LIMIT 1
                        ) ar ON TRUE
                        WHERE dpm.device_id IN ({format_device_ids})
                        AND ap.name IN ('Power', 'VAH', 'KVAH', 'Power Factor')
                        ORDER BY dpm.device_id, ap.id, ar.timestamp DESC
                        """,
                        [start_date, end_date, *device_ids]
                    )
                    reading_columns = [col[0] for col in cursor.description]
                    reading_rows = cursor.fetchall()
                    readings = [dict(zip(reading_columns, row)) for row in reading_rows]

                # 4️⃣ Compute totals by parameter name
                parameter_summary = {}
                for r in readings:
                    name = r["name"]
                    value = r["value"]
                    if value is not None:
                        parameter_summary[name] = parameter_summary.get(name, 0) + float(value)

                averages = []
                total_current, total_voltage = 0.0, 0.0
                if device_ids:
                    format_device_ids = ','.join(['%s'] * len(device_ids))
                    cursor.execute(f"""
                    SELECT 
                        dpm.device_id,
                        AVG(CASE WHEN LOWER(ap.code) = 'curr' THEN ar.value END) AS avg_current,
                        AVG(CASE WHEN LOWER(ap.code) = 'volt' THEN ar.value END) AS avg_voltage
                    FROM device_parameter_mst dpm
                    JOIN asset_parameter ap 
                        ON ap.id = dpm.parameter_id
                    JOIN asset_reading ar 
                        ON ar.device_parameter_id = dpm.id
                    WHERE dpm.device_id IN ({format_device_ids})
                    AND ar.timestamp BETWEEN %s AND %s
                    GROUP BY dpm.device_id
                """, [*device_ids, start_date, end_date])
                avg_cols = [col[0] for col in cursor.description]
                avg_rows = cursor.fetchall()
                averages = [dict(zip(avg_cols, row)) for row in avg_rows] 

                for a in averages:
                        if a["avg_current"] is not None:
                            total_current += float(a["avg_current"])
                        if a["avg_voltage"] is not None:
                            total_voltage += float(a["avg_voltage"])   
                total_current = round(total_current, 2)
                total_voltage = round(total_voltage, 2)

                phase_totals=[] 

                if device_ids:
                    format_device_ids = ','.join(['%s'] * len(device_ids))

                    query = f"""
                    SELECT 
                        
                        ph.name,
                        SUM(CASE WHEN LOWER(ap.code) = 'curr' THEN ar.value END) AS total_current,
                        SUM(CASE WHEN LOWER(ap.code) = 'volt' THEN ar.value END) AS total_voltage
                    FROM asset_reading ar
                    JOIN device_parameter_mst dpm 
                        ON ar.device_parameter_id = dpm.id        
                    JOIN asset_parameter ap 
                        ON dpm.parameter_id = ap.id               
                    JOIN phase_mst ph 
                        ON dpm.phase_id = ph.id 
                    WHERE dpm.device_id IN ({format_device_ids})
                    AND ar.timestamp BETWEEN %s AND %s
                """

                params = [*device_ids, start_date, end_date]

                if phase_id:
                    if isinstance(phase_id, list):   
                        phase_placeholders = ",".join(["%s"] * len(phase_id))
                        query += f" AND dpm.phase_id IN ({phase_placeholders})"
                        params.extend(phase_id)
                    else:  
                        query += " AND dpm.phase_id = %s"
                        params.append(phase_id)

                query += " GROUP BY ph.name ORDER BY ph.name"


            
                cursor.execute(query, params)
                rows = cursor.fetchall()

                phase_totals = [
                    {
                        "phase": r[0],
                        "total_current": round(float(r[1]),2) if r[1] is not None else None,
                        "total_voltage": round(float(r[2]),2) if r[2] is not None else None
                    }
                    for r in rows
                ]  

                current_trend=[] 

                if device_ids:
                    format_device_ids = ','.join(['%s'] * len(device_ids)) 

                    query = f"""
                    SELECT dpm.device_id, ar.timestamp, ar.value, dpm.phase_id, ph.name
                    FROM asset_reading ar
                    JOIN device_parameter_mst dpm ON ar.device_parameter_id = dpm.id
                    JOIN asset_parameter ap ON dpm.parameter_id = ap.id
                    LEFT JOIN phase_mst ph ON dpm.phase_id = ph.id
                    WHERE dpm.device_id IN ({format_device_ids})
                    AND (LOWER(ap.code) = 'curr' OR LOWER(ap.name) = 'current')
                    AND ar.timestamp BETWEEN %s AND %s
                """
                params = [*device_ids, start_date, end_date]



                if phase_id:
                    print("AAAAAAAAAAAAAAAAAAA", phase_id)
                    if isinstance(phase_id, list):   # ✅ multiple phases
                        phase_placeholders = ",".join(["%s"] * len(phase_id))
                        query += f" AND dpm.phase_id IN ({phase_placeholders})"
                        params.extend(phase_id)
                    else:   # ✅ single phase
                        query += " AND dpm.phase_id = %s"
                        params.append(phase_id)

                query += " ORDER BY dpm.device_id, ar.timestamp"

            
                cursor.execute(query, params)
                rows = cursor.fetchall()



                current_trend = [
                    {
                        "device_id": r[0],
                        "timestamp": r[1].astimezone(ist).strftime("%Y-%m-%d %H:%M:%S%z"),
                        "value": float(r[2]) if r[2] is not None else None,
                        "phase_id": r[3],
                        "phase_name": r[4]
                    }
                    for r in rows
                ] 

                voltage_trend=[]
                if device_ids:
                    format_device_ids = ','.join(['%s'] * len(device_ids)) 

                    query = f"""
                        SELECT dpm.device_id, ar.timestamp, ar.value, dpm.phase_id, ph.name
                        FROM asset_reading ar
                        JOIN device_parameter_mst dpm ON ar.device_parameter_id = dpm.id
                        JOIN asset_parameter ap ON ar.parameter_id = ap.id
                        LEFT JOIN phase_mst ph ON dpm.phase_id = ph.id
                        WHERE dpm.device_id IN ({format_device_ids})
                        AND (LOWER(ap.code) = 'volt' OR LOWER(ap.name) = 'voltage')
                        AND ar.timestamp BETWEEN %s AND %s
                    """
                    params = [*device_ids, start_date, end_date]

                    if phase_id:
                        if isinstance(phase_id, list):   # ✅ multiple phases
                            phase_placeholders = ",".join(["%s"] * len(phase_id))
                            query += f" AND dpm.phase_id IN ({phase_placeholders})"
                            params.extend(phase_id)
                        else:   # ✅ single phase
                            query += " AND dpm.phase_id = %s"
                            params.append(phase_id)

                    query += " ORDER BY dpm.device_id, ar.timestamp"

                    cursor.execute(query, params)
                    rows = cursor.fetchall()
                    voltage_trend = [
                        {
                            "device_id": r[0],
                            "timestamp": r[1].astimezone(ist).strftime("%Y-%m-%d %H:%M:%S%z"),
                            "value": float(r[2]) if r[2] is not None else None,
                            "phase_id": r[3],
                            "phase_name": r[4]
                        }
                        for r in rows
                    ]

                kvah_history=[]
                if device_ids:
                    format_device_ids = ','.join(['%s'] * len(device_ids))

                    cursor.execute(f"""
                    SELECT dpm.device_id, ar.id, ar.value, ar.raw_value, ar.timestamp, ap.code, ap.name
                    FROM asset_reading ar
                    JOIN device_parameter_mst dpm ON dpm.parameter_id = ar.parameter_id
                    JOIN asset_parameter ap ON ar.parameter_id = ap.id
                    WHERE dpm.device_id IN ({format_device_ids})
                    AND (LOWER(ap.code) = 'kvah' OR LOWER(ap.name) = 'kvah')
                    AND ar.timestamp BETWEEN %s AND %s
                    ORDER BY ar.timestamp DESC
                    LIMIT 15
                """, [*device_ids, start_date, end_date])
                rows = cursor.fetchall()
                readings, parameter_name = [], None
                for r in rows:
                    
                    ts_local = r[4].astimezone(ist).strftime("%Y-%m-%d %H:%M:%S%z")
                    readings.append({
                        "device_id": r[0],
                        "reading_id": r[1],
                        "value": float(r[2]) if r[2] is not None else None,
                        "raw_value": int(r[3]) if r[3] is not None else None, 
                        "timestamp": ts_local
                    })

                    if not parameter_name:
                        parameter_name = r[6] or r[5]

                    kvah_history = readings

                
                # if not kvah_history:
                #     print("No KVAH data found, providing sample data")
                #     # Generate sample KVAH data for testing
                #     sample_timestamps = [
                #         (datetime.now(pytz.UTC) - timedelta(hours=i)).astimezone(ist).strftime("%Y-%m-%d %H:%M:%S")
                #         for i in range(15, 0, -1)
                #     ]
                    
                #     kvah_history = [
                #         {
                #             "device_id": device_ids[0] if device_ids else 1,
                #             "reading_id": 1000 + i,
                #             "value": round(1500 + random.uniform(-200, 200), 2),
                #             "raw_value": 150000 + random.randint(-20000, 20000),
                #             "timestamp": sample_timestamps[i],
                #             "parameter_code": "kvah",
                #             "parameter_name": "KVAH",
                #             "unit": "kvah"
                #         }
                #         for i in range(min(10, len(sample_timestamps)))
                #     ]
                power_factor = []

                if device_ids:
                    format_device_ids = ",".join(["%s"] * len(device_ids))

                    query = f"""
                        SELECT DISTINCT ON (ar.id)
                            dpm.device_id,
                            ar.id,
                            ar.value,
                            ar.raw_value,
                            ar.timestamp,
                            ap.code,
                            ap.name,
                            dpm.phase_id, ph.name
                        FROM asset_reading ar
                        JOIN device_parameter_mst dpm ON dpm.id = ar.device_parameter_id
                        JOIN asset_parameter ap ON ap.id = ar.parameter_id
                        JOIN phase_mst ph ON dpm.phase_id = ph.id
                        WHERE dpm.device_id IN ({format_device_ids})
                        AND (LOWER(ap.code) = 'pf' OR LOWER(ap.name) = 'power factor')
                        AND ar.timestamp BETWEEN %s AND %s
                    """
                    params = [*device_ids, start_date, end_date]

                    if phase_id:
                        if isinstance(phase_id, list):  # list of phases
                            phase_placeholders = ",".join(["%s"] * len(phase_id))
                            query += f" AND dpm.phase_id IN ({phase_placeholders})"
                            params.extend(phase_id)
                        else:  # single phase
                            query += " AND dpm.phase_id = %s"
                            params.append(phase_id)

                    query += " ORDER BY ar.id, ar.timestamp DESC"

                    cursor.execute(query, params)
                    rows = cursor.fetchall()
                    columns = [col[0] for col in cursor.description]
                    for r in rows:
                        rec = dict(zip(columns, r))
                        ts = rec.get("timestamp")
                        if hasattr(ts, "astimezone"):
                            rec["timestamp"] = ts.astimezone(ist).strftime("%Y-%m-%d %H:%M:%S")
                        power_factor.append(rec)



            data = {
                "parameters": parameter_summary,
                "averages": averages,
                "total_current_sum": total_current,
                "total_voltage_sum": total_voltage,
                "phase_totals": phase_totals,
                "current_trend": current_trend,
                "voltage_trend": voltage_trend,
                "kvah_history": kvah_history,
                "power_factor": power_factor,

            }
            return ApiResponse.success('true','type_2',data)
        
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))


#--------Without Filter----------

# class PowerQualityDashboardAPIView(APIView):
#     """
#     Unified API:
#     - List all devices (GET)
#     - Fetch detailed dashboard for one device (POST)
#       Includes:
#         * Device info
#         * Parameters (latest phase-wise values)
#         * Average current & voltage
#         * Phase-wise totals
#         * KVAH history (last 5 readings)
#         * Current trend
#         * Voltage trend
#         * Power factor
#     """

#     def get(self, request):
#         """List all devices"""
#         with connection.cursor() as cursor:
#             cursor.execute("""
#                 SELECT id, name
#                 FROM device_mst
#                 ORDER BY id
#             """)
#             rows = cursor.fetchall()

#         devices = [{"id": row[0], "name": row[1]} for row in rows]
#         return JsonResponse({"devices": devices}, status=status.HTTP_200_OK)

#     def post(self, request):
#         """Fetch full dashboard for a given device"""
#         device_id = request.data.get("device_id")
#         if not device_id:
#             return JsonResponse({"error": "device_id is required"}, status=400)

#         data = {"device_id": device_id}

#         with connection.cursor() as cursor:
#             # 1. Device info
#             cursor.execute("SELECT id, name FROM device_mst WHERE id = %s", [device_id])
#             row = cursor.fetchone()
#             if not row:
#                 return JsonResponse({"error": "Device not found"}, status=404)
#             data["device"] = {"id": row[0], "name": row[1]}

#             # 2. Parameters (latest phase-wise values)
#             cursor.execute("""
#                 SELECT ap.id, ap.name, ap.unit, ph.name, ar.value, ar.timestamp
#                 FROM asset_parameter ap
#                 JOIN parameter_mapping pm ON ap.id = pm.asset_parameter_id
#                 JOIN phase_mst ph ON pm.phase_id = ph.id
#                 JOIN asset_reading ar ON ar.parameter_mapping_id = pm.id
#                 WHERE ap.device_id = %s
#                   AND ar.timestamp = (
#                       SELECT MAX(ar2.timestamp)
#                       FROM asset_reading ar2
#                       WHERE ar2.parameter_mapping_id = pm.id
#                   )
#                 ORDER BY ph.name, ap.name
#             """, [device_id])
#             rows = cursor.fetchall()
#             data["parameters"] = [
#                 {
#                     "parameter_id": r[0],
#                     "name": r[1],
#                     "unit": r[2],
#                     "phase": r[3],
#                     "value": r[4],
#                     "timestamp": r[5]
#                 } for r in rows
#             ]

#             # 3. Average current & voltage
#             cursor.execute("""
#                 SELECT
#                     AVG(CASE WHEN ap.code = 'CURR' THEN ar.value END),
#                     AVG(CASE WHEN ap.code = 'VOLT' THEN ar.value END)
#                 FROM asset_reading ar
#                 JOIN parameter_mapping pm ON ar.parameter_mapping_id = pm.id
#                 JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
#                 WHERE ap.device_id = %s
#             """, [device_id])
#             row = cursor.fetchone()
#             data["averages"] = {
#                 "avg_current": round(float(row[0]), 2) if row[0] else None,
#                 "avg_voltage": round(float(row[1]), 2) if row[1] else None,
#             }

#             # 4. Phase-wise totals
#             cursor.execute("""
#                 SELECT ph.name,
#                        SUM(CASE WHEN ap.code = 'CURR' THEN ar.value END),
#                        SUM(CASE WHEN ap.code = 'VOLT' THEN ar.value END)
#                 FROM asset_reading ar
#                 JOIN parameter_mapping pm ON ar.parameter_mapping_id = pm.id
#                 JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
#                 JOIN phase_mst ph ON pm.phase_id = ph.id
#                 WHERE ap.device_id = %s
#                 GROUP BY ph.name
#                 ORDER BY ph.name
#             """, [device_id])
#             rows = cursor.fetchall()
#             data["phase_totals"] = [
#                 {"phase": r[0], "total_current": float(r[1]) if r[1] else None,
#                  "total_voltage": float(r[2]) if r[2] else None}
#                 for r in rows
#             ]

#             # 5. KVAH last 5 readings
#             cursor.execute("""
#                 SELECT ar.id, ar.value, ar.raw_value, ar.timestamp, ap.code, ap.name
#                 FROM asset_reading ar
#                 JOIN parameter_mapping pm ON ar.parameter_mapping_id = pm.id
#                 JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
#                 WHERE ap.device_id = %s
#                   AND (LOWER(ap.code) = 'kvah' OR LOWER(ap.name) = 'kvah')
#                   AND pm.id = (
#                       SELECT pm2.id
#                       FROM parameter_mapping pm2
#                       JOIN asset_parameter ap2 ON pm2.asset_parameter_id = ap2.id
#                       WHERE ap2.device_id = %s
#                         AND (LOWER(ap2.code) = 'kvah' OR LOWER(ap2.name) = 'kvah')
#                       ORDER BY pm2.created_at DESC
#                       LIMIT 1
#                   )
#                 ORDER BY ar.timestamp DESC
#                 LIMIT 5
#             """, [device_id, device_id])
#             rows = cursor.fetchall()
#             readings, parameter_name = [], None
#             ist = pytz.timezone("Asia/Kolkata")
#             for r in rows:
#                 ts_local = r[3].astimezone(ist).strftime("%Y-%m-%d %H:%M:%S%z")
#                 readings.append({
#                     "reading_id": r[0], "value": float(r[1]),
#                     "raw_value": int(r[2]), "timestamp": ts_local
#                 })
#                 parameter_name = parameter_name or r[4] or r[5]
#             data["kvah_history"] = {
#                 "parameter": parameter_name, "last_readings": readings
#             }

#             # 6. Current trend (ap.id = 4)
#             cursor.execute("""
#                 SELECT ar.timestamp, ar.value, pm.phase_id, ph.name
#                 FROM asset_reading ar
#                 JOIN parameter_mapping pm ON ar.parameter_mapping_id = pm.id
#                 JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
#                 LEFT JOIN phase_mst ph ON pm.phase_id = ph.id
#                 WHERE ap.id = 4
#                 ORDER BY ar.timestamp
#             """)
#             rows = cursor.fetchall()
#             ist = pytz.timezone("Asia/Kolkata")

#             data["current_trend"] = [
#                 {"timestamp": r[0].astimezone(ist).strftime("%Y-%m-%d %H:%M:%S%z"),
#                 "value": r[1],
#                  "phase_id": r[2], "phase_name": r[3]}
#                 for r in rows
#             ]

#             # 7. Voltage trend (ap.id = 3)
#             cursor.execute("""
#                 SELECT ar.timestamp, ar.value, pm.phase_id, ph.name
#                 FROM asset_reading ar
#                 JOIN parameter_mapping pm ON ar.parameter_mapping_id = pm.id
#                 JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
#                 LEFT JOIN phase_mst ph ON pm.phase_id = ph.id
#                 WHERE ap.id = 3
#                 ORDER BY ar.timestamp
#             """)
#             rows = cursor.fetchall()
#             ist = pytz.timezone("Asia/Kolkata")
#             data["voltage_trend"] = [
#                 {"timestamp": r[0].astimezone(ist).strftime("%Y-%m-%d %H:%M:%S%z"),
#                   "value": r[1],
#                  "phase_id": r[2], "phase_name": r[3]}
#                 for r in rows
#             ]

#             # 8. Power Factor (ap.id = 7)
            

#             cursor.execute("""
#                 SELECT 
#                     ar.id,
#                     ar.value,
#                     ar.raw_value,
#                     ar.timestamp,
#                     pm.phase_id,
#                     phm.name AS phase
#                 FROM asset_reading ar
#                 INNER JOIN parameter_mapping pm 
#                     ON ar.parameter_mapping_id = pm.id
#                 INNER JOIN asset_parameter ap 
#                     ON pm.asset_parameter_id = ap.id
#                 INNER JOIN phase_mst phm 
#                     ON pm.phase_id = phm.id
#                 WHERE ap.device_id = %s
#                   AND (LOWER(ap.code) = 'pf' OR LOWER(ap.name) = 'power factor')
#                 ORDER BY ar.timestamp DESC
#                 LIMIT 50;   -- limit for performance
#             """, [device_id])

#             rows = cursor.fetchall()
#             columns = [col[0] for col in cursor.description]

#         # Convert to dict with IST timestamp formatting
#         data["power_factor"] = []
#         ist = pytz.timezone("Asia/Kolkata")   

#         for r in rows:
#             row_dict = dict(zip(columns, r))
#             if row_dict["timestamp"]:
#                 ts_local = row_dict["timestamp"].astimezone(ist).strftime("%Y-%m-%d %H:%M:%S%z")
#                 row_dict["timestamp"] = ts_local
#             data["power_factor"].append(row_dict)

#         return JsonResponse(data, status=200)

