from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.change_password_util import *


class ChangePasswordView(APIView):
    def post(self, request):
        try:
            data = request.data
            user_id = data.get("id")
            current_password = data.get("current_password")
            new_password = data.get("new_password")
            confirm_password = data.get("confirm_password")

            if not all([user_id, current_password, new_password, confirm_password]):
                return JsonResponse({"error": "All fields are required"}, status=400)

            result = get_user_password(user_id)
            if not result:
                return JsonResponse({"error": "User not found"}, status=404)

            hashed_password = result[0]

            if not verify_current_password(current_password, hashed_password):
                return JsonResponse({"error": "Current password is incorrect"}, status=401)

            if new_password != confirm_password:
                return JsonResponse({"error": "New password and confirm password do not match"}, status=400)

            update_user_password(user_id, new_password)
            
            current_username = request.META.get("HTTP_X_USERNAME", "Unknown")
            log_user_activity(user_id, f"{current_username} changed password")

            return JsonResponse({"message": "Password changed successfully"}, status=200)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)
