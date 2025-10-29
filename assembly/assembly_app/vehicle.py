from django.db import connection
from rest_framework.views import APIView
from django.http import JsonResponse
import json
import logging
from .response import *


class GetVehiclesView(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT 
                    v.id,
                    v.name,
                    v.model_id,
                    v.vehicle_type AS vehicle_type_id,
                    vt.name AS vehicle_type_name,
                    v.department AS department_id,
                    d.department_name,
                    v.area AS area_id,
                    a.area_name,
                    v.line AS line_id,
                    l.line_name,
                    v.is_active As status
                FROM vehicle_mst v
                INNER JOIN vehicle_type vt ON vt.id = v.vehicle_type
                INNER JOIN department_mst d ON d.department_id = v.department
                INNER JOIN area_mst a ON a.area_id = v.area
                INNER JOIN line_mst l ON l.line_id = v.line
            """
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)