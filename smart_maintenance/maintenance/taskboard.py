# taskboard.py

from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.taskboard_util import *
import json


class TaskBoardView(APIView):
    def get(self, request):
        try:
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

