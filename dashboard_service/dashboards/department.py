from rest_framework.views import APIView
from django.db import connection
from django.http import JsonResponse


class DepartmentView(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT department_id, department_name, is_active, created_at FROM  department_mst
 """
            )
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()

        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)

class DepartmentCreateView(APIView):
    def post(self, request, id=None):
        department_name = request.data.get('department_name')
        is_active = request.data.get('is_active')

        # If not explicitly provided, default is_active to True
        if is_active is None:
            is_active = True

        if not department_name:
            return JsonResponse({"error": "Department name is required"}, status=400)

        with connection.cursor() as cursor:
            if id:  # Update logic
                cursor.execute("""
                    UPDATE department_mst
                    SET department_name = %s, is_active = %s
                    WHERE department_id = %s
                """, [department_name, is_active, id])
                return JsonResponse({"message": "Department updated successfully"}, status=200)
            else:  # Insert logic
                cursor.execute("""
                    INSERT INTO department_mst (department_name, is_active, created_at)
                    VALUES (%s, %s, NOW())
                """, [department_name, is_active])
                return JsonResponse({"message": "Department added successfully"}, status=201)
