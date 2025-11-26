from django.db import connection
from rest_framework.views import APIView
from django.http import JsonResponse
import json
import logging
from smart_maintenance.response import *
from django.utils.timezone import now


logger = logging.getLogger(__name__)
logging.basicConfig(level=logging.DEBUG)

# class Linemanageview(APIView):
#     def get(self, request):
#         with connection.cursor()as cursor:
#             cursor.execute("""
#                 SELECT 
#                     um.id AS user_id,
#                     um.username,
#                     um.usertype,
#                     ut.user_type,
#                     array_agg(DISTINCT p.plant_name) AS plants,
#                     array_agg(DISTINCT l.line_name) AS lines,   
#                     array_agg(DISTINCT up.id) AS plant_id,
#                     array_agg(DISTINCT ul.id) AS line_id,
#                     array_agg(DISTINCT dm.department_name) AS departments,  
#                     array_agg(DISTINCT ud.id) AS department_id,
#                     array_agg(DISTINCT am.area_name) AS areas,
#                     array_agg(DISTINCT ua.id) AS area_id     
#                     FROM users_mst um
#                     INNER JOIN users_plants up ON um.id = up.user_id
#                     INNER JOIN plant_mst p ON up.plant_id = p.plant_id
#                     INNER JOIN users_lines ul ON um.id = ul.user_id
#                     INNER JOIN line_mst l ON ul.line_id = l.line_id
#                     INNER JOIN user_type ut ON um.usertype= ut.id
#                     INNER JOIN  user_department ud ON um.id= ud.user_id
#                     INNER JOIN department_mst dm ON ud.dept_id=dm.department_id
#                     INNER JOIN user_area ua ON um.id=ua.user_id
#                     INNER JOIN area_mst am ON ua.area_id = am.area_id
#                     GROUP BY um.id, um.username, um.usertype,ut.user_type
#                     ORDER BY um.id""")
#             cloumns=[col[0] for col in cursor.description]
#             rows=cursor.fetchall()
#         data=[dict(zip(cloumns,row))for row in rows]   
#         return JsonResponse(data, safe=False)

# class Linemanageview(APIView):
#     def get(self, requests):
#         with connection.cursor() as cursor:
#             cursor.execute("""
#                 SELECT 
#                     um.id AS user_id,
#                     um.username,
#                     um.usertype,
#                     ut.user_type,
#                     array_remove(array_agg(DISTINCT p.plant_name), NULL) AS plants,
#                     array_remove(array_agg(DISTINCT l.line_name), NULL) AS lines,
#                     array_remove(array_agg(DISTINCT up.plant_id), NULL) AS plant_id,
#                     array_remove(array_agg(DISTINCT ul.line_id), NULL) AS line_id,
#                     array_remove(array_agg(DISTINCT am.area_name), NULL) AS areas,
#                     array_remove(array_agg(DISTINCT ua.area_id), NULL) AS area_id,
#                     array_remove(array_agg(DISTINCT dm.department_name), NULL) AS departments,
#                     array_remove(array_agg(DISTINCT ud.dept_id), NULL) AS department_id
#                 FROM users_mst um
#                 LEFT JOIN users_plants up ON um.id = up.user_id
#                 LEFT JOIN plant_mst p ON up.plant_id = p.plant_id
#                 LEFT JOIN users_lines ul ON um.id = ul.user_id
#                 LEFT JOIN line_mst l ON ul.line_id = l.line_id
#                 LEFT JOIN user_area ua ON um.id = ua.user_id
#                 LEFT JOIN area_mst am ON ua.area_id = am.area_id
#                 LEFT JOIN user_type ut ON um.usertype = ut.id
#                 LEFT JOIN user_department ud ON um.id=ud.user_id
#                 LEFT JOIN department_mst dm ON ud.user_id = dm.department_id
#                 GROUP BY um.id, um.username, um.usertype, ut.user_type
#                 ORDER BY um.id
#             """)
#             columns = [col[0] for col in cursor.description]
#             rows = cursor.fetchall()
#         data = [dict(zip(columns, row)) for row in rows]
#         return JsonResponse(data, safe=False)

