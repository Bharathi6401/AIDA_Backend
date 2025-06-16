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
            cursor.execute("""
                SELECT 
                    mm.id AS asset_master_id,
                    u.username AS assigned_to,
                    assigned_at,
                    description,
                    tb.is_active,
                    is_scheduled,
                    mt.service_name AS maintanence_type,
                    mm.machine_name          
                FROM task_board tb
                INNER JOIN maintanence_type_mst mt ON tb.maintanence_type=mt.service_id
                INNER JOIN users_mst u ON tb.assigned_to=u.id
                INNER JOIN model_master mm ON tb.asset_master_id=mm.id WHERE tb.is_active=true
            """)
            columns = [col[0] for col in cursor.description]
            data = [
                dict(zip(columns, row))
                for row in cursor.fetchall()
            ]
        return JsonResponse(data, safe=False)


class TaskDescription(APIView):
    def post(self, request):
        data = json.loads(request.body)
        with connection.cursor() as cursor:
            cursor.execute(
                """
            INSERT INTO task_board (
            description,  assigned_at
            ) VALUES (%s, %s) 

        """,
                [data["description"], data["assigned_at"]],
            )
        return JsonResponse({"message": "task  updated"})
