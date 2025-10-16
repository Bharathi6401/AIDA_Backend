from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.user_url_util import *
from smart_maintenance.response import *

# class UserURLAccessView(APIView):
#     def post(self, request):
#         data = request.data
#         user_id = data.get("user_id")
#         access_list = data.get("access", [])

#         if not user_id:
#             return JsonResponse({"error": "user_id is required"}, status=400)

#         try:
#             upsert_user_url_access(user_id, access_list)

#             all_access = fetch_user_url_access(user_id)

#             access_response = []
#             for row in all_access:
#                 url_id, base_url, url_name, read, edit = row
#                 access_response.append({
#                     "url_id": url_id,
#                     "base_url": base_url,
#                     "url_name": url_name,
#                     "read": read,
#                     "edit": edit,
#                 })

            
#             performed_by = request.META.get("HTTP_X_USERNAME", "unknown")
#             performed_by_id = request.META.get("HTTP_X_USER_ID")
#             target_username = get_username_by_id(user_id)  

#             log_msg = f"{performed_by} updated URL access for {target_username}"
#             user_log_activity(performed_by_id, log_msg)
#             user_type_id, user_type_name = get_user_type_info(user_id)


#             return JsonResponse({"user_id": user_id, "user_type_id": user_type_id,
#                 "user_type_name": user_type_name,"access": access_response}, status=200)

#         except Exception as e:
#             return JsonResponse({"status": "error", "message": str(e)}, status=500)


class UserURLAccessView(APIView):
    def post(self, request):
        data = request.data
        user_id = data.get("user_id")
        access_list = data.get("access", [])

        if not user_id:
            return ApiResponse.validation_error('False', 'user_id is required')
           
        try:
    
            user_type_id, user_type_name = get_user_type_info(user_id)

            upsert_user_url_access(user_id, access_list)

            all_access = fetch_user_url_access(user_id, user_type_name)
            access_response = group_access_by_module(all_access)

            performed_by = request.META.get("HTTP_X_USERNAME", "unknown")
            performed_by_id = request.META.get("HTTP_X_USER_ID")
            target_username = get_username_by_id(user_id)

            log_msg = f"{performed_by} updated URL access for {target_username}"
            user_log_activity(performed_by_id, log_msg)

            response_data = {
                "user_id": user_id,
                "user_type_id": user_type_id,
                "user_type_name": user_type_name,
                "modules": access_response
            }
            return ApiResponse.success('true','type_2',response_data)

        except Exception as e:
            return ApiResponse.exception_error('false',str(e))