class Linemanageview(APIView):
    def get(self, request):
        try:
            with connection.cursor() as cursor:
                cursor.execute("""
                    SELECT 
                        um.id AS user_id,
                        um.username,
                        um.usertype,
                        ut.user_type,
                        COALESCE(array_agg(DISTINCT up.id) FILTER (WHERE up.id IS NOT NULL), ARRAY[]::int[]) AS plant_id,
                        COALESCE(array_agg(DISTINCT p.plant_name) FILTER (WHERE p.plant_name IS NOT NULL), ARRAY[]::text[]) AS plants,
                        COALESCE(array_agg(DISTINCT ul.id) FILTER (WHERE ul.id IS NOT NULL), ARRAY[]::int[]) AS line_id,
                        COALESCE(array_agg(DISTINCT l.line_name) FILTER (WHERE l.line_name IS NOT NULL), ARRAY[]::text[]) AS lines,
                        COALESCE(array_agg(DISTINCT ua.id) FILTER (WHERE ua.id IS NOT NULL), ARRAY[]::int[]) AS area_id,
                        COALESCE(array_agg(DISTINCT am.area_name) FILTER (WHERE am.area_name IS NOT NULL), ARRAY[]::text[]) AS areas,
                        COALESCE(array_agg(DISTINCT dm.department_name) FILTER (WHERE dm.department_name IS NOT NULL), ARRAY[]::text[]) AS departments,
                        COALESCE(array_agg(DISTINCT ud.id) FILTER (WHERE ud.id IS NOT NULL), ARRAY[]::int[]) AS department_id
                    FROM users_mst um
                    LEFT JOIN users_plants up ON um.id = up.user_id
                    LEFT JOIN plant_mst p ON up.plant_id = p.plant_id
                    LEFT JOIN users_lines ul ON um.id = ul.user_id
                    LEFT JOIN line_mst l ON ul.line_id = l.line_id
                    LEFT JOIN user_type ut ON um.usertype = ut.id
                    LEFT JOIN user_department ud ON um.id = ud.user_id
                    LEFT JOIN department_mst dm ON ud.dept_id = dm.department_id
                    LEFT JOIN user_area ua ON um.id = ua.user_id
                    LEFT JOIN area_mst am ON ua.area_id = am.area_id
                    WHERE um.usertype !=1
                    GROUP BY um.id, um.username, um.usertype, ut.user_type
                    ORDER BY um.id
                """)
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()
            data = [dict(zip(columns, row)) for row in rows]
            # return JsonResponse(data, safe=False)
            return ApiResponse.success('true','type_2',data)
        
        except Exception as e:
            return ApiResponse.exception_error('false',str(e))

def user_log_activity(user_id, activity):
    with connection.cursor() as cursor:
        cursor.execute(
            """INSERT INTO user_activity_log(user_id, activity, updated_at) VALUES (%s, %s, %s)""", 
            [user_id, activity, now()]
        )

