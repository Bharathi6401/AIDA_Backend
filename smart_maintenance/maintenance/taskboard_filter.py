from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.taskboard_filter_util import get_taskboard_filter_data
import jwt
from django.conf import settings
from django.db import connection



# class TaskBoardFilterView(APIView):
#     def post(self, request):
#         try:
#             data = request.data

#             def extract_ids_and_names(key):
#                 items = data.get(key, [])
#                 ids = [item.get("id") for item in items if "id" in item]
#                 names = [item.get("name") for item in items if "name" in item]
#                 return ids, names

#             status_ids, _ = extract_ids_and_names("Status")
#             reason_ids, reason_names = extract_ids_and_names("Reason")
#             plant_ids, plant_names = extract_ids_and_names("Plant")
#             line_ids, line_names = extract_ids_and_names("Line")
#             user_ids, _ = extract_ids_and_names("User")
#             machine_ids, machine_names = extract_ids_and_names("Machine") 

#             result = get_taskboard_filter_data(
#                 status_ids,
#                 reason_ids,
#                 reason_names,
#                 plant_ids,
#                 plant_names,
#                 line_ids,
#                 line_names,
#                 user_ids,
#                 machine_ids,
#                 machine_names
#             )
#             return JsonResponse(result, safe=False)

#         except Exception as e:
#             return JsonResponse({"error": str(e)}, status=500)


class TaskBoardFilterView(APIView):
    def post(self, request):
        try:
            usertype=request.META.get("HTTP_X_USERTYPE")
            user_id=request.META.get("HTTP_X_USER_ID")

            usertype = int(usertype)
            user_id = int(user_id)

            data = request.data

            def extract_ids_and_names(key):
                items = data.get(key, [])
                ids = [item.get("id") for item in items if "id" in item]
                names = [item.get("name") for item in items if "name" in item]
                return ids, names

            status_ids, _ = extract_ids_and_names("Status")
            reason_ids, reason_names = extract_ids_and_names("Reason")
            plant_ids, plant_names = extract_ids_and_names("Plant")
            line_ids, line_names = extract_ids_and_names("Line")
            user_ids, _ = extract_ids_and_names("User")
            machine_ids, machine_names = extract_ids_and_names("Machine")

 
            if usertype != 4:
                if not line_ids and not line_names:  
                    with connection.cursor()as cursor:
                        cursor.execute("""
                          SELECT line_id FROM users_lines WHERE user_id=%s""",[user_id]) 
                        row_user=cursor.fetchall()
                        line_ids=[r[0]for r in row_user if r[0]is not None]


            result = get_taskboard_filter_data(
                status_ids,
                reason_ids,
                reason_names,
                plant_ids,
                plant_names,
                line_ids,
                line_names,
                user_ids,
                machine_ids,
                machine_names
            )

            return JsonResponse(result, safe=False)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)
