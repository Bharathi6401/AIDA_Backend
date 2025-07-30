from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.report_utils import  *
import logging
from rest_framework.views import APIView
from django.http import JsonResponse
from django.db import connection
import logging
import jwt
from django.conf import settings

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)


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




# logger = logging.getLogger(__name__)


# class CombinedReportView(APIView):
#     def get(self, request):
#         try:
#             with connection.cursor() as cursor:
#                 cursor.execute(
#                     """
#                    SELECT  
#                     t.asset_master_id AS machine_id,
#                     am.machine_name,
#                     am.model_id AS model_number,
#                     t.date AS date_of_service,
#                     t.maintanence_type AS reason,
#                     t.status,
#                     um.username AS assigned_to,
#                     t.description,
#                     t.assigned_at,
#                     t.completed_at,
#                     t.approved_at, 
#                     EXTRACT(EPOCH FROM (t.approved_at - t.completed_at )) AS time_taken
#                     FROM task_board t
#                     INNER JOIN model_master am ON am.id = t.asset_master_id
#                     INNER JOIN users_mst um ON um.id = t.assigned_to
#                      WHERE t.is_active = TRUE;
#                 """
#                 )
#                 combined_report = dict_fetchall(cursor)

#             return JsonResponse(combined_report, safe=False)

#         except Exception as e:
#             logger.error(f"Error in CombinedReportView: {str(e)}")
#             return JsonResponse(
#                 {"status": "error", "message": "Server error", "details": str(e)},
#                 status=500,
#             )


# def dict_fetchall(cursor):
#     columns = [col[0] for col in cursor.description]
#     return [dict(zip(columns, row)) for row in cursor.fetchall()]


class CombinedReportView(APIView):
    def get(self, request):
        try:
            # --- Read token from header ---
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

            user_id = payload.get("user_id")
            usertype = payload.get("usertype")
            line_ids = payload.get("line_id")  # could be int or list

            if not user_id or usertype is None:
                return JsonResponse({"status": "error", "message": "Invalid token payload"}, status=401)

            # Ensure list
            if isinstance(line_ids, int):
                line_ids = [line_ids]
            elif not isinstance(line_ids, list):
                line_ids = []

            logger.debug(f"DEBUG: line_ids = {line_ids}")

            # --- Fetch data ---
            if usertype == 1:  # Admin → all
                combined_report = get_all_reports()
            else:
                combined_report = get_reports_for_lines(line_ids)

            return JsonResponse(combined_report, safe=False)

        except Exception as e:
            logger.error(f"Error in CombinedReportView: {str(e)}", exc_info=True)
            return JsonResponse(
                {"status": "error", "message": "Server error", "details": str(e)},
                status=500,
            )


def get_all_reports():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT  
                t.asset_master_id AS machine_id,
                am.machine_name,
                am.model_id AS model_number,
                am.model_line AS line_id,
                lm.line_name,
                t.date AS date_of_service,
                t.maintanence_type AS reason,
                t.status,
                um.username AS assigned_to,
                t.description,
                t.assigned_at,
                t.completed_at,
                t.approved_at, 
                EXTRACT(EPOCH FROM (t.approved_at - t.completed_at)) AS time_taken
            FROM task_board t
            INNER JOIN model_master am ON am.id = t.asset_master_id
            LEFT JOIN line_mst lm ON am.model_line = lm.line_id
            INNER JOIN users_mst um ON um.id = t.assigned_to
            WHERE t.is_active = TRUE
            ORDER BY t.date DESC
        """)
        return dict_fetchall(cursor)


def get_reports_for_lines(line_ids):
    if not line_ids:
        return []

    line_ids = [int(l) for l in line_ids]

    with connection.cursor() as cursor:
        if len(line_ids) == 1:
            # Single line
            cursor.execute("""
                SELECT  
                    t.asset_master_id AS machine_id,
                    am.machine_name,
                    am.model_id AS model_number,
                    am.model_line AS line_id,
                    lm.line_name,
                    t.date AS date_of_service,
                    t.maintanence_type AS reason,
                    t.status,
                    um.username AS assigned_to,
                    t.description,
                    t.assigned_at,
                    t.completed_at,
                    t.approved_at, 
                    EXTRACT(EPOCH FROM (t.approved_at - t.completed_at)) AS time_taken
                FROM task_board t
                INNER JOIN model_master am ON am.id = t.asset_master_id
                LEFT JOIN line_mst lm ON am.model_line = lm.line_id
                INNER JOIN users_mst um ON um.id = t.assigned_to
                WHERE t.is_active = TRUE
                  AND am.model_line = %s
                ORDER BY t.date DESC
            """, [line_ids[0]])
        else:
            # Multiple lines
            cursor.execute("""
                SELECT  
                    t.asset_master_id AS machine_id,
                    am.machine_name,
                    am.model_id AS model_number,
                    am.model_line AS line_id,
                    lm.line_name,
                    t.date AS date_of_service,
                    t.maintanence_type AS reason,
                    t.status,
                    um.username AS assigned_to,
                    t.description,
                    t.assigned_at,
                    t.completed_at,
                    t.approved_at, 
                    EXTRACT(EPOCH FROM (t.approved_at - t.completed_at)) AS time_taken
                FROM task_board t
                INNER JOIN model_master am ON am.id = t.asset_master_id
                LEFT JOIN line_mst lm ON am.model_line = lm.line_id
                INNER JOIN users_mst um ON um.id = t.assigned_to
                WHERE t.is_active = TRUE
                  AND am.model_line = ANY(%s)
                ORDER BY t.date DESC
            """, [line_ids])

        return dict_fetchall(cursor)


def dict_fetchall(cursor):
    columns = [col[0] for col in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]