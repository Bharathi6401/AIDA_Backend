from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection
from rest_framework.parsers import MultiPartParser, FormParser
from datetime import datetime
import os
from django.conf import settings
from django.utils import timezone
import json


class TaskBoardView(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT 
                    mm.id AS asset_master_id,
                    u.username AS assigned_to,
                    u.id as assigned_to_id,
                    assigned_at,
                    description,
                    tb.is_active,
                    is_scheduled,
                    mt.service_name AS maintanence_type,
                    mm.machine_name,
                    date ,
                    tb.status,
                    tb.completed_at,
                    approved_at   
                FROM task_board tb
                INNER JOIN maintanence_type_mst mt ON tb.maintanence_type=mt.service_id
                INNER JOIN users_mst u ON tb.assigned_to=u.id
                INNER JOIN model_master mm ON tb.asset_master_id=mm.id WHERE tb.is_active=true
            """
            )
            columns = [col[0] for col in cursor.description]
            data = [dict(zip(columns, row)) for row in cursor.fetchall()]
        return JsonResponse(data, safe=False)


class TaskInsert(APIView):
    def post(self, request):
        data = json.loads(request.body)
        is_scheduled = data.get("is_scheduled")
        assigned_to = data.get("assigned_to")
        description = data.get("description")
        task_id = data.get("taskid")

        with connection.cursor() as cursor:

            update_query = """
                    UPDATE task_board SET assigned_to = %s, assigned_at = NOW(), description = %s,
                    is_scheduled = %s WHERE task_id = %s 
                """
            cursor.execute(
                update_query,
                [
                    assigned_to,
                    description,
                    is_scheduled,
                    task_id,
                ],
            )
            return JsonResponse(
                {"message": "Scheduled task updated with status transitions"}
            )

        # else:

        #     cursor.execute(
        #         """
        #         INSERT INTO task_board (
        #             asset_master_id,
        #             assigned_to,
        #             assigned_at,
        #             description,
        #             is_active,
        #             is_scheduled,
        #             maintanence_type,
        #             date,
        #             status
        #         ) VALUES (%s, %s, NOW(), %s, %s, %s, %s, CURRENT_DATE, %s)
        #     """,
        #         [
        #             data["asset_master_id"],
        #             data["assigned_to"],
        #             data["description"],
        #             data.get("is_active", True),
        #             data["is_scheduled"],
        #             data.get("maintanence_type", 1),
        #             data["status"],
        #         ],
        #     )
        #     return JsonResponse({"message": "Task inserted successfully"})


class TasksByTechnician(APIView):
    def get(self, request, technician_id):
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT 
                    task_id,
                    asset_master_id,
                    assigned_at,
                    description,
                    is_active,
                    is_scheduled,
                    maintanence_type,
                    date,
                    status
                FROM task_board
                WHERE assigned_to = %s
            """,
                [technician_id],
            )

            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
            data = [dict(zip(columns, row)) for row in rows]

        return JsonResponse(data, safe=False)
