from rest_framework.views import APIView
from django.http import JsonResponse
from maintenance.utils.user_util  import  *
import json
import logging

logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)


class UserListView(APIView):
    def get(self, request):
        try:
            users = fetch_all_users()
            return JsonResponse(users, safe=False, status=200)
        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)


class UserCreateView(APIView):
    def post(self, request):
        try:
            data = json.loads(request.body.decode("utf-8"))
        except json.JSONDecodeError:
            return JsonResponse({"error": "Invalid JSON format"}, status=400)

        # Get current user from headers
        user_id = request.META.get("HTTP_X_USER_ID")
        username = request.META.get("HTTP_X_USERNAME")

        logger.info(f"User {user_id} ({username}) is performing user upsert")

        line = data.get("line")
        plant = data.get("plant")

        if not line or not plant:
            return JsonResponse(
                {"error": "Both line and plant must be provided."},
                status=400
            )

        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 1 FROM line_mst
                    WHERE line_id = %s AND plant = %s
                """, [line, plant])
                if not cursor.fetchone():
                    return JsonResponse(
                        {"error": "Selected line does not belong to the selected plant."},
                        status=400
                    )

            target_user_id = data.get("id")

            response, status_code = upsert_user(data, user_id=target_user_id, current_user={"id": user_id, "username": username})
            return JsonResponse(response, status=status_code)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)



class FilterUserView(APIView):
    def post(self, request):
        try:
            filters = request.data


            def extract_ids(value):
                if isinstance(value, list):
                    return [v["id"] if isinstance(v, dict) and "id" in v else v for v in value]
                elif isinstance(value, dict) and "id" in value:
                    return [value["id"]]
                elif value is not None:
                    return [value]
                return []


            plant = extract_ids(filters.get("Plant"))
            line = extract_ids(filters.get("Line"))
            usertype = extract_ids(filters.get("Type"))
            isactive = extract_ids(filters.get("Status"))
            department = extract_ids(filters.get("Department"))
            username=extract_ids(filters.get("username"))

            query = ("""
                SELECT 
                    u.id, 
                    u.username, 
                    u.gender, 
                    u.isactive, 
                    ut.user_type AS usertype,
                    ut.id AS userTypeId,
                    ud.designation_name AS designation,
                    ud.designation_id AS designationId,
                    us.state_name AS state,  
                    u.address, 
                    ue.employment_type AS employment_type,
                    u.plant_location, 
                    u.email, 
                    u.contact, 
                    li.line_name AS line, 
                    u.employee_id,
                    up.plant_name AS plant,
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
                WHERE 1=1
                  AND li.plant = u.plant  -- Ensure user's line belongs to their plant
            """)

            params = []

            if plant:
                query += f" AND u.plant IN ({','.join(['%s'] * len(plant))})"
                params.extend(plant)

            if line:
                query += f" AND u.line IN ({','.join(['%s'] * len(line))})"
                params.extend(line)

            if usertype:
                query += f" AND u.usertype IN ({','.join(['%s'] * len(usertype))})"
                params.extend(usertype)

            if isactive:
                query += f" AND u.isactive IN ({','.join(['%s'] * len(isactive))})"
                params.extend(isactive)

            if department:
                query += f" AND u.department IN ({','.join(['%s'] * len(department))})"
                params.extend(department)

            if username:
                query+=f"AND u.username IN ({','.join(['%s']* len(username))})"
                params.extend(username)

            query += " ORDER BY u.updated_at DESC"

            with connection.cursor() as cursor:
                cursor.execute(query, params)
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

            result = [dict(zip(columns, row)) for row in rows]
            return JsonResponse(result, safe=False, status=200)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)