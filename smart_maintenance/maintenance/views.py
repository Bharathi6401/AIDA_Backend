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

        
        line = data.get("line")
        plant = data.get("plant")

        if not line or not plant:
            return JsonResponse(
                {"error": "Both line and plant must be provided."},
                status=400
            )

        try:

            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 1 FROM line_mst
                    WHERE line_id = %s AND plant = %s
                """, [line, plant])
                if not cursor.fetchone():
                    return JsonResponse(
                        {"error": "Selected line does not belong to the selected plant."},
                        status=400
                    )

            
            response, status_code = upsert_user(data, user_id=pk)
            return JsonResponse(response, status=status_code)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)
