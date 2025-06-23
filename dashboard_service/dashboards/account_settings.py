from django.http import JsonResponse
from rest_framework.views import APIView
from django.db import connection


class AccountDetailView(APIView):
    def post(self, request):
        
        data = request.data
        user_id = data.get("id")
        username = data.get("username")
        gender = data.get("gender")
        isactive = data.get("isactive")
        usertype = data.get("usertype")
        designation = data.get("designation")
        state = data.get("state")
        address = data.get("address")
        employment_type = data.get("employment_type")
        email = data.get("email")
        contact = data.get("contact")
        line = data.get("line")
        employee_id = data.get("employee_id")
        plant = data.get("plant")
        department = data.get("department")
        print("Logged-in user ID:", user_id)

        with connection.cursor() as cursor:
            cursor.execute(
                """
                UPDATE users_mst
                SET username = %s,
                gender = %s,
                isactive = %s,
                usertype = %s,
                designation = %s,
                state = %s,
                address = %s,
                employment_type = %s,
                email = %s,
                contact = %s,
                line = %s,
                employee_id = %s,
                plant = %s,
                department = %s
                WHERE id = %s   
            """,
                [
                    username,
                    gender,
                    isactive,
                    usertype,
                    designation,
                    state,
                    address,
                    employment_type,
                    email,
                    contact,
                    line,
                    employee_id,
                    plant,
                    department,
                    user_id,
                ],
            )
            with connection.cursor() as cursor:
                cursor.execute(
                    """
                    SELECT
                        u.id, u.username, u.gender, u.isactive, u.usertype, u.designation,
                        u.state, u.address, u.employment_type, u.email,
                        u.contact, u.line, u.employee_id, u.plant, u.department
                    FROM users_mst u
                    INNER JOIN gender_mst gm ON u.gender = gm.gender_id
                    INNER JOIN user_type ut ON u.usertype = ut.id
                    INNER JOIN designation_mst dm ON u.designation = dm.designation_id
                    INNER JOIN state_mst sm ON u.state = sm.state_id
                    INNER JOIN employment_mst em ON u.employment_type = em.employment_id
                    INNER JOIN line_mst lm ON u.line = lm.line_id
                    INNER JOIN plant_mst pm ON u.plant = pm.plant_id
                    INNER JOIN department_mst dmt ON u.department = dmt.department_id
                    WHERE u.id = %s
                    """,
                    [user_id],
                )

                row = cursor.fetchone()

            if not row:
                return JsonResponse(
                    {"error": "User not found after update"}, status=404
                )
        fields = [
            "id",
            "username",
            "gender",
            "isactive",
            "usertype",
            "designation",
            "state",
            "address",
            "employment_type",
            "email",
            "contact",
            "line",
            "employee_id",
            "plant",
            "department",
        ]

        response_data = dict(zip(fields, row))

        return JsonResponse(
            {"message": "User updated successfully"}
        )
