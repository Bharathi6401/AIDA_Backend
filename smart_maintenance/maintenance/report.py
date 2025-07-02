from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.report_utils import  *
import logging

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)


class MachineInfoView(APIView):
    def post(self, request):
        machine_ids = request.data.get("id", [])
        reasons = request.data.get("reasons", [])
        start_date_str = request.data.get("start")
        end_date_str = request.data.get("end")

        try:
            result = fetch_machine_info(machine_ids, reasons, start_date_str, end_date_str)
            return JsonResponse(result, safe=False)
        except Exception as e:
            logger.error("Error in MachineInfoView: %s", str(e))
            return JsonResponse({"status": "error", "message": "Server error", "details": str(e)}, status=500)


class UserInfoView(APIView):
    def post(self, request):
        user_ids = request.data.get("id", [])
        reasons = request.data.get("reasons", [])
        start_date_str = request.data.get("start")
        end_date_str = request.data.get("end")

        try:
            result = fetch_user_info(user_ids, reasons, start_date_str, end_date_str)
            return JsonResponse(result, safe=False)
        except Exception as e:
            logger.error("Error in UserInfoView: %s", str(e))
            return JsonResponse({"status": "error", "message": "Server error", "details": str(e)}, status=500)
