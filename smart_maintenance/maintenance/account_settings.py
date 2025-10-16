from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.account_util import *
import logging
from smart_maintenance.response import *


logger = logging.getLogger(__name__)



class AccountRetrieveView(APIView):
    def post(self, request):
        user_id = request.data.get("id")
        if not user_id:
            return ApiResponse.validation_error('False', 'Missing user ID')
        
        row = get_user_details(user_id)
        if not row:
            return ApiResponse.not_found_error('False', 'User not found')

        fields = [
            "id", "username", "gender", "gender_name", "isactive",
            "usertype", "usertype_name", "designation", "designation_name",
            "address", "employment_type", "employment_type_name",
            "email", "contact", "lines", "line_names", "employee_id",
            "plants", "plant_names", "areas", "area_names", "department", "department_name"
        ]

        response_data = {"user": dict(zip(fields, row))}
        return ApiResponse.success('true','type_2',response_data)


# class AccountDetailView(APIView):
#     def post(self, request):
#         user_data = request.data

#         modifier_id = request.META.get("HTTP_X_USER_ID")
#         modifier_name = request.META.get("HTTP_X_USERNAME", "Unknown")
#         logger.info(f"User {modifier_id} ({modifier_name}) is updating user ID {user_data.get('id')}")

#         required_fields = [
#             "id", "username", "gender", "designation", "state", "address",
#             "employment_type", "email", "contact", "line", "employee_id", "plant", "department"
#         ]
#         missing = [field for field in required_fields if field not in user_data]
#         if missing:
#             return JsonResponse({"error": f"Missing fields: {', '.join(missing)}"}, status=400)
        


#         user_id=user_data["id"]
#         old_data=get_existing_user_data(user_id)
#         if not old_data:
#             return JsonResponse({"error":"user not found"},status=400)
        

#         changed_fields=[]
#         for key in [   "username", "gender", "designation", "state", "address",
#             "employment_type", "email", "contact", "line",
#             "employee_id", "plant", "department"
#         ]:
#             old_val=str(old_data.get(key)) if old_data.get(key) is not None else "Null"
#             new_val=str(user_data.get(key)) if user_data.get(key) is not None else "Null"
#             if old_val != new_val:
#                   changed_fields.append(
#                     f" {modifier_name} changed {key} from '{old_val}' to '{new_val}'"
#                 )
                


#         update_user_details(user_data)
#         if changed_fields:
#             activity_message="; ".join(changed_fields)
#             print("Detected changes:", activity_message)
#             log_user_activity(user_id,activity_message)



#         row = get_user_details(user_data["id"])
#         if not row:
#             return JsonResponse({"error": "User not found after update"}, status=404)

#         fields = [
#             "id", "username", "gender", "gender_name", "isactive",
#             "usertype", "usertype_name", "designation", "designation_name",
#             "state", "state_name", "address", "employment_type", "employment_type_name",
#             "email", "contact", "line", "line_name", "employee_id",
#             "plant", "plant_name", "department", "department_name"
#         ]
#         return JsonResponse({
#             "message": "User updated successfully",
#             "user": dict(zip(fields, row))
#         }, status=200)


class AccountDetailView(APIView):
    def post(self, request):
        user_data = request.data

        if "employee_id" in user_data:
            return ApiResponse.validation_error('False', 'Employee ID cannot be updated')

        modifier_id = request.META.get("HTTP_X_USER_ID")
        modifier_name = request.META.get("HTTP_X_USERNAME", "Unknown")
        logger.info(f"User {modifier_id} ({modifier_name}) is updating user ID {user_data.get('id')}")

        required_fields = [
            "id", "username", "gender", "address",
             "contact"
        ]
        missing = [field for field in required_fields if field not in user_data]
        if missing:
            return ApiResponse.validation_error('False', 'Missing fields: {', '.join(missing)}')

        user_id = user_data["id"]
        old_data = get_existing_user_data(user_id)
        if not old_data:
            return ApiResponse.validation_error('False', 'User not found')

        changed_fields = []
        for key in [
            "username", "gender",  "address",
             "contact"
        ]:
            old_val = str(old_data.get(key)) if old_data.get(key) is not None else "Null"
            new_val = str(user_data.get(key)) if user_data.get(key) is not None else "Null"
            if old_val != new_val:
                changed_fields.append(
                    f"{modifier_name} changed {key} from '{old_val}' to '{new_val}'"
                )

        # Update users_mst table (excluding plant and line)
        update_user_details(user_data)

        # Update mapping tables
        # update_user_plants(user_id, user_data["plants"])
        # update_user_lines(user_id, user_data["lines"])
        # update_user_areas(user_id, user_data["areas"])

        if changed_fields:
            activity_message = "; ".join(changed_fields)
            log_user_activity(user_id, activity_message)

        row = get_user_details(user_id)
        if not row:
            return ApiResponse.not_found_error('False','User not found after update')

        fields = [
            "id", "username", "gender", "gender_name", "isactive",
            "usertype", "usertype_name", "designation", "designation_name",
            "address", "employment_type", "employment_type_name",
            "email", "contact", "line", "line_name", "employee_id",
            "plant", "plant_name", "area","area_name", "department", "department_name"
        ]
        response_data = {
            "message": "User updated successfully",
            "user": dict(zip(fields, row))
        }
        return ApiResponse.success('true','type_2',response_data)

