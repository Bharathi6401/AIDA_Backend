from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.report_utils import *
import jwt
from django.conf import settings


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
         
            auth_header = request.META.get("HTTP_AUTHORIZATION", "")
            if not auth_header.startswith("Bearer "):
                return JsonResponse({"status": "error", "message": "Missing or invalid token"}, status=401)

            token = auth_header.split(" ")[1]
            try:
                payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
            except jwt.ExpiredSignatureError:
                return JsonResponse({"status": "error", "message": "Token expired"}, status=401)
            except jwt.InvalidTokenError:
                return JsonResponse({"status": "error", "message": "Invalid token"}, status=401)

            usertype = payload.get("usertype")
            token_line_ids = payload.get("line_id")

            if isinstance(token_line_ids, int):
                token_line_ids = [token_line_ids]
            elif not isinstance(token_line_ids, list):
                token_line_ids = []

          
            data = request.data
            status = data.get("Status", [])
            reasons = data.get("Reason", [])
            plants = data.get("Plant", [])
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
            line_ids = [l["id"] for l in lines] if lines else []
            user_ids = [u["id"] for u in users] if users else []
            machine_ids = [m["id"] for m in machines] if machines else []

            
            if usertype != 1:
                if not line_ids:  
                    line_ids = token_line_ids

            result = get_report_filter_data(
                status_ids, reason_ids, plant_ids, line_ids,
                user_ids, machine_ids,
                from_date=from_date, to_date=to_date
            )

            return JsonResponse(result, safe=False)
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)
