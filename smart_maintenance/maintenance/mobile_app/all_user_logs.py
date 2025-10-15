from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.all_user_logs_utils import *
import json
from smart_maintenance.response import *


class AllUserActivityLogApi(APIView):
    def get(self, request):
        try:
            data = get_user_activity_logs()
            return JsonResponse(data, safe=False)
        except Exception as e:
               return ApiResponse.exception_error("false", str(e))
        





