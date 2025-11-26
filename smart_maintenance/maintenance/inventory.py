from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.inventory_utils import *
from django.db import connection, DatabaseError
from django.utils import timezone
import logging
import jwt
from django.conf import settings
import logging
from smart_maintenance.response import *

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)  

class InventoryAction(APIView):
    def get(self, request):
        try:
            usertype = request.META.get("HTTP_X_USERTYPE")
            if not usertype:
                return ApiResponse.response_data('Missing X-USERTYPE or X-USER-ID header', status.HTTP_401_UNAUTHORIZED)
            try:
                usertype = int(usertype)  
            except ValueError:
                return ApiResponse.response_data('Missing X-USERTYPE or X-USER-ID header', status.HTTP_400_BAD_REQUEST)
            
            with connection.cursor() as cursor:
                if usertype == 1: 
                    cursor.execute("""
                        SELECT 
                            im.id, 
                            im.machine_id,
                            mm.machine_name, 
                            im.part_id, 
                            im.part_name, 
                            im.department,
                            d.department_name,
                            im.quantity, 
                            im.is_active,
                            im.maximum_qty,
                            im.minimum_qty,
                            mm.model_line AS line_id,
                            lm.line_name AS line_Name,
                            mm.model_plant AS plant_id,
                            pm.plant_name AS plant_name,
                            mm.area_id,
                            am.area_name           
                        FROM inventory_mst im
                        LEFT JOIN department_mst d ON im.department = d.department_id
                        LEFT JOIN model_master mm ON im.machine_id = mm.id
                        LEFT JOIN line_mst lm ON mm.model_line = lm.line_id
                        LEFT JOIN plant_mst pm ON mm.model_plant = pm.plant_id
                        LEFT JOIN area_mst am ON mm.area_id = am.area_id
                        WHERE im.department=1
                    """)
                else:  
                    cursor.execute("""
                        SELECT line_id 
                        FROM users_lines
                        WHERE user_id = %s
                    """, [usertype])
                    rows_user = cursor.fetchall()

                    line_ids = [r[0] for r in rows_user if r[0] is not None]

                    if not line_ids:
                        return JsonResponse([], safe=False)

                    if len(line_ids) == 1:
                        cursor.execute("""
                            SELECT 
                                im.id, 
                                im.machine_id,
                                mm.machine_name, 
                                im.part_id, 
                                im.part_name, 
                                im.department,
                                d.department_name,
                                im.quantity, 
                                im.is_active,
                                im.maximum_qty,
                                im.minimum_qty,
                                mm.model_line AS line_id,
                                lm.line_name AS line_Name,
                                mm.model_plant AS plant_id,
                                pm.plant_name AS plant_name,
                                mm.area_id,
                                am.area_name   
                            FROM inventory_mst im
                            LEFT JOIN department_mst d ON im.department = d.department_id
                            LEFT JOIN model_master mm ON im.machine_id = mm.id
                            LEFT JOIN line_mst lm ON mm.model_line = lm.line_id
                            LEFT JOIN plant_mst pm ON mm.model_plant = pm.plant_id
                            LEFT JOIN area_mst am ON mm.area_id = am.area_id
                            WHERE mm.model_line = %s AND mm.department=1
                        """, [line_ids[0]])
                    else:
                        placeholders = ",".join(["%s"] * len(line_ids))
                        query = f"""
                            SELECT 
                                im.id, 
                                im.machine_id,
                                mm.machine_name, 
                                im.part_id, 
                                im.part_name, 
                                im.department,
                                d.department_name,
                                im.quantity, 
                                im.is_active,
                                im.maximum_qty,
                                im.minimum_qty,
                                mm.model_line AS line_id,
                                lm.line_name AS line_Name,
                                mm.model_plant AS plant_id,
                                pm.plant_name AS plant_name,
                                mm.area_id,
                                am.area_name    
                            FROM inventory_mst im
                            LEFT JOIN department_mst d ON im.department = d.department_id
                            LEFT JOIN model_master mm ON im.machine_id = mm.id
                            LEFT JOIN line_mst lm ON mm.model_line = lm.line_id
                            LEFT JOIN plant_mst pm ON mm.model_plant = pm.plant_id
                            LEFT JOIN area_mst am ON mm.area_id = am.area_id
                            WHERE mm.model_line IN ({placeholders})
                            AND im.department = 1
                        """
                        cursor.execute(query, line_ids)

                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()
                data = [dict(zip(columns, row)) for row in rows]
                return ApiResponse.success('true', 'type_2', data)

        except Exception as e:
            return ApiResponse.exception_error('false', str(e))

    def post(self, request):
        data = request.data
        id = data.get("id")
        machine_id = data.get("machine_id")
        part_id = data.get("part_id")
        part_name = data.get("part_name")
        is_active = data.get("is_active")
        department = data.get("department")
        Quantity = data.get("quantity")
        maximum_qty = data.get("maximum_qty")
        minimum_qty = data.get("minimum_qty")

        username = request.META.get("HTTP_X_USERNAME", "unknown")
        user_id = request.META.get("HTTP_X_USER_ID")

        if not part_name:
            return ApiResponse.response_data('Missing required fields', status.HTTP_404_NOT_FOUND)
        
        created_at = timezone.now()
        updated_at = timezone.now()

        try:
            with connection.cursor() as cursor:
                if id:
                    # Get ALL current values before update for comprehensive tracking
                    cursor.execute("""
                        SELECT part_name, part_id, quantity, is_active, machine_id, department, maximum_qty, minimum_qty 
                        FROM inventory_mst WHERE id=%s
                    """, [id])
                    result = cursor.fetchone()
                    if result:
                        old_part_name, old_part_id, old_quantity, old_status, old_machine_id, old_department, old_max_qty, old_min_qty = result
                        
                        # Execute the update
                        cursor.execute("""
                            UPDATE inventory_mst
                            SET machine_id=%s,
                                part_id=%s,
                                part_name=%s,
                                is_active=%s,
                                created_at=%s,
                                updated_at=%s,
                                department=%s,
                                quantity=%s,
                                maximum_qty=%s,
                                minimum_qty=%s
                            WHERE id=%s
                        """, [machine_id, part_id, part_name, is_active, created_at, updated_at, department, Quantity, maximum_qty, minimum_qty, id])

                        # 🎯 COMPREHENSIVE CHANGE LOGGING
                        changes = []
                        
                        # Log part ID changes
                        if old_part_id != part_id:
                            changes.append(f"part ID from '{old_part_id}' to '{part_id}'")
                        
                        # Log part name changes
                        if old_part_name != part_name:
                            changes.append(f"part name from '{old_part_name}' to '{part_name}'")
                        
                        # Log quantity changes  
                        if old_quantity != Quantity:
                            changes.append(f"quantity from {old_quantity} to {Quantity}")
                        
                        # Log status changes
                        if old_status != is_active:
                            status_change = "activated" if is_active else "deactivated"
                            changes.append(f"status {status_change}")
                        
                        # Log machine changes
                        if old_machine_id != machine_id:
                            changes.append(f"machine from {old_machine_id} to {machine_id}")
                        
                        # Log department changes
                        if old_department != department:
                            changes.append(f"department from {old_department} to {department}")
                        
                        # Log maximum quantity changes
                        if old_max_qty != maximum_qty:
                            changes.append(f"maximum quantity from {old_max_qty} to {maximum_qty}")
                        
                        # Log minimum quantity changes
                        if old_min_qty != minimum_qty:
                            changes.append(f"minimum quantity from {old_min_qty} to {minimum_qty}")

                        # Create detailed log message
                        if changes:
                            log_msg = f"{username} updated inventory '{old_part_name}': " + "; ".join(changes)
                        else:
                            log_msg = f"{username} updated inventory '{old_part_name}' (no changes detected)"
                            
                        user_log_activity(user_id, log_msg)
                        
                        response_data = {
                            "status": "success",
                            "message": "Inventory Updated successfully"
                        }
                        return ApiResponse.success('True', 'type_2', response_data)
                    else:
                        return ApiResponse.response_data('ID not found', status.HTTP_404_NOT_FOUND)
                else:
                    # CREATE NEW INVENTORY ITEM
                    cursor.execute("""
                        SELECT part_id, part_name
                        FROM inventory_mst
                        WHERE part_id = %s OR LOWER(part_name) = LOWER(%s)
                    """, [part_id, part_name])
                    duplicate = cursor.fetchone()

                    if duplicate:
                        message = f"'{part_id, part_name}' already exists"
                        return ApiResponse.response_data(message, status.HTTP_409_CONFLICT)
                    
                    created_at = timezone.now()
                    cursor.execute("""
                        INSERT INTO inventory_mst
                        (machine_id, part_id, part_name, is_active, created_at, updated_at, department, quantity, maximum_qty, minimum_qty)
                        VALUES(%s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                        RETURNING id
                    """, [machine_id, part_id, part_name, is_active, created_at, updated_at, department, Quantity, maximum_qty, minimum_qty])
                    new_id = cursor.fetchone()[0]
                    
                    log_msg = f"{username} created new inventory item '{part_name}' with quantity {Quantity}"
                    user_log_activity(user_id, log_msg)
                    
                    response_data = {
                        "status": "success",
                        "message": "Inventory created successfully"
                    }
                    return ApiResponse.success('True', 'type_1', response_data)
                    
        except DatabaseError as e:
            return ApiResponse.exception_error('false', str(e))
        except Exception as e:
            return ApiResponse.exception_error('false', str(e))




                        

