from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.report_utils import *
import jwt
from django.conf import settings
from django.db import connection



# class ReportFilterView(APIView):
#     def post(self, request):
#         try:
            
#             data = request.data

#             status = data.get("Status", [])
#             reasons = data.get("Reason", [])
#             plants = data.get("Plant", [])
#             lines = data.get("Line", [])
#             users = data.get("User", [])
#             machines = data.get("Machine", [])
#             date_filters = data.get("date", [])


#             from_date = None
#             to_date = None

#             for date_filter in date_filters:
#                 if date_filter.get("id") == "fromDate":
#                     from_date = datetime.strptime(date_filter.get("fromDate"), "%d/%m/%Y").date()
#                 elif date_filter.get("id") == "toDate":
#                     to_date = datetime.strptime(date_filter.get("toDate"), "%d/%m/%Y").date()

            

#             status_ids = [s["id"] for s in status] if status else []
#             reason_ids = [r["id"] for r in reasons] if reasons else []
#             plant_ids = [p["id"] for p in plants] if plants else []
#             line_ids = [l["id"] for l in lines] if lines else []
#             user_ids = [u["id"] for u in users] if users else []
#             machine_ids = [m["id"] for m in machines] if machines else []

#             result = get_report_filter_data(status_ids, reason_ids, plant_ids, line_ids, user_ids, machine_ids, from_date=from_date,
#                 to_date=to_date)
            
#             return JsonResponse(result, safe=False)
#         except Exception as e:
#             return JsonResponse({"error": str(e)}, status=500)


class ReportFilterView(APIView):
    def post(self, request):
        try:
            usertype=request.META.get("HTTP_X_USERTYPE")

            if not usertype:
                 return JsonResponse({"status": "error", "message": "Missing X-USERTYPE header"}, status=401)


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

            
            if usertype not in [1,4]:
                with connection.cursor() as cursor:
                    cursor.execute("SELECT line_id FROM users_lines WHERE user_id = %s", [usertype])
                    rows = cursor.fetchall()
                    line_ids = [r[0] for r in rows if r[0] is not None]

            result = get_report_filter_data(
                status_ids, reason_ids, plant_ids, area_ids, line_ids,
                user_ids, machine_ids,
                from_date=from_date, to_date=to_date
            )

            return JsonResponse(result, safe=False)
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)
