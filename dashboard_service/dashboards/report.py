from rest_framework.views import APIView
from django.db import connection
from django.http import JsonResponse
from datetime import datetime
from django.utils.dateparse import parse_date
import logging

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)


class MachineInfoView(APIView):
    def post(self, request):
        machine_ids = request.data.get("id", [])
        reasons = request.data.get("reasons", [])
        start_date_str = request.data.get("start")
        end_date_str = request.data.get("end")

        query = """
            SELECT 
                mm.id AS machine_id,
                mm.machine_name,
                tb.assigned_at AS date_of_service,
                mt.service_id AS reason,
                tb.status,
                tb.assigned_to,
                tb.description,
                tb.completed_at,
                tb.approved_at   
            FROM task_board tb
            INNER JOIN model_master mm ON tb.asset_master_id = mm.id
            INNER JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id
        """
        params = []

        if machine_ids:
            placeholders = ",".join(["%s"] * len(machine_ids))
            query += f" where mm.id IN ({placeholders})"
            params.extend(machine_ids)

        if reasons:
            placeholders = ",".join(["%s"] * len(reasons))
            query += f" AND mt.service_id IN ({placeholders})"
            params.extend(reasons)

        if start_date_str and end_date_str:
            start_date = datetime.strptime(start_date_str, "%d/%m/%Y").date()
            end_date = datetime.strptime(end_date_str, "%d/%m/%Y").date()
            query += " AND tb.date BETWEEN %s AND %s"
            params.append(start_date)
            params.append(end_date)

        logger.info(query)

        with connection.cursor() as cursor:
            cursor.execute(query, params)
            rows = cursor.fetchall()

        result = [
            {
                "machine_id": row[0],
                "machine_name": row[1],
                "date_of_service": row[2].strftime("%d/%m/%Y") if row[2] else None,
                "reason": row[3],
                "status": row[4],
                "assigned_to": row[5],
                "description": row[6],
            }
            for row in rows
        ]

        return JsonResponse(result, safe=False)


class UserInfoView(APIView):

    def post(self, request):
        user_ids = request.data.get("id", [])
        reasons = request.data.get("reasons", [])
        start_date_str = request.data.get("start")
        end_date_str = request.data.get("end")

        query = """
            SELECT
                tb.assigned_to,
                mm.machine_name AS machine,
                 tb.assigned_at,
                 tb.status,
                 mm.id AS machine_id,
                mt.service_id AS reason,
                tb.completed_at,
                tb.approved_at 
                FROM task_board tb
                INNER JOIN users_mst um ON tb.assigned_to = um.id
                INNER JOIN model_master mm ON tb.asset_master_id = mm.id 
                INNER JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id

"""
        params = []

        if user_ids:
            placeholders = ",".join(["%s"] * len(user_ids))
            query += f" where um.id IN ({placeholders})"
            params.extend(user_ids)

        if reasons:
            placeholders = ",".join(["%s"] * len(reasons))
            query += f" AND mt.service_id IN ({placeholders})"
            params.extend(reasons)

        if start_date_str and end_date_str:
            start_date = datetime.strptime(start_date_str, "%d/%m/%Y").date()
            end_date = datetime.strptime(end_date_str, "%d/%m/%Y").date()
            query += " AND tb.date BETWEEN %s AND %s"
            params.append(start_date)
            params.append(end_date)

        with connection.cursor() as cursor:
            cursor.execute(query, params)
            rows = cursor.fetchall()

        result = [
            {
                "assigned_to": row[0],
                "machine": row[1],
                "assigned_at": row[2],
                "status": row[3],
                "machine_id": row[4],
                "reason": row[5],
                "completed_at": row[6],
                "approved_at": row[7]
            }
            for row in rows
        ]

        return JsonResponse(result, safe=False)
