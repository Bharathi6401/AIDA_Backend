from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.machine_task_utils import *
import json


class MachineTaskApi(APIView):
    def get(self, request):
        try:
            data = get_machine_task()
            return JsonResponse(data, safe=False)
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)
        
class TotalMachineCountView(APIView):
    def get(self, request):
        try:
            data = get_total_machine_count()
            return JsonResponse(data)
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)

