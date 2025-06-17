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
                    mm.machine_name,
                    date        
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



class TaskInsert(APIView):
    def post(self, request):
        data = json.loads(request.body)
        is_scheduled = data.get("is_scheduled")

        with connection.cursor() as cursor:
            if is_scheduled:  # ===> True: Update maintenance
                cursor.execute("""
                    UPDATE task_board
                    SET
                        assigned_to = %s,
                        assigned_at = NOW(),
                        description = %s,
                        is_active = %s,
                        maintanence_type = %s,
                        date = CURRENT_DATE
                    WHERE asset_master_id = %s AND is_scheduled = TRUE
                """, [
                    data["assigned_to"],
                    data["description"],
                    data["is_active"],
                    data["maintanence_type"],
                    data["asset_master_id"]
                ])
                return JsonResponse({"message": "Scheduled maintenance updated successfully"})
            else:  # ===> False: Insert new task
                cursor.execute("""
                    INSERT INTO task_board (
                        asset_master_id,
                        assigned_to,
                        assigned_at,
                        description,
                        is_active,
                        is_scheduled,
                        maintanence_type,
                        date
                    ) VALUES (%s, %s, NOW(), %s, %s, %s, %s, CURRENT_DATE)
                """, [
                    data["asset_master_id"],
                    data["assigned_to"],
                    data["description"],
                    data["is_active"],
                    data["is_scheduled"],
                    data["maintanence_type"]
                ])
                return JsonResponse({"message": "Task inserted successfully"})
