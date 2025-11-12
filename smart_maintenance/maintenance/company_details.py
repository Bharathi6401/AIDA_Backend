from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db import connection

class CompanyDetails(APIView):
    def post(self, request):
        try:
            # Get user_type_id from header
            user_type = request.META.get("HTTP_X_USERTYPE")


            if not user_type:
                return Response(
                    {"status": "error", "message": "User type header (X-USER-TYPE) is missing"},
                    status=status.HTTP_400_BAD_REQUEST
                )

            with connection.cursor() as cursor:
                # Query company details for the given user_type_id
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
                    return Response(
                        {"status": "error", "message": f"No company found for user_type_id {user_type}"},
                        status=status.HTTP_404_NOT_FOUND
                    )

                columns = ['id', 'name', 'description',]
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