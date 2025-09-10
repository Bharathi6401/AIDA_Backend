from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db import connection
from django.http import JsonResponse
from django.utils.timezone import localtime
import pytz

from .PowerQuality_Utils import fetch_trends,fetch_readings



class AssetListAPIView(APIView):
    """
    Fetch all devices
    """
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id, name
                FROM device_mst
                ORDER BY id
            """)
            rows = cursor.fetchall()

        data = [{"id": row[0], "name": row[1]} for row in rows]
        return Response(data, status=status.HTTP_200_OK)


# class DeviceParametersAPIView(APIView):
#     """
#     Fetch all parameters of a given device with their latest values
#     """

#     def post(self, request):
#         device_id = request.data.get("device_id")
#         if not device_id:
#             return Response({"error": "device_id is required"}, status=status.HTTP_400_BAD_REQUEST)

#         data = {}

#         with connection.cursor() as cursor:
#             # 1. Fetch device info
#             cursor.execute("""
#                 SELECT id, name
#                 FROM device_mst
#                 WHERE id = %s
#             """, [device_id])
#             device_row = cursor.fetchone()
#             if not device_row:
#                 return Response({"error": "Device not found"}, status=status.HTTP_404_NOT_FOUND)

#             data["device"] = {"id": device_row[0], "name": device_row[1]}

#             # 2. Fetch latest readings for all parameters of this device
#             cursor.execute("""
#                 SELECT ap.id, ap.name, ap.unit, pm.id as mapping_id,
#                        ph.name as phase_name, ar.value, ar.timestamp
#                 FROM asset_parameter ap
#                 JOIN parameter_mapping pm ON ap.id = pm.asset_parameter_id
#                 JOIN phase_mst ph ON pm.phase_id = ph.id
#                 JOIN asset_reading ar ON ar.parameter_mapping_id = pm.id
#                 WHERE ap.device_id = %s
#                   AND ar.timestamp = (
#                       SELECT MAX(timestamp)
#                       FROM asset_reading
#                       WHERE parameter_mapping_id = pm.id
#                   )
#                 ORDER BY ap.name, ph.name
#             """, [device_id])

#             rows = cursor.fetchall()

#             parameters = []
#             for param_id, param_name, unit, mapping_id, phase_name, value, ts in rows:
#                 parameters.append({
#                     "parameter_id": param_id,
#                     "name": param_name,
#                     "unit": unit,
#                     "phase": phase_name,
#                     "value": value,
#                     "timestamp": ts
#                 })

#             data["parameters"] = parameters

#         return Response(data, status=status.HTTP_200_OK)




