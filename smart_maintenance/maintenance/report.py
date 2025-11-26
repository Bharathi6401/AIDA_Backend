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
from smart_maintenance.response import *
logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)


class CombinedReportView(APIView):
    def get(self, request):
        try:
            usertype = request.META.get("HTTP_X_USERTYPE")
            user_id = request.META.get("HTTP_X_USER_ID")

            if not user_id or usertype is None:
                return ApiResponse.response_data('Missing X-USERTYPE or X-USER-ID header', status.HTTP_401_UNAUTHORIZED)
                
            usertype = int(usertype)
            user_id = int(user_id)

            line_ids = []
            if usertype !=1:
                with connection.cursor() as cursor:
                    cursor.execute("""SELECT line_id FROM users_lines WHERE user_id=%s""", [user_id])
                    rows_user = cursor.fetchall()   
                line_ids = [r[0] for r in rows_user if r[0] is not None]

            if usertype==1:
                combined_report = get_all_reports()
            else:
                combined_report = get_reports_for_lines(line_ids)

            return ApiResponse.success('true','type_2',combined_report)

        except Exception as e:
            logger.error(f"Error in CombinedReportView: {str(e)}", exc_info=True)
            return ApiResponse.exception_error("false", str(e))


def get_all_reports():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT  
                t.task_id,
                t.asset_master_id AS machine_id,
                am.machine_name,
                am.department,
                am.model_id AS model_number,
                am.model_line AS line_id,
                lm.line_name,
                t.date AS date_of_service,
                t.maintanence_type AS reason_id,
                mt.service_name AS reason,
                t.status,
                um.username AS assigned_to,
                t.description,
                t.assigned_at,
                t.completed_at,
                t.approved_at, 
                (TRUNC(EXTRACT(EPOCH FROM (t.completed_at - t.started_at)) / 86400) || 'd ' ||
                TO_CHAR(justify_hours(justify_days(t.completed_at - t.started_at)), 'HH24"h" MI"m"')
                ) AS time_taken,
                COALESCE(json_agg(tn.note) FILTER (WHERE tn.id IS NOT NULL), '[]') AS notes
            FROM task_board t
            LEFT JOIN model_master am ON am.id = t.asset_master_id
            LEFT JOIN line_mst lm ON am.model_line = lm.line_id
            LEFT JOIN maintanence_type_mst mt ON t.maintanence_type=mt.service_id
            LEFT JOIN users_mst um ON um.id = t.assigned_to
            LEFT JOIN task_notes tn ON t.task_id=tn.task_id
            WHERE t.is_active = TRUE
            AND am.department=1
            GROUP BY 
    t.task_id,t.asset_master_id, am.machine_name, am.department,am.model_id, am.model_line, lm.line_name,
    t.date, t.maintanence_type, mt.service_name, t.status, um.username, 
    t.description, t.assigned_at, t.completed_at, t.approved_at, t.started_at
ORDER BY t.date DESC;
        """)
        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
    return [dict(zip(columns, row)) for row in rows]   


def get_reports_for_lines(line_ids):
    if not line_ids:
        return []

    line_ids = [int(l) for l in line_ids]

    with connection.cursor() as cursor:
        if len(line_ids) == 1:
            cursor.execute("""
                SELECT  
                    t.task_id,
                    t.asset_master_id AS machine_id,
                    am.machine_name,
                    am.department,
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
                    (TRUNC(EXTRACT(EPOCH FROM (t.completed_at - t.started_at)) / 86400) || 'd ' ||
                    TO_CHAR(justify_hours(justify_days(t.completed_at - t.started_at)), 'HH24"h" MI"m"')
                    ) AS time_taken,
                    COALESCE(json_agg(tn.note) FILTER (WHERE tn.id IS NOT NULL), '[]') AS notes
                FROM task_board t
                LEFT JOIN model_master am ON am.id = t.asset_master_id
                LEFT JOIN line_mst lm ON am.model_line = lm.line_id
                LEFT JOIN users_mst um ON um.id = t.assigned_to
                LEFT JOIN task_notes tn ON t.task_id=tn.task_id
                WHERE t.is_active = TRUE
                  AND am.model_line = %s
                AND am.department=1
                GROUP BY 
                    t.task_id, t.asset_master_id, am.machine_name, am.model_id, am.model_line, lm.line_name,
                    t.date, t.maintanence_type, t.status, um.username, t.description, 
                    t.assigned_at, t.completed_at, t.approved_at, t.started_at
                ORDER BY t.date DESC
            """, [line_ids[0]])
        else:
            cursor.execute("""
                SELECT  
                     t.task_id,
                    t.asset_master_id AS machine_id,
                    am.machine_name,
                    am.department,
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
                    (TRUNC(EXTRACT(EPOCH FROM (t.completed_at - t.started_at)) / 86400) || 'd ' ||
                    TO_CHAR(justify_hours(justify_days(t.completed_at - t.started_at)), 'HH24"h" MI"m"')
                    ) AS time_taken,
                     COALESCE(json_agg(tn.note) FILTER (WHERE tn.id IS NOT NULL), '[]') AS notes
                FROM task_board t
                LEFT JOIN model_master am ON am.id = t.asset_master_id
                LEFT JOIN line_mst lm ON am.model_line = lm.line_id
                LEFT JOIN users_mst um ON um.id = t.assigned_to
                WHERE t.is_active = TRUE
                  AND am.model_line = ANY(%s)
                AND am.department=1
                GROUP BY 
                    t.task_id, t.asset_master_id, am.machine_name, am.model_id, am.model_line, lm.line_name,
                    t.date, t.maintanence_type, t.status, um.username, t.description, 
                    t.assigned_at, t.completed_at, t.approved_at, t.started_at
                ORDER BY t.date DESC
            """, [line_ids])

        rows = cursor.fetchall()
        columns = [col[0] for col in cursor.description]
    return [dict(zip(columns, row)) for row in rows]   



