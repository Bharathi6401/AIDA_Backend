# taskboard.py

from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.taskboard_util import *
import json
import jwt
from django.conf import settings



# class TaskBoardView(APIView):
#     def get(self, request):
#         try:
#             user_id=request.META.get("HTTP_X_USER_ID")
#             if not user_id:
#                 return JsonResponse({"status": "error", "message": "Missing user ID"}, status=400)

#             with connection.cursor() as cursor:
#                 cursor.execute("SELECT usertype FROM users_mst WHERE id = %s", [user_id])
#                 result = cursor.fetchone()
#                 user_type = result[0] if result else None

#             if user_type == 2:  
#                 data = get_all_tasks_for_user(user_id)
#             else:  
#                 data = get_all_tasks()
#             return JsonResponse(data, safe=False)
#         except Exception as e:
#             return JsonResponse({"status": "error", "message": str(e)}, status=500)
        
class TaskDescAssign(APIView):
    def get(self, request):
        try:
            data = get_desc_assignat()
            return JsonResponse(data, safe=False)
        except Exception as e:
            return  JsonResponse({"status": "error", "message": str(e)}, status=500)


class TaskInsert(APIView):
    def post(self, request):
        try:
            data = json.loads(request.body)
            user_id=request.META.get("HTTP_X_USER_ID")
            username=request.META.get("HTTP_X_USERNAME","unknown")
            result = update_task_schedule(data,username=username,user_id=user_id)
            return JsonResponse(result)
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


class TasksByTechnician(APIView):
    def get(self, request, technician_id):
        try:
            data = get_tasks_by_technician(technician_id)
            return JsonResponse(data, safe=False)
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)



class TaskBoardView(APIView):
    def get(self, request):
        try:
            auth_header = request.META.get("HTTP_AUTHORIZATION", "")
            if not auth_header.startswith("Bearer "):
                return JsonResponse({"status": "error", "message": "Missing or invalid token"}, status=401)

            token = auth_header.split(" ")[1]
            try:
                payload = jwt.decode(token, settings.SECRET_KEY, algorithms=["HS256"])
            except jwt.ExpiredSignatureError:
                return JsonResponse({"status": "error", "message": "Token expired"}, status=401)
            except jwt.InvalidTokenError:
                return JsonResponse({"status": "error", "message": "Invalid token"}, status=401)

            user_id = payload.get("user_id")
            usertype = payload.get("usertype")
            line_ids = payload.get("line_id")  

            if not user_id or usertype is None:
                return JsonResponse({"status": "error", "message": "Invalid token payload"}, status=401)


            if isinstance(line_ids, int):
                line_ids = [line_ids]
            elif not isinstance(line_ids, list):
                line_ids = []


            if usertype == 1:
                tasks = get_all_tasks()
            else:
                tasks = get_all_tasks_for_line(line_ids)

            return JsonResponse(tasks, safe=False)

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


def get_all_tasks():
    with connection.cursor() as cursor:
        cursor.execute("""
            SELECT 
                tb.task_id,
                mm.id AS asset_master_id,
                mm.model_id AS model_number,
                u.username AS assigned_to,
                u.id AS assigned_to_id,
                assigned_at,
                description,
                tb.is_active,
                is_scheduled,
                mt.service_name AS reason,
                mm.machine_name,
                date AS date_of_service,
                tb.status,
                mm.model_line AS line_id,
                lm.line_name
            FROM task_board tb
            INNER JOIN maintanence_type_mst mt ON tb.maintanence_type=mt.service_id
            INNER JOIN users_mst u ON tb.assigned_to=u.id
            INNER JOIN model_master mm ON tb.asset_master_id=mm.id
            LEFT JOIN line_mst lm ON mm.model_line = lm.line_id
            WHERE tb.is_active = true
            ORDER BY u.updated_at DESC
        """)
        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]


def get_all_tasks_for_line(line_ids):
    if not line_ids:
        return []

    line_ids = [int(l) for l in line_ids]
    print("DEBUG: line_ids =", line_ids)

    with connection.cursor() as cursor:
        if len(line_ids) == 1:

            cursor.execute("""
                SELECT 
                    tb.task_id,
                    mm.id AS asset_master_id,
                    mm.model_id AS model_number,
                    u.username AS assigned_to,
                    u.id AS assigned_to_id,
                    assigned_at,
                    description,
                    tb.is_active,
                    is_scheduled,
                    mt.service_name AS reason,
                    mm.machine_name,
                    date AS date_of_service,
                    tb.status,
                    mm.model_line AS line_id,
                    lm.line_name
                FROM task_board tb
                INNER JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id
                INNER JOIN users_mst u ON tb.assigned_to = u.id
                INNER JOIN model_master mm ON tb.asset_master_id = mm.id
                LEFT JOIN line_mst lm ON mm.model_line = lm.line_id
                WHERE tb.is_active = true
                  AND mm.model_line = %s
                ORDER BY u.updated_at DESC
            """, [line_ids[0]])
        else:

            cursor.execute("""
                SELECT 
                    tb.task_id,
                    mm.id AS asset_master_id,
                    mm.model_id AS model_number,
                    u.username AS assigned_to,
                    u.id AS assigned_to_id,
                    assigned_at,
                    description,
                    tb.is_active,
                    is_scheduled,
                    mt.service_name AS reason,
                    mm.machine_name,
                    date AS date_of_service,
                    tb.status,
                    mm.model_line AS line_id,
                    lm.line_name
                FROM task_board tb
                INNER JOIN maintanence_type_mst mt ON tb.maintanence_type = mt.service_id
                INNER JOIN users_mst u ON tb.assigned_to = u.id
                INNER JOIN model_master mm ON tb.asset_master_id = mm.id
                LEFT JOIN line_mst lm ON mm.model_line = lm.line_id
                WHERE tb.is_active = true
                  AND mm.model_line IN %s
                ORDER BY u.updated_at DESC
            """, [tuple(line_ids)])

        columns = [col[0] for col in cursor.description]
        return [dict(zip(columns, row)) for row in cursor.fetchall()]
