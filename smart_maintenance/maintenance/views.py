from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.user_util  import  *
import json
import logging

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)


class UserListView(APIView):
    def get(self, request):
        try:
            users = fetch_all_users()
            return JsonResponse(users, safe=False, status=200)
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)


class UserCreateView(APIView):
    def post(self, request, pk=None):
        try:
            data = json.loads(request.body.decode("utf-8"))
            logger.info(request.user)
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON format"}, status=400)
        
        user_id = pk or data.get("id")

        try:
            response, status_code = upsert_user(data, user_id=user_id, current_user=request.user)
            return JsonResponse(response, status=status_code)
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)
