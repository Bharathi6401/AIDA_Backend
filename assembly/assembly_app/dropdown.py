from django.db import connection
from rest_framework.views import APIView
from django.http import JsonResponse
import json
import logging
from  assembly.response  import *
 


class VehicleByVehicletype(APIView):
    def post(self,request):
        data=request.data
        vehicle_type=data.get("vehicle_type")

        if not vehicle_type:
            return ApiResponse.response_data('Missing required fields', status.HTTP_400_BAD_REQUEST)
        
        with connection.cursor() as cursor:
            cursor.execute("""
                          SELECT 
                           id,
                           name,
                           model_id,
                           department,
                           station
                           FROM vehicle_mst
                           WHERE vehicle_type = %s 
                              AND is_active = true
                           ORDER BY id ASC""",
                           [vehicle_type])
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()
        result=[dict(zip(columns,row))for row in rows]  
        return JsonResponse(result,safe=False)
    
class VehicleComponentsAPIView(APIView):
    def post(self, request):
        vehicle_id = request.data.get("vehicle_id")

        # Validate input
        if not vehicle_id:
            return JsonResponse({"error": "vehicle_id is required"}, status=400)

        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 
                        c.id, 
                        c.name,
                        COALESCE(SUM(smc.count), 0) AS quantity
                    FROM vehicle_components vc
                    JOIN component_mst c ON vc.component_id = c.id
                    LEFT JOIN station_mapping_component smc 
                        ON smc.component = c.id
                    WHERE vc.vehicle_id = %s
                    GROUP BY c.id, c.name
                    ORDER BY c.id ASC
                """, [vehicle_id])
                
                rows = cursor.fetchall()

            components = [
                {"id": r[0], "name": r[1], "quantity": r[2]} for r in rows
            ]

            return JsonResponse({
                "vehicle_id": vehicle_id,
                "components": components
            }, status=200)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)


class Vehicletype(APIView):
    def get(self,request):
        with connection.cursor() as cursor:
            cursor.execute("""SELECT id AS vehicle_type_id,name AS vehicle_type_name FROM vehicle_type WHERE is_active=true """)
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()
        data=[dict(zip(columns,row))for row in rows]
        return JsonResponse(data,safe=False)


class VehicleStationTimeAPIView(APIView):
    def post(self, request):
        station_id = request.data.get("station_id")
        vehicle_id = request.data.get("vehicle_id")
        time = request.data.get("time")

        # Input validation
        if not all([station_id, vehicle_id, time]):
            return JsonResponse(
                {"error": "station_id, vehicle_id, and time are required"},
                status=400
            )

        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    UPDATE station_mapping
                    SET time = %s
                    WHERE station_id = %s AND vehicle_id = %s
                """, [
                    time,
                    station_id,
                    vehicle_id
                ])

                # Check how many rows were updated
                if cursor.rowcount == 0:
                    return JsonResponse({"message": "No matching record found."}, status=404)

            return JsonResponse({"message": "Record updated successfully."}, status=200)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)


class Station(APIView):
    def get(self,request):
        with connection.cursor()as cursor:
            cursor.execute("""
                        SELECT 
                        sm.id,
                        sm.station_name,
                        sm.sub_assembly_id,
                        sa.sub_assembly_name,
                        sm.plant,
                        pm.plant_name  
                        FROM station_mst sm
                        INNER JOIN sub_assembly_mst sa ON sm.sub_assembly_id=sa.id
                        INNER JOIN plant_mst pm ON sm.plant=pm.plant_id 
                        WHERE sm.is_active=true
                        ORDER BY sm.id ASC""")
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()
        data=[dict(zip(columns,row))for row in rows]
        return JsonResponse(data,safe=False)
