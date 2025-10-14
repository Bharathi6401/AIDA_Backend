from rest_framework.views import APIView
from django.http import JsonResponse
from django.utils import timezone
from django.core.mail import send_mail
from django.conf import settings
from django.http import JsonResponse, FileResponse, Http404
import logging
from rest_framework.parsers import MultiPartParser, FormParser
from django.core.files.storage import default_storage
from django.conf import settings
import datetime
import os
from maintenance.mobile_app.utils.task_status_utils import *

# class ApprovedorReject(APIView):
#     def post(self,request):
#         task_id=request.data.get("task_id")
#         action=request.data.get("action")

#         if not task_id or not action:
#             return JsonResponse({"error":"Task id required"},status=400)
        
#         row=get_task_status(task_id)
#         if not row:
#             return JsonResponse({"error":"Task not found"}, status=400)
        
#         if action.lower()=='approve':
#             update_task_status(task_id, 3)
#             return JsonResponse({"message":"Task completed successfully"},status=200)

#         elif action.lower()== 'reject':
#             update_task_status(task_id, 4)
#             return JsonResponse({"message":"Task Rejected successfully"},status=200)
#         else:
#             return JsonResponse({"error": "Invalid action. Use 'approve' or 'reject'."}, status=400)


        
class UserComplete(APIView):
    def post(self,request):
        # data = request.data 
        data = request.data.get("taskData", {})

        print(data,'data----inv')

        task_id = data.get("taskId")
        issue = data.get("issue")
        action_taken = data.get("action_taken")
        pending_action = data.get("pending_action")
        inventory_used = data.get("usedInventory", [])

        # task_id= data.get("task_id")
        # items = data.get("usedInventory")

        print(inventory_used,'inventory_used--inv')
        # print(items,'items--inv')

        if not task_id or not issue:
            return JsonResponse({"error": "task_id and issue are required"}, status=400)
            # return JsonResponse({"error":"Task_id is required"},status=400)
        
       

        if isinstance(inventory_used, int):
               inventory_used = [inventory_used]
        elif not isinstance(inventory_used, list):
               inventory_used = []


        row=get_task_status(task_id)
        if not row:
            return JsonResponse({"error":"Task not found"},status=400)
        
        current_status=row[0]
        if current_status ==3:
            return JsonResponse({"message":"Task already completed"},status=200)
        elif current_status==4:
            return JsonResponse({"message":"Task rejected"},status=200)
        

        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    INSERT INTO task_summary_mst
                    (task_id, issue, action_taken, pending_action, updated_at)
                    VALUES (%s, %s, %s, %s, %s)
                """, [task_id, issue, action_taken, pending_action, datetime.datetime.now()])

                if isinstance(inventory_used, list) and inventory_used:
                    for item in inventory_used:
                        inventory_id = item.get("id")
                        count = item.get("quantity_used", 0)

                        if not inventory_id or not isinstance(count, int) or count < 0:
                            continue  


                        cursor.execute("""
                            INSERT INTO inventory_for_task (task_id, inventory_id)
                            VALUES (%s, %s)
                        """, [task_id, inventory_id])


                        cursor.execute("SELECT quantity FROM inventory_mst WHERE id = %s", [inventory_id])
                        result = cursor.fetchone()

                        if result:
                            current_qty = result[0]
                            new_qty = max(0, current_qty - count)


                            cursor.execute("""
                                UPDATE inventory_mst
                                SET quantity = %s,
                                updated_at = %s
                                WHERE id = %s
                            """, [new_qty,now(), inventory_id])

            update_task_complete(task_id)

            return JsonResponse({
                "message": f"Task summary created successfully and Task {task_id} marked complete, awaiting manager approval"}, status=200)

        except Exception as e:
            return JsonResponse({
                "error": "Failed to update task","details": str(e)}, status=500)
        

        
