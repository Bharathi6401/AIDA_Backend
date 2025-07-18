from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.user_task_summary_utils import *
import json




class UserTaskSummary(APIView):
    def get(self, request):
        try:          
            data = get_user_task_summary()
            return JsonResponse(data, safe=False)
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)
        