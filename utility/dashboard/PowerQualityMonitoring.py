from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from django.db import connection


class PowerQualityAPIView(APIView):
    """
    Get all asset names from model_master
    """

    def get(self, request):   # 👈 make sure this exists!
        sql = "SELECT id, machine_name FROM model_master ORDER BY machine_name;"

        with connection.cursor() as cursor:
            cursor.execute(sql)
            columns = [col[0] for col in cursor.description]
            assets = [dict(zip(columns, row)) for row in cursor.fetchall()]

        return Response({"assets": assets}, status=status.HTTP_200_OK)
    












    
