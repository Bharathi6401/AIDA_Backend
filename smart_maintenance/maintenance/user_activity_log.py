from django.db import connection
from rest_framework.views import APIView
from django.http import JsonResponse
import json
from smart_maintenance.response import *

class userActivityLog(APIView):
    def post(self, request):
        
        try:
            data = json.loads(request.body)
            user_id = data.get("user_id")
            fromDate = data.get("fromDate")
            toDate = data.get("toDate")

            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT 
                            um.employee_id,
                            um.username,
                            al.activity,
                            al.updated_at
                        FROM user_activity_log al
                        INNER JOIN users_mst um ON um.id = al.user_id
                        WHERE al.user_id = %s 
                        AND al.updated_at BETWEEN %s AND %s ORDER BY al.id DESC
                    """,
                    [user_id, fromDate, toDate],
                )
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()
            data = [dict(zip(columns, row)) for row in rows]
            return ApiResponse.success('true','type_2',data)

        except Exception as e:
            return ApiResponse.exception_error('false',str(e))