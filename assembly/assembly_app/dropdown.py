from django.db import connection
from rest_framework.views import APIView
from django.http import JsonResponse
import json
import logging
from .response import *



class VehicleByVehicletype(APIView):
    def post(self,request):
        data=request.data
        vehicle_type=data.get("vehicle_type")

        if not vehicle_type:
            return ApiResponse.response_data('Missing required fields', status.HTTP_400_BAD_REQUEST)
        
        with connection.cursor() as cursor:
            cursor.execute("""
                          SELECT name,
                           model_id,
                           department,
                           line,
                           area
                           FROM vehicle_mst
                           WHERE vehicle_type = %s 
                              AND is_active = true
                           ORDER BY id ASC""",
                           [vehicle_type])
            columns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()
        result=[dict(zip(columns,row))for row in rows]  
        return JsonResponse(result,safe=False)