class AssignlineView(APIView):
    def post(self, request):
        try:
            user_id = request.data.get("user_id")
            line_ids = request.data.get("line_ids", [])
            current_user_id = request.META.get("HTTP_X_USER_ID")
            current_username = request.META.get("HTTP_X_USERNAME", "unknown")
            logger.info(current_username,"bbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbbb")

            if isinstance(line_ids, int):
                line_ids = [line_ids]

            if not user_id or not isinstance(line_ids, list):
                return ApiResponse.validation_error('False', 'user_id and line_ids are required')

            with connection.cursor() as cursor:
                # Get the target user's username
                cursor.execute("SELECT username FROM users_mst WHERE id = %s", [user_id])
                target_user_result = cursor.fetchone()
                if not target_user_result:
                    return ApiResponse.not_found_error('False', 'Target user not found')
                target_username = target_user_result[0]

                # Get line names for meaningful logging
                line_names = {}
                if line_ids:
                    placeholders = ','.join(['%s'] * len(line_ids))
                    cursor.execute(f"SELECT line_id, line_name FROM line_mst WHERE line_id IN ({placeholders})", line_ids)
                    line_names = {row[0]: row[1] for row in cursor.fetchall()}

                # Get current lines with names
                cursor.execute("""
                    SELECT ul.line_id, lm.line_name 
                    FROM users_lines ul 
                    LEFT JOIN line_mst lm ON ul.line_id = lm.line_id 
                    WHERE ul.user_id = %s
                """, [user_id])
                old_lines = {row[0]: row[1] for row in cursor.fetchall()}
                old_line_ids = list(old_lines.keys())

                cursor.execute("DELETE FROM users_lines WHERE user_id = %s", [user_id])
                
                # Calculate changes
                removed_lines = set(old_line_ids) - set(line_ids)
                added_lines = set(line_ids) - set(old_line_ids)
                
                # Log line removals with names
                if removed_lines:
                    removed_line_names = [old_lines.get(lid, f"Line-{lid}") for lid in removed_lines]
                    log_msg = f"{current_username} removed lines: {', '.join(removed_line_names)} from {target_username}"
                    user_log_activity(current_user_id, log_msg)
                
                # Log if all lines were cleared
                if not line_ids and old_line_ids:
                    log_msg = f"{current_username} cleared all lines from {target_username}"
                    user_log_activity(current_user_id, log_msg)
                
                # Add new line assignments
                for line_id in line_ids:
                    cursor.execute("INSERT INTO users_lines (user_id, line_id) VALUES (%s, %s)", [user_id, line_id])
                
                # Log new assignments with names
                if added_lines:
                    added_line_names = [line_names.get(lid, f"Line-{lid}") for lid in added_lines]
                    log_msg = f"{current_username} assigned lines: {', '.join(added_line_names)} to {target_username}"
                    user_log_activity(current_user_id, log_msg)
            
            response_data = {"status": "success", "message": "Lines updated successfully"}
            return ApiResponse.success('True', 'type_2', response_data)
            
        except Exception as e:
            return ApiResponse.exception_error('false', str(e))




class LineByUserAreaId(APIView):
    def post(self, request):
        try:
            data = request.data  
            user_area_ids = data.get("user_area_ids")  

            if not user_area_ids:
                return ApiResponse.validation_error('False', 'user_area_ids is required')

            with connection.cursor() as cursor:
                
                cursor.execute(
                    """
                    SELECT area_id
                    FROM user_area
                    WHERE id = ANY(%s)
                    """,
                    [user_area_ids],
                )
                area_ids = [row[0] for row in cursor.fetchall()]

                if not area_ids:
                    return JsonResponse({"lines": []}, safe=False)

            
                cursor.execute(
                    """
                    SELECT l.line_id, l.line_name, l.area_id
                    FROM line_mst l
                    WHERE l.area_id = ANY(%s)
                      AND l.is_active = true
                    ORDER BY l.line_id ASC
                    """,
                    [area_ids],
                )

                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

            result = [dict(zip(columns, row)) for row in rows]
            # return JsonResponse(result, safe=False)
            return ApiResponse.success('true','type_2',result)

        except Exception as e:
            return ApiResponse.exception_error('false',str(e))


