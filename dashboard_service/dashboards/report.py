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


class MachineInfoView(APIView):
    def get(self,request):
        with connection.cursor() as cursor:
            cursor.execute(""" 
                SELECT
                    mm.id AS machine_id,
                    mm.machine_name AS model_name,
                    tb.assigned_at AS date_of_service,
                    mt.service_name AS reason,
                    mm.model_incharge AS assigned_to,
                    tb.description 
                FROM task_board tb
                INNER JOIN maintanence_type_mst mt ON tb.maintanence_type=mt.service_id
                INNER JOIN model_master mm ON tb.asset_master_id=mm.id
                                       
            """)
            columns = [col[0] for col in cursor.description]
            data = [
                dict(zip(columns, row))
                for row in cursor.fetchall()
            ]
        return JsonResponse(data, safe=False)


class UserInfoView(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                """
                    SELECT
               tb.assigned_to AS assigned_to,
                mm.machine_name AS machine,
                tb.assigned_at,
                mm.id AS machine_id
                FROM  task_board tb
                INNER JOIN model_master mm ON tb.asset_master_id = mm.id
"""
            )
            columns = [col[0] for col in cursor.description]
            data = [
                dict(zip(columns, row))
                for row in cursor.fetchall()
            ]
        return JsonResponse(data, safe=False)