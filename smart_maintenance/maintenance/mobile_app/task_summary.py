from rest_framework.views import APIView
from django.http import JsonResponse
from rest_framework import status
from django.db import connection
import datetime

# class TaskSummary(APIView):
#     def post(self,request):
#         try:
#             data= request.data
            
#             task_id = data.get("task_id")
#             issue = data.get("issue")
#             action_taken = data.get("action_taken")
#             pending_action = data.get("pending_action")
#             inventory_used = data.get("inventory_used") 
#             if not task_id or not issue:
#                 return JsonResponse({"error": "task_id and issue are required"}, status=status.HTTP_400_BAD_REQUEST)
            

#             with connection.cursor()as cursor:
#                 for inv_id in inventory_used:
#                     cursor.execute("""
#                        INSERT INTO task_summary_mst
#                         (task_id, issue, action_taken, pending_action, updated_at, inventory_used)
#                         VALUES (%s, %s, %s, %s, %s, %s)
#                     """, [
#                         task_id, issue, action_taken, pending_action, datetime.datetime.now(), inv_id
#                     ])
#             return JsonResponse({"message": "Task summary created successfully"}, status=status.HTTP_201_CREATED)

#         except Exception as e:
#             return JsonResponse({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)


#     def get(self,request):
#         try:
#             with connection.cursor() as cursor:
#                 cursor.execute(""" SELECT ts.task_id, ts.issue, ts.action_taken, ts.pending_action, json_agg(
#                         json_build_object(
#                             'id', i.id,
#                             'name', i.inventory_name)) AS inventories
#                         FROM task_summary_mst ts
#                         INNER JOIN task_board tb ON ts.task_id=tb.task_id
#                         GROUP BY ts.task_id, tb.asset_master_id, ts.issue, ts.action_taken, ts.pending_action
#                         ORDER BY ts.task_id; """)
                
#             columns=[col[0] for col in cursor.description]
#             results = [dict(zip(columns, row))for row in cursor.fetchall()]

#             return JsonResponse(results, status=status.HTTP_200_OK)
#         except Exception as e:
#             return JsonResponse({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

class TaskSummary(APIView):
    def post(self, request):
        try:
            data = request.data 
            task_id = data.get("task_id")
            issue = data.get("issue")
            action_taken = data.get("action_taken")
            pending_action = data.get("pending_action")
            inventory_used = data.get("inventory_used", []) 

            if isinstance(inventory_used, int):
               inventory_used = [inventory_used]
            elif not isinstance(inventory_used, list):
               inventory_used = []

            if not task_id or not issue:
                return JsonResponse({"error": "task_id and issue are required"}, status=status.HTTP_400_BAD_REQUEST)

            with connection.cursor() as cursor:

                cursor.execute("""
                    INSERT INTO task_summary_mst
                    (task_id, issue, action_taken, pending_action, updated_at)
                    VALUES (%s, %s, %s, %s, %s)
                """, [task_id, issue, action_taken, pending_action, datetime.datetime.now()])

                for inv_id in inventory_used:
                    cursor.execute("""
                        INSERT INTO inventory_for_task (task_id, inventory_id)
                        VALUES (%s, %s)
                    """, [task_id, inv_id])

            return JsonResponse({"message": "Task summary created successfully"}, status=status.HTTP_201_CREATED)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

    def get(self, request):
        try:
          with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    ts.task_id,
                    ts.issue,
                    ts.action_taken,
                    ts.pending_action,
                    COALESCE(JSON_AGG(
                        JSON_BUILD_OBJECT(
                            'inventory_id', it.inventory_id,
                            'part_name', im.part_name
                        )
                    ) FILTER (WHERE it.inventory_id IS NOT NULL), '[]') AS inventory
                FROM task_summary_mst ts
                LEFT JOIN inventory_for_task it ON ts.task_id = it.task_id
                LEFT JOIN inventory_mst im ON it.inventory_id = im.id
                GROUP BY ts.task_id, ts.issue, ts.action_taken, ts.pending_action
                ORDER BY ts.task_id;
            """)
            
            columns = [col[0] for col in cursor.description]
            results = [dict(zip(columns, row)) for row in cursor.fetchall()]

            return JsonResponse(results, safe=False, status=status.HTTP_200_OK)
    
        except Exception as e:
          return JsonResponse({"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR)

