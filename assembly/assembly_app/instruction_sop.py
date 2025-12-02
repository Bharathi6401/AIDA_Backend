import json
import logging
from rest_framework import status
from assembly.response import *
from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection, transaction

logger = logging.getLogger(__name__)


class MainAssemblybyPlant(APIView):
    def post(self,request):
        plant=request.data.get("plant")

        if not plant:
            return ApiResponse.not_found_error('False','Plant IDs are required')
        if isinstance(plant, str):
            try:
                plant = json.loads(plant)  
            except json.JSONDecodeError:
                plant = [int(plant)] if plant.isdigit() else [plant]
        elif isinstance(plant, int):
            plant = [plant]
        elif not isinstance(plant, list):
            return ApiResponse.validation_error('False', 'Plants must be int or list of ints')
        
        with connection.cursor()as cursor:
            cursor.execute("""SELECT
                           mam.id,
                           mam.main_assembly,
                           mam.is_active,
                           mam.plant,
                           pm.plant_name
                           FROM main_assembly_mst mam
                           INNER JOIN plant_mst pm ON mam.plant= pm.plant_id
                           WHERE mam.plant=ANY(%s)
                           AND mam.is_active=true
                           AND pm.is_active=true""",[plant])
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()
            data=[dict(zip(columns,row))for row in rows]
            return JsonResponse(data, safe=False)

    def put(self, request):
        try:
            plant_ids = request.data.get("plant_id", [])

            if not plant_ids:
                return JsonResponse({'error': 'plant_id is required'}, status=400)

            plant_ids = [str(pid) for pid in plant_ids]

            placeholders = ",".join(["%s"] * len(plant_ids))

            query = f"""
                SELECT ma.id, ma.main_assembly,ma.plant,pm.plant_name
                FROM main_assembly_mst ma
                LEFT JOIN plant_mst pm ON ma.plant=pm.plant_id
                WHERE plant IN ({placeholders}) AND ma.is_active = TRUE
            """

            with connection.cursor() as cursor:
                cursor.execute(query, plant_ids)
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

                data = [dict(zip(columns, row)) for row in rows]
                return JsonResponse(data, safe=False)

        except Exception as e:
            return JsonResponse({'error': str(e)}, status=500)

