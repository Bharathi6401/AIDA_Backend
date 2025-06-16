from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection
from rest_framework.parsers import MultiPartParser, FormParser
from datetime import datetime
import os
from django.conf import settings
from django.utils import timezone

from rest_framework.views import APIView
from django.db import connection
from django.http import JsonResponse
from datetime import datetime
from django.utils.dateparse import parse_date

class MachineInfoView(APIView):
    def post(self, request):
        machine_name = request.data.get('machine_name')
        reason = request.data.get('reason')

        query = """
            SELECT 
                mm.id AS machine_id,
                mm.machine_name,
                tb.assigned_at AS date_of_service,
                mt.service_id AS reason,
                tb.is_active AS status,
                tb.assigned_to,
                tb.description
            FROM task_board tb
            INNER JOIN model_master mm ON tb.asset_master_id = mm.id
            INNER JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id
            WHERE 1=1
        """
        params = []

        if machine_name:
            query += " AND mm.machine_name = %s"
            params.append(machine_name)

        if reason:
            query += " AND mt.service_id = %s"
            params.append(reason)

        with connection.cursor() as cursor:
            cursor.execute(query, params)
            rows = cursor.fetchall()

        result = [
            {
                "machine_id": row[0],
                "machine_name": row[1],
                "date_of_service": row[2],
                "reason": row[3],
                "status": "Active" if row[4] == 1 else "Inactive",
                "assigned_to": row[5],
                "description": row[6]
            }
            for row in rows
        ]

        return JsonResponse(result, safe=False)



class UserInfoView(APIView):
    def post(self, request):
        assigned_to = request.data.get('assigned_to')
        machine_name = request.data.get('machine_name')

        # If either condition is missing, return empty response
        if not assigned_to or not machine_name:
            return JsonResponse([], safe=False)

        query = """
            SELECT
                tb.assigned_to,
                mm.machine_name AS machine,
                tb.assigned_at,
                tb.is_active AS status,
                mm.id AS machine_id
            FROM task_board tb
            INNER JOIN model_master mm ON tb.asset_master_id = mm.id
            WHERE tb.assigned_to = %s AND mm.machine_name = %s
        """
        params = [assigned_to, machine_name]

        with connection.cursor() as cursor:
            cursor.execute(query, params)
            rows = cursor.fetchall()

        result = [
            {
                "assigned_to": row[0],
                "machine": row[1],
                "assigned_at": row[2],
                "status": "Active" if row[3] == 1 else "Inactive",
                "machine_id": row[4]
            }
            for row in rows
        ]

        return JsonResponse(result, safe=False)
