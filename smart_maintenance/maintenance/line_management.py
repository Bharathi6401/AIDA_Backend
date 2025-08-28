from django.db import connection
from rest_framework.views import APIView
from django.http import JsonResponse

class Linemanageview(APIView):
    def get(self, request):
        with connection.cursor()as cursor:
            cursor.execute("""
                SELECT 
                    um.id AS user_id,
                    um.username,
                    um.usertype,
                    ut.user_type,
                    um.department,
                    dm.department_name,
                    array_agg(DISTINCT p.plant_name) AS plants,
                    array_agg(DISTINCT l.line_name) AS lines,
                    array_agg(DISTINCT up.id) AS plant_id,
                    array_agg(DISTINCT ul.id) AS line_id
                    FROM users_mst um
                    INNER JOIN users_plants up ON um.id = up.user_id
                    INNER JOIN plant_mst p ON up.plant_id = p.plant_id
                    INNER JOIN users_lines ul ON um.id = ul.user_id
                    INNER JOIN line_mst l ON ul.line_id = l.line_id
                    INNER JOIN user_type ut ON um.usertype= ut.id
                    INNER JOIN department_mst dm ON um.department=dm.department_id
                    GROUP BY um.id, um.username, um.usertype, um.department,ut.user_type,dm.department_name
                    ORDER BY um.id""")
            cloumns=[col[0] for col in cursor.description]
            rows=cursor.fetchall()
        data=[dict(zip(cloumns,row))for row in rows]   
        return JsonResponse(data, safe=False)


class AssignlineView(APIView):
    def post(self, request):
        try:
            user_id=request.data.get("user_id")
            line_ids=request.data.get("line_ids",[])

            if isinstance(line_ids, int):
                line_ids = [line_ids]

            if not user_id or not isinstance(line_ids, list):
                    return JsonResponse(
                        {"status": "error", "message": "user_id and line_ids are required"}, status=400)
            with connection.cursor() as cursor:
                cursor.execute("DELETE FROM users_lines WHERE user_id= %s",[user_id])
                for line_id in line_ids:
                    cursor.execute(" INSERT INTO users_lines (user_id,line_id) VALUES (%s, %s)",[user_id,line_id])

            return JsonResponse({"status": "success", "message": "Lines updated successfully"})
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)



