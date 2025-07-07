from django.db import connection
from rest_framework_simplejwt.tokens import RefreshToken
from .auth_utils import *
from .jwt_backend import RawSQLUser
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework import status
from rest_framework.parsers import MultiPartParser, FormParser
import logging

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)


class RegisterUser(APIView):
    def post(self, request):
        try:
            data = request.data

            required_fields = [
                "username",
                "usertype",
                "designation",
                "gender",
                "state",
                "address",
                "employee_id",
                "employment_type",
                "plant",
                "plant_location",
                "email",
                "contact",
                "line",
            ]
            if not all(field in data for field in required_fields):
                return Response(
                    {"error": "Missing required fields"},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            with connection.cursor() as cursor:
                cursor.execute("SET search_path TO public")

                existing_user = check_user_exists(cursor, data.get("email"), data.get("employee_id"))
                if existing_user:
                    _, existing_email, existing_emp_id = existing_user
                    if existing_email == data.get("email"):
                        return Response(
                            {"error": "Email already exists"},
                            status=status.HTTP_409_CONFLICT,
                        )
                    if existing_emp_id == data.get("employee_id"):
                        return Response(
                            {"error": "Employee ID already exists"},
                            status=status.HTTP_409_CONFLICT,
                        )

                user_id = insert_new_user(cursor, data)

                activity = f"User {data.get('username')} registered"
                updated_at = datetime.now()

                cursor.execute("""
                    INSERT INTO user_activity_log (user_id, activity, updated_at)
                    VALUES (%s, %s, %s)
                """, [user_id, activity, updated_at])
            return Response(
                {"status": True, "user_id": user_id}, status=status.HTTP_201_CREATED
            )

        except Exception as e:
            return Response(
                {"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class LoginUser(APIView):
    def post(self, request):
        try:
            data = request.data
            email_or_id = data.get("email_or_id")
            password = data.get("password")

            if not email_or_id or not password:
                return Response(
                    {"error": "Email/Employee ID and Password Required"},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            
            result = get_user_by_credentials(email_or_id, password)
            if not result:
                return Response(
                    {"error": "Invalid credentials"},
                    status=status.HTTP_401_UNAUTHORIZED,
                )

            user_id, hashed_password, isactive, usertype, username = result

            if not isactive:
                return Response(
                    {"error": "User not active"},
                    status=status.HTTP_403_FORBIDDEN,
                )
            
            if usertype == 3:
                return Response(
                    {"error": "Login not allowed for this user type"},
                    status=status.HTTP_403_FORBIDDEN,
                )

            user = RawSQLUser(user_id, hashed_password)
            refresh = RefreshToken.for_user(user)

            refresh["username"] = username

            userData, baseURL, moduleList = find_URL_by_user(user_id)

            if not userData or not baseURL or not moduleList:
                return Response(
                    {"error": "User data not found"},
                    status=status.HTTP_404_NOT_FOUND,
                )

            token_backed_up = get_backup_refreshToken(user_id, str(refresh))
            if not token_backed_up:
                return Response(
                    {"error": "Failed to save refresh token"},
                    status=status.HTTP_500_INTERNAL_SERVER_ERROR,
                )

            activity = f"User {username} logged in"
            updated_at = datetime.now()

            with connection.cursor() as cursor:
                cursor.execute("""
                    INSERT INTO user_activity_log(user_id, activity)
                    VALUES(%s, %s)
                """, [user_id, activity])

            return Response(
                {
                    "auth": True,
                    "accessToken": str(refresh.access_token),
                    "refreshToken": str(refresh),
                    "userData": userData,
                    "baseURL": baseURL,
                    "moduleList": moduleList,
                },
                status=status.HTTP_200_OK,
            )

        except Exception as e:
            return Response(
                {"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class RefreshTokenGenerate(APIView):
    def post(self, request):
        try:
            data = request.data
            refresh_token = data.get("refreshToken")

            if not refresh_token:
                return Response(
                    {"error": "Refresh Token required."},
                    status=status.HTTP_400_BAD_REQUEST,
                )

            result = find_by_token(refresh_token)
            if not result:
                return Response(
                    {"error": "Refresh Token not found."},
                    status=status.HTTP_401_UNAUTHORIZED,
                )
            

            token_id, user_id = result
            hashed_password = get_password_by_id(user_id)
            user = RawSQLUser(user_id, hashed_password)

            new_refresh = RefreshToken.for_user(user)

            delete_by_refreshToken(token_id)
            get_backup_refreshToken(user_id, str(new_refresh))

            return Response(
                {
                    "accessToken": str(new_refresh.access_token),
                    "refreshToken": str(new_refresh),
                },
                status=status.HTTP_200_OK,
            )

        except Exception as e:
            return Response(
                {"error": str(e)}, status=status.HTTP_500_INTERNAL_SERVER_ERROR
            )


class LocationList(APIView):
    def post(self, request):
        try:
            data = request.data
            location_id = data.get("locationID")

            result = find_location_by_id(location_id)
            if not result:
                return Response(
                    {"error": "Location id not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )
            return Response(
                {"location": result},
                status=status.HTTP_200_OK,
            )

        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )

    def get(self, request):
        try:
            result = get_location_list()
            if not result:
                return Response(
                    {"error": "Location list not found."},
                    status=status.HTTP_404_NOT_FOUND,
                )
            return Response(
                {"location": result},
                status=status.HTTP_200_OK,
            )

        except Exception as e:
            return Response(
                {"error": str(e)},
                status=status.HTTP_500_INTERNAL_SERVER_ERROR,
            )




