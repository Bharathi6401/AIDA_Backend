from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection
from rest_framework.parsers import MultiPartParser, FormParser
from datetime import datetime
import os
from django.conf import settings
from django.utils import timezone


class TaskBoardView(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    model_number, 
                    model_name, 
                    task_date, 
                    reason, 
                    status, 
                    assigned_to, 
                    assigned_at, 
                    technician_name, 
                    task_description, 
                    maintenance_date, 
                    maintenance_description 
                FROM task_board
            """)
            columns = [col[0] for col in cursor.description]
            data = [
                dict(zip(columns, row))
                for row in cursor.fetchall()
            ]
        return JsonResponse(data, safe=False)