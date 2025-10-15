from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.machine_task_utils import *
import json
from smart_maintenance.response import *


class MachineTaskApi(APIView):
    def get(self, request):
        try:
            data = get_machine_task()
            return ApiResponse.success("True", "type_2", data)
        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class TotalTaskCountView(APIView):
    def get(self, request):
        try:
            data = get_total_machine_count()
            return ApiResponse.success("True", "type_2", data)
        except Exception as e:
            return ApiResponse.exception_error("false", str(e))


class MachineTasksById(APIView):
    def post(self, request):
        try:
            request_data = json.loads(request.body)
            machine_id = request_data.get("machine_id")

            if not machine_id:
                return ApiResponse.validation_error(
                    "False", "Missing machine_id in request body"
                )

            data = get_tasks_by_machine_id(machine_id)
            return JsonResponse(data, safe=False)
        except json.JSONDecodeError:
            return ApiResponse.validation_error("False", "Invalid JSON format")

        except Exception as e:
            return ApiResponse.exception_error("false", str(e))
