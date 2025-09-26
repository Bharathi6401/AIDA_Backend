from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.mobile_app.utils.account_utils import *
import logging
logger = logging.getLogger(__name__)


class GetUserDetails(APIView):
    def post(self,request):
        user_id =request.META.get("HTTP_X_USER_ID")

        if not user_id:
            return JsonResponse({"error":"Missing User ID"},status=400)
        user=get_user_details(user_id)

        if not user:
            return JsonResponse({"error": "User not found"}, status=404)

        return JsonResponse({"user": user}, status=200)
    def put(self, request):
        """
        Update user details
        """
        user_data = request.data

        # Validate
        required_fields = ["id", "username", "gender", "address", "contact", "email", "dob"]
        missing = [f for f in required_fields if f not in user_data or not user_data[f]]

        if missing:
            return JsonResponse({"error": f"Missing fields: {', '.join(missing)}"}, status=400)

        # Check if user exists
        existing_user = get_existing_user_data(user_data["id"])
        if not existing_user:
            return JsonResponse({"error": "User not found"}, status=404)

        # Update user
        update_user_details(user_data)

        # Log activity
        log_user_activity(user_data["id"], "Updated user details")

        return JsonResponse({"message": "User details updated successfully"}, status=200)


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
                return JsonResponse({"error": "All fields are required"}, status=400)

            # Fetch hashed password from DB
            result = get_user_password(user_id)
            if not result:
                return JsonResponse({"error": "User not found"}, status=404)

            hashed_password = result[0]

            # Verify current password
            if not verify_current_password(current_password, hashed_password):
                return JsonResponse({"error": "Current password is incorrect"}, status=401)

            # Match new + confirm
            if new_password != confirm_password:
                return JsonResponse({"error": "New password and confirm password do not match"}, status=400)

            # Update password
            update_user_password(user_id, new_password)

            # Log activity
            current_username = request.META.get("HTTP_X_USERNAME", "Unknown")
            log_user_activity(user_id, f"{current_username} changed password")

            return JsonResponse({"message": "Password changed successfully"}, status=200)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)
