from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.taskboard_util import *
import json
from django.conf import settings

     
class TaskDescAssign(APIView):
    def get(self, request):
        try:
            data = get_desc_assignat()
            return JsonResponse(data, safe=False)
        except Exception as e:
            return  JsonResponse({"status": "error", "message": str(e)}, status=500)


class TaskInsert(APIView):
    def post(self, request):
        try:
            data = json.loads(request.body)
            user_id=request.META.get("HTTP_X_USER_ID")
            username=request.META.get("HTTP_X_USERNAME","unknown")
            result = update_task_schedule(data,username=username,user_id=user_id)
            return JsonResponse(result)
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


class TasksByTechnician(APIView):
    def get(self, request, technician_id):
        try:
            data = get_tasks_by_technician(technician_id)
            return JsonResponse(data, safe=False)
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)



class TaskBoardView(APIView):
    def get(self, request):
        try:
            usertype=request.META.get("HTTP_X_USERTYPE")
            user_id=request.META.get("HTTP_X_USER_ID")

            if not user_id or usertype is None:
                return JsonResponse(
                    {"status": "error", "message": "Missing X-USERTYPE or X-USER-ID header"},
                    status=401,
                )
            usertype = int(usertype)

            if usertype in(1,4):
                tasks = get_all_tasks()
            else:
                with connection.cursor() as cursor:
                    cursor.execute("""
                        SELECT line_id 
                        FROM users_lines
                        WHERE user_id = %s
                    """, [user_id])
                    rows_user = cursor.fetchall()
                    line_ids = [r[0] for r in rows_user if r[0] is not None]
                    
                if not line_ids:
                    tasks = []
                else:
                    tasks = get_all_tasks_for_line(line_ids)
            

            return JsonResponse(tasks, safe=False)

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


class TaskDetails(APIView):
    def post(self,request):
        date=request.data.get("date")

        if not date:
            return JsonResponse({"error":"Date is required"},status=400)
        with connection.cursor() as cursor:
            cursor.execute(""" SELECT tb.asset_master_id,mm.model_id, mm.machine_name, tb.assigned_to,u.username, tb.status, tb.maintanence_type, tb.date 
                   FROM public.task_board tb
                   INNER JOIN users_mst u ON  u.id=tb.assigned_to
                   INNER JOIN model_master mm ON mm.id=tb.asset_master_id
                   WHERE tb.date = %s 
             """, [date] )
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()
            data=[dict(zip(columns, row))for row in rows]
            return JsonResponse(data,safe=False)
            

class ApprovedorReject(APIView):
    def post(self,request):
        task_id=request.data.get("task_id")
        status=request.data.get("status")
        note1=request.data.get("note1")
        note2=request.data.get("note2")
        created_by=request.data.get("created_by")

        username = request.META.get("HTTP_X_USERNAME", "unknown")
        user_id = request.META.get("HTTP_X_USER_ID")

        created_by=user_id

        if not task_id or not status:
            return JsonResponse({"error":"Task id required"},status=400)
        
        row=get_task_status(task_id)
        if not row:
            return JsonResponse({"error":"Task not found"}, status=400)
        
        try:
            update_task_status(task_id, int(status), [note1, note2],created_by)
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)
        
        if int(status) == 3:
            return JsonResponse({"message": "Task Approved  successfully"}, status=200)
        elif int(status) == 4:
            return JsonResponse({"message": "Task rejected successfully"}, status=200)
        else:
            return JsonResponse({"message": "Task status updated"}, status=200)
