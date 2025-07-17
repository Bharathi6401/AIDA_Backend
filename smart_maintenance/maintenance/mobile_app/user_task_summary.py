from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.user_task_summary_utils import *
import json




class UserTaskSummary(APIView):
    def get(self, request):
        try:
            user_id = request.META.get("HTTP_X_USER_ID")
            if not user_id:
                return JsonResponse(
                    {"status": "error", "message": "Missing X-USER-ID header"},
                    status=400,
                )
            data = get_user_task_summary(user_id)
            return JsonResponse(data, safe=False)
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)
        