from django.db import connection,DatabaseError
from rest_framework.views import APIView
from django.http import JsonResponse
from  assembly.response  import *

class Component(APIView):
    def get(self,request):
        try:
            with connection.cursor()as cursor:
                cursor.execute("""
                            SELECT vc.component_id,
                               cm.name, 
                               vc.vehicle_id, 
                               vm.name AS vehicle_name,
                               vm.vehicle_type,
                               vt.name AS vehicle_type_name,
                               cm.torque,
                               cm.part_number,
                               cm.is_active
                            FROM vehicle_components vc
                            INNER JOIN component_mst cm ON vc.component_id=cm.id
                            INNER JOIN vehicle_mst vm ON vc.vehicle_id=vm.id
                            INNER JOIN vehicle_type vt ON vm.vehicle_type=vt.id
                            ORDER BY vc.id ASC""")
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()
            data = [dict(zip(columns, row)) for row in rows]
            return JsonResponse(data,safe=False)
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))
    
    def post(self, request):
        try:
            data = request.data
            component_id = data.get("component_id")
            part_number = data.get("part_number")
            name = data.get("name")
            description = data.get("description")
            torque = data.get("torque")
            vehicle_id = data.get("vehicle_id")
            is_active = data.get("is_active", True)

            if not name or not vehicle_id:
                return ApiResponse.response_data('Missing required fields', status.HTTP_400_BAD_REQUEST)

            with connection.cursor() as cursor:
                if component_id:
                    cursor.execute("""
                        SELECT vc.id
                        FROM vehicle_components vc
                        JOIN component_mst cm ON vc.component_id = cm.id
                        WHERE vc.vehicle_id = %s 
                        AND cm.part_number = %s
                        AND cm.id != %s
                    """, [vehicle_id, part_number, component_id])
                    duplicate = cursor.fetchone()

                    if duplicate:
                        return ApiResponse.response_data(
                            f"Component name '{name}' already exists for this vehicle.",
                            status.HTTP_409_CONFLICT
                        )

                    cursor.execute("""
                        UPDATE component_mst
                        SET part_number=%s, name=%s, description=%s, torque=%s, is_active=%s, updated_at=NOW()
                        WHERE id=%s
                    """, [part_number, name, description, torque, is_active, component_id])

                    cursor.execute("""
                        UPDATE vehicle_components
                        SET vehicle_id=%s
                        WHERE component_id=%s
                    """, [vehicle_id, component_id])

                    response_data = {"status": "success", "message": "Component updated successfully."}
                    return ApiResponse.success("True", "type_2", response_data)

                else:
                    cursor.execute("""
                        SELECT vc.id 
                        FROM vehicle_components vc
                        JOIN component_mst cm ON vc.component_id = cm.id
                        WHERE vc.vehicle_id = %s AND cm.part_number = %s
                    """, [vehicle_id, part_number])
                    duplicate = cursor.fetchone()

                    if duplicate:
                        return ApiResponse.response_data(f"Component name '{name}' already exists for this vehicle.", status.HTTP_409_CONFLICT)

                    cursor.execute("""
                        INSERT INTO component_mst (part_number, name, description, torque)
                        VALUES (%s, %s, %s, %s)
                        RETURNING id
                    """, [part_number, name, description, torque])
                    new_component_id = cursor.fetchone()[0]

                    cursor.execute("""
                        INSERT INTO vehicle_components (vehicle_id, component_id)
                        VALUES (%s, %s)
                    """, [vehicle_id, new_component_id])

                    response_data = {
                        "status": "success",
                        "message": "Component inserted successfully.",
                    }
                    return ApiResponse.created('True', 'type_2', response_data)
        except DatabaseError as e:
            return ApiResponse.exception_error('false', str(e))
        except Exception as e:
            return ApiResponse.exception_error('false', str(e))
