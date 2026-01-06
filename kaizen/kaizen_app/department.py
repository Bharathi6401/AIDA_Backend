from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import connection
from rest_framework import status

class DepartmentListView(APIView):

    def get(self, request):
        with connection.cursor() as cursor:

            # 🔹 Fetch departments
            cursor.execute("""
                SELECT id, name, display_name, created_at
                FROM departments_department
                ORDER BY id;
            """)
            departments = cursor.fetchall()

            # 🔹 Fetch evaluation questions
            cursor.execute("""
                SELECT
                    id, department_id, key, text, is_required, "order"
                FROM departments_evaluationquestion
                ORDER BY "order";
            """)
            questions = cursor.fetchall()

        # 🔹 Group questions by department
        question_map = {}
        for q in questions:
            question_map.setdefault(q[1], []).append({
                "id": q[0],
                "key": q[2],
                "text": q[3],
                "is_required": q[4],
                "order": q[5]
            })

        # 🔹 Build response
        data = []
        for d in departments:
            data.append({
                "id": d[0],
                "name": d[1],
                "display_name": d[2],
                "created_at": d[3],
                "evaluation_questions": question_map.get(d[0], [])
            })

        return Response(data)

class DepartmentDetailView(APIView):

    def get(self, request, pk):
        with connection.cursor() as cursor:

            # 🔹 Fetch department
            cursor.execute("""
                SELECT id, name, display_name, created_at
                FROM departments_department
                WHERE id = %s;
            """, [pk])
            department = cursor.fetchone()

            if not department:
                return Response(
                    {"error": "Department not found"},
                    status=status.HTTP_404_NOT_FOUND
                )

            # 🔹 Fetch evaluation questions
            cursor.execute("""
                SELECT
                    id, key, text, is_required, "order"
                FROM departments_evaluationquestion
                WHERE department_id = %s
                ORDER BY "order";
            """, [pk])
            questions = cursor.fetchall()

        data = {
            "id": department[0],
            "name": department[1],
            "display_name": department[2],
            "created_at": department[3],
            "evaluation_questions": [
                {
                    "id": q[0],
                    "key": q[1],
                    "text": q[2],
                    "is_required": q[3],
                    "order": q[4]
                } for q in questions
            ]
        }

        return Response(data)
