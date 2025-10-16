from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection
from smart_maintenance.response import *



class DashboardSummary(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT
                        (SELECT COUNT(*) FROM public.users_mst) AS total_employees,
                        (SELECT COUNT(*) FROM public.model_master) AS total_machines,
                        (SELECT COUNT(*) FROM public.task_board WHERE maintanence_type = 1) AS total_breakdown,
                        (SELECT COUNT(*) FROM public.task_board WHERE maintanence_type = 2) AS total_maintenance
                """)
                columns = [col[0] for col in cursor.description]
                row = cursor.fetchone()
                data = dict(zip(columns, row))
                # return JsonResponse(data, safe=False)
                return ApiResponse.success("True", "type_2", data)
            
        except Exception as e:
            print("Dashboard API Error:", e)
            return JsonResponse({"error": str(e)}, status=500)
