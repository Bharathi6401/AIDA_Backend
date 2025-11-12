from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db import connection

class CompanyDetails(APIView):
    def post(self, request):
        try:
            
            user_type = request.data.get("user_type")

            if user_type is None:
                return Response(
                    {"status": "error", "message": "user_type is missing in request body"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            
            user_type = int(user_type)

     
            if user_type != 1:
                return Response({
                    "status": "success",
                    "message": f"No data available for user_type_id {user_type}",
                    "data": None
                }, status=status.HTTP_200_OK)

          
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 
                        id, 
                        name, 
                        description
                    FROM company_details
                    WHERE user_type_id = %s
                """, [user_type])

                rows = cursor.fetchall()

            if not rows:
                return Response({
                    "status": "success",
                    "message": f"No company details found for user_type_id {user_type}",
                    "data": None
                }, status=status.HTTP_200_OK)

            columns = ['id', 'name', 'description']
            company_data = [dict(zip(columns, row)) for row in rows]

            return Response({
                "status": "success",
                "message": f"Company details for user_type_id {user_type}",
                "data": company_data
            }, status=status.HTTP_200_OK)

        except Exception as e:
            return Response({
                "status": "error",
                "message": str(e)
            }, status=status.HTTP_500_INTERNAL_SERVER_ERROR)
