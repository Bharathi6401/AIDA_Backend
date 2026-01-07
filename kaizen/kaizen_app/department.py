from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import connection
from rest_framework import status

# Department List ::
class DepartmentListView(APIView):

    def get(self, request):
        with connection.cursor() as cursor:

            cursor.execute("""
                SELECT department_id, department_name
                FROM department_mst
                ORDER BY department_id;
            """)
            departments = cursor.fetchall()

            cursor.execute("""
                SELECT
                    id, department, key, text, is_required, "order"
                FROM evaluation_question
                ORDER BY "order";
            """)
            questions = cursor.fetchall()

        question_map = {}
        for q in questions:
            question_map.setdefault(q[1], []).append({
                "id": q[0],
                "key": q[2],
                "text": q[3],
                "is_required": q[4],
                "order": q[5]
            })
        data = []
        for d in departments:
            data.append({
                "department_id": d[0],
                "department_name": d[1],
                "evaluation_questions": question_map.get(d[0], [])
            })

        return Response(data)

