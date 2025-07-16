from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.machine_task_utils import *
import json


class MachineTaskApi(APIView):
    def post(self, request):
        try:
            machine_id = request.data.get('machine_id')
            data = get_machine_task(machine_id)
            return JsonResponse(data, safe=False)
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)
        


