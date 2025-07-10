from rest_framework.views import APIView
from django.http import JsonResponse
from django.db import connection



class ReportFilterView(APIView):
    def post(self, request):
        try:
            filters = request.data

            user = filters.get("user", [])
            machine = filters.get("machine", [])

            query = """
                SELECT 
                    u.id AS user_id, 
                    u.username, 
                    m.id AS machine_id, 
                    m.machine_name 
                FROM users_mst u
                LEFT JOIN model_master m ON u.department = m.model_line
                WHERE 1=1
            """
            params = []

            if user:
                query += f" AND u.id IN ({','.join(['%s'] * len(user))})"
                params.extend(user)

            if machine:
                query += f" AND m.id IN ({','.join(['%s'] * len(machine))})"
                params.extend(machine)

            with connection.cursor() as cursor:
                cursor.execute(query, params)
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

            result = [dict(zip(columns, row)) for row in rows]
            return JsonResponse(result, safe=False, status=200)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)
