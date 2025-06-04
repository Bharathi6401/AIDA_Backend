from rest_framework.views import APIView
from rest_framework.response import Response
from django.db import connection
from rest_framework import status
from .auth_utils import *
from django.contrib.auth.hashers import make_password

import json
from django.views import View
from django.http import JsonResponse, Http404
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.db import connection
from datetime import datetime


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


# Retrive data
class UserListView(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                "SELECT id, username, gender,isactive usertype, designation, state, address, employment_type, password, plant_location, email, contact, line, employee_id, plant, role  FROM users_mst"
            )
            rows = cursor.fetchall()

        data = [
            {
                "id": row[0],
                "username": row[1],
                "gender": row[2],
                "isactive": row[3],
                "usertype": row[4],
                "designation": row[5],
                "state": row[6],
                "address": row[7],
                "employment_type": row[8],
                "password": row[9],
                "plant_location": row[10],
                "email": row[11],
                "contact": row[12],
                "line": row[13],
                "employee_id": row[14],
                "plant": row[15],
            }
            for row in rows
        ]
        return JsonResponse(data, safe=False, status=200)


# Post
class UserCreateView(APIView):
    def post(self, request, pk=None):
        try:
            data = json.loads(request.body.decode("utf-8"))
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON format"}, status=400)

        user_id = pk or data.get("id")

        hashed_password = make_password(data["password"])

        try:
            with connection.cursor() as cursor:
                if user_id:
                    # update logic
                    cursor.execute(
                        """
                        UPDATE users_mst SET
                            username = %s,
                            gender = %s,
                            isactive = %s,
                            usertype = %s,
                            designation = %s,
                            state = %s,
                            address = %s,
                            employment_type = %s,
                            password = %s,
                            plant_location = %s,
                            email = %s,
                            contact = %s,
                            line = %s,
                            employee_id = %s,
                            plant = %s
                        WHERE id = %s
                    """,
                        [
                            data["username"],
                            data["gender"],
                            data["isactive"],
                            data["usertype"],
                            data["designation"],
                            data["state"],
                            data["address"],
                            data["employment_type"],
                            hashed_password,
                            data["plant_location"],
                            data["email"],
                            data["contact"],
                            data["line"],
                            data["employee_id"],
                            data["plant"],
                            user_id,
                        ],
                    )
                    return JsonResponse(
                        {"message": "User updated successfully"}, status=200
                    )
                else:
                    
                    cursor.execute(
                        """
                        INSERT INTO users_mst (
                            username, gender, isactive, usertype, designation, state, address,
                            employment_type, password, plant_location, email, contact, line,
                            employee_id, plant
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    """,
                        [
                            data["username"],
                            data["gender"],
                            data["isactive"],
                            data["usertype"],
                            data["designation"],
                            data["state"],
                            data["address"],
                            data["employment_type"],
                            hashed_password,
                            data["plant_location"],
                            data["email"],
                            data["contact"],
                            data["line"],
                            data["employee_id"],
                            data["plant"],
                        ],
                    )
                    return JsonResponse(
                        {"message": "User inserted successfully"}, status=201
                    )

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)
