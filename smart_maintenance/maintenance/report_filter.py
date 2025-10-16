from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.report_utils import *
import jwt
from django.conf import settings
from django.db import connection
from smart_maintenance.response import *



class ReportFilterView(APIView):
    def post(self, request):
        try:
            usertype=request.META.get("HTTP_X_USERTYPE")

            if not usertype:
                return ApiResponse.response_data('Missing X-USERTYPE or X-USER-ID header', status.HTTP_401_UNAUTHORIZED)

            usertype=int(usertype)
            data = request.data

            status = data.get("Status", [])
            reasons = data.get("Reason", [])
            plants = data.get("Plant", [])
            areas=data.get("Area",[])
            lines = data.get("Line", [])
            users = data.get("User", [])
            machines = data.get("Machine", [])
            date_filters = data.get("date", [])

            from_date = None
            to_date = None
            for date_filter in date_filters:
                if date_filter.get("id") == "fromDate":
                    from_date = datetime.strptime(date_filter.get("fromDate"), "%d/%m/%Y").date()
                elif date_filter.get("id") == "toDate":
                    to_date = datetime.strptime(date_filter.get("toDate"), "%d/%m/%Y").date()

            status_ids = [s["id"] for s in status] if status else []
            reason_ids = [r["id"] for r in reasons] if reasons else []
            plant_ids = [p["id"] for p in plants] if plants else []
            area_ids=[a["id"] for a in areas] if areas else []
            line_ids = [l["id"] for l in lines] if lines else []
            user_ids = [u["id"] for u in users] if users else []
            machine_ids = [m["id"] for m in machines] if machines else []

            
            if usertype !=1:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT line_id FROM users_lines WHERE user_id = %s", [usertype])
                    rows = cursor.fetchall()
                    line_ids = [r[0] for r in rows if r[0] is not None]

            result = get_report_filter_data(
                status_ids, reason_ids, plant_ids, area_ids, line_ids,
                user_ids, machine_ids,
                from_date=from_date, to_date=to_date
            )
            return ApiResponse.success("True", "type_2", result)
        
        except Exception as e:
            return ApiResponse.exception_error("false", str(e))
