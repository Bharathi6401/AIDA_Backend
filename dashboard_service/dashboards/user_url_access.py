# user_url_access.py

from rest_framework.views import APIView
from django.http import JsonResponse
from dashboards.utils.user_url_util import *


class UserURLAccessView(APIView):
    def post(self, request):
        data = request.data
        user_id = data.get("user_id")
        access_list = data.get("access", [])

        if not user_id:
            return JsonResponse({"error": "user_id is required"}, status=400)

        try:
            upsert_user_url_access(user_id, access_list)

            all_access = fetch_user_url_access(user_id)

            access_response = []
            for row in all_access:
                url_id, base_url, url_name, read, edit = row
                access_response.append({
                    "url_id": url_id,
                    "base_url": base_url,
                    "url_name": url_name,
                    "read": read,
                    "edit": edit,
                })

            return JsonResponse({"user_id": user_id, "access": access_response}, status=200)

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)
