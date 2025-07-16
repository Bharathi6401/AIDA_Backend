from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.usertask_utils import *
import json
    
class UserTasksByAssignee(APIView):
    def post(self, request):
        try:
            user_id = request.META.get("HTTP_X_USER_ID")
            data = get_user_tasks_by_assignee(user_id)
            return JsonResponse(data, safe=False)
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)
        
        
        
        
        
class LoginUserTasksBreakdown(APIView):
    def post(self, request):
        try:
            data = json.loads(request.body)
            user_id = data.get("user_id")

            if not user_id:
                return JsonResponse({"status": "error", "message": "Missing user_id in request body"}, status=400)
            
            tasks = get_tasks_by_user(user_id)
            return JsonResponse(tasks, safe=False)
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)