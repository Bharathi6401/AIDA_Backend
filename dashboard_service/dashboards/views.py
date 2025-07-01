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


def hash_password(password: str) -> str:
    return make_password(password)


def dictfetchall(cursor):
    columns = [col[0] for col in cursor.description]
    return [dict(zip(columns, row)) for row in cursor.fetchall()]


# Retrive data
class UserListView(APIView):
    def get(self, request):
        with connection.cursor() as cursor:
            cursor.execute(
                """
                SELECT 
                    u.id, 
                    u.username, 
                    u.gender, 
                    u.isactive, 
                    ut.user_type AS usertype,
                    ut.id as userTypeId,
                    ud.designation_name AS designation,
                    ud.designation_id as designationId,
                    us.state_name AS state,  
                    u.address, 
                    ue.employment_type AS employment_type,
                    u.plant_location, 
                    u.email, 
                    u.contact, 
                    li.line_name AS line, 
                    u.employee_id,
                    up.plant_name AS  plant,
                    dm.department_id AS department
                FROM 
                    users_mst u
                LEFT JOIN user_type ut ON u.usertype = ut.id
                LEFT JOIN designation_mst ud ON u.designation = ud.designation_id
                LEFT JOIN state_mst us ON u.state = us.state_id
                LEFT JOIN employment_mst ue ON u.employment_type = ue.employment_id
                LEFT JOIN plant_mst up ON u.plant = up.plant_id
                LEFT JOIN line_mst li ON u.line = li.line_id
                LEFT JOIN department_mst dm ON u.department = dm.department_id

                                                                                                                                                                                                                                                                                                                                             
                """
            )
            rows = dictfetchall(cursor)
        return JsonResponse(rows, safe=False, status=200)


# Post
class UserCreateView(APIView):
    def post(self, request, pk=None):
        hashedPassword = hash_password("User@123")
        try:
            data = json.loads(request.body.decode("utf-8"))
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON format"}, status=400)

        user_id = pk or data.get("id")

        try:
            with connection.cursor() as cursor:
                if user_id:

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
                            plant_location = %s,
                            email = %s,
                            contact = %s,
                            line = %s,
                            employee_id = %s,
                            plant = %s,
                            password = %s,
                            department = %s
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
                            data["plant_location"],
                            data["email"],
                            data["contact"],
                            data["line"],
                            data["employee_id"],
                            data["plant"],
                            hashedPassword,
                            data["department"],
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
                            employment_type, plant_location, email, contact, line,
                            employee_id, plant, password, department
                        ) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id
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
                            data["plant_location"],
                            data["email"],
                            data["contact"],
                            data["line"],
                            data["employee_id"],
                            data["plant"],
                            hashedPassword,
                            data["department"],
                        ],
                    )
                    userid = cursor.fetchone()[0]

                    # cursor.execute(
                    #     """
                    #     INSERT INTO user_url_access (user_id, url_id, read, edit)
                    #     SELECT %s, id, TRUE, FALSE FROM base_url_master
                    #     """,
                    #     [userid],
                    # )

                    cursor.execute(
                        """
                    INSERT INTO user_url_access(user_id, url_id, read, edit)
                    SELECT %s, ub.url_id, TRUE, TRUE
                    FROM user_base_url_mapping ub
                    WHERE ub.usertype = %s
                    """,
                        [userid, data["usertype"]],
                    )

                    return JsonResponse(
                        {"message": "User inserted successfully"}, status=201
                    )

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)
