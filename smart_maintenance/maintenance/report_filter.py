from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.report_utils import *


class ReportFilterView(APIView):
    def post(self, request):
        try:
            data = request.data

            status = data.get("Status", [])
            print(status)
            reasons = data.get("Reason", [])
            plants = data.get("Plant", [])
            lines = data.get("Line", [])
            users = data.get("User", [])
            machines = data.get("Machine", [])

            status_ids = [s["id"] for s in status] if status else []
            print(status_ids)
            reason_ids = [r["id"] for r in reasons] if reasons else []
            plant_ids = [p["id"] for p in plants] if plants else []
            line_ids = [l["id"] for l in lines] if lines else []
            user_ids = [u["id"] for u in users] if users else []
            machine_ids = [m["id"] for m in machines] if machines else []

            result = get_report_filter_data(status_ids, reason_ids, plant_ids, line_ids, user_ids, machine_ids)
            
            return JsonResponse(result, safe=False)
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)
