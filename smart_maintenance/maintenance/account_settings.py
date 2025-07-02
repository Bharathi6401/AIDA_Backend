from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.account_util import *


class AccountRetrieveView(APIView):
    def post(self, request):
        user_id = request.data.get("id")
        if not user_id:
            return JsonResponse({"error": "Missing user ID"}, status=400)

        row = get_user_details(user_id)
        if not row:
            return JsonResponse({"error": "User not found"}, status=404)

        fields = [
            "id", "username", "gender", "gender_name", "isactive",
            "usertype", "usertype_name", "designation", "designation_name",
            "state", "state_name", "address", "employment_type", "employment_type_name",
            "email", "contact", "line", "line_name", "employee_id",
            "plant", "plant_name", "department", "department_name"
        ]
        return JsonResponse({"user": dict(zip(fields, row))}, status=200)


class AccountDetailView(APIView):
    def post(self, request):
        user_data = request.data
        required_fields = [
            "id", "username", "gender", "designation", "state", "address",
            "employment_type", "email", "contact", "line", "employee_id", "plant", "department"
        ]
        missing = [field for field in required_fields if field not in user_data]
        if missing:
            return JsonResponse({"error": f"Missing fields: {', '.join(missing)}"}, status=400)

        update_user_details(user_data)

        row = get_user_details(user_data["id"])
        if not row:
            return JsonResponse({"error": "User not found after update"}, status=404)

        fields = [
            "id", "username", "gender", "gender_name", "isactive",
            "usertype", "usertype_name", "designation", "designation_name",
            "state", "state_name", "address", "employment_type", "employment_type_name",
            "email", "contact", "line", "line_name", "employee_id",
            "plant", "plant_name", "department", "department_name"
        ]
        return JsonResponse({
            "message": "User updated successfully",
            "user": dict(zip(fields, row))
        }, status=200)
