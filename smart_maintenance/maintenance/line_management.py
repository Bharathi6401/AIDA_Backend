from django.db import connection
from rest_framework.views import APIView
from django.http import JsonResponse
import json
import logging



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
                GROUP BY um.id, um.username, um.usertype, ut.user_type
                ORDER BY um.id
            """)
            columns = [col[0] for col in cursor.description]
            rows = cursor.fetchall()
        data = [dict(zip(columns, row)) for row in rows]
        return JsonResponse(data, safe=False)



class AssignlineView(APIView):
    def post(self, request):
        try:
            user_id=request.data.get("user_id")
            line_ids=request.data.get("line_ids",[])

            if isinstance(line_ids, int):
                line_ids = [line_ids]

            if not user_id or not isinstance(line_ids, list):
                    return JsonResponse(
                        {"status": "error", "message": "user_id and line_ids are required"}, status=400)
            with connection.cursor() as cursor:
                cursor.execute("DELETE FROM users_lines WHERE user_id= %s",[user_id])
                for line_id in line_ids:
                    cursor.execute(" INSERT INTO users_lines (user_id,line_id) VALUES (%s, %s)",[user_id,line_id])

            return JsonResponse({"status": "success", "message": "Lines updated successfully"})
        except Exception as e:
            return JsonResponse({"status": "error", "message": str(e)}, status=500)




class LineByUserAreaId(APIView):
    def post(self, request):
        try:
            data = request.data  
            user_area_ids = data.get("user_area_ids")  

            if not user_area_ids:
                return JsonResponse(
                    {"error": "user_area_ids is required"}, status=400
                )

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
            return JsonResponse(result, safe=False)

        except Exception as e:
            return JsonResponse({"error": str(e)}, status=500)


class Linefilter(APIView):
    def post(self,request):
        try:
            filters=request.data

            def extract_ids(value):
                if isinstance(value,list):
                    return[
                        v["id"] if isinstance(v,dict) and "id" in v else v for v in value
                    ]
                elif isinstance(value,dict) and "id"in value:
                    return[value["id"]]
                elif value is not None:
                    return[value]
                return[]
            plant=extract_ids(filters.get("Plant"))
            area=extract_ids(filters.get("Area"))
            usertype=extract_ids(filters.get("Type"))
            department=extract_ids(filters.get("Department"))
            username=extract_ids(filters.get("User"))

            query="""
                SELECT 
    u.id,
    u.username,
    ut.user_type AS usertype,
    ARRAY_AGG(DISTINCT pm.plant_id) AS plant_ids,
    ARRAY_AGG(DISTINCT pm.plant_name) AS plants,
    ARRAY_AGG(DISTINCT am.area_id) AS area_ids,
    ARRAY_AGG(DISTINCT am.area_name) AS areas,
    ARRAY_AGG(DISTINCT dm.department_id) AS department_ids,
    ARRAY_AGG(DISTINCT dm.department_name) AS departments,
    ARRAY_AGG(DISTINCT lm.line_id) AS line_ids,
    ARRAY_AGG(DISTINCT lm.line_name) AS lines

FROM users_mst u
INNER JOIN users_plants upl ON u.id = upl.user_id
INNER JOIN plant_mst pm ON upl.plant_id = pm.plant_id
INNER JOIN user_area ua ON u.id = ua.user_id
INNER JOIN area_mst am ON am.area_id = ua.area_id
INNER JOIN user_department ud ON u.id = ud.user_id
INNER JOIN users_lines ul ON u.id = ul.user_id
INNER JOIN line_mst lm ON lm.line_id = ul.line_id
INNER JOIN department_mst dm ON ud.dept_id = dm.department_id

INNER JOIN user_type ut ON u.usertype = ut.id
WHERE 1=1
                """
            params=[]

            if plant:
                query+=f" AND upl.plant_id IN ({','.join(['%s']*len(plant))})"
                params.extend(plant)
            if area:
                query+=f" AND ua.area_id IN ({','.join(['%s']*len(area))})"
                params.extend(area)
            if usertype:
                query+=f" AND u.usertype IN ({','.join(['%s']*len(usertype))})"
                params.extend(usertype)
            if department:
                query+=f"AND ud.dept_id IN({','.join(['%s']*len(department))})"
                params.extend(department)
            if username:
                query+=f" AND u.id IN ({','.join(['%s']*len(username))})"
                params.extend(username)
            query+="""GROUP BY 
                        u.id, u.username,ut.user_type
                    ORDER BY u.updated_at DESC
            """
            
            with connection.cursor() as cursor:
                cursor.execute(query, params)
                columns = [col[0] for col in cursor.description]
                rows = cursor.fetchall()

            result = [dict(zip(columns, row)) for row in rows]
            return JsonResponse(result, safe=False, status=200)
        except Exception as e:
            logger.error(f"Error in FilterUserView API: {str(e)}", exc_info=True)
            return JsonResponse({"error": str(e)}, status=500)
       