class DeviceParametersAPIView(APIView):
    """
    Fetch all parameters of a given device with their latest phase-wise values
    """

    def post(self, request):
        device_id = request.data.get("device_id")
        if not device_id:
            return JsonResponse(
                {"error": "device_id is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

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
                return JsonResponse(
                    {"error": "Device not found"},
                    status=status.HTTP_404_NOT_FOUND
                )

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

        return JsonResponse(data, status=status.HTTP_200_OK)



class DeviceAverageCurrentVoltageAPIView(APIView):
    """
    Fetch average Current and Voltage for a given device
    """

    def post(self, request):
        device_id = request.data.get("device_id")
        if not device_id:
            return JsonResponse(
                {"error": "device_id is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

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
            "avg_current": float(row[0]) if row[0] is not None else None,
            "avg_voltage": float(row[1]) if row[1] is not None else None
        }

        return JsonResponse(data, status=status.HTTP_200_OK)



class PhaseWiseTotalCurrentVoltageAPIView(APIView):
    """
    Fetch total Current and Voltage (sum) per phase for a given device
    """

    def post(self, request):
        device_id = request.data.get("device_id")
        if not device_id:
            return JsonResponse(
                {"error": "device_id is required"},
                status=status.HTTP_400_BAD_REQUEST
            )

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

        return JsonResponse(data, status=status.HTTP_200_OK)






class KvahHistoryAPIView(APIView):
    """
    Fetch last 5 readings for the latest parameter_mapping 
    of a given device where parameter is KVAH
    """

    def post(self, request):
        device_id = request.data.get("device_id")
        if not device_id:
            return JsonResponse(
                {"error": "device_id is required"},
                status=400
            )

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

        return JsonResponse({
            "device_id": device_id,
            "parameter": parameter_name,
            "last_readings": readings
        }, status=200)


# class DeviceAverageValuesAPIView(APIView):
#     """
#     Fetch average Current(A) and Voltage(V) for a given device
#     """

#     def post(self, request):
#         device_id = request.data.get("device_id")
#         if not device_id:
#             return Response({"error": "device_id is required"}, status=status.HTTP_400_BAD_REQUEST)

#         with connection.cursor() as cursor:
#             # Fetch average current & voltage (latest per parameter mapping)
#             cursor.execute("""
#                 WITH latest_readings AS (
#                     SELECT ar.parameter_mapping_id, ar.value, ar.timestamp
#                     FROM asset_reading ar
#                     JOIN (
#                         SELECT parameter_mapping_id, MAX(timestamp) AS max_ts
#                         FROM asset_reading
#                         GROUP BY parameter_mapping_id
#                     ) latest ON latest.parameter_mapping_id = ar.parameter_mapping_id
#                              AND latest.max_ts = ar.timestamp
#                 )
#                 SELECT 
#                     ap.name, ap.unit, AVG(lr.value) AS avg_value
#                 FROM asset_parameter ap
#                 JOIN parameter_mapping pm ON ap.id = pm.asset_parameter_id
#                 JOIN latest_readings lr ON pm.id = lr.parameter_mapping_id
#                 WHERE ap.device_id = %s
#                   AND (ap.name ILIKE '%%Current%%' OR ap.name ILIKE '%%Voltage%%')
#                 GROUP BY ap.name, ap.unit
#             """, [device_id])

#             rows = cursor.fetchall()

#         avg_current = None
#         avg_voltage = None

#         for name, unit, avg_val in rows:
#             if "Current" in name:
#                 avg_current = round(avg_val, 2)
#             elif "Voltage" in name:
#                 avg_voltage = round(avg_val, 2)

#         data = {
#             "device_id": device_id,
#             "average_current": avg_current,
#             "average_voltage": avg_voltage
#         }

#         return Response(data, status=status.HTTP_200_OK)




# class LatestReadingsAPIView(APIView):
#     """
#     Get parameter readings for a given device
#     Supports realtime, hourly, daily, monthly, quarterly, yearly
#     """
#     def post(self, request):
#         device_id = request.data.get("device_id")
#         granularity = request.data.get("granularity", "realtime")

#         if not device_id:
#             return JsonResponse({"error": "device_id required"}, status=400)
        
#         rows = fetch_readings(device_id, granularity)

#         data = [
#             {
#                 "parameter": p,
#                 "phase": ph,
#                 "unit": u,
#                 "value": v,
#                 "timestamp": ts
#             }
#             for ts, p, ph, v, u in rows
#         ]
#         return JsonResponse(data, status=200)



# class AverageValuesAPIView(APIView):
#     def post(self, request):
#         device_id = request.data.get("device_id")
#         granularity = request.data.get("granularity", "realtime")
#         if not device_id:
#             return JsonResponse({"error": "device_id required"}, status=400)

#         rows = fetch_readings(device_id, granularity)
#         avg_current = [v for _, p, _, v, _ in rows if "Current" in p]
#         avg_voltage = [v for _, p, _, v, _ in rows if "Voltage" in p]

#         return JsonResponse({
#             "average_current": round(sum(avg_current)/len(avg_current), 2) if avg_current else None,
#             "average_voltage": round(sum(avg_voltage)/len(avg_voltage), 2) if avg_voltage else None,
#         })



# class PhaseBreakdownAPIView(APIView):
#     def post(self, request):
#         device_id = request.data.get("device_id")
#         granularity = request.data.get("granularity", "realtime")
#         if not device_id:
#             return JsonResponse({"error": "device_id required"}, status=400)

#         rows = fetch_readings(device_id, granularity)

#         phase_data = {}
#         for _, param_name, phase, value, _ in rows:
#             if "Current" in param_name:
#                 phase_data.setdefault(phase, {})["current"] = value
#             elif "Voltage" in param_name:
#                 phase_data.setdefault(phase, {})["voltage"] = value

#         return JsonResponse(phase_data)



# class TrendsAPIView(APIView):
#     def post(self, request):
#         device_id = request.data.get("device_id")
#         granularity = request.data.get("granularity", "hourly")
#         if not device_id:
#             return JsonResponse({"error": "device_id required"}, status=400)

#         rows = fetch_trends(device_id, granularity)

#         trends = {}
#         for bucket, param, phase, avg_val, unit in rows:
#             trends.setdefault(param, {}).setdefault(phase, []).append({
#                 "bucket": bucket,
#                 "value": avg_val,
#                 "unit": unit
#             })

#         return JsonResponse(trends)


# class PowerQualityAPIView(APIView):
#     def get(self, request):
#         device_id = request.query_params.get("device_id")
#         if not device_id:
#             return JsonResponse({"error": "device_id is required"}, status=400)

#         data = {}
#         with connection.cursor() as cursor:
#             # Device info
#             cursor.execute("SELECT id, name FROM device_mst WHERE id = %s", [device_id])
#             row = cursor.fetchone()
#             if not row:
#                 return JsonResponse({"error": "Device not found"}, status=404)
#             data["device"] = {"id": row[0], "name": row[1]}

#             # Latest readings
#             rows = fetch_readings(device_id, "realtime")
#             latest = [
#                 {"parameter": p, "phase": ph, "value": v, "unit": u, "timestamp": ts}
#                 for ts, p, ph, v, u in rows
#             ]
#             data["latest_readings"] = latest

#             # Averages
#             avg_current = [r[3] for r in rows if "Current" in r[1]]
#             avg_voltage = [r[3] for r in rows if "Voltage" in r[1]]
#             data["averages"] = {
#                 "average_current": round(sum(avg_current)/len(avg_current), 2) if avg_current else None,
#                 "average_voltage": round(sum(avg_voltage)/len(avg_voltage), 2) if avg_voltage else None,
#             }

#             # Phase breakdown
#             phase_data = {}
#             for _, param_name, phase, value, _ in rows:
#                 if "Current" in param_name:
#                     phase_data.setdefault(phase, {})["current"] = value
#                 elif "Voltage" in param_name:
#                     phase_data.setdefault(phase, {})["voltage"] = value
#             data["phase_data"] = phase_data

#             # Trends
#             trend_rows = fetch_trends(device_id, "hourly")
#             trends = {}
#             for bucket, param, phase, avg_val, unit in trend_rows:
#                 trends.setdefault(param, {}).setdefault(phase, []).append({
#                     "bucket": bucket,
#                     "value": avg_val,
#                     "unit": unit
#                 })
#             data["trends"] = trends

#         return JsonResponse(data)






class CurrentDataView(APIView):
    def get(self, request, *args, **kwargs):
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

        return JsonResponse(data, safe=False, status=status.HTTP_200_OK)
    

class VoltageDataView(APIView):
    def get(self, request, *args, **kwargs):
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

        return JsonResponse(data, safe=False, status=status.HTTP_200_OK)
    


# class PowerQualityAPIView(APIView):
#     """
#     Fetch asset info + dynamic power quality details
#     """

#     def get(self, request):
#         asset_id = request.query_params.get("asset_id")

#         if not asset_id:
#             return Response({"error": "asset_id is required"}, status=status.HTTP_400_BAD_REQUEST)

#         data = {}

#         with connection.cursor() as cursor:
#             # 1. Asset info
#             cursor.execute("""
#                 SELECT id, machine_name
#                 FROM model_master
#                 WHERE id = %s
#             """, [asset_id])
#             row = cursor.fetchone()
#             if not row:
#                 return Response({"error": "Asset not found"}, status=status.HTTP_404_NOT_FOUND)

#             data["asset"] = {"id": row[0], "name": row[1]}

#             # 2. Fetch all latest readings dynamically for this asset
#             cursor.execute("""
#                 SELECT ap.name, ap.unit, ar.value, ar.timestamp
#                 FROM asset_reading ar
#                 JOIN parameter_mapping pm ON ar.parameter_mapping_id = pm.id
#                 JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
#                 WHERE pm.asset_connection_id IN (
#                     SELECT id FROM asset_connection WHERE asset_id = %s
#                 )
#                 AND ar.timestamp = (
#                     SELECT MAX(timestamp)
#                     FROM asset_reading
#                     WHERE parameter_mapping_id = pm.id
#                 )
#                 ORDER BY ap.name
#             """, [asset_id])
#             rows = cursor.fetchall()

#             latest = []
#             for param_name, unit, value, ts in rows:
#                 latest.append({
#                     "parameter": param_name,  # e.g. "Current Phase 1"
#                     "unit": unit,
#                     "value": value,
#                     "timestamp": ts
#                 })
#             data["latest_readings"] = latest

#             # 3. Compute Average Current & Voltage
#             avg_current = [r[2] for r in rows if "Current" in r[0]]
#             avg_voltage = [r[2] for r in rows if "Voltage" in r[0]]
#             data["averages"] = {
#                 "average_current": round(sum(avg_current) / len(avg_current), 2) if avg_current else None,
#                 "average_voltage": round(sum(avg_voltage) / len(avg_voltage), 2) if avg_voltage else None
#             }

#             # 4. Phase-wise breakdown
#             phase_data = {}
#             for param_name, _, value, _ in rows:
#                 if "Current" in param_name:
#                     phase = param_name.replace("Current ", "")
#                     phase_data.setdefault(phase, {})["current"] = value
#                 elif "Voltage" in param_name:
#                     phase = param_name.replace("Voltage ", "")
#                     phase_data.setdefault(phase, {})["voltage"] = value
#             data["phase_data"] = phase_data

#             # 5. Aggregated trends (hourly average, dynamic)
#             cursor.execute("""
#                 SELECT ta.bucket, ap.name, ROUND(ta.avg_value::numeric, 2), ap.unit
#                 FROM hourly_consumption ta
#                 JOIN parameter_mapping pm ON ta.parameter_mapping_id = pm.id
#                 JOIN asset_parameter ap ON pm.asset_parameter_id = ap.id
#                 WHERE pm.asset_connection_id IN (
#                     SELECT id FROM asset_connection WHERE asset_id = %s
#                 )
#                 ORDER BY ta.bucket, ap.name
#             """, [asset_id])
#             trend_rows = cursor.fetchall()

#             trends = {}
#             for bucket, param_name, avg_val, unit in trend_rows:
#                 if param_name not in trends:
#                     trends[param_name] = []
#                 trends[param_name].append({
#                     "bucket": bucket,
#                     "value": avg_val,
#                     "unit": unit
#                 })
#             data["trends"] = trends

#         return Response(data, status=status.HTTP_200_OK)



class PowerFactor(APIView):
    def get(self,request):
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
            return JsonResponse(result,safe=False)
           