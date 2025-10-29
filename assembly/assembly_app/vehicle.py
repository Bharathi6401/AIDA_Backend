from django.db import connection, DatabaseError
from rest_framework.views import APIView
from django.http import JsonResponse
import json
import logging
from .response import *


class GetVehiclesView(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT 
                    v.id,
                    v.name,
                    v.model_id,
                    v.vehicle_type AS vehicle_type_id,
                    vt.name AS vehicle_type_name,
                    v.department AS department_id,
                    d.department_name,
                    v.area AS area_id,
                    a.area_name,
                    v.line AS line_id,
                    l.line_name,
                    v.is_active As status
                FROM vehicle_mst v
                INNER JOIN vehicle_type vt ON vt.id = v.vehicle_type
                INNER JOIN department_mst d ON d.department_id = v.department
                INNER JOIN area_mst a ON a.area_id = v.area
                INNER JOIN line_mst l ON l.line_id = v.line
            """
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class Vehicle(APIView):
    def post(self, request):
        data = request.data
        vehicle_id = data.get("vehicle_id")
        name = data.get("name")
        model_id = data.get("model_id")
        vehicle_type = data.get("vehicle_type")
        department = data.get("department")
        line = data.get("line")
        area = data.get("area")
        is_active = data.get("is_active", True)

        if not name or not model_id:
            return ApiResponse.response_data('Missing required fields', status.HTTP_400_BAD_REQUEST)

        try:
            with connection.cursor() as cursor:
             
                if vehicle_id:
                    
                    cursor.execute("""
                        SELECT id FROM vehicle_mst 
                        WHERE (LOWER(name) = LOWER(%s) OR model_id = %s)
                        AND id != %s
                    """, [name, model_id, vehicle_id])
                    duplicate = cursor.fetchone()

                    if duplicate:
                        message = f"Vehicle '{name}' already exists for this same model"
                        return ApiResponse.response_data(message, status.HTTP_409_CONFLICT)

                    cursor.execute("""
                        UPDATE vehicle_mst
                        SET name = %s, is_active = %s, updated_at = NOW(),
                            model_id = %s, vehicle_type = %s, department = %s, line = %s, area = %s
                        WHERE id = %s
                    """, [name, is_active, model_id, vehicle_type, department, line, area, vehicle_id])

                    response_data = {"status": "success", "message": "Vehicle updated successfully."}
                    return ApiResponse.success(True, "type_2", response_data)

                else:
                   
                    cursor.execute("""
                        SELECT id FROM vehicle_mst 
                        WHERE LOWER(name) = LOWER(%s) AND model_id = %s
                    """, [name, model_id])
                    duplicate = cursor.fetchone()

                    if duplicate:
                        message = f"Vehicle '{name}' already exists for this same model"
                        return ApiResponse.response_data(message, status.HTTP_409_CONFLICT)

            
                    cursor.execute("""
                        INSERT INTO vehicle_mst (name, model_id, vehicle_type, department, line, area, is_active)
                        VALUES (%s, %s, %s, %s, %s, %s, %s)
                        RETURNING id
                    """, [name, model_id, vehicle_type, department, line, area, is_active])
                    new_id = cursor.fetchone()[0]

                    response_data = {
                        "status": "success",
                        "message": "Vehicle inserted successfully.",
                        "vehicle_id": new_id
                    }
                    return ApiResponse.created(True, 'type_2', response_data)

        except DatabaseError as e:
            logging.exception("Database error in Vehicle API:")
            return ApiResponse.exception_error(False, str(e))
