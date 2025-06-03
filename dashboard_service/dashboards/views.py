from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import connection
from rest_framework import status
from .auth_utils import *
from django.contrib.auth.hashers import make_password



class InsertUser(APIView):
    def post(self, request):
        print("checking.......", flush=True)
        username = request.data.get("username")
        fullname = request.data.get("fullname")
        email = request.data.get("email")
        role = request.data.get("role")
        gender = request.data.get("gender")
        raw_password = "user@123"
        hashed_password = make_password(raw_password)

        if not all([username, fullname, email]):
            return Response(
                {"error": "Required fields are missing"},
                status=status.HTTP_400_BAD_REQUEST,
            )

        print("checking.......", flush=True)
        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO insert_user (username, fullname, email, password, role, gender)
                    VALUES (%s, %s, %s, %s, %s, %s)
                """,
                    [username, fullname, email, hashed_password, role, gender],
                )
            return Response(
                {"message": "User inserted successfully"},
                status=status.HTTP_201_CREATED,
            )
        except Exception as e:
            return Response(
                {"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )
