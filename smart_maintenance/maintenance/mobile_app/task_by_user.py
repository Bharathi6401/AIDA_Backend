from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.usertask_utils import *
import json


class UserTasksByAssignee(APIView):
    def post(self, request):
        try:
            print(request.data, 'gggggggggg')
            user_id = request.META.get("HTTP_X_USER_ID")
            usertype=request.META.get("HTTP_X_USERTYPE")
            data = get_user_tasks_by_assignee(user_id,usertype)
            range_type = request.data.get("range", "all")

            # optional from/to date (ISO string from frontend)
            from_date = request.data.get("from_date")
            to_date = request.data.get("to_date")

            date_filter_sql = ""

            if from_date and to_date:
                # Manual range from frontend (convert string to timestamp)
                date_filter_sql = "tb.updated_at BETWEEN %s AND %s"
                date_params = [from_date, to_date]
            elif range_type == "today":
                date_filter_sql = "tb.updated_at::date = CURRENT_DATE"
                date_params = []
            elif range_type == "last7":
                date_filter_sql = "tb.updated_at >= NOW() - INTERVAL '7 day'"
                date_params = []
            elif range_type == "last30":
                date_filter_sql = "tb.updated_at >= NOW() - INTERVAL '30 day'"
                date_params = []
            else:
                date_filter_sql = ""
                date_params = []

            data = get_user_tasks_by_assignee(user_id, date_filter_sql, date_params)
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
