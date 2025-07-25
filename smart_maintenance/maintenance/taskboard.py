# taskboard.py

from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.taskboard_util import *
import json


class TaskBoardView(APIView):
    def get(self, request):
        try:
            user_id=request.META.get("HTTP_X_USER_ID")
            if not user_id:
                return JsonResponse({"status": "error", "message": "Missing user ID"}, status=400)

            with connection.cursor() as cursor:
                cursor.execute("SELECT usertype FROM users_mst WHERE id = %s", [user_id])
                result = cursor.fetchone()
                user_type = result[0] if result else None

            if user_type == 2:  
                data = get_all_tasks_for_user(user_id)
            else:  
                data = get_all_tasks()
            return JsonResponse(data, safe=False)
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)
        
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

