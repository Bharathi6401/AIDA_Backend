from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.change_password_util import *
from smart_maintenance.response import *

class ChangePasswordView(APIView):
    def post(self, request):
        try:
            data = request.data
            user_id = data.get("id")
            current_password = data.get("current_password")
            new_password = data.get("new_password")
            confirm_password = data.get("confirm_password")

            if not all([user_id, current_password, new_password, confirm_password]):
                return ApiResponse.validation_error('False', 'All fields are required')

            result = get_user_password(user_id)
            if not result:
                return ApiResponse.not_found_error('False','User not found')

            hashed_password = result[0]

            if not verify_current_password(current_password, hashed_password):
                return ApiResponse.authentication_error('False', 'Current password is incorrect')

            if new_password != confirm_password:
                return ApiResponse.validation_error('False', 'New password and confirm password do not match')
        
            update_user_password(user_id, new_password)
            
            current_username = request.META.get("HTTP_X_USERNAME", "Unknown")
            log_user_activity(user_id, f"{current_username} changed password")

            response_data = {"message": "Password changed successfully"}
            return ApiResponse.success('true','type_2',response_data)

        except Exception as e:
            return ApiResponse.exception_error('false',str(e))
