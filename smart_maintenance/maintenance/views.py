from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.user_util  import  *
import json
import logging

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)


class UserListView(APIView):
    def get(self, request):
        try:
            users = fetch_all_users()
            return JsonResponse(users, safe=False, status=200)
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)


class UserCreateView(APIView):
    def post(self, request):
        try:
            data = json.loads(request.body.decode("utf-8"))
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON format"}, status=400)

        line = data.get("line")
        plant = data.get("plant")

        if not line or not plant:
            return JsonResponse(
                {"error": "Both line and plant must be provided."},
                status=400
            )

        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 1 FROM line_mst
                    WHERE line_id = %s AND plant = %s
                """, [line, plant])
                if not cursor.fetchone():
                    return JsonResponse(
                        {"error": "Selected line does not belong to the selected plant."},
                        status=400
                    )
            user_id = data.get("id")

            response, status_code = upsert_user(data, user_id=user_id)
            return JsonResponse(response, status=status_code)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)


class FilterUserView(APIView):
    def post(self, request):
        try:
            filters = request.data  # expecting JSON object with optional keys

            plant = filters.get("plant", [])  # list
            line = filters.get("line", [])  # list
            usertype = filters.get("usertype", [])  # list
            isactive = filters.get("isactive", [])  # list of true/false
            department = filters.get("department", [])  # list

            query = "SELECT * FROM users_mst WHERE 1=1"
            params = []

            if plant:
                query += f" AND plant IN ({','.join(['%s'] * len(plant))})"
                params.extend(plant)

            if line:
                query += f" AND line IN ({','.join(['%s'] * len(line))})"
                params.extend(line)

            if usertype:
                query += f" AND usertype IN ({','.join(['%s'] * len(usertype))})"
                params.extend(usertype)

            if isactive:
                query += f" AND isactive IN ({','.join(['%s'] * len(isactive))})"
                params.extend(isactive)

            if department:
                query += f" AND department IN ({','.join(['%s'] * len(department))})"
                params.extend(department)

            with connection.cursor() as cursor:
                cursor.execute(query, params)
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

            result = [dict(zip(columns, row)) for row in rows]
            return JsonResponse(result, safe=False, status=200)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)