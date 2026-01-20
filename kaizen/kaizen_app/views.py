from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db import connection

class KaiZenHealthCheckAPIView(APIView):
    
    def get(self, request):
        return Response(
            {
                "status": "ok",
                "service": "Hello KaiZen Service",
            },
            status=status.HTTP_200_OK
        )

class DepartmentMasterListView(APIView):
    def get(self, request, *args, **kwargs):
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 
                        department_id,
                        department_name,
                        is_active,
                        created_at,
                        created_by,
                        updated_at
                    FROM public.department_mst
                    ORDER BY department_id ASC
                """)

                # Fetch all rows
                rows = cursor.fetchall()

                # Get column names
                columns = [col[0] for col in cursor.description]

                # Convert to list of dicts
                departments = [
                    dict(zip(columns, row)) for row in rows
                ]

            return Response({
                "status": "success",
                "data": departments,
                "count": len(departments)
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "status": "error",
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)