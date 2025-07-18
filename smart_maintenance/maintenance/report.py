# from rest_framework.views import APIView
# from django.http import JsonResponse
# from maintenance.utils.report_utils import  *
# import logging

# logger = logging.getLogger(__name__)
# logging.basicConfig(level=logging.DEBUG)


# class MachineInfoView(APIView):
#     def post(self, request):
#         machine_ids = request.data.get("id", [])
#         reasons = request.data.get("reasons", [])
#         start_date_str = request.data.get("start")
#         end_date_str = request.data.get("end")

#         try:
#             result = fetch_machine_info(machine_ids, reasons, start_date_str, end_date_str)
#             return JsonResponse(result, safe=False)
#         except Exception as e:
#             logger.error("Error in MachineInfoView: %s", str(e))
#             return JsonResponse({"status": "error", "message": "Server error", "details": str(e)}, status=500)


# class UserInfoView(APIView):
#     def post(self, request):
#         user_ids = request.data.get("id", [])
#         reasons = request.data.get("reasons", [])
#         start_date_str = request.data.get("start")
#         end_date_str = request.data.get("end")

#         try:
#             result = fetch_user_info(user_ids, reasons, start_date_str, end_date_str)
#             return JsonResponse(result, safe=False)
#         except Exception as e:
#             logger.error("Error in UserInfoView: %s", str(e))
#             return JsonResponse({"status": "error", "message": "Server error", "details": str(e)}, status=500)


from rest_framework.views import APIView
from django.http import JsonResponse
from django.db import connection
import logging

logger = logging.getLogger(__name__)


class CombinedReportView(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                   SELECT  
                    t.asset_master_id AS machine_id,
                    am.machine_name,
                    am.model_id AS model_number,
                    t.date AS date_of_service,
                    t.maintanence_type AS reason,
                    t.status,
                    um.username AS assigned_to,
                    t.description,
                    t.assigned_at,
                    t.completed_at,
                    t.approved_at, 
                    EXTRACT(EPOCH FROM (t.approved_at - t.completed_at )) AS time_taken
                    FROM task_board t
                    INNER JOIN model_master am ON am.id = t.asset_master_id
                    INNER JOIN users_mst um ON um.id = t.assigned_to
                     WHERE t.is_active = TRUE;
                """
                )
                combined_report = dict_fetchall(cursor)

            return JsonResponse(combined_report, safe=False)

        except Exception as e:
            logger.error(f"Error in CombinedReportView: {str(e)}")
            return JsonResponse(
                {"status": "error", "message": "Server error", "details": str(e)},
                status=500,
            )


def dict_fetchall(cursor):
    columns = [col[0] for col in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]
