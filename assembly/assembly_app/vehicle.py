from django.db import connection, DatabaseError
from rest_framework.views import APIView
from django.http import JsonResponse
import json
import logging
from .response import *












































































from django.db import connection, DatabaseError
from rest_framework.views import APIView
from rest_framework import status
from django.http import JsonResponse
import logging
from .response import ApiResponse  # assuming ApiResponse is your custom response helper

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
