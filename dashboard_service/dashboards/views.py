from django.db import models
from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import connection
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework import status
from .auth_utils import *
from django.db import connection
from rest_framework.views import APIView
from rest_framework.response import Response
from django.contrib.auth.hashers import make_password


class RegisterUser(APIView):

    def post(self, request):
        try:
            data = request.data

            required_fields = ["username", "email", "password"]
            if not all(field in data for field in required_fields):
                return Response(
                    {"error": "Missing required fields"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            with connection.cursor() as cursor:

                if check_user_exists(cursor, data["username"], data["email"]):
                    return Response(
                        {"error": "User already exists"},
                        status=status.HTTP_409_CONFLICT,
                    )

                user_id = register_new_user(cursor, data)

            return Response(
                {"status": True, "user_id": user_id}, status=status.HTTP_201_CREATED
            )

        except Exception as e:
            return Response(
                {"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class InsertUser(APIView):
    def post(self, request):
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

        try:
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    INSERT INTO public.users (username, fullname, email, password, role, gender)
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
