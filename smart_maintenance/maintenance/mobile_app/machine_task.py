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
        
class TotalTaskCountView(APIView):
    def get(self, request):
        try:
            data = get_total_machine_count()
            return JsonResponse(data)
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


class MachineTasksById(APIView):
    def post(self, request):
        try:
            # Get machine ID from request body
            request_data = json.loads(request.body)
            machine_id = request_data.get('machine_id')
            
            if not machine_id:
                return JsonResponse(
                    {"status": "error", "message": "Missing machine_id in request body"},
                    status=400,
                )
            
            data = get_tasks_by_machine_id(machine_id)
            return JsonResponse(data, safe=False)
        except json.JSONDecodeError:
            return JsonResponse(
                {"status": "error", "message": "Invalid JSON format"},
                status=400,
            )
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


