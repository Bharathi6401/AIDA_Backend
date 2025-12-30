from django.db import connection, DatabaseError
from rest_framework.views import APIView
from django.http import JsonResponse
import json
import logging
from  assembly.response  import *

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
                    v.vehicle_model_id,
                    vt.name AS vehicle_type_name,
                    vm.name AS vehicle_model_name,
                    v.department AS department_id,
                    d.department_name,
                    v.assembly_id,
                    ma.main_assembly,
                    ma.plant,
                    pm.plant_name,
                    v.is_active As status
                FROM vehicle_mst v
                LEFT JOIN  vehicle_type vt ON vt.id = v.vehicle_type
                LEFT JOIN  vehicle_model vm ON vm.id = v.vehicle_model_id
                LEFT JOIN department_mst d ON d.department_id = v.department
                LEFT JOIN main_assembly_mst ma ON ma.id = v.assembly_id
                LEFT JOIN plant_mst pm ON ma.plant=pm.plant_id
            """
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class Vehicle(APIView):
    def post(self, request):
        data = request.data

        print(data,'data-----------q')
        vehicle_id = data.get("vehicle_id")
        vehicle_model_id = data.get("vehicle_model_id")
        name = data.get("name")
        model_id = data.get("model_id")
        vehicle_type = data.get("vehicle_type")
        department = data.get("department")
        main_assembly = data.get("main_assembly")
        is_active = data.get("is_active", True)
        

        if not model_id:
            return ApiResponse.response_data('Missing required field: model_id', status.HTTP_400_BAD_REQUEST)

        try:
            with connection.cursor() as cursor:
                if vehicle_id:
                    cursor.execute("""
                        SELECT id FROM vehicle_mst 
                        WHERE model_id = %s AND id != %s
                    """, [model_id, vehicle_id])
                    duplicate = cursor.fetchone()

                    if duplicate:
                        message = f"Vehicle with model_id '{model_id}' already exists."
                        return ApiResponse.response_data(message, status.HTTP_409_CONFLICT)

                    cursor.execute("""
                        UPDATE vehicle_mst
                        SET name = %s, is_active = %s, updated_at = NOW(),
                            model_id = %s, vehicle_type = %s, department = %s, assembly_id = %s,vehicle_model_id = %s
                        WHERE id = %s
                    """, [name, is_active, model_id, vehicle_type, department, main_assembly,vehicle_model_id,vehicle_id])

                    response_data = {"status": "success", "message": "Vehicle updated successfully."}
                    return ApiResponse.success(True, "type_2", response_data)


                else:

                    cursor.execute("""
                        SELECT id FROM vehicle_mst 
                        WHERE model_id = %s
                    """, [model_id])
                    duplicate = cursor.fetchone()

                    if duplicate:
                        message = f"Vehicle with model_id '{model_id}' already exists."
                        return ApiResponse.response_data(message, status.HTTP_409_CONFLICT)


                    cursor.execute("""
                        INSERT INTO vehicle_mst (name, model_id, vehicle_type, department, assembly_id,vehicle_model_id,is_active, created_at, updated_at)
                        VALUES (%s, %s, %s,%s, %s, %s,%s,NOW(), NOW())
                        RETURNING id
                    """, [name, model_id, vehicle_type, department, main_assembly,vehicle_model_id,is_active])
                    new_vehicle_id = cursor.fetchone()[0]

                    
                    response_data = {
                        "status": "success",
                        "message": "Vehicle inserted successfully.",
                        "vehicle_id": new_vehicle_id
                    }
                    return ApiResponse.created(True, 'type_2', response_data)

        except DatabaseError as e:
            logging.exception("Database error in Vehicle API:")
            return ApiResponse.exception_error(False, str(e))
