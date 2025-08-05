from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.inventory_utils import *
from django.db import connection, DatabaseError
from django.utils import timezone


class InvView(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("""
                SELECT 
                    id, 
                    part_id, 
                    part_name, 
                    count_no,
                    quantity,
                    maximum_qty,
                    minimum_qty
                FROM inventory_mst
            """)
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)

    

    