class Linefilter(APIView):
    def post(self, request):
        try:
            filters = request.data

            def extract_ids(value):
                if isinstance(value, list):
                    return [
                        v["id"] if isinstance(v, dict) and "id" in v else v for v in value
                    ]
                elif isinstance(value, dict) and "id" in value:
                    return [value["id"]]
                elif value is not None:
                    return [value]
                return []

            plant = extract_ids(filters.get("Plant"))
            area = extract_ids(filters.get("Area"))
            usertype = extract_ids(filters.get("Type"))
            department = extract_ids(filters.get("Department"))
            username = extract_ids(filters.get("User"))

            # Corrected query using LEFT JOIN with subqueries
            query = """0
                SELECT 
                    u.id,
                    u.username,
                    ut.user_type AS usertype,
                    COALESCE(plant_data.plant_ids, ARRAY[]::INTEGER[]) AS plant_ids,
                    COALESCE(plant_data.plants, ARRAY[]::TEXT[]) AS plants,
                    COALESCE(area_data.area_ids, ARRAY[]::INTEGER[]) AS area_ids,
                    COALESCE(area_data.areas, ARRAY[]::TEXT[]) AS areas,
                    COALESCE(dept_data.department_ids, ARRAY[]::INTEGER[]) AS department_ids,
                    COALESCE(dept_data.departments, ARRAY[]::TEXT[]) AS departments,
                    COALESCE(line_data.line_ids, ARRAY[]::INTEGER[]) AS line_ids,
                    COALESCE(line_data.lines, ARRAY[]::TEXT[]) AS lines

                FROM users_mst u
                INNER JOIN user_type ut ON u.usertype = ut.id

                -- Plants subquery
                LEFT JOIN (
                    SELECT 
                        upl.user_id,
                        ARRAY_AGG(DISTINCT pm.plant_id) AS plant_ids,
                        ARRAY_AGG(DISTINCT pm.plant_name) AS plants
                    FROM users_plants upl
                    INNER JOIN plant_mst pm ON upl.plant_id = pm.plant_id
                    GROUP BY upl.user_id
                ) plant_data ON u.id = plant_data.user_id

                -- Areas subquery
                LEFT JOIN (
                    SELECT 
                        ua.user_id,
                        ARRAY_AGG(DISTINCT am.area_id) AS area_ids,
                        ARRAY_AGG(DISTINCT am.area_name) AS areas
                    FROM user_area ua
                    INNER JOIN area_mst am ON am.area_id = ua.area_id
                    GROUP BY ua.user_id
                ) area_data ON u.id = area_data.user_id

                -- Departments subquery
                LEFT JOIN (
                    SELECT 
                        ud.user_id,
                        ARRAY_AGG(DISTINCT dm.department_id) AS department_ids,
                        ARRAY_AGG(DISTINCT dm.department_name) AS departments
                    FROM user_department ud
                    INNER JOIN department_mst dm ON ud.dept_id = dm.department_id
                    GROUP BY ud.user_id
                ) dept_data ON u.id = dept_data.user_id

                -- Lines subquery (LEFT JOIN allows users without lines)
                LEFT JOIN (
                    SELECT 
                        ul.user_id,
                        ARRAY_AGG(DISTINCT lm.line_id) AS line_ids,
                        ARRAY_AGG(DISTINCT lm.line_name) AS lines
                    FROM users_lines ul
                    INNER JOIN line_mst lm ON lm.line_id = ul.line_id
                    GROUP BY ul.user_id
                ) line_data ON u.id = line_data.user_id

                WHERE 1=1
            """
            
            params = []
            
            # Apply filters using subqueries to avoid excluding users
            if plant:
                query += " AND u.id IN (SELECT user_id FROM users_plants WHERE plant_id IN (" + ','.join(['%s'] * len(plant)) + "))"
                params.extend(plant)
            
            if area:
                query += " AND u.id IN (SELECT user_id FROM user_area WHERE area_id IN (" + ','.join(['%s'] * len(area)) + "))"
                params.extend(area)
                
            if usertype:
                query += " AND u.usertype IN (" + ','.join(['%s'] * len(usertype)) + ")"
                params.extend(usertype)
                
            if department:
                query += " AND u.id IN (SELECT user_id FROM user_department WHERE dept_id IN (" + ','.join(['%s'] * len(department)) + "))"
                params.extend(department)
                
            if username:
                query += " AND u.id IN (" + ','.join(['%s'] * len(username)) + ")"
                params.extend(username)
                
            query += " ORDER BY u.updated_at DESC"
            
            with connection.cursor() as cursor:
                cursor.execute(query, params)
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

            result = [dict(zip(columns, row)) for row in rows]
            # return JsonResponse(result, safe=False, status=200)
            return ApiResponse.success('true','type_2',result)
            
        except Exception as e:
            logger.error(f"Error in FilterUserView API: {str(e)}", exc_info=True)
            return ApiResponse.exception_error('false',str(e))
        

