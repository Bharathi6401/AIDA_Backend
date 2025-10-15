from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.user_task_summary_utils import *
import json
from smart_maintenance.response import *


class UserTaskSummary(APIView):
    def get(self, request):
        try:
            data = get_user_task_summary()
            return ApiResponse.success("True", "type_2", data)
        except Exception as e:
            return ApiResponse.exception_error("false", str(e))
