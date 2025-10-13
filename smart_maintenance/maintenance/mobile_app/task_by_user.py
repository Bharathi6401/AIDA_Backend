from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.usertask_utils import *
import json


class UserTasksByAssignee(APIView):
    def post(self, request):
        try:
            user_id = request.META.get("HTTP_X_USER_ID")
            usertype=request.META.get("HTTP_X_USERTYPE")
            data = get_user_tasks_by_assignee(user_id,usertype)
            return JsonResponse(data, safe=False)
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


class LoginUserTasksBreakdown(APIView):
    def post(self, request):
        try:
            user_id = request.META.get("HTTP_X_USER_ID")
            usertype=request.META.get("HTTP_X_USERTYPE")

            if not user_id:
                return JsonResponse(
                    {"status": "error", "message": "Missing X-USER-ID header"},
                    status=400,
                )
            if not usertype:
                return JsonResponse(
                    {"status": "error", "message": "Missing X-USER-TYPE header"},
                    status=400,
                )

            usertype = int(usertype)  # safe to cast now

            data = get_breakdown_tasks_by_user(user_id, usertype)
            return JsonResponse(data, safe=False)

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)


class LoginUserTaskSummaryCounts(APIView):
    def get(self, request):
        try:
            user_id = request.META.get("HTTP_X_USER_ID")
            usertype=request.META.get("HTTP_X_USERTYPE")

            if not user_id:
                return JsonResponse(
                    {"status": "error", "message": "Missing X-USER-ID header"},
                    status=400,
                )
            if not usertype:
                return JsonResponse(
                    {"status": "error", "message": "Missing X-USER-TYPE header"},
                    status=400,
                )

            usertype = int(usertype)  # safe to cast now

            data = get_user_task_summary_counts(user_id, usertype)
            return JsonResponse(data)

        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)
