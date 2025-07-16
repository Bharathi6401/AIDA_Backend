from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.usertask_utils import *
import json


class UserTaskView(APIView):
    def get(self, request):
        try:
            data = get_all_user_tasks()
            return JsonResponse(data, safe=False)
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)
        
class UserTaskDescriptionAssignment(APIView):
    def get(self, request):
        try:
            data = get_user_task_descriptions()
            return JsonResponse(data, safe=False)
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


class UserTaskUpdate(APIView):
    def post(self, request):
        try:
            data = json.loads(request.body)
            user_id = request.META.get("HTTP_X_USER_ID")
            username = request.META.get("HTTP_X_USERNAME", "unknown")
            result = modify_user_task_schedule(data, username=username, user_id=user_id)
            return JsonResponse(result)
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


class UserTasksByAssignee(APIView):
    def get(self, request, assignee_id):
        try:
            data = get_user_tasks_by_assignee(assignee_id)
            return JsonResponse(data, safe=False)
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)