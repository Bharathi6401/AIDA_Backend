from django.db import connection
from rest_framework.views import APIView
from django.http  import JsonResponse

class userTypeDropDown(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute("SELECT id, user_type FROM user_type")
            columns =  [col[0] for col in cursor.description]
            rows =  cursor.fetchall()

        data =  [dict(zip(columns, row)) for row in rows]
        return  JsonResponse(data, safe=False)
