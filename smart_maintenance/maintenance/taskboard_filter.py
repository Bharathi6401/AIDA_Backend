from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.taskboard_filter_util import get_taskboard_filter_data
import jwt
from django.conf import settings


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

            usertype = payload.get("usertype")
            token_line_ids = payload.get("line_id")  

            if isinstance(token_line_ids, int):
                token_line_ids = [token_line_ids]
            elif not isinstance(token_line_ids, list):
                token_line_ids = []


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

 
            if usertype != 1:
                if not line_ids and not line_names:  
                    line_ids = token_line_ids  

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
