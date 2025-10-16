from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.mobile_app.utils.account_utils import *
import logging
logger = logging.getLogger(__name__)
from smart_maintenance.response import *

class GetUserDetails(APIView):
    def post(self,request):
        user_id=request.data.get("id")

        if not user_id:
            return ApiResponse.validation_error('False', 'Missing User ID')
           
        user=get_user_details(user_id)

        if not user:
            return ApiResponse.not_found_error('False','User not found')
           
        data ={
            "user": user
        }
        return ApiResponse.success('True', 'type_2',data )
        
    def put(self, request):
        """
        Update user details
        """
        user_data = request.data

        # Validate
        required_fields = ["id", "username", "gender", "address", "contact", "email", "dob"]
        missing = [f for f in required_fields if f not in user_data or not user_data[f]]

        if missing:
            return ApiResponse.validation_error('False',"Missing fields: {', '.join(missing)}")
           
        # Check if user exists
        existing_user = get_existing_user_data(user_data["id"])
        if not existing_user:
            return ApiResponse.not_found_error('False','User not found')
            

        # Update user
        update_user_details(user_data)

        # Log activity
        log_user_activity(user_data["id"], "Updated user details")
        
        response_data ={
            "message": "User details updated successfully"
        }
        return ApiResponse.success('True', 'type_2', response_data )
        

class ChangePasswordView(APIView):
    def post(self, request):
        try:
            data = request.data
            user_id = data.get("id")
            current_password = data.get("current_password")
            new_password = data.get("new_password")
            confirm_password = data.get("confirm_password")

            # Validate input
            if not all([user_id, current_password, new_password, confirm_password]):
                return ApiResponse.validation_error('False', 'All fields are required')
                

            # Fetch hashed password from DB
            result = get_user_password(user_id)
            if not result:
                return ApiResponse.not_found_error('False','User not found')
            
            hashed_password = result[0]

            # Verify current password
            if not verify_current_password(current_password, hashed_password):
                return ApiResponse.authentication_error('False', 'Current password is incorrect')
               

            # Match new + confirm
            if new_password != confirm_password:
                return ApiResponse.validation_error('False', 'New password and confirm password do not match')
                
            # Update password
            update_user_password(user_id, new_password)

            # Log activity
            current_username = request.META.get("HTTP_X_USERNAME", "Unknown")
            log_user_activity(user_id, f"{current_username} changed password")


            response_data ={
                    "message": "Password changed successfully"
              }
            return ApiResponse.success('True', 'type_2', response_data )
        
         
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))
