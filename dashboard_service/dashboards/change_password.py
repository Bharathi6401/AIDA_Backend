from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection
from django.contrib.auth.hashers import check_password, make_password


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

            with connection.cursor() as cursor:
                cursor.execute("SELECT password FROM users_mst WHERE id = %s", [user_id])
                result = cursor.fetchone()

            if not result:
                return JsonResponse({"error": "User not found"}, status=404)

            hashed_password = result[0]

            if not check_password(current_password, hashed_password):
                return JsonResponse({"error": "Current password is incorrect"}, status=401)

            if new_password != confirm_password:
                return JsonResponse({"error": "New password and confirm password do not match"}, status=400)

            new_hashed_password = make_password(new_password)
            with connection.cursor() as cursor:
                cursor.execute(
                    "UPDATE users_mst SET password = %s WHERE id = %s",
                    [new_hashed_password, user_id]
                )

            return JsonResponse({"message": "Password changed successfully"}, status=200)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)
