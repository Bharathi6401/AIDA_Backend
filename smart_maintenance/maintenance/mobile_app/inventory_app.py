from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.inventory_utils import *
from rest_framework import status
from django.db import connection, DatabaseError
from django.utils import timezone


class InvView(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT 
                    id, 
                    part_id, 
                    part_name, 
                    quantity,
                    maximum_qty,
                    minimum_qty
                FROM inventory_mst
            """
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)


class InventoryStatusAPI(APIView):
    def post(self, request):
        try:
            filter_type = request.data.get("filter", "all")

            with connection.cursor() as cursor:
                if filter_type == "critical":
                    cursor.execute(
                        """
                        SELECT id, part_id, part_name, quantity AS quantity
                        FROM inventory_mst
                        WHERE is_active = TRUE AND quantity <= minimum_qty
                    """
                    )
                elif filter_type == "low":
                    cursor.execute(
                        """
                        SELECT id, part_id, part_name, quantity AS quantity
                        FROM inventory_mst
                        WHERE is_active = TRUE AND quantity = 0
                    """
                    )
                else:
                    cursor.execute(
                        """
                        SELECT id, part_id, part_name, quantity AS quantity
                        FROM inventory_mst
                        WHERE is_active = TRUE
                    """
                    )

                columns = [col[0] for col in cursor.description]
                results = [dict(zip(columns, row)) for row in cursor.fetchall()]

                return JsonResponse(results, safe=False, status=status.HTTP_200_OK)

        except Exception as e:
            return JsonResponse(
                {"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
