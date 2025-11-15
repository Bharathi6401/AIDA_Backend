from django.db import connection
from rest_framework.views import APIView
from django.http import JsonResponse
import json
from smart_maintenance.response import *

class userActivityLog(APIView):
    def post(self, request):
        try:
            data = json.loads(request.body)
            user_ids = data.get("user_ids")  
            plant_ids = data.get("plant_ids") 
            fromDate = data.get("fromDate")
            toDate = data.get("toDate")

            with connection.cursor() as cursor:
                query = """
                    SELECT 
                        um.employee_id,
                        um.username,
                        al.activity,
                        al.updated_at
                    FROM user_activity_log al
                    INNER JOIN users_mst um ON um.id = al.user_id
                    WHERE al.updated_at BETWEEN %s AND %s
                """
                params = [fromDate, toDate]

                if user_ids:
                    if isinstance(user_ids, list) and len(user_ids) > 0:
                        placeholders = ','.join(['%s'] * len(user_ids))
                        query += f" AND al.user_id IN ({placeholders})"
                        params.extend(user_ids)
                    else:
                        query += " AND al.user_id = %s"
                        params.append(user_ids)
                elif plant_ids:
                    if isinstance(plant_ids, list) and len(plant_ids) > 0:
                        placeholders = ','.join(['%s'] * len(plant_ids))
                        query += f"""
                            AND um.id IN (
                                SELECT user_id FROM user_plants WHERE plant_id IN ({placeholders})
                            )
                        """
                        params.extend(plant_ids)
                    else:
                        query += """
                            AND um.id IN (
                                SELECT user_id FROM user_plants WHERE plant_id = %s
                            )
                        """
                        params.append(plant_ids)

                query += " ORDER BY al.id DESC"

                cursor.execute(query, params)
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()
                
            data = [dict(zip(columns, row)) for row in rows]
            return ApiResponse.success('true','type_2',data)

        except Exception as e:
            return ApiResponse.exception_error('false',str(e))