# class InventoryView(APIView):
#     def get(self, request):
#         try:
            
#             auth_header = request.META.get("HTTP_AUTHORIZATION", "")
#             if not auth_header.startswith("Bearer "):
#                 return JsonResponse({"status": "error", "message": "Missing or invalid token"}, status=401)

#             token = auth_header.split(" ")[1]
#             try:
#                 payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
#             except jwt.ExpiredSignatureError:
#                 return JsonResponse({"status": "error", "message": "Token expired"}, status=401)
#             except jwt.InvalidTokenError:
#                 return JsonResponse({"status": "error", "message": "Invalid token"}, status=401)

#             user_id = payload.get("user_id")
#             usertype = payload.get("usertype")
#             line_ids = payload.get("line_id")

#             if not user_id or usertype is None:
#                 return JsonResponse({"status": "error", "message": "Invalid token payload"}, status=401)


#             if isinstance(line_ids, int):
#                 line_ids = [line_ids]
#             elif not isinstance(line_ids, list):
#                 line_ids = []

#             with connection.cursor() as cursor:
#                 if usertype == 1:
#                     cursor.execute("""
#                         SELECT 
#                             im.id, 
#                             im.machine_id,
#                             mm.machine_name, 
#                             im.part_id, 
#                             im.part_name, 
#                             im.department,
#                             d.department_name,
#                             im.count_no, 
#                             im.is_active,
#                             mm.model_line AS line_id,
#                             lm.line_name AS line_Name  
#                         FROM inventory_mst im
#                         INNER JOIN department_mst d ON im.department = d.department_id
#                         INNER JOIN model_master mm ON im.machine_id = mm.id
#                         INNER JOIN line_mst lm ON mm.model_line= lm.line_id
#                     """)
#                 else:
#                     if len(line_ids) == 1:
#                         cursor.execute("""
#                             SELECT 
#                                 im.id, 
#                                 im.machine_id,
#                                 mm.machine_name, 
#                                 im.part_id, 
#                                 im.part_name, 
#                                 im.department,
#                                 d.department_name,
#                                 im.count_no, 
#                                 im.is_active,
#                                 mm.model_line AS line_id,
#                                 lm.line_name AS line_Name                     
#                             FROM inventory_mst im
#                             INNER JOIN department_mst d ON im.department = d.department_id
#                             INNER JOIN model_master mm ON im.machine_id = mm.id
#                             INNER JOIN line_mst lm ON mm.model_line= lm.line_id
#                             WHERE mm.model_line = %s
#                         """, [line_ids[0]])
#                     else:
#                         cursor.execute("""
#                             SELECT 
#                                 im.id, 
#                                 im.machine_id,
#                                 mm.machine_name, 
#                                 im.part_id, 
#                                 im.part_name, 
#                                 im.department,
#                                 d.department_name,
#                                 im.count_no, 
#                                 im.is_active ,
#                                 mm.model_line AS line_id,
#                                 lm.line_name AS line_Name  
#                             FROM inventory_mst im
#                             INNER JOIN department_mst d ON im.department = d.department_id
#                             INNER JOIN model_master mm ON im.machine_id = mm.id
#                             INNER JOIN line_mst lm ON mm.model_line= lm.line_id
#                             WHERE mm.model_line IN %s
#                         """, [tuple(line_ids)])

#                 columns = [col[0] for col in cursor.description]
#                 rows = cursor.fetchall()

#             data = [dict(zip(columns, row)) for row in rows]
#             return JsonResponse(data, safe=False)

#         except Exception as e:
#             return JsonResponse({"status": "error", "message": str(e)}, status=500)
        


