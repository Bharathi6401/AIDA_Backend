from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.inventory_utils import *
from django.db import connection,DatabaseError
from django.utils import timezone


class InventoryView(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    im.id, 
                    im.machine_id,
                    mm.machine_name, 
                    im.part_id, 
                    im.part_name, 
                    im.department,
                    d.department_name,
                    im.count_no, 
                    im.is_active 
                FROM inventory_mst im
                INNER JOIN department_mst d ON im.department = d.department_id
                INNER JOIN model_master mm ON im.machine_id = mm.id
            """)
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)

    
class InventoryAction(APIView):
    def post(self,request):
        data=request.data
        id=data.get("id")
        machine_id=data.get("machine_id")
        part_id=data.get("part_id")
        part_name=data.get("part_name")
        is_active=data.get("is_active")
        department=data.get("department")
        count_no=data.get("count_no")


        username=request.META.get("HTTP_X_USERNAME","unknown")
        user_id=request.META.get("HTTP_X_USER_ID")

        if not part_name :
            return JsonResponse({"status":"error","message":"Missing required fields"})
        
        created_at=timezone.now()
        updated_at=timezone.now()

        try:
            with connection.cursor() as cursor:
                if id:
                    cursor.execute("SELECT part_name FROM inventory_mst WHERE id=%s",[id])
                    result=cursor.fetchone()
                    if result:
                        old_part=result[0]
                        cursor.execute("""
                               UPDATE inventory_mst
                            SET machine_id=%s,
                                part_id=%s,
                                part_name=%s,
                                is_active=%s,
                                created_at=%s,
                                updated_at=%s,
                                department=%s,
                                count_no=%s
                            WHERE id=%s
                        """,[machine_id,part_id,part_name,is_active,created_at,updated_at,department,count_no,id])
                        log_msg=f"{username} updated Inventory from '{old_part}' to '{part_name}'"
                        user_log_activity(user_id,log_msg)
                        return JsonResponse({"status":"success","message":"Inventory Updated"},status=200)
                    else:
                        return JsonResponse({"status": "error", "message": " ID not found"}, status=404)
                else:
                    created_at=timezone.now()
                    cursor.execute("""
                           INSERT INTO inventory_mst
                            (machine_id,part_id,part_name,is_active,created_at,updated_at,department,count_no)
                            VALUES(%s,%s,%s,%s,%s,%s,%s,%s)
                            RETURNING id
                    """,[machine_id,part_id,part_name,is_active,created_at,updated_at,department,count_no])
                    new_id=cursor.fetchone()[0]
                    log_msg=f"{username} created new Inventory'{part_name}'"
                    user_log_activity(user_id,log_msg)

                    return JsonResponse({"status": "success","message": "Inventory inserted successfully",}, status=201)
        except DatabaseError as e:
            return JsonResponse({"status": "error","message": "Database error","data": str(e)}, status=500)
        except Exception as e:
            return JsonResponse({"status": "error","message": "Unexpected error","data": str(e)}, status=500)




                        


                


