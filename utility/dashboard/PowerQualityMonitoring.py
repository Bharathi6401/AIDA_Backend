from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db import connection
from .PowerQuality_Utils import fetch_latest_readings, fetch_latest_values, fetch_trends,fetch_readings

# class PowerQualityAPIView(APIView):
#     """
#     Get all asset names from model_master
#     """

#     def get(self, request):   # 👈 make sure this exists!
#         sql = "SELECT id, machine_name FROM model_master ORDER BY machine_name;"

#         with connection.cursor() as cursor:
#             cursor.execute(sql)
#             columns = [col[0] for col in cursor.description]
#             assets = [dict(zip(columns, row)) for row in cursor.fetchall()]

#         return Response({"assets": assets}, status=status.HTTP_200_OK)
    


class AssetListAPIView(APIView):
    """
    Get list of all assets (id + name)
    """
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT id, machine_name
                FROM model_master
                ORDER BY machine_name
            """)
            rows = cursor.fetchall()

        assets = [{"id": r[0], "name": r[1]} for r in rows]
        return Response(assets, status=status.HTTP_200_OK)


class LatestReadingsAPIView(APIView):
    def post(self, request):
        asset_id = request.data.get("asset_id")
        granularity = request.data.get("granularity", "realtime")

        if not asset_id:
            return Response({"error": "asset_id required"}, status=400)
        
        rows = fetch_readings(asset_id, granularity)

        return Response([
            {"parameter": p, "phase": ph, "unit": u, "value": v, "timestamp": ts}
            for ts, p, ph, v, u in rows
        ])



class AverageValuesAPIView(APIView):
    def post(self, request):
        asset_id = request.data.get("asset_id")
        granularity = request.data.get("granularity", "realtime")
        if not asset_id:
            return Response({"error": "asset_id required"}, status=400)

        rows = fetch_readings(asset_id, granularity)

        avg_current = [v for _, p, _, v, _ in rows if "Current" in p]
        avg_voltage = [v for _, p, _, v, _ in rows if "Voltage" in p]

        return Response({
            "average_current": round(sum(avg_current)/len(avg_current), 2) if avg_current else None,
            "average_voltage": round(sum(avg_voltage)/len(avg_voltage), 2) if avg_voltage else None,
        })




class PhaseBreakdownAPIView(APIView):
    def post(self, request):
        asset_id = request.data.get("asset_id")
        granularity = request.data.get("granularity", "realtime")
        if not asset_id:
            return Response({"error": "asset_id required"}, status=400)

        rows = fetch_readings(asset_id, granularity)

        phase_data = {}
        for _, param_name, phase, value, _ in rows:
            if "Current" in param_name:
                phase_data.setdefault(phase, {})["current"] = value
            elif "Voltage" in param_name:
                phase_data.setdefault(phase, {})["voltage"] = value

        return Response(phase_data)



class TrendsAPIView(APIView):
    def post(self, request):
        asset_id = request.data.get("asset_id")
        granularity = request.data.get("granularity", "hourly")
        if not asset_id:
            return Response({"error": "asset_id required"}, status=400)

        rows = fetch_trends(asset_id, granularity)

        trends = {}
        for bucket, param, phase, avg_val, unit in rows:
            trends.setdefault(param, {}).setdefault(phase, []).append({
                "bucket": bucket,
                "value": avg_val,
                "unit": unit
            })

        return Response(trends)





class PowerQualityAPIView(APIView):
    """
    Fetch asset info + dynamic power quality details
    """

    def get(self, request):
        asset_id = request.query_params.get("asset_id")

        if not asset_id:
            return Response({"error": "asset_id is required"}, status=status.HTTP_400_BAD_REQUEST)

        data = {}

        with connection.cursor() as cursor:
            # 1. Asset info
            cursor.execute("""
                SELECT id, machine_name
                FROM model_master
                WHERE id = %s
            """, [asset_id])
            row = cursor.fetchone()
            if not row:
                return Response({"error": "Asset not found"}, status=status.HTTP_404_NOT_FOUND)

            data["asset"] = {"id": row[0], "name": row[1]}

            # 2. Fetch all latest readings dynamically for this asset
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
            rows = cursor.fetchall()

            latest = []
            for param_name, unit, value, ts in rows:
                latest.append({
                    "parameter": param_name,  # e.g. "Current Phase 1"
                    "unit": unit,
                    "value": value,
                    "timestamp": ts
                })
            data["latest_readings"] = latest

            # 3. Compute Average Current & Voltage
            avg_current = [r[2] for r in rows if "Current" in r[0]]
            avg_voltage = [r[2] for r in rows if "Voltage" in r[0]]
            data["averages"] = {
                "average_current": round(sum(avg_current) / len(avg_current), 2) if avg_current else None,
                "average_voltage": round(sum(avg_voltage) / len(avg_voltage), 2) if avg_voltage else None
            }

            # 4. Phase-wise breakdown
            phase_data = {}
            for param_name, _, value, _ in rows:
                if "Current" in param_name:
                    phase = param_name.replace("Current ", "")
                    phase_data.setdefault(phase, {})["current"] = value
                elif "Voltage" in param_name:
                    phase = param_name.replace("Voltage ", "")
                    phase_data.setdefault(phase, {})["voltage"] = value
            data["phase_data"] = phase_data

            # 5. Aggregated trends (hourly average, dynamic)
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
            trend_rows = cursor.fetchall()

            trends = {}
            for bucket, param_name, avg_val, unit in trend_rows:
                if param_name not in trends:
                    trends[param_name] = []
                trends[param_name].append({
                    "bucket": bucket,
                    "value": avg_val,
                    "unit": unit
                })
            data["trends"] = trends

        return Response(data, status=status.HTTP_200_OK